#!/usr/bin/env python3
"""Obsidian connector: the vault as a knowledge graph for every agent. Standard library only.

  connector.py status                                   vault, index, app, command-line tool, search by meaning
  connector.py find "<text>" [--top N]                  keyword search over titles, aliases, headings and bodies
  connector.py links "<note>"                           backlinks and outgoing links
  connector.py neighbours "<note>" [--depth N]          the notes around a note
  connector.py search "<query>" [--seed "<note>" ...] [--top N]
                                                        keywords, meaning (when the app and Smart Connections are
                                                        ready) and link closeness, fused by rank; says why each came back
  connector.py semantic "<query>" [--top N]             search by meaning: the connector's own vectors when
                                                        `knowledge_embeddings` is set, else the Smart Connections plugin
  connector.py embed [--limit N]                        build or refresh the connector's own vectors
  connector.py audit                                    orphans, dead ends, unresolved links
  connector.py read "<note>"                            the note's frontmatter and text
  connector.py suggest-links "<text>" | --file <draft>  existing notes the text should link to (by name, words and
                                                        meaning), with the wikilink
  connector.py related "<note>" [--top N]               its nearest notes by meaning, grouped by kind
  connector.py check-note <file>                        every link resolves (or the nearest note), frontmatter sound
  connector.py recent [--days N]                        notes changed lately, with their links in and out
  connector.py setup --vault <path> | --off             what `px connect obsidian` runs

Add --json to any command for JSON. Add --read-only to answer from the existing index without refreshing it or
writing anything (the output says when the index is more than a day old). The vault's place is the `knowledge`
handle in the home's praxis.yaml (PRAXIS_HOME names another home); optional `knowledge_exclude` there lists folders
or patterns to skip: they stay out of search, links and suggestions, and `read` still opens a note there by its path.
Optional `knowledge_kinds` there adds the home's own note types and top folders to the kinds below:
`knowledge_kinds: {types: {<frontmatter type>: <kind>}, folders: {<top folder>: <kind>}}`, a kind being one of
concept, hub, project, paper, session, column or capture.
The connector never writes into the vault. Its index lives in <home>/state/knowledge-index/.

Search by meaning without the app: set `knowledge_embeddings: {url: <OpenAI-compatible base URL>, model: <id>}` in
praxis.yaml (a local LM Studio or Ollama server, for example). The connector then embeds each note itself, keeps the
vectors in its own index, and answers `semantic`, `related` and the meaning legs from them.
"""
from __future__ import annotations

import fnmatch, hashlib, json, math, operator, os, re, shutil, sqlite3, subprocess, sys, time, unicodedata, urllib.error, urllib.request, uuid
from array import array
from collections import defaultdict, deque
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "core" / "tools"))
import praxis_home  # noqa: E402

CLI = os.environ.get("PRAXIS_OBSIDIAN_CLI", "obsidian")
SCHEMA = 4
WIKI = re.compile(r"(!?)\[\[([^\[\]\n]+?)\]\]")
MDLINK = re.compile(r"(!?)\[[^\]\n]*\]\((?:<([^>\n]+)>|([^)\n]+?))(?:\s+\"[^\"]*\")?\)")
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
FENCE = re.compile(r"^\s*(```|~~~)")


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


class Fail(Exception):
    pass


# ------------------------------------------------------------------ home and vault
def home() -> Path:
    try:
        return Path(praxis_home.place("home"))
    except FileNotFoundError:
        return praxis_home.settings_path().parent


def vault() -> Path:
    try:
        v = Path(praxis_home.place("knowledge"))
    except FileNotFoundError:
        raise Fail(f"no praxis.yaml at {praxis_home.settings_path()}; run: px connect obsidian --vault <path>")
    except KeyError:
        raise Fail("no `knowledge` handle in praxis.yaml; run: px connect obsidian --vault <path>")
    if not v.is_dir():
        raise Fail(f"the vault folder does not exist: {v}")
    return v


def excludes() -> list[str]:
    try:
        ex = praxis_home.load().get("knowledge_exclude") or []
    except FileNotFoundError:
        return []
    return [str(e).strip("/") for e in (ex if isinstance(ex, list) else [ex]) if e]


def excluded(rel: str, pats: list[str]) -> bool:
    rel = nfc(rel)
    return any(rel == p or rel.startswith(p + "/") or fnmatch.fnmatch(rel, p) for p in pats)


def under_excluded(rel: str, pats: list[str]) -> bool:
    """The path or any folder above it is excluded (the walk prunes folders, so a file inherits its folder's exclusion)."""
    parts = nfc(rel).split("/")
    return any(excluded("/".join(parts[: i + 1]), pats) for i in range(len(parts)))


def index_path() -> Path:
    try:
        state = Path(praxis_home.place("state"))
    except (KeyError, FileNotFoundError):
        state = home() / "state"
    return state / "knowledge-index" / "index.sqlite3"


# ------------------------------------------------------------------ parsing one note
def strip_code(text: str) -> str:
    out, fenced = [], False
    for line in text.split("\n"):
        if FENCE.match(line):
            fenced = not fenced
            out.append("")
            continue
        out.append("" if fenced else re.sub(r"`[^`\n]*`", "", line))
    return "\n".join(out)


def split_front(text: str) -> tuple[str, str]:
    if text.startswith("---\n") or text.startswith("---\r\n"):
        end = re.search(r"\r?\n---\s*(\r?\n|$)", text[3:])
        if end:
            return text[4 : 3 + end.start()], text[3 + end.end() :]
    return "", text


def parse_front(fm: str) -> dict:
    if not fm.strip():
        return {}
    try:
        data = praxis_home.parse_yaml(fm)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    data = {}
    for line in fm.splitlines():
        k, sep, v = line.partition(":")
        if sep and k and not k.startswith((" ", "-")):
            data[k.strip()] = v.strip().strip("\"'")
    return data


def parse_note(text: str) -> dict:
    fm_text, body = split_front(text)
    fm = parse_front(fm_text)
    al = fm.get("aliases", fm.get("alias")) or []
    if isinstance(al, str):
        al = [a.strip() for a in al.split(",")]
    aliases = [str(a) for a in al if a]
    clean = strip_code(text)
    headings = [m.group(2) for line in strip_code(body).split("\n") if (m := HEADING.match(line))]
    links = []
    for lineno, line in enumerate(clean.split("\n"), 1):
        for m in WIKI.finditer(line):
            target = m.group(2).split("|", 1)[0].rstrip("\\").split("#", 1)[0].split("^", 1)[0].strip()
            if target:
                links.append((target, "embed" if m.group(1) else "link", lineno, "wiki"))
        for m in MDLINK.finditer(line):
            t = (m.group(2) or m.group(3)).strip()
            if re.match(r"^[a-zA-Z][\w+.-]*:", t) or t.startswith("#"):
                continue
            t = unquote(t.split("#", 1)[0])
            if t:
                links.append((t, "embed" if m.group(1) else "link", lineno, "md"))
    return {"fm": fm, "aliases": aliases, "headings": headings, "body": body, "links": links}


# ------------------------------------------------------------------ the index
def connect_db() -> sqlite3.Connection:
    p = index_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(p)
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
        CREATE TABLE IF NOT EXISTS files(id INTEGER PRIMARY KEY, path TEXT UNIQUE, mtime INTEGER, size INTEGER,
            note INTEGER, title TEXT, aliases TEXT, headings TEXT, fm TEXT);
        CREATE TABLE IF NOT EXISTS links(src TEXT, raw TEXT, kind TEXT, line INTEGER, style TEXT, dst TEXT, how TEXT);
        CREATE INDEX IF NOT EXISTS links_src ON links(src);
        CREATE INDEX IF NOT EXISTS links_dst ON links(dst);
        CREATE VIRTUAL TABLE IF NOT EXISTS fts USING fts5(title, aliases, headings, body,
            tokenize='unicode61 remove_diacritics 2');
        CREATE TABLE IF NOT EXISTS vecs(path TEXT PRIMARY KEY, mtime INTEGER, size INTEGER, model TEXT, vec BLOB);
        """
    )
    return db


def meta(db, k, v=None):
    if v is None:
        r = db.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
        return r[0] if r else None
    db.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (k, str(v)))


def walk(root: Path, pats: list[str]):
    files, placeholders, skipped = {}, 0, 0
    for d, dirs, names in os.walk(root):
        reld = os.path.relpath(d, root)
        reld = "" if reld == "." else reld.replace(os.sep, "/")
        keep = []
        for x in dirs:
            r = f"{reld}/{x}" if reld else x
            if x.startswith("."):
                continue
            if excluded(r, pats):
                skipped += 1
                continue
            keep.append(x)
        dirs[:] = keep
        for n in names:
            if n.startswith("."):
                placeholders += n.endswith(".md.icloud")
                continue
            r = f"{reld}/{n}" if reld else n
            if excluded(r, pats):
                continue
            try:
                st = os.stat(os.path.join(d, n))
            except OSError:
                continue
            files[r] = (st.st_mtime_ns, st.st_size)
    return files, placeholders, skipped


def excluded_notes(root: Path, pats: list[str]) -> list[str]:
    """Notes inside excluded folders (never indexed; used only to resolve links into them)."""
    out = []
    for d, dirs, names in os.walk(root):
        reld = os.path.relpath(d, root)
        reld = "" if reld == "." else reld.replace(os.sep, "/")
        dirs[:] = [x for x in dirs if not x.startswith(".")]
        if not under_excluded(reld, pats) if reld else True:
            continue
        out += [nfc(f"{reld}/{n}") for n in names if n.endswith(".md") and not n.startswith(".")]
    return out


class Resolver:
    def __init__(self, rows):
        self.exact, self.name, self.alias, self.paths = {}, defaultdict(list), defaultdict(list), []
        for path, note, aliases in rows:
            low = nfc(path).lower()
            self.paths.append(path)
            self.exact[low] = path
            if note:
                stem = low[:-3]
                self.exact.setdefault(stem, path)
                self.name[stem.rsplit("/", 1)[-1]].append(path)
                for a in json.loads(aliases or "[]"):
                    self.alias[nfc(a).lower()].append(path)
            else:
                self.name[low.rsplit("/", 1)[-1]].append(path)

    @staticmethod
    def pick(cands, src):
        folder = src.rsplit("/", 1)[0] if "/" in src else ""
        same = [c for c in cands if (nfc(c).rsplit("/", 1)[0] if "/" in c else "") == folder]
        return sorted(same or cands, key=lambda c: (c.count("/"), len(c), c))[0]

    def resolve(self, src, raw, style="wiki"):
        t, src = nfc(raw.strip().replace("\\", "/")), nfc(src)
        if style == "md" and not t.startswith("/"):
            rel = os.path.normpath(os.path.join(os.path.dirname(src), t)).replace(os.sep, "/").lower()
            for key in (rel, rel[:-3] if rel.endswith(".md") else rel):
                if key in self.exact:
                    return self.exact[key], "path"
        low = t.lstrip("/").lower()
        if low in self.exact:
            return self.exact[low], "path"
        if "/" in low:
            cands = [p for p in self.paths if nfc(p).lower() in (low, low + ".md")
                     or nfc(p).lower().endswith(("/" + low + ".md", "/" + low))]
            if cands:
                return self.pick(cands, src), "path"
        base = low.rsplit("/", 1)[-1]
        if base.endswith(".md"):
            base = base[:-3]
        if self.name.get(base):
            return self.pick(self.name[base], src), "name"
        if self.alias.get(low):
            return self.pick(self.alias[low], src), "alias"
        return None, None


def update(db, root: Path) -> dict:
    t0 = time.time()
    pats = excludes()
    if meta(db, "vault") != str(root) or meta(db, "schema") != str(SCHEMA) or meta(db, "exclude") != json.dumps(pats):
        for t in ("files", "links", "fts"):
            db.execute(f"DELETE FROM {t}")
        meta(db, "vault", root); meta(db, "schema", SCHEMA); meta(db, "exclude", json.dumps(pats))
        meta(db, "built_at", time.strftime("%Y-%m-%dT%H:%M:%S"))
    disk, placeholders, skipped = walk(root, pats)
    known = {p: (i, m, s) for i, p, m, s in db.execute("SELECT id, path, mtime, size FROM files")}
    removed = [p for p in known if p not in disk]
    changed = [p for p, ms in disk.items() if p not in known or known[p][1:] != ms]
    unreadable = []
    for p in removed:
        db.execute("DELETE FROM fts WHERE rowid=?", (known[p][0],))
        db.execute("DELETE FROM files WHERE path=?", (p,))
        db.execute("DELETE FROM links WHERE src=?", (p,))
    for p in changed:
        note = p.lower().endswith(".md")
        info = {"fm": {}, "aliases": [], "headings": [], "body": "", "links": []}
        if note:
            try:
                info = parse_note((root / p).read_text(encoding="utf-8", errors="replace"))
            except OSError:
                unreadable.append(p)
                continue
        if p in known:
            db.execute("DELETE FROM fts WHERE rowid=?", (known[p][0],))
            db.execute("DELETE FROM links WHERE src=?", (p,))
            db.execute("DELETE FROM files WHERE path=?", (p,))
        title = p.rsplit("/", 1)[-1][:-3] if note else p.rsplit("/", 1)[-1]
        cur = db.execute("INSERT INTO files(path, mtime, size, note, title, aliases, headings, fm) VALUES(?,?,?,?,?,?,?,?)",
                         (p, *disk[p], int(note), title, json.dumps(info["aliases"], ensure_ascii=False),
                          json.dumps(info["headings"], ensure_ascii=False), json.dumps(info["fm"], ensure_ascii=False, default=str)))
        if note:
            db.execute("INSERT INTO fts(rowid, title, aliases, headings, body) VALUES(?,?,?,?,?)",
                       (cur.lastrowid, nfc(title), " ".join(info["aliases"]), " ".join(info["headings"]), info["body"]))
            db.executemany("INSERT INTO links(src, raw, kind, line, style) VALUES(?,?,?,?,?)",
                           [(p, *lk[:3], lk[3]) for lk in info["links"]])
    if removed or any(p not in known for p in changed):
        targets = None  # the set of names changed: resolve every link again
    else:
        targets = changed
    if removed or changed:
        res = Resolver(db.execute("SELECT path, note, aliases FROM files").fetchall())
        q = "SELECT rowid, src, raw, style FROM links" + ("" if targets is None else
            f" WHERE src IN ({','.join('?' * len(targets))})")
        rows = db.execute(q, () if targets is None else targets).fetchall()
        db.executemany("UPDATE links SET dst=?, how=? WHERE rowid=?",
                       [(*res.resolve(src, raw, style), rid) for rid, src, raw, style in rows])
        # A link into an excluded folder is not broken (Obsidian opens it): resolve it there, marked `excluded`,
        # without putting the note into search or the graph.
        gone = db.execute("SELECT rowid, src, raw, style FROM links WHERE dst IS NULL").fetchall()
        if gone and pats:
            xres = Resolver([(r, 1, "[]") for r in excluded_notes(root, pats)])
            db.executemany("UPDATE links SET dst=?, how='excluded' WHERE rowid=?",
                           [(d, rid) for rid, src, raw, style in gone if (d := xres.resolve(src, raw, style)[0])])
        meta(db, "updated_at", time.strftime("%Y-%m-%dT%H:%M:%S"))
    db.commit()
    stats = {"changed": len(changed), "removed": len(removed), "unreadable": len(unreadable),
             "icloud_not_downloaded": placeholders, "excluded_folders": skipped, "seconds": round(time.time() - t0, 3)}
    meta(db, "last_update", json.dumps(stats)); db.commit()
    return stats


READ_ONLY = {"on": False, "note": None}


def open_index():
    root = vault()
    if not READ_ONLY["on"]:
        db = connect_db()
        return root, db, update(db, root)
    p = index_path()  # --read-only: answer from the existing index; write nothing anywhere
    if not p.is_file():
        raise Fail(f"no index at {p}; run any command once without --read-only to build it")
    db = sqlite3.connect(f"file:{p}?mode=ro&immutable=1", uri=True)
    stamp = meta(db, "updated_at") or meta(db, "built_at")
    age = int(time.time() - time.mktime(time.strptime(stamp, "%Y-%m-%dT%H:%M:%S"))) if stamp else None
    note = {"read_only": True, "index_changed_at": stamp, "index_age_seconds": age}
    if meta(db, "vault") != str(root):
        note["warning"] = "the index was built for another vault"
    elif age is None or age > 86400:
        note["warning"] = "the index is more than a day old; notes changed since then are not reflected"
    READ_ONLY["note"] = note
    return root, db, {"changed": 0, "removed": 0, "unreadable": 0, "icloud_not_downloaded": 0, "excluded_folders": 0,
                      "seconds": 0.0, "read_only": True}


# ------------------------------------------------------------------ graph helpers
def find_note(db, name: str) -> tuple[str, list[str]]:
    n = nfc(name).strip().strip("[]").split("|", 1)[0].split("#", 1)[0].strip()
    rows = db.execute("SELECT path, aliases FROM files WHERE note=1").fetchall()
    low = n.lower().lstrip("/")
    base = low.removesuffix(".md")
    hit = [p for p, _ in rows if nfc(p).lower() == low] or \
          [p for p, _ in rows if nfc(p).lower()[:-3] == base or nfc(p).lower()[:-3].endswith("/" + base)]
    if not hit:
        hit = [p for p, a in rows if low in (nfc(x).lower() for x in json.loads(a or "[]"))]
    if not hit:
        sugg = [r["path"] for r in keyword(db, n, 5)]
        raise Fail(f"no note named {name!r}" + (f"; closest by keyword: {', '.join(sugg)}" if sugg else ""))
    hit.sort(key=lambda c: (c.count("/"), len(c), c))
    return hit[0], hit[1:]


def edges(db):
    out, inc = defaultdict(set), defaultdict(set)
    for s, d in db.execute("SELECT l.src, l.dst FROM links l JOIN files f ON f.path=l.dst AND f.note=1 WHERE l.dst IS NOT NULL AND l.src != l.dst"):
        out[s].add(d); inc[d].add(s)
    return out, inc


def bfs(out, inc, start, depth):
    seen = {start: (0, None, None)}
    q = deque([start])
    while q:
        cur = q.popleft()
        dist = seen[cur][0]
        if dist >= depth:
            continue
        for nxt, direction in [(x, "out") for x in sorted(out[cur])] + [(x, "in") for x in sorted(inc[cur])]:
            if nxt not in seen:
                seen[nxt] = (dist + 1, cur, direction)
                q.append(nxt)
    seen.pop(start)
    return seen


# ------------------------------------------------------------------ keyword search
def fts_query(text: str, mode: str) -> str:
    toks = [t for t in re.findall(r"\w+", nfc(text).lower()) if t]
    return f" {mode} ".join(f'"{t}"*' for t in toks)


def keyword(db, text: str, top: int):
    rows = []
    for mode in ("AND", "OR"):
        q = fts_query(text, mode)
        if not q:
            return []
        rows = db.execute(
            "SELECT f.path, bm25(fts, 10.0, 8.0, 4.0, 1.0) AS s, snippet(fts, 3, '[', ']', '…', 12), f.title, f.aliases, f.headings "
            "FROM fts JOIN files f ON f.id = fts.rowid WHERE fts MATCH ? ORDER BY s LIMIT ?", (q, top)).fetchall()
        if rows:
            break
    if not rows:
        return []
    best = rows[0][1] or -1.0
    toks = re.findall(r"\w+", nfc(text).lower())
    res = []
    for path, s, snip, title, aliases, heads in rows:
        where = [w for w, v in (("title", title), ("aliases", aliases), ("headings", heads)) if any(t in (v or "").lower() for t in toks)]
        res.append({"path": path, "score": round(s / best, 3) if best else 0.0, "matched": where + ["body"] if "[" in snip else where,
                    "snippet": snip, "match": "all words" if mode == "AND" else "some words"})
    return res


# ------------------------------------------------------------------ the app and its command-line tool
def run_cli(name: str, *args, timeout=10) -> str | None:
    try:
        r = subprocess.run([CLI, f"vault={name}", *args], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    out = r.stdout.strip()
    if r.returncode != 0 or not out:
        return None
    return out[3:].strip() if out.startswith("=> ") else out


def app_running() -> bool:
    if os.environ.get("PRAXIS_OBSIDIAN_ASSUME_RUNNING") == "1":  # tests with a stand-in command-line tool
        return True
    try:
        if sys.platform == "win32":
            r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Obsidian.exe"], capture_output=True, text=True, timeout=5)
            return "Obsidian.exe" in r.stdout
        return subprocess.run(["pgrep", "-i", "-x", "obsidian"], capture_output=True, timeout=5).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def app_state(root: Path) -> dict:
    """Ask the app only when it is already running, so that nothing here starts it."""
    st = {"app_running": app_running(), "cli": shutil.which(CLI), "cli_answers": False, "vault_open": False,
          "semantic": False, "semantic_why": ""}
    if not st["cli"]:
        st["semantic_why"] = f"the Obsidian command-line tool ({CLI}) is not on PATH"
    elif not st["app_running"]:
        st["semantic_why"] = "the Obsidian app is not running"
    else:
        got = run_cli(root.name, "vault", "info=path", timeout=5)
        st["cli_answers"] = got is not None
        st["vault_open"] = bool(got) and os.path.realpath(os.path.expanduser(got)) == os.path.realpath(root)
        if not st["vault_open"]:
            st["semantic_why"] = "the app is running but does not answer for this vault (open the vault in Obsidian)"
        else:
            code = ('code={const p=app.plugins.plugins["smart-connections"]; '
                    'const s=p?.env?.smart_sources; s && p?.env?.lookup_lists && p.env.state === "loaded" ? "READY " + (s.items ? Object.keys(s.items).length : -1) '
                    ': p ? "NOT_READY " + (p.env?.state || "none") : "PLUGIN_MISSING"}')
            probe = run_cli(root.name, "eval", code) or run_cli(root.name, "eval", code)  # the app now and then misses one call
            if probe and probe.startswith("READY"):
                st["semantic_entries"] = int(probe.split()[1])
                st["semantic"] = st["semantic_entries"] != 0
                st["semantic_why"] = "" if st["semantic"] else "the Smart Connections index is empty; rebuild it in Obsidian"
            elif probe and probe.startswith("NOT_READY"):
                st["semantic_state"] = probe.split()[-1]
                st["semantic_loadable"] = st["semantic_state"] in ("init", "loading")
                st["semantic_why"] = (f"Smart Connections has not finished loading its index (state: {st['semantic_state']}); "
                                      "`semantic` starts the plugin's own load and waits for it")
            elif probe == "PLUGIN_MISSING":
                st["semantic_why"] = "the Smart Connections plugin is not installed or not enabled"
            else:
                st["semantic_why"] = "the app did not answer the plugin probe"
    return st


FIRE = ("(()=>{{const q={q};const top={top};const env=app.plugins.plugins['smart-connections'].env;window.{v}='PENDING';"
        "let pr;if(env.lookup_lists?.new_item){{const l=env.lookup_lists.new_item({{query:q}});"
        "pr=l.get_results({{query:q,results_collection_key:{coll},limit:top}});}}"
        "else if(env.smart_sources?.lookup){{pr=env.smart_sources.lookup({{hypotheticals:[q],filter:{{limit:top}}}});}}"
        "else{{window.{v}='ERROR: no supported Smart Connections lookup';return 'ERROR';}}"
        "Promise.resolve(pr).then(r=>{{window.{v}=JSON.stringify(r.slice(0,top).map(x=>({{path:x.item?.path||x.item?.key||x.path,score:x.score}})))}})"
        ".catch(e=>{{window.{v}='ERROR: '+e.message}});return 'FIRED';}})()")


LOAD = ("(()=>{const e=app.plugins.plugins['smart-connections'].env;if(e.state!=='init')return 'ALREADY '+e.state;"
        "window._praxis_sc_load='PENDING';Promise.resolve(e.before_load()).then(c=>c===false?'SKIPPED':e.load())"
        ".then(()=>{window._praxis_sc_load='DONE'}).catch(err=>{window._praxis_sc_load='ERROR: '+err.message});return 'STARTED'})()")


def ensure_loaded(root: Path, st: dict, wait: int) -> dict:
    """Start Smart Connections' own environment load when it sits in `init`, then wait up to `wait` seconds."""
    if st["semantic"] or not st.get("semantic_loadable"):
        return st
    started = run_cli(root.name, "eval", "code=" + LOAD) or ""
    t0 = time.time()
    print(f"Smart Connections is loading its index ({started.lower() or 'no answer'}); waiting up to {wait} s",
          file=sys.stderr)
    while time.time() - t0 < wait:
        time.sleep(3)
        err = run_cli(root.name, "eval", "code=String(window._praxis_sc_load||'')") or ""
        if err.startswith("ERROR"):
            return {**st, "semantic_why": f"Smart Connections failed to load its index: {err[7:]}"}
        st = app_state(root)
        if st["semantic"] or not st.get("semantic_loadable"):
            return st
        print(f"  still loading ({int(time.time() - t0)} s)", file=sys.stderr)
    return {**st, "semantic_why": f"Smart Connections was still loading its index after {wait} s; try again shortly"}


def semantic(root: Path, query: str, top: int, st: dict | None = None, wait: int = 180, notes: bool = False, db=None) -> dict:
    """Sections nearest the query by meaning, or whole notes with notes=True (one vector per note, one hit per note).
    With `knowledge_embeddings` set, whole notes from the connector's own vectors, and the app is not asked."""
    if (cfg := embedder()):
        return own_semantic(db if db is not None else open_index()[1], cfg, query, top)
    st = ensure_loaded(root, st or app_state(root), wait)
    if not st["semantic"]:
        return {"available": False, "why": st["semantic_why"], "results": []}
    v = "_praxis_sem_" + uuid.uuid4().hex[:8]
    t0 = time.time()
    coll = "'smart_sources'" if notes else "env.smart_blocks?'smart_blocks':'smart_sources'"
    if run_cli(root.name, "eval", "code=" + FIRE.format(q=json.dumps(query), top=int(top), v=v, coll=coll)) != "FIRED":
        return {"available": False, "why": "the lookup could not be started", "results": []}
    while time.time() - t0 < 10:
        got = run_cli(root.name, "eval", f"code=window.{v}")
        if got and got != "PENDING":
            run_cli(root.name, "eval", f"code=(()=>{{delete window.{v};return 'ok'}})()")
            if got.startswith("ERROR"):
                return {"available": False, "why": got, "results": []}
            res = []
            for x in json.loads(got):
                p = str(x.get("path") or "")
                note, _, section = p.partition("#")
                res.append({"path": note, "section": section, "score": round(float(x.get("score") or 0), 4)})
            return {"available": True, "seconds": round(time.time() - t0, 2), "results": res}
        time.sleep(0.3)
    return {"available": False, "why": "the lookup was still pending after 10 seconds", "results": []}


NEAREST = ("(()=>{{const e=app.plugins.plugins['smart-connections'].env;const P={p};"
           "const s=e.smart_sources.get(P)||e.smart_sources.get(P.normalize('NFC'))||e.smart_sources.get(P.normalize('NFD'));"
           "if(!s)return 'NO_SOURCE';const v=s.vec;if(!v)return 'NO_VECTOR';const r=[];"
           "for(const x of Object.values(e.smart_sources.items)){{const w=x.vec;if(!w||x.key===s.key||w.length!==v.length)continue;"
           "let d=0,a=0,b=0;for(let i=0;i<v.length;i++){{d+=v[i]*w[i];a+=v[i]*v[i];b+=w[i]*w[i]}}r.push([x.key,d/Math.sqrt(a*b)])}}"
           "r.sort((m,n)=>n[1]-m[1]);return 'NEAREST '+JSON.stringify(r.slice(0,{top}))}})()")


def nearest(root: Path, path: str, top: int, wait: int = 180, db=None) -> dict:
    """Notes nearest one note by meaning: the cosine of Smart Connections' stored note vectors, computed in the app.
    Reads the vectors only; nothing is embedded, queued or saved. With `knowledge_embeddings` set, the connector's own."""
    if (cfg := embedder()):
        return own_nearest(db if db is not None else open_index()[1], cfg, path, top)
    st = ensure_loaded(root, app_state(root), wait)
    if not st["semantic"]:
        return {"available": False, "why": st["semantic_why"], "results": []}
    got = run_cli(root.name, "eval", "code=" + NEAREST.format(p=json.dumps(path), top=int(top)), timeout=30) or ""
    if got in ("NO_SOURCE", "NO_VECTOR"):
        return {"available": False, "why": f"Smart Connections has no vector for {path} yet (new, excluded there, or not embedded)",
                "results": []}
    if not got.startswith("NEAREST "):
        return {"available": False, "why": "the app did not answer the nearest-notes lookup", "results": []}
    return {"available": True, "results": [{"path": p, "score": round(float(x), 4)} for p, x in json.loads(got[8:])]}


# ------------------------------------------------------------------ the connector's own vectors (knowledge_embeddings)
# A note is embedded as its title and text in up to PIECES pieces of PIECE characters, averaged into one vector.
PIECE, PIECES, INLINE = 6000, 2, 25   # INLINE: changed notes embedded during a search before it answers
COVERAGE = 0.9                        # below this share of notes with a vector, search by meaning says to run `embed`
TEXT_VERSION = 1                      # how a note becomes text to embed; raise it when note_vector changes
REFUSED = (400, 413, 422)             # the server read the request and refused this input; any other HTTP error stops


class NoteRejected(Fail):
    """The server refused this input (HTTP 400, 413 or 422): skip the note, keep going."""


def embedder() -> dict | None:
    try:
        cfg = praxis_home.load().get("knowledge_embeddings")
    except FileNotFoundError:
        return None
    if not isinstance(cfg, dict) or not cfg.get("url") or not cfg.get("model"):
        return None
    model = str(cfg["model"])   # the home's choice; no model, and no model's prefixes, are assumed here
    out = {"url": str(cfg["url"]).rstrip("/"), "model": model,
           "query_prefix": str(cfg.get("query_prefix", "")).replace("\\n", "\n"),
           "doc_prefix": str(cfg.get("doc_prefix", "")).replace("\\n", "\n")}
    # The embedding space a stored vector belongs to: everything that shapes a document vector. A vector made under
    # any other server, model, document prefix or text recipe is never compared with this one.
    ident = json.dumps([out["url"], model, out["doc_prefix"], PIECE, PIECES, TEXT_VERSION])
    out["space"] = f"{model}#{hashlib.sha256(ident.encode()).hexdigest()[:12]}"
    return out


def unit(values) -> array | None:
    """The unit vector of `values` as stored (32-bit floats), or None when it cannot be one: a value that is not finite
    before or after conversion, a zero or non-finite length, or a result that is not finite with length one."""
    try:
        if not all(isinstance(t, (int, float)) and not isinstance(t, bool) and math.isfinite(t) for t in values):
            return None
        v = array("f", values)
    except (TypeError, OverflowError):
        return None
    if not all(math.isfinite(t) for t in v):
        return None
    n = math.sqrt(sum(float(t) * t for t in v))
    if not math.isfinite(n) or n == 0:
        return None
    u = array("f", (t / n for t in v))
    return u if usable(u) else None


def usable(v: array) -> bool:
    """A stored vector may be scored: every value finite and its length one, within float rounding."""
    if not v or not all(math.isfinite(t) for t in v):
        return False
    return abs(math.sqrt(sum(float(t) * t for t in v)) - 1.0) < 1e-3


def embed_texts(cfg: dict, texts: list[str], dims: int | None = None) -> list[array]:
    """Unit vectors from the server's /embeddings endpoint (OpenAI-compatible), one per input, in order. An answer
    that is not exactly one finite, nonzero vector of one common length per input (and of `dims`, when given) fails."""
    req = urllib.request.Request(cfg["url"] + "/embeddings", json.dumps({"model": cfg["model"], "input": texts}).encode(),
                                 {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            data = json.load(r)["data"]
    except urllib.error.HTTPError as e:
        if e.code in REFUSED:
            raise NoteRejected(f"the embedding server refused the input (HTTP {e.code})")
        raise Fail(f"the embedding server at {cfg['url']} answered HTTP {e.code} for {cfg['model']}; check the server, "
                   "the model name and any sign-in, then try again")
    except OSError as e:
        raise Fail(f"the embedding server at {cfg['url']} did not answer for {cfg['model']} ({e}); start it and try again")
    except (ValueError, KeyError, TypeError) as e:
        raise Fail(f"the embedding server at {cfg['url']} sent an answer that is not an embeddings list ({e})")
    bad = lambda why: Fail(f"the embedding server at {cfg['url']} sent unusable embeddings ({why})")
    if not isinstance(data, list) or len(data) != len(texts):
        raise bad(f"{len(data) if isinstance(data, list) else 'no'} answers for {len(texts)} inputs")
    by_index = {}
    for x in data:
        i = x.get("index") if isinstance(x, dict) else None
        if not isinstance(i, int) or i in by_index or not 0 <= i < len(texts):
            raise bad(f"index {i!r} is missing, repeated or out of range")
        by_index[i] = x.get("embedding")
    out = []
    for i in range(len(texts)):
        e = by_index[i]
        u = unit(e) if isinstance(e, list) and e else None
        if u is None:
            raise bad(f"answer {i} is not a usable vector (a value that is not finite, overflows or is all zero)")
        if out and len(u) != len(out[0]) or dims is not None and len(u) != dims:
            raise bad(f"answer {i} has {len(u)} dimensions, expected {dims or len(out[0])}")
        out.append(u)
    return out


class NoteUnusable(NoteRejected):
    """The note's pieces were embedded but their average is not a usable vector (they cancel out): skip the note."""


def note_vector(cfg: dict, db, path: str, dims: int | None) -> array:
    title = path.rsplit("/", 1)[-1][:-3]
    row = db.execute("SELECT fts.body FROM fts JOIN files f ON f.id = fts.rowid WHERE f.path=?", (path,)).fetchone()
    body = WIKI.sub(lambda m: m.group(2).split("|")[-1].split("#")[0], row[0] if row else "")
    text = (title + "\n\n" + body).strip()
    pieces = [cfg["doc_prefix"] + text[i:i + PIECE] for i in range(0, len(text), PIECE)][:PIECES] or [cfg["doc_prefix"] + title]
    vs = embed_texts(cfg, pieces, dims)
    v = unit([sum(col) for col in zip(*vs)])
    if v is None:
        raise NoteUnusable(f"the pieces of {path} average to no usable vector")
    return v


def space_dims(db, cfg: dict) -> int | None:
    d = meta(db, "dims:" + cfg["space"])
    return int(d) if d else None


def refresh_vectors(db, cfg: dict, limit: int | None, progress: bool = False, retry_refused: bool = False) -> dict:
    """Embed notes that are new, changed, or embedded in another space; drop vectors of notes that are gone.
    Each vector is computed before its write and committed alone, so the index is never locked during a server call.
    A note the server refuses is recorded without a vector and tried again when it changes, or by `embed`."""
    notes = {p: (m, s) for p, m, s in db.execute("SELECT path, mtime, size FROM files WHERE note=1")}
    rows = {p: (m, s, sp, v is None) for p, m, s, sp, v in db.execute("SELECT path, mtime, size, model, vec FROM vecs")}
    gone = [p for p in rows if p not in notes]
    db.executemany("DELETE FROM vecs WHERE path=?", [(p,) for p in gone])
    db.commit()
    todo = [p for p, ms in notes.items() if p not in rows or rows[p][:2] != ms or rows[p][2] != cfg["space"]
            or (retry_refused and rows[p][3])]
    dims = space_dims(db, cfg)
    done, failed, t0 = 0, [], time.time()
    for p in todo[:limit] if limit is not None else todo:
        try:
            v = note_vector(cfg, db, p, dims)
            if dims is None:
                dims = len(v)
                meta(db, "dims:" + cfg["space"], dims)
            b = v.tobytes()
        except NoteRejected:
            b = None
            failed.append(p)
        db.execute("INSERT OR REPLACE INTO vecs VALUES(?,?,?,?,?)", (p, *notes[p], cfg["space"], b))
        db.commit()
        done += 1
        if progress and done % 50 == 0:
            print(f"  embedded {done} of {len(todo)} ({int(time.time() - t0)} s)", file=sys.stderr)
    return {"embedded": done - len(failed), "failed": failed, "waiting": len(todo) - done, "removed": len(gone),
            "seconds": round(time.time() - t0, 1)}


def vectors(db, cfg: dict) -> dict:
    """The eligible vectors only: this embedding space, this dimension, and a note that is in the index now with the
    same modification time and size as when it was embedded. A deleted, excluded or changed note never comes back."""
    dims = space_dims(db, cfg)
    if dims is None:
        return {}
    try:
        rows = db.execute("SELECT v.path, v.vec FROM vecs v JOIN files f ON f.path = v.path AND f.note = 1 "
                          "AND f.mtime = v.mtime AND f.size = v.size WHERE v.model = ? AND v.vec IS NOT NULL",
                          (cfg["space"],)).fetchall()
    except sqlite3.OperationalError:  # a read-only index built before this table existed
        return {}
    out = {}
    for p, b in rows:
        if len(b) == 4 * dims and usable(v := array("f", b)):
            out[p] = v
    return out


def own_ready(db, cfg: dict) -> tuple[dict, dict]:
    """Bring the vectors up to date (a few notes inline; `embed` does a full build) unless the index is read-only.
    Returns the eligible vectors and a status; the status carries `why` when too few notes have one to search fairly."""
    upd = {"embedded": 0, "waiting": None}
    if not READ_ONLY["on"]:
        try:
            upd = refresh_vectors(db, cfg, INLINE)
        except Fail as e:
            upd["error"] = str(e)
    vs = vectors(db, cfg)
    notes = db.execute("SELECT COUNT(*) FROM files WHERE note=1").fetchone()[0]
    try:
        refused = db.execute("SELECT COUNT(*) FROM vecs v JOIN files f ON f.path = v.path AND f.note = 1 "
                             "WHERE v.model = ? AND v.vec IS NULL", (cfg["space"],)).fetchone()[0]
    except sqlite3.OperationalError:  # a read-only index built before the vectors table existed
        refused = 0
    st = {"vectors": len(vs), "notes": notes, "model": cfg["model"], "space": cfg["space"], **upd}
    if notes and len(vs) < COVERAGE * notes:
        st["why"] = (upd.get("error") or "") + ("; " if upd.get("error") else "") + \
            f"only {len(vs)} of {notes} notes have a current vector for {cfg['model']}" + \
            (f" ({refused} refused by the server)" if refused else "") + "; run `connector.py embed`"
    elif upd.get("waiting"):
        st["note"] = f"{upd['waiting']} notes still need vectors; run `connector.py embed`"
    return vs, st


def ranked(vs: dict, q: array, top: int, skip: str | None = None) -> list[dict]:
    scores = [(sum(map(operator.mul, q, v)), p) for p, v in vs.items() if p != skip and len(v) == len(q)]
    scores.sort(reverse=True)
    return [{"path": p, "section": "", "score": round(s, 4)} for s, p in scores[:top]]


def own_semantic(db, cfg: dict, query: str, top: int) -> dict:
    t0 = time.time()
    vs, st = own_ready(db, cfg)
    if st.get("why"):
        return {"available": False, "why": st["why"], "results": []}
    try:
        q = embed_texts(cfg, [cfg["query_prefix"] + query], space_dims(db, cfg))[0]
    except Fail as e:
        return {"available": False, "why": str(e), "results": []}
    return {"available": True, "engine": "own", "index": st, "seconds": round(time.time() - t0, 2), "results": ranked(vs, q, top)}


def own_nearest(db, cfg: dict, path: str, top: int) -> dict:
    vs, st = own_ready(db, cfg)
    if st.get("why") or path not in vs:
        return {"available": False, "why": st.get("why") or f"no current vector for {path}; run `connector.py embed`", "results": []}
    return {"available": True, "engine": "own", "index": st, "results": ranked(vs, vs[path], top, skip=path)}


# ------------------------------------------------------------------ commands
def cmd_status(a):
    st = {"home": str(home()), "settings": str(praxis_home.settings_path())}
    try:
        root, db, upd = open_index()
    except Fail as e:
        return {**st, "vault_found": False, "why": str(e)}
    n = db.execute("SELECT COUNT(*), SUM(note) FROM files").fetchone()
    nl = db.execute("SELECT COUNT(*), SUM(dst IS NULL) FROM links").fetchone()
    upd_at = meta(db, "updated_at") or meta(db, "built_at")
    age = None
    if upd_at:
        age = int(time.time() - time.mktime(time.strptime(upd_at, "%Y-%m-%dT%H:%M:%S")))
    out = {**st, "vault_found": True, "vault": str(root), "notes": n[1] or 0, "other_files": (n[0] or 0) - (n[1] or 0),
           "links": nl[0], "unresolved_links": nl[1] or 0, "exclude": excludes(), "index": str(index_path()),
           "index_built": meta(db, "built_at"), "index_changed_at": upd_at, "index_age_seconds": age,
           "this_update": upd, **app_state(root)}
    if (cfg := embedder()):  # search by meaning comes from the connector's own vectors, not the app
        have = len(vectors(db, cfg))
        try:
            embed_texts(cfg, ["ping"]); answers, why = True, ""
        except Fail as e:
            answers, why = False, str(e)
        listed = None
        try:  # a server may answer for any model name with whatever model it has loaded
            with urllib.request.urlopen(cfg["url"] + "/models", timeout=10) as r:
                listed = cfg["model"] in [m.get("id") for m in json.load(r).get("data", [])]
        except (OSError, ValueError, AttributeError):
            pass
        if listed is False:
            out["embeddings_warning"] = f"{cfg['model']} is not among the models {cfg['url']}/models lists; check the name"
        out.update(meaning_engine="own", embeddings={"url": cfg["url"], "model": cfg["model"], "server_answers": answers,
                                                      "vectors": have, "notes_without_vector": max((n[1] or 0) - have, 0)})
        short = have < COVERAGE * (n[1] or 0)
        out["semantic"] = answers and not short
        out["semantic_why"] = why or (f"only {have} of {n[1] or 0} notes have a vector; run `connector.py embed`" if short else "")
    return out


def cmd_embed(a):
    if READ_ONLY["on"]:
        raise Fail("embed writes vectors into the index; run it without --read-only")
    _, db, _ = open_index()
    cfg = embedder()
    if not cfg:
        raise Fail("no `knowledge_embeddings` in praxis.yaml; add {url: <OpenAI-compatible base URL>, model: <id>}")
    return {"model": cfg["model"], "url": cfg["url"], **refresh_vectors(db, cfg, a.limit, progress=not a.json, retry_refused=True)}


def cmd_find(a):
    _, db, _ = open_index()
    return {"query": a.text, "results": keyword(db, a.text, a.top)}


def cmd_links(a):
    _, db, _ = open_index()
    path, others = find_note(db, a.note)
    outl = defaultdict(lambda: {"count": 0})
    unres = defaultdict(int)
    for raw, kind, dst, how in db.execute("SELECT raw, kind, dst, how FROM links WHERE src=?", (path,)):
        if dst is None:
            unres[raw] += 1
        else:
            e = outl[(dst, kind)]; e.update(path=dst, kind=kind, via=how); e["count"] += 1
    back = db.execute("SELECT src, COUNT(*) FROM links WHERE dst=? AND src != ? GROUP BY src ORDER BY src", (path, path)).fetchall()
    return {"note": path, "also_named": others, "outgoing": sorted(outl.values(), key=lambda e: e["path"]),
            "unresolved": [{"target": k, "count": v} for k, v in sorted(unres.items())],
            "backlinks": [{"path": s, "count": c} for s, c in back]}


def cmd_neighbours(a):
    _, db, _ = open_index()
    path, others = find_note(db, a.note)
    out, inc = edges(db)
    seen = bfs(out, inc, path, max(1, min(a.depth, 4)))
    res = [{"path": p, "distance": d, "via": via, "direction": "outgoing" if dr == "out" else "backlink"}
           for p, (d, via, dr) in seen.items()]
    res.sort(key=lambda r: (r["distance"], r["path"]))
    return {"note": path, "also_named": others, "depth": a.depth, "neighbours": res}


def cmd_audit(a):
    _, db, _ = open_index()
    notes = [p for (p,) in db.execute("SELECT path FROM files WHERE note=1 ORDER BY path")]
    out, inc = edges(db)
    has_out = {s for (s,) in db.execute("SELECT DISTINCT src FROM links WHERE dst IS NOT NULL AND dst != src")}
    unres = defaultdict(lambda: {"count": 0, "from": set()})
    for src, raw in db.execute("SELECT src, raw FROM links WHERE dst IS NULL"):
        u = unres[nfc(raw).removesuffix(".md")]; u["count"] += 1; u["from"].add(src)
    ul = sorted(({"target": k, "count": v["count"], "from": sorted(v["from"])} for k, v in unres.items()),
                key=lambda x: (-x["count"], x["target"]))
    return {"notes": len(notes), "orphans": [p for p in notes if not inc[p]], "dead_ends": [p for p in notes if p not in has_out],
            "unresolved": ul}


def excluded_file(root: Path, name: str) -> str | None:
    """A note in an excluded folder named by its exact path: readable by path, never found by name or search."""
    rel = nfc(name).strip().strip("/")
    rel = rel if rel.lower().endswith(".md") else rel + ".md"
    f = (root / rel).resolve()
    if root.resolve() not in f.parents or not f.is_file() or not under_excluded(rel, excludes()):
        return None
    return rel


def cmd_read(a):
    root, db, _ = open_index()
    try:
        path, others = find_note(db, a.note)
    except Fail:
        path, others = excluded_file(root, a.note), []
        if not path:
            raise
    text = (root / path).read_text(encoding="utf-8", errors="replace")
    fm_text, body = split_front(text)
    out = {"note": path, "also_named": others, "frontmatter": parse_front(fm_text), "text": body}
    if under_excluded(path, excludes()):
        out["excluded"] = True
    return out


def cmd_semantic(a):
    root = vault()
    r = semantic(root, a.query, a.top, wait=a.wait)
    pats = excludes()
    r["results"] = [x for x in r["results"] if not under_excluded(x["path"], pats)]
    return {"query": a.query, **r}


RRF_K = 10  # rank fusion: a note scores 1/(RRF_K + rank) in each leg that found it, so a top hit by meaning counts
            # as much as a top keyword hit, and a note found by several legs rises above one found by a single leg


def search_words(text: str) -> str:
    """The keyword leg leaves out question words ('who', 'when', 'is'), which would otherwise all have to match."""
    toks = [t for t in re.findall(r"\w+", nfc(text).lower()) if t not in STOP]
    return " ".join(toks) or text


def cmd_search(a):
    t0 = time.time()
    root, db, _ = open_index()
    q = a.query.strip()
    kw = keyword(db, search_words(q), 50) if q else []
    seeds = [find_note(db, s)[0] for s in a.seed]
    st = None if embedder() else app_state(root)
    sem = semantic(root, q, 60, st, wait=a.wait, notes=True, db=db) if q else {"available": False, "why": "no query", "results": []}
    now = time.time()
    mtimes = dict(db.execute("SELECT path, mtime FROM files WHERE note=1").fetchall())
    byname = {nfc(p): p for p in mtimes}
    titles = {p: p.rsplit("/", 1)[-1][:-3] for p in mtimes}
    meaning = {}
    for r in sem.get("results", []):
        p = byname.get(nfc(r["path"]))
        if p and p not in meaning:
            meaning[p] = r["score"]
    legs = {"keyword": [r["path"] for r in kw], "meaning": list(meaning)}
    first = defaultdict(float)
    for lst in legs.values():
        for i, p in enumerate(lst):
            first[p] += 1 / (RRF_K + i + 1)
    # The links leg: closeness to the seeds, or to the best hits by keyword and meaning together.
    anchors = seeds or sorted(first, key=lambda p: (-first[p], p))[:5]
    out, inc = edges(db)
    near = defaultdict(lambda: [0.0, []])
    for anc in anchors:
        name = titles.get(anc, anc)
        for p, (d, via, dr) in bfs(out, inc, anc, 2).items():
            n = near[p]
            n[0] += 0.5 if d == 1 else 0.2
            n[1].append(f"{'linked from' if dr == 'out' else 'links to'} {'seed' if seeds else 'top hit'} '{name}'" if d == 1
                        else f"two links from '{name}' via '{titles.get(via, via)}'")
    legs["links"] = sorted((p for p in near if p in mtimes), key=lambda p: (-near[p][0], -first.get(p, 0), p))
    kwr = {r["path"]: r for r in kw}
    R = defaultdict(lambda: {"score": 0.0, "legs": [], "ranks": {}, "why": []})
    for leg, lst in legs.items():
        for i, p in enumerate(lst):
            e = R[p]; e["score"] += 1 / (RRF_K + i + 1); e["legs"].append(leg); e["ranks"][leg] = i + 1
            if leg == "keyword":
                r = kwr[p]
                e["why"].append(f"keyword rank {i + 1} ({r['match']}; in {', '.join(r['matched']) or 'body'})")
            elif leg == "meaning":
                e["why"].append(f"meaning rank {i + 1} ({meaning[p]:.2f})")
            else:
                more = len(near[p][1]) - 2
                e["why"] += near[p][1][:2] + ([f"and {more} more links to top hits"] if more > 0 else [])
    for p in seeds:
        R.pop(p, None)
    res = []
    for p, e in R.items():
        days = (now - mtimes[p] / 1e9) / 86400
        if days < 90:  # recency only breaks near-ties: at most a seventh of one top rank
            e["score"] += 0.15 / (RRF_K + 1) * (1 - days / 90)
            if days < 30:
                e["why"].append(f"edited {int(days)} days ago")
        res.append({"path": p, "score": round(e["score"], 4), "legs": e["legs"], "ranks": e["ranks"], "why": e["why"]})
    res.sort(key=lambda r: (-r["score"], r["path"]))
    return {"query": a.query, "seeds": seeds, "anchors": anchors, "meaning": sem["available"] or sem.get("why"),
            "fusion": f"reciprocal rank, k={RRF_K}", "seconds": round(time.time() - t0, 2), "results": res[: a.top]}


# ------------------------------------------------------------------ growing the vault: link suggestions and note checks
# What a note is, for suggestions and `related`: its frontmatter `type`, else its top folder.
TYPE_KIND = {"concept": "concept", "hub": "hub", "project": "project", "paper": "project", "paper-note": "paper",
             "session-plan": "session", "column": "column", "quick-capture": "capture"}
FOLDER_KIND = {"concepts": "concept", "hubs": "hub", "projects": "project", "papers": "paper", "columns": "column",
               "inbox": "capture"}


def kind_maps() -> tuple[dict, dict]:
    """TYPE_KIND and FOLDER_KIND, with the home's own additions (`knowledge_kinds` in praxis.yaml)."""
    try:
        node = praxis_home.load().get("knowledge_kinds") or {}
    except FileNotFoundError:
        node = {}
    node = node if isinstance(node, dict) else {}
    own = lambda k: {str(a): str(b) for a, b in (node.get(k) or {}).items()} if isinstance(node.get(k), dict) else {}
    return {**TYPE_KIND, **own("types")}, {**FOLDER_KIND, **own("folders")}


def note_kinds(db) -> dict:
    types, folders = kind_maps()
    out = {}
    for p, fm in db.execute("SELECT path, fm FROM files WHERE note=1"):
        t = json.loads(fm or "{}").get("type")
        out[p] = types.get(str(t)) if t else folders.get(p.split("/", 1)[0] if "/" in p else "")
    return out


def note_names(db):
    """Every note with its title, aliases and backlink count."""
    back = dict(db.execute("SELECT dst, COUNT(DISTINCT src) FROM links WHERE dst IS NOT NULL AND src != dst GROUP BY dst"))
    rows = db.execute("SELECT path, title, aliases FROM files WHERE note=1").fetchall()
    count = defaultdict(int)
    for _, t, _ in rows:
        count[nfc(t).lower()] += 1
    return [(p, nfc(t), [nfc(x) for x in json.loads(al or "[]")], back.get(p, 0), count[nfc(t).lower()] > 1) for p, t, al in rows]


def wikilink(path: str, title: str, ambiguous: bool, shown: str | None = None) -> str:
    """An ambiguous title needs the note's path; a different spelling or an alias is kept as the shown text."""
    if ambiguous:
        return f"[[{path[:-3]}|{shown or title}]]"
    return f"[[{title}|{shown}]]" if shown and shown.lower() != title.lower() else f"[[{title}]]"


def mentions(text: str, name: str) -> str | None:
    if len(name) < 3 or re.fullmatch(r"[\d\s._-]+", name):
        return None
    m = re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", text, re.I)
    return m.group(0) if m else None


STOP = set("""a an and are as at be been but by can could did do does for from had has have how if in into is it its
may might more most no not of on or our over should so such than that the their them then there these they this
those through to under up was we were what when where which who why will with would you your about also just like
only other some very""".split())


def cmd_suggest_links(a):
    root, db, _ = open_index()
    src = None
    if a.file:
        f = Path(os.path.expanduser(a.file)).resolve()
        text = f.read_text(encoding="utf-8", errors="replace")
        src = os.path.relpath(f, root).replace(os.sep, "/") if f.is_relative_to(root.resolve()) else None
    else:
        text = a.text or ""
    text = nfc(text)
    info = parse_note(text)
    res_ = Resolver(db.execute("SELECT path, note, aliases FROM files").fetchall())
    linked = {res_.resolve(src or "", raw, style)[0] for raw, _, _, style in info["links"]}
    plain = strip_code(WIKI.sub(" ", split_front(text)[1]))
    out = {}
    for path, title, aliases, back, amb in note_names(db):
        if path == src:
            continue
        for name, kind in [(title, "title")] + [(x, "alias") for x in aliases]:
            got = mentions(plain, name)
            if got:
                shown = got if kind == "alias" or amb else None
                out[path] = {"path": path, "wikilink": wikilink(path, title, amb, shown), "kind": "mention",
                             "why": f"the text names it ('{got}', its {kind}); {back} notes link to it",
                             "already_linked": path in linked, "_score": 2 + min(back, 50) / 50 + len(name) / 100}
                break
    words = [w for w in re.findall(r"\w+", plain.lower()) if len(w) > 3 and w not in STOP and not w.isdigit()]
    freq = defaultdict(int)
    for w in words:
        freq[w] += 1
    terms = sorted(freq, key=lambda w: -freq[w])[:12]
    names = {p: (t, amb, back) for p, t, _, back, amb in note_names(db)}
    kr = 0
    for r in keyword(db, " ".join(terms), 30) if terms else []:
        p = r["path"]
        if p in out or p == src or p not in names:
            continue
        t, amb, back = names[p]
        shared = [w for w in terms if w in (r["snippet"] + " " + t).lower()][:4]
        out[p] = {"path": p, "wikilink": wikilink(p, t, amb), "kind": "related",
                  "why": f"shares the text's main words ({', '.join(shared) or 'several'}); {back} notes link to it",
                  "already_linked": p in linked, "_score": 1 / (RRF_K + (kr := kr + 1))}
    # By meaning: the nearest concept, hub, project, paper, session and column notes join, ranked with the keyword
    # candidates by reciprocal rank; a note the text names stays first.
    sem = semantic(root, plain[:3000], 60, wait=a.wait, notes=True, db=db) if plain.strip() else {"available": False, "results": []}
    kinds, byname = note_kinds(db), {nfc(p): p for p in names}
    rank = 0
    for r in sem["results"]:
        p = byname.get(nfc(r["path"]))
        if not p or p == src or kinds.get(p) not in ("concept", "hub", "project", "paper", "session", "column"):
            continue
        rank += 1
        if rank > 12:
            break
        why = f"close in meaning ({r['score']:.2f}; a {kinds[p]} note)"
        if p in out:
            if out[p]["kind"] == "related":
                out[p]["_score"] += 1 / (RRF_K + rank)
            out[p]["why"] += f"; also {why}"
            continue
        t, amb, back = names[p]
        out[p] = {"path": p, "wikilink": wikilink(p, t, amb), "kind": "meaning", "why": f"{why}; {back} notes link to it",
                  "already_linked": p in linked, "_score": 1 / (RRF_K + rank)}
    res = sorted(out.values(), key=lambda x: (-x["_score"], x["path"]))
    for x in res:
        x.pop("_score")
    return {"file": a.file, "meaning": sem["available"] or sem.get("why"), "suggestions": res[: a.top]}


def cmd_related(a):
    root, db, _ = open_index()
    path, others = find_note(db, a.note)
    sem = nearest(root, path, 300, wait=a.wait, db=db)
    kinds = note_kinds(db)
    byname = {nfc(p): p for p in kinds}
    out, inc = edges(db)
    groups = {g: [] for g in ("concepts", "projects", "papers", "sessions", "columns", "captures")}
    group_of = {"concept": "concepts", "hub": "concepts", "project": "projects", "paper": "papers", "session": "sessions",
                "column": "columns", "capture": "captures"}
    for r in sem["results"]:
        p = byname.get(nfc(r["path"]))
        g = group_of.get(kinds.get(p)) if p else None
        if not g or len(groups[g]) >= a.top:
            continue
        link = ("both ways" if p in out[path] and p in inc[path] else "linked from this note" if p in out[path]
                else "links to this note" if p in inc[path] else None)
        groups[g].append({"path": p, "score": r["score"], "kind": kinds[p], "linked": link})
    return {"note": path, "also_named": others, "meaning": sem["available"] or sem.get("why"), "groups": groups}


def cmd_check_note(a):
    root, db, _ = open_index()
    f = Path(os.path.expanduser(a.file)).resolve()
    if not f.is_file():
        raise Fail(f"no such file: {f}")
    text = f.read_text(encoding="utf-8", errors="replace")
    src = os.path.relpath(f, root.resolve()).replace(os.sep, "/") if f.is_relative_to(root.resolve()) else f.name
    fm = {"present": False, "ok": True, "problems": []}
    if text.startswith("---"):
        fm["present"] = True
        fm_text, body = split_front(text)
        if body is text or not re.match(r"---\r?\n", text):
            fm["problems"].append("the frontmatter has no closing '---' line")
        else:
            if "\t" in fm_text:
                fm["problems"].append("the frontmatter contains a tab; YAML needs spaces")
            keys = [m.group(1) for m in re.finditer(r"(?m)^([^\s#-][^:\n]*):", fm_text)]
            fm["problems"] += [f"key '{k}' appears more than once" for k in sorted({k for k in keys if keys.count(k) > 1})]
            try:
                if not isinstance(praxis_home.parse_yaml(fm_text) or {}, dict):
                    fm["problems"].append("the frontmatter is not a set of 'key: value' lines")
            except Exception as e:
                fm["problems"].append(f"the frontmatter does not parse: {e}")
    fm["ok"] = not fm["problems"]
    res_ = Resolver(db.execute("SELECT path, note, aliases FROM files").fetchall())
    import difflib
    names = note_names(db)
    lookup = {}
    for p, t, al, back, amb in names:
        for n in [t] + al:
            lookup.setdefault(n.lower(), (p, t, amb, n))
    good, bad = [], []
    for raw, kind, line, style in parse_note(text)["links"]:
        dst, how = res_.resolve(src, raw, style)
        if dst:
            good.append({"link": raw, "line": line, "kind": kind, "path": dst, "via": how})
            continue
        base = nfc(raw).rsplit("/", 1)[-1].removesuffix(".md").lower()
        near = []
        for n in difflib.get_close_matches(base, list(lookup), n=3, cutoff=0.6):
            p, t, amb, shown = lookup[n]
            near.append({"path": p, "wikilink": wikilink(p, t, amb, shown if shown != t else None)})
        if not near:
            for r in [r for r in keyword(db, base, 3) if r["match"] == "all words"]:
                p = r["path"]
                t = p.rsplit("/", 1)[-1][:-3]
                near.append({"path": p, "wikilink": wikilink(p, t, any(x[0] == p and x[4] for x in names))})
        bad.append({"link": raw, "line": line, "kind": kind, "nearest": near})
    return {"file": str(f), "in_vault": f.is_relative_to(root.resolve()), "ok": fm["ok"] and not bad,
            "frontmatter": fm, "links": good, "unresolved": bad}


def cmd_recent(a):
    root, db, _ = open_index()
    since = time.time() - a.days * 86400
    out, inc = edges(db)
    unres = dict(db.execute("SELECT src, COUNT(*) FROM links WHERE dst IS NULL GROUP BY src"))
    res = []
    for p, m in db.execute("SELECT path, mtime FROM files WHERE note=1 AND mtime >= ? ORDER BY mtime DESC", (int(since * 1e9),)):
        try:
            born = getattr(os.stat(root / p), "st_birthtime", None)
        except OSError:
            born = None
        res.append({"path": p, "changed": time.strftime("%Y-%m-%d %H:%M", time.localtime(m / 1e9)),
                    "created": time.strftime("%Y-%m-%d %H:%M", time.localtime(born)) if born else None,
                    "new": bool(born and born >= since), "links_in": len(inc[p]), "links_out": len(out[p]),
                    "unresolved_out": unres.get(p, 0), "unlinked": not inc[p] and not out[p]})
    return {"days": a.days, "notes": res, "unlinked": sum(r["unlinked"] for r in res)}


# ------------------------------------------------------------------ setup (px connect obsidian)
TOOLS = {
    "knowledge.search": 'search \\"<query>\\" [--seed \\"<note>\\" ...] [--top N] [--json]',
    "knowledge.find": 'find \\"<text>\\" [--top N] [--json]',
    "knowledge.links": 'links \\"<note>\\" [--json] | neighbours \\"<note>\\" --depth N [--json]',
    "knowledge.semantic": 'semantic \\"<query>\\" [--top N] [--json]',
    "knowledge.audit": "audit [--json]",
    "knowledge.status": "status [--json]",
    "knowledge.suggest-links": 'suggest-links \\"<text>\\" | --file <draft> [--top N] [--json]',
    "knowledge.check-note": "check-note <file> [--json]",
    "knowledge.related": 'related \\"<note>\\" [--top N] [--json]',
}


def tilde(p: Path) -> str:
    p, h = Path(p).resolve(), Path.home().resolve()
    return "~/" + str(p.relative_to(h)) if p.is_relative_to(h) else str(p)


def drop_blocks(lines, key_re, indent):
    out, skip = [], False
    for line in lines:
        ind = len(line) - len(line.lstrip(" "))
        if skip and (not line.strip() or ind > indent):
            continue
        skip = bool(re.match(rf"^ {{{indent}}}{key_re}:", line))
        if not skip:
            out.append(line)
    return out


def section_end(lines, name):
    """Index after the last line of the top-level mapping `name:`, or None when there is none."""
    start = next((i for i, l in enumerate(lines) if re.match(rf"^{name}:", l)), None)
    if start is None:
        return None
    end = start + 1
    while end < len(lines) and (not lines[end].strip() or lines[end].startswith(" ")):
        end += 1
    while end > start + 1 and not lines[end - 1].strip():
        end -= 1
    return end


def setup(vault_path: str | None, off: bool) -> int:
    settings = praxis_home.settings_path()
    tools = settings.parent / "tools.yaml"
    me = Path(__file__).resolve()
    if not off:
        v = Path(os.path.expanduser(vault_path)).resolve()
        if not v.is_dir():
            print(f"not a folder: {v}"); return 1
        if not (v / ".obsidian").is_dir():
            print(f"note: {v} has no .obsidian folder; the connector still reads it, but the app does not know it as a vault")
    # praxis.yaml: the knowledge handle, and any one-line knowledge.* mirror under tools:
    lines = settings.read_text().splitlines() if settings.is_file() else [f"home: {tilde(settings.parent)}"]
    at = next((i for i, l in enumerate(lines) if re.match(r"^  knowledge:", l)), None)
    lines = [l for l in lines if not re.match(r"^  knowledge:", l)]
    if not off:
        entry = f'  knowledge: "{tilde(v)}"'
        h = next((i + 1 for i, l in enumerate(lines) if re.match(r"^handles:", l)), None)
        if at is None and h is None:
            lines += ["handles:", entry]
        else:
            lines.insert(at if at is not None else h, entry)
    mirror = []
    for l in lines:
        m = re.match(r'^  (knowledge\.[\w-]+): ', l)
        if m:
            if not off and m.group(1) in TOOLS:
                mirror.append(f'  {m.group(1)}: "python3 {tilde(me)} {TOOLS[m.group(1)]}"')
            continue
        mirror.append(l)
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text("\n".join(mirror) + "\n")
    # tools.yaml: the knowledge.* entries
    tl = tools.read_text().splitlines() if tools.is_file() else ["tools:"]
    first = next((i for i, l in enumerate(tl) if re.match(r"^  knowledge\.[\w-]+:", l)), None)
    kept = {m.group(1): m.group(3) for m in re.finditer(  # a status survives a re-run when the command is unchanged
        r'(?m)^  (knowledge\.[\w-]+):\n(?:    .*\n)*?    implementation: (.*)\n(?:    .*\n)*?    status: (\S+)', "\n".join(tl) + "\n")
        if m.group(2) == f'"python3 {tilde(me)} {TOOLS.get(m.group(1), "")}"'}
    tl = drop_blocks(tl, r"knowledge\.[\w-]+", 2)
    if not off:
        block = []
        for k, args in TOOLS.items():
            block += [f"  {k}:", "    effect: read", f'    implementation: "python3 {tilde(me)} {args}"',
                      f"    folder: {tilde(me.parent)}/", f"    status: {kept.get(k, 'fixed-untested')}",
                      '    note: "add --read-only to answer from the existing index without refreshing it or writing anything"']
        at = first if first is not None else section_end(tl, "tools")
        if at is None:
            tl += ["tools:"]; at = len(tl)
        tl[at:at] = block
    tools.write_text("\n".join(tl) + "\n")
    praxis_home._CACHE.clear()
    if off:
        print(f"Obsidian connector switched off: the knowledge handle and knowledge.* tools are removed from "
              f"{settings} and {tools}. The index in {index_path().parent} is left; delete it freely.")
        return 0
    print(f"recorded the vault in {settings} and the knowledge.* tools in {tools}; building the index")
    show("status", cmd_status(None))
    return 0


# ------------------------------------------------------------------ output
def show(cmd, r):
    if cmd == "status":
        if not r.get("vault_found"):
            print(f"vault: not found ({r['why']})"); return
        u = r["this_update"]
        print(f"vault: {r['vault']}\nnotes: {r['notes']} (other files {r['other_files']}); links {r['links']}, unresolved {r['unresolved_links']}")
        print(f"index: {r['index']}; built {r['index_built']}; last change {r['index_changed_at']}; "
              f"this update {u['changed']} changed, {u['removed']} removed in {u['seconds']}s")
        if u["icloud_not_downloaded"]:
            print(f"warning: {u['icloud_not_downloaded']} notes are in iCloud but not downloaded to this machine; they are not indexed")
        print(f"app running: {r['app_running']}; command-line tool: {r['cli'] or 'not found'}; answers for this vault: {r['vault_open']}")
        if r.get("embeddings"):
            e = r["embeddings"]
            print(f"own vectors: {e['model']} at {e['url']}; {e['vectors']} notes embedded, {e['notes_without_vector']} waiting; "
                  f"server answers: {e['server_answers']}")
            if r.get("embeddings_warning"):
                print(f"warning: {r['embeddings_warning']}")
        print("search by meaning: " + ("available" if r["semantic"] else f"not available ({r['semantic_why']})"))
    elif cmd == "embed":
        print(f"{r['model']}: embedded {r['embedded']} notes in {r['seconds']} s; {r['waiting']} still waiting; "
              f"{r['removed']} vectors of removed notes dropped")
        for p in r["failed"]:
            print(f"  refused by the server (tried again when the note changes or by `embed`): {p}")
    elif cmd in ("find", "semantic"):
        if cmd == "semantic" and not r["available"]:
            print(f"search by meaning not available: {r['why']}"); return
        for i, x in enumerate(r["results"], 1):
            extra = x.get("snippet", "").replace("\n", " ") if cmd == "find" else x.get("section", "")
            print(f"{i:3}. {x['score']:.3f}  {x['path']}  {extra}")
        if not r["results"]:
            print("no matches")
    elif cmd == "search":
        print(f"anchors: {', '.join(r['anchors']) or 'none'}; meaning: {r['meaning'] if r['meaning'] is not True else 'used'}")
        for i, x in enumerate(r["results"], 1):
            print(f"{i:3}. {x['score']:.3f}  {x['path']}\n       " + "; ".join(x["why"]))
    elif cmd == "links":
        print(f"{r['note']}\noutgoing ({len(r['outgoing'])}):")
        for x in r["outgoing"]:
            print(f"  -> {x['path']}" + (" (embed)" if x["kind"] == "embed" else "") + (" (by alias)" if x["via"] == "alias" else ""))
        for x in r["unresolved"]:
            print(f"  -> [[{x['target']}]] (unresolved)")
        print(f"backlinks ({len(r['backlinks'])}):")
        for x in r["backlinks"]:
            print(f"  <- {x['path']}")
    elif cmd == "neighbours":
        print(f"{r['note']} (depth {r['depth']}): {len(r['neighbours'])} notes")
        for x in r["neighbours"]:
            print(f"  {x['distance']}  {x['path']}  ({x['direction']} of {x['via']})")
    elif cmd == "audit":
        print(f"notes {r['notes']}: orphans {len(r['orphans'])}, dead ends {len(r['dead_ends'])}, unresolved targets {len(r['unresolved'])}")
        for x in r["unresolved"][:20]:
            print(f"  [[{x['target']}]] x{x['count']}")
    elif cmd == "suggest-links":
        for x in r["suggestions"]:
            print(f"{x['wikilink']}{'  (already linked)' if x['already_linked'] else ''}\n    {x['why']}")
        if not r["suggestions"]:
            print("no suggestions")
    elif cmd == "related":
        if r["meaning"] is not True:
            print(f"{r['note']}: nearest notes by meaning not available ({r['meaning']})"); return
        print(f"{r['note']}: nearest notes by meaning")
        for g, xs in r["groups"].items():
            if xs:
                print(f"  {g}:")
            for x in xs:
                print(f"    {x['score']:.3f}  {x['path']}" + (f"  ({x['linked']})" if x["linked"] else ""))
    elif cmd == "check-note":
        print(f"{r['file']}: {'ok' if r['ok'] else 'problems'}; {len(r['links'])} links resolve, {len(r['unresolved'])} do not")
        for p in r["frontmatter"]["problems"]:
            print(f"  frontmatter: {p}")
        for x in r["unresolved"]:
            print(f"  line {x['line']}: [[{x['link']}]] unresolved; nearest: {', '.join(n['wikilink'] for n in x['nearest']) or 'none'}")
    elif cmd == "recent":
        print(f"{len(r['notes'])} notes changed in {r['days']} days; {r['unlinked']} have no links in or out")
        for x in r["notes"]:
            print(f"  {x['changed']}  in {x['links_in']:3} out {x['links_out']:3}  {'NEW ' if x['new'] else ''}{'UNLINKED ' if x['unlinked'] else ''}{x['path']}")
    elif cmd == "read":
        if r["frontmatter"]:
            print(json.dumps(r["frontmatter"], ensure_ascii=False, indent=1, default=str))
        print(r["text"])
    if r.get("also_named"):
        print(f"(also named: {', '.join(r['also_named'])})")


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="connector.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    js = argparse.ArgumentParser(add_help=False); js.add_argument("--json", action="store_true")
    js.add_argument("--read-only", action="store_true", help="answer from the existing index; refresh and write nothing")
    sub.add_parser("status", parents=[js])
    p = sub.add_parser("find", parents=[js]); p.add_argument("text"); p.add_argument("--top", type=int, default=20)
    p = sub.add_parser("links", parents=[js]); p.add_argument("note")
    p = sub.add_parser("neighbours", aliases=["neighbors"], parents=[js]); p.add_argument("note"); p.add_argument("--depth", type=int, default=1)
    p = sub.add_parser("search", parents=[js]); p.add_argument("query"); p.add_argument("--seed", action="append", default=[]); p.add_argument("--top", type=int, default=20)
    p.add_argument("--wait", type=int, default=20, help="seconds to wait for Smart Connections to load its index")
    p = sub.add_parser("semantic", parents=[js]); p.add_argument("query"); p.add_argument("--top", type=int, default=30)
    p.add_argument("--wait", type=int, default=180, help="seconds to wait for Smart Connections to load its index")
    p = sub.add_parser("embed", parents=[js]); p.add_argument("--limit", type=int, help="embed at most N notes this run")
    sub.add_parser("audit", parents=[js])
    p = sub.add_parser("read", parents=[js]); p.add_argument("note")
    p = sub.add_parser("suggest-links", parents=[js]); p.add_argument("text", nargs="?"); p.add_argument("--file"); p.add_argument("--top", type=int, default=15)
    p.add_argument("--wait", type=int, default=20, help="seconds to wait for Smart Connections to load its index")
    p = sub.add_parser("related", parents=[js]); p.add_argument("note"); p.add_argument("--top", type=int, default=5)
    p.add_argument("--wait", type=int, default=20, help="seconds to wait for Smart Connections to load its index")
    p = sub.add_parser("check-note", parents=[js]); p.add_argument("file")
    p = sub.add_parser("recent", parents=[js]); p.add_argument("--days", type=int, default=7)
    p = sub.add_parser("setup"); p.add_argument("--vault"); p.add_argument("--off", action="store_true")
    a = ap.parse_args(argv)
    cmd = "neighbours" if a.cmd == "neighbors" else a.cmd
    READ_ONLY["on"] = getattr(a, "read_only", False)
    try:
        if cmd == "setup":
            if not a.off and not a.vault:
                print("setup needs --vault <path> or --off"); return 2
            return setup(a.vault, a.off)
        r = globals()["cmd_" + cmd.replace("-", "_")](a)
    except Fail as e:
        if getattr(a, "json", False):
            print(json.dumps({"error": str(e)}))
        else:
            print(f"error: {e}", file=sys.stderr)
        return 1
    if READ_ONLY["note"]:
        r["index_read_only"] = READ_ONLY["note"]
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1, default=str))
    else:
        show(cmd, r)
        if READ_ONLY["note"] and READ_ONLY["note"].get("warning"):
            print(f"(read-only: {READ_ONLY['note']['warning']})")
    return 0 if cmd != "status" or r.get("vault_found") else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
