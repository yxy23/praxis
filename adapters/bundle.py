#!/usr/bin/env python3
"""Bundles: one body of work added to a home as one piece (core/contracts/bundle.md).

  px bundle add SOURCE [--yes] --by NAME [--without EXT ...] [--no-install]
                        check the bundle, show it, ask, place it at <home>/bundles/<name>/, record it in
                        <home>/bundles.yaml, commit those two paths only, then offer to install. SOURCE is the name of
                        a bundle in the tree's bundles/ (copied, pinned by the tree's commit and its content hash) or a
                        folder on this machine (pinned by its content hash). A git address is refused at the first
                        check, before anything is read: bundles from a git address are not available yet.
  px bundle update NAME [SOURCE] [--yes] --by NAME [--no-install]
                        the same with new content for an added bundle: what changes is shown, then the folder and its
                        line are replaced and committed. Without SOURCE: the recorded source read again.
  px bundle remove NAME [--yes] --by NAME [--no-install]
                        refused while another bundle includes it, the role registry lists one of its skills, a skill
                        cites one of its references or a role has one of its seats' ids; otherwise its folder (as
                        committed) and its line go, in one commit. Overlays and handles left behind are named.
  px bundle list        each added bundle: its pin, whether its placed copy and its source still match, whether it is
                        in the current installation; what a stopped run left
  px bundle check FOLDER [--source folder|tree]   the checker alone (core/tools/check_bundle.py); changes nothing

A bundle is added from a folder you wrote or trust. The check finds mistakes; it does not make a stranger's bundle safe.

`--yes` answers only "Add?", "Update?", "Remove?" and "Install now?" (yes; --no-install: no). Any other question
without its flag stops with exit 2 and names the flag (--without EXT for an extension the home does not use). A bundle
reaches agents at `px install`, never before: it is part of the home's procedure, installed from the home commit.
Before add, update or remove asks or writes anything, the home as the verb would leave it (HEAD with the staged
version in place, or the bundle gone) goes through the installer's own path from its entry to its switch
(install.would_be: its inputs, the installation root, the build and validation with the composition, the doorways);
the verb goes on only when that ends with no problem at all. Each problem refuses it, named, with nothing written; one
px install already raises for the home as it is is marked "(already there)": correct the home first. Anything that
cannot be told (a read that fails or is cut, in either build) stops as not known. HEAD and bundles.yaml are read again
immediately before the first write and before the commit: if either is not what was checked, the home changed while
px bundle was asking, and the verb stops (before the first write: nothing written; after it: as a stopped run, which
the next run on that name checks again the same way before it commits). What the installer does not check is px
bundle's own: a seat against the home's roles and the other bundles' seats, a folder bundle named like one of the
tree's, and the registry and roles for what a removal or update takes away.

Every look is strict (plainfile): a read that fails or is cut short stops, never reads as absent. A source is read
once; what is checked, shown and placed is that snapshot, staged in a folder of this run's own under
<home>/bundles/ (install.Built: each write recorded as it is made, compared by the build's predicate before and after
the placing) and placed by one rename where nothing is. bundles.yaml is replaced in one step over the bytes read
(plainfile.replace). A removal or a replacement takes the committed folder away through git (`git rm`), only when git
says the bundle's paths have no uncommitted change. Nothing of a bundle runs: no hook, no script, no install step.

What comes from outside is checked whole before its first use: a source that is a git address is refused before
anything is read, and a bundle's name (typed, recorded or in bundle.md) and every name it brings (skill, alias, loader,
reference, seat, include) are matched against NAME. The home's git is run with literal pathspecs. Before its first write a run notes its exact intended change (<git dir>/praxis-bundle/<name>.json: the
record's bytes before and after, the folder's content hash); a later run on that name finishes it only when the home
holds exactly that change and nothing else uncommitted under bundles.yaml and bundles/, and any other uncommitted
change there stops every run, named. bundles.yaml is rewritten only when it is exactly what px bundle writes. After a
commit, HEAD's bundles.yaml and bundles/<name> are compared with what was written: what git ignored or changed is named.
"""
import argparse, datetime as dt, difflib, hashlib, json, os, re, secrets, stat, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(os.path.realpath(__file__, strict=True) if sys.version_info >= (3, 10) else Path(__file__).resolve(strict=True)).parent
sys.path.insert(0, str(HERE))
import plainfile, install, skill_plan as sp   # noqa: E402

RECORD, FOLDER = "bundles.yaml", "bundles"
KEYS = ("version", "scope", "source", "commit", "sha256", "added", "by")
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
PART = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._-]{0,254}")                   # one part of a branch name
# A git address in any of its forms (git+<url>, <scheme>://, the scp form user@host:path): refused before anything is read.
GIT_ADDRESS = re.compile(r"(?:git\+|[A-Za-z][A-Za-z0-9+.-]*://|[A-Za-z0-9._-]+@[A-Za-z0-9.-]+:)")
NOT_YET = "bundles from a git address are not available yet"
TRUST = "A bundle is added from a folder you wrote or trust. The check finds mistakes; it does not make a stranger's bundle safe."
EXTENSIONS = ("obsidian", "hermes", "orca")
HEAD = ("# The bundles added to this home (px bundle add). A bundle not listed here is not installed.\n"
        "# Written by px bundle; each line is the pin of what is placed in bundles/<name>/.\n")


class BundleError(Exception):
    code = 1


class Ask(BundleError):
    """A question --yes does not answer, asked without its flag."""
    code = 2


def _py():
    sys.path.insert(0, str(HERE.parent / "core/tools")); from praxis_home import parse_yaml
    return parse_yaml


def strict(f, *a, **k):
    try: return f(*a, **k)
    except plainfile.Error as e: raise BundleError(str(e))


def git(repo, *a, env=None, check=True, input=None, literal=True):
    """git in repo, its pathspecs literal (a path is never a pattern or a magic word), never asking. (check-ignore takes
    paths, never a pathspec, and refuses the literal setting: literal=False there, every path beginning bundles/.)"""
    env = {**(env or os.environ), "GIT_TERMINAL_PROMPT": "0", **({"GIT_LITERAL_PATHSPECS": "1"} if literal else {})}
    r = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, env=env, input=input)
    if check and (r.returncode or r.stderr.strip()):
        raise BundleError(f"git {' '.join(a)[:120]}: exit {r.returncode}: {r.stderr.decode(errors='replace').strip()[:300]}")
    return r


def tree_hash(files):
    """The content hash of a bundle: sha256 of its sorted lines `<path>\\t<x or ->\\t<sha256 of the bytes>`."""
    lines = "".join(f"{r}\t{'x' if m & 0o111 else '-'}\t{hashlib.sha256(d).hexdigest()}\n" for r, (d, m) in sorted(files.items()))
    return hashlib.sha256(lines.encode()).hexdigest()


def walk_hash(folder):
    """The content hash of a folder as it is (plainfile.walk, every entry strictly; a link or another object refuses)."""
    w = strict(plainfile.walk, folder)
    bad = [r for r, e in w.items() if e[0] not in ("file", "dir")]
    if bad: raise BundleError(f"{folder} holds what is not a file or a folder: {', '.join(bad[:5])}")
    lines = "".join(f"{r}\t{'x' if e[2] & 0o111 else '-'}\t{e[1]}\n" for r, e in sorted(w.items()) if e[0] == "file")
    return hashlib.sha256(lines.encode()).hexdigest()


# ---- the record ------------------------------------------------------------------------------------------------
def read_record(home):
    """(the bytes read or None where it is established absent, {name: entry})."""
    k, raw, _ = strict(plainfile.read, home / RECORD)
    if k == "absent": return None, {}
    if k != "file": raise BundleError(f"{home / RECORD} is {plainfile.WHAT.get(k, k)}, not the bundles record")
    return parse_record(home, raw)


def parse_record(home, raw):
    try: data = _py()(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as e: raise BundleError(f"{home / RECORD} does not parse: {e}")
    node = (data or {}).get("bundles") if isinstance(data, dict) else None
    if data and (not isinstance(data, dict) or set(data) - {"bundles"} or not isinstance(node, (dict, type(None)))):
        raise BundleError(f"{home / RECORD} is not a record of bundles (bundles: <name>: {{{', '.join(KEYS)}}})")
    out = {}
    for n, e in (node or {}).items():
        if not NAME.fullmatch(str(n)) or not isinstance(e, dict) or set(e) - set(KEYS):
            raise BundleError(f"{home / RECORD}: the entry {n!r} is not <name>: {{{', '.join(KEYS)}}}")
        out[str(n)] = {k: (None if e.get(k) is None else str(e.get(k))) for k in KEYS}
    return raw, out


def render(entries):
    q = lambda v: "null" if v is None else '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'
    body = "".join(f"  {n}:\n" + "".join(f"    {k}: {q(e.get(k))}\n" for k in KEYS) for n, e in sorted(entries.items()))
    return (HEAD + "bundles:\n" + body).encode("utf-8") if entries else (HEAD + "bundles: {}\n").encode("utf-8")


def writable(home, raw):
    """The record is rewritten only when it is exactly what px bundle writes for its entries (or absent): a record
    edited by hand by other means is never rewritten over."""
    if raw is not None and raw != render(parse_record(home, raw)[1]):
        raise BundleError(f"{home / RECORD} is not as px bundle writes it (edited by hand?); px bundle rewrites only its own record: "
                          f"restore it from git or write it as px bundle does; nothing was changed")


def rendered(home, entries):
    """The record's bytes for `entries`, only when reading them back gives exactly the entries meant: a value that
    would read as more, or as other, than it is never reaches the record, the note or the commit."""
    data = render(entries)
    try: back = parse_record(home, data)[1]
    except BundleError: back = None
    meant = {n: {k: (None if e.get(k) is None else str(e.get(k))) for k in KEYS} for n, e in entries.items()}
    if back != meant or not all(v.isprintable() for e in meant.values() for v in e.values() if v is not None):
        raise BundleError(f"the record {home / RECORD} would not read back as written, or holds a character that is not printable; nothing was changed")
    return data


def outside(value, what, limit):
    """A value from outside, matched whole before its first use: text of printable characters only (no control,
    line-separator or direction character), no blank at either end, at most `limit` characters."""
    v = "" if value is None else str(value)
    if not v or len(v) > limit or v != v.strip() or not v.isprintable():
        raise BundleError(f"{what} {v[:limit]!r}: printable characters only, no blank at either end, 1 to {limit} characters; nothing was changed")
    return v


def write_record(home, raw_before, entries):
    try: plainfile.replace(home / RECORD, rendered(home, entries), raw_before, mode=0o644)
    except plainfile.Error as e: raise BundleError(f"the record {home / RECORD} cannot be written: {e}")


# ---- sources ---------------------------------------------------------------------------------------------------
def settings(home):
    try: s = sp.settings(home)
    except (plainfile.Error, ValueError) as e: raise BundleError(f"{home}/praxis.yaml cannot be read: {e}")
    node = s.get("install") or {}
    src = Path(str(node["source"])).expanduser() if isinstance(node, dict) and node.get("source") else HERE.parent
    branch = str((node or {}).get("branch") or "main") if isinstance(node, dict) else "main"
    if not all(PART.fullmatch(x) and x not in (".", "..") for x in branch.split("/")) or branch.endswith(".lock"):
        raise BundleError(f"{home}/praxis.yaml: install: branch {branch!r} is not a branch name")
    return s, src, branch


def git_address(text):
    """Whether a source or a recorded source is a git address (matched at its start, before anything else reads it)."""
    return bool(GIT_ADDRESS.match(str(text or "")))


def parse_source(text, home):
    """(kind, where) for what the user typed: ("tree", name) or ("folder", path). A git address is refused first."""
    if git_address(text): raise BundleError(f"{text!r}: {NOT_YET}; add the bundle from a folder on this machine; nothing was read or changed")
    if any(ord(c) < 32 or ord(c) == 127 for c in text): raise BundleError(f"{text!r}: a source holds no control character")
    if NAME.fullmatch(text) and not os.path.exists(text): return "tree", text
    return "folder", os.path.abspath(os.path.expanduser(text))


def from_commit(repo, commit, sub):
    """{path: (bytes, mode)} and the folders of `sub` in `commit` of repo, every object checked against its id
    (install.listing, install.objects); a link or a submodule refuses."""
    tree = install.tree_of(repo, commit)
    for part in [x for x in sub.split("/") if x]:
        e = install.listing(repo, tree).get(part)
        if e is None or e[1] != "tree": raise BundleError(f"{sub} is not a folder in commit {commit[:12]}")
        tree = e[2]
    items = install.listing(repo, tree, recursive=True)
    bad = [p for p, (m, k, _) in items.items() if m == "120000" or k == "commit"]
    if bad: raise BundleError(f"commit {commit[:12]} holds a link or a submodule in the bundle ({', '.join(bad[:5])}); a bundle holds none")
    data = install.objects(repo, [o for m, k, o in items.values() if k == "blob"], "blob")
    files = {p: (data[o], 0o755 if m == "100755" else 0o644) for p, (m, k, o) in items.items() if k == "blob"}
    return files, sorted(p for p, (m, k, o) in items.items() if k == "tree")


def from_folder(folder):
    """{path: (bytes, mode)} and the folders of a folder, read once, strictly: the inventory complete, every file read
    whole, and the inventory the same after the reads (else it changed while read, and nothing is taken)."""
    if strict(plainfile.kind, folder) != "dir": raise BundleError(f"{folder} is not a folder")
    w = strict(plainfile.walk, folder)
    bad = [r for r, e in w.items() if e[0] not in ("file", "dir")]
    if bad: raise BundleError(f"{folder} holds a link or another object ({', '.join(bad[:5])}); a bundle holds files and folders only, and nothing is followed")
    files = {}
    for r, e in w.items():
        if e[0] != "file": continue
        k, raw, s = strict(plainfile.read, Path(folder) / r)
        if k != "file" or hashlib.sha256(raw).hexdigest() != e[1]: raise BundleError(f"{Path(folder) / r} changed while it was read; nothing was taken")
        files[r] = (raw, 0o755 if s.st_mode & 0o111 else 0o644)
    if strict(plainfile.walk, folder) != w: raise BundleError(f"{folder} changed while it was read; nothing was taken")
    return files, sorted(r for r, e in w.items() if e[0] == "dir")


def snapshot(kind, where, home):
    """(files, folders, the line's source, commit) of a source, read once."""
    if kind == "folder":
        files, dirs = from_folder(where); return files, dirs, f"folder:{where}", None
    _, src, branch = settings(home)
    try: commit = install.rev(src, branch)
    except install.InstallError as e: raise BundleError(f"the tree's bundles cannot be read: {e}")
    try: files, dirs = from_commit(src, commit, f"bundles/{where}")
    except install.InstallError as e: raise BundleError(f"the tree's bundle {where}: {e}")
    return files, dirs, "tree", commit


# ---- what a bundle holds -----------------------------------------------------------------------------------------
def manifest(files):
    if "bundle.md" not in files: raise BundleError("the source holds no bundle.md")
    try: t = files["bundle.md"][0].decode("utf-8")
    except UnicodeDecodeError: raise BundleError("bundle.md is not UTF-8 text")
    m = re.match(r"---\n(.*?)\n---\n", t, re.S)
    if not m: raise BundleError("bundle.md has no frontmatter")
    try: fm = _py()(m.group(1))
    except ValueError as e: raise BundleError(f"bundle.md: frontmatter: {e}")
    meta = fm.get("bundle") if isinstance(fm, dict) and isinstance(fm.get("bundle"), dict) else {}
    name = str(meta.get("name") or "")
    if not NAME.fullmatch(name): raise BundleError(f"bundle.md names the bundle {name!r}: lower-case letters, digits and single hyphens")
    needs = fm.get("needs") if isinstance(fm.get("needs"), dict) else {}
    lst = lambda v: [str(x) for x in v] if isinstance(v, list) else [] if v in (None, "") else [str(v)]
    for what, v, limit in (("bundle.version", meta.get("version"), 40), ("bundle.description", meta.get("description"), 300), ("scope", fm.get("scope"), 40),
                           ("license", fm.get("license"), 100)):
        if v not in (None, ""): outside(v, f"bundle.md: {what}", limit)
    for k in ("tools", "handles", "extensions", "capabilities"):
        for x in lst(needs.get(k)): outside(x, f"bundle.md: needs.{k}", 100)
    for x in lst(fm.get("includes")): outside(x, "bundle.md: includes", 100)
    return {"name": name, "version": str(meta.get("version") or ""), "description": str(meta.get("description") or ""),
            "scope": str(fm.get("scope") or ""), "license": fm.get("license"), "includes": lst(fm.get("includes")),
            "tools": lst(needs.get("tools")), "handles": lst(needs.get("handles")), "extensions": lst(needs.get("extensions")),
            "body": t[m.end():]}


def parts(files):
    """The names a bundle brings: skills (with their aliases), loaders, references, seats."""
    skills = sorted({r.split("/")[1] for r in files if r.startswith("skills/") and r.endswith("/SKILL.md") and r.count("/") == 2})
    aliases = {}
    for s in skills:
        t = files[f"skills/{s}/SKILL.md"][0].decode("utf-8", errors="replace"); m = re.match(r"---\n(.*?)\n---\n", t, re.S)
        aliases[s] = sp.aliases(m.group(1)) if m else []
    loaders = sorted({r.split("/")[1] for r in files if r.startswith("loaders/") and r.endswith("/LOADER.md") and r.count("/") == 2})
    refs = sorted(Path(r).stem for r in files if r.startswith("references/") and r.endswith(".md") and r.count("/") == 1)
    seats = sorted(Path(r).stem for r in files if r.startswith("seats/") and r.endswith(".md") and r.count("/") == 1)
    folders = {(r.split("/")[0], r.split("/")[1]) for r in files if r.split("/")[0] in ("skills", "loaders") and r.count("/") >= 1}
    bad = sorted({f"{k}/{n}" for k, n in folders if not NAME.fullmatch(n)} | {f"references/{n}.md" for n in refs if not NAME.fullmatch(n)}
                 | {f"seats/{n}.md" for n in seats if not NAME.fullmatch(n)} | {f"an alias {a} of {s}" for s, v in aliases.items() for a in v if not NAME.fullmatch(a)})
    if bad: raise BundleError(f"the bundle brings names that are not lower-case letters, digits and single hyphens: {', '.join(bad[:6])}; nothing was changed")
    return {"skills": skills, "aliases": aliases, "loaders": loaders, "references": refs, "seats": seats}


def check_includes(man, entries):
    """Each include named whole (<bundle>@<major.minor>) before its name is used."""
    for x in man["includes"]:
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*@\d+\.\d+", x): raise BundleError(f"includes: {x!r} is not <bundle>@<major.minor>; nothing was changed")


def include_args(home, includes, entries):
    """--include <folder> for each include this home has added: the same inputs for every caller of the checker."""
    out = []
    for x in includes:
        n = x.split("@")[0]
        if NAME.fullmatch(n) and n in entries: out += ["--include", str(home / FOLDER / n)]
    return out


def placed_files(home, name):
    folder = home / FOLDER / name
    if strict(plainfile.kind, folder) != "dir": return None
    return from_folder(folder)[0]


def connected(home, ext, s):
    """Whether this home uses an extension: the one rule, core/tools/connections.py (a bots map listing at least one
    bot; the notes app's knowledge.app mapped). A file it cannot read whole stops, never reads as off."""
    sys.path.insert(0, str(HERE.parent / "core/tools")); import connections
    try: c = connections.connections(home)
    except plainfile.Error as e: raise BundleError(f"which extensions this home uses cannot be told ({e}); nothing was changed")
    return bool(c[ext])


def tools_mapped(home):
    k, raw, _ = strict(plainfile.read, home / "tools.yaml")
    return set(re.findall(r"(?m)^\s{0,4}([a-z][\w-]*\.[a-z][\w.-]*):", raw.decode("utf-8", errors="replace"))) if k == "file" else set()


def role_ids(home):
    out = set()
    if strict(plainfile.is_dir, home / "roles"):
        for n in strict(plainfile.names, home / "roles") or []:
            if strict(plainfile.is_file, home / "roles" / n / "ROLE.md"): out.add(n)
    return out


# ---- the checks against this home -----------------------------------------------------------------------------------
def against_home(home, man, brings, entries, kind, replacing=None):
    """What the installer does not check of a bundle against this home: a seat with a role's id or another bundle's
    seat's, and, for a folder source, a name that is one of the tree's bundles. Everything px install checks (names,
    references, includes, the skill map) is the would-be home's validation (installer_problems)."""
    p = []
    name = man["name"]
    others = {n: e for n, e in entries.items() if n != replacing}
    other_seats = {x.casefold(): b for b in others for x in parts(placed_files(home, b) or {})["seats"]}
    roles = {x.casefold() for x in role_ids(home)}
    for x in brings["seats"]:
        if x.casefold() in roles: p.append(f"the seat {x} has the id of a role of this home")
        if x.casefold() in other_seats: p.append(f"the seat {x} is already the bundle {other_seats[x.casefold()]}'s")
    if kind == "folder":
        _, src, branch = settings(home)
        try:
            commit = install.rev(src, branch); e = install.listing(src, install.tree_of(src, commit)).get("bundles")
            tree_bundles = set(install.listing(src, e[2])) if e and e[1] == "tree" else set()
        except install.InstallError as x: raise BundleError(f"the tree's bundles cannot be read ({x}); whether {name} is one of them is not known")
        if name in tree_bundles: p.append(f"the name {name} is a bundle of the tree's; add that one by its name, or rename this one")
    return p


class Scratch:
    """A folder of this run's own under TMPDIR (made exclusively, mode 0700), where the installer's builds of the home
    are made and removed (install.would_be); removed after, only while it is the empty folder this run made."""
    path = ident = None

    @classmethod
    def make(cls):
        # TMPDIR named, so that Python does not first write and remove a probe file there (left behind if stopped)
        cls.path = Path(tempfile.mkdtemp(prefix="praxis-bundle-run-", dir=os.environ.get("TMPDIR") or "/tmp"))
        s = os.lstat(cls.path); cls.ident = (s.st_dev, s.st_ino)
        return cls.path

    @classmethod
    def remove(cls):
        if cls.path is None: return
        p, cls.path = cls.path, None
        try:
            s = os.lstat(p)
            if not stat.S_ISDIR(s.st_mode) or (s.st_dev, s.st_ino) != cls.ident: print(f"note: {p} is not the folder this run made; it is left as it is", file=sys.stderr); return
            os.rmdir(p)
        except OSError as e: print(f"note: this run's folder {p} is left ({plainfile._why(e)}); move it aside", file=sys.stderr)


def one_line(e):
    return " ".join(str(e).split())[:600]


ALREADY = " (already there)"
FIRST = "px install already refuses this home as it is: correct the home first"


def installer_problems(home, change):
    """The one rule for add, update and remove, and for finishing a stopped run, before anything is written: the home
    as the verb would leave it (`change` on HEAD: the staged version in place, or the bundle gone) goes through the
    installer's own path from its entry to its switch (install.would_be: its inputs, the installation root as it reads
    it, its build and validation, the composition included, and what it reads after the build, the doorways among
    them), and the verb goes on only when that ends with no problem at all. Each problem is named; when there is one,
    the home as it is (HEAD) is built the same way only to mark those already there ("(already there)": they refuse
    too). Returns (the HEAD id the would-be build read, the problems). Anything unknown stops: a read that fails or is
    not whole in either build, or an exception that is not the installer's own refusal, named in one line."""
    d = Scratch.make()
    try:
        try:
            head, after = install.would_be(home, d, change, Path.home())
            now = set(after) if change is None else set(install.would_be(home, d, None, Path.home())[1]) if after else set()
        except install.InstallError as e: raise BundleError(f"whether px install would take the home as this would leave it is not known ({one_line(e)}); nothing was changed")
        except Exception as e: raise BundleError(f"whether px install would take the home as this would leave it is not known ({type(e).__name__}: {one_line(e)}); nothing was changed")
    finally: Scratch.remove()
    return head, [f"px install would refuse it: {x}" + (ALREADY if x in now else "") for x in after]


def taken_as_it_is(home, said):
    """A verb that ends without a change of its own (nothing to do, or a stopped run found complete) exits 0 only when px
    install would take the home as it is (installer_problems with no change); otherwise it refuses, naming each problem."""
    _, problems = installer_problems(home, None)
    if problems: raise BundleError(f"{said}; but px install refuses this home as it is: correct the home first:\n  " + "\n  ".join(seen(x) for x in problems))


def as_built(home, head, record, when):
    """Rule 3: what was checked is what is written on. HEAD and bundles.yaml, read again here, whole, must be the HEAD
    the would-be build read and the record's bytes it was given (or the record before the verb's write); otherwise
    the verb refuses (`when` says what is left)."""
    try: now = install.rev(home, "HEAD")
    except install.InstallError as e: raise BundleError(f"the home's HEAD cannot be read again ({e}); {when}")
    k, raw, _ = strict(plainfile.read, home / RECORD)
    if k not in ("file", "absent"): raise BundleError(f"{home / RECORD} is {plainfile.WHAT.get(k, k)}, not the bundles record; {when}")
    why = ([f"HEAD is {now[:12]}, not {head[:12]} as it was checked"] if now != head else []) + \
          ([f"{RECORD} is not the record it checked"] if (raw if k == "file" else None) != record else [])
    if why: raise BundleError(f"the home changed while px bundle was asking ({'; '.join(why)}); {when}")


def refused_because(problems):
    return f"; {FIRST}" if any(x.endswith(ALREADY) for x in problems) else ""


def composed_into(home, head, skills):
    """The home's own skill folders that the installer composes into the bundle's skill of that name: a folder of HEAD's
    skills/ named like the skill, without a SKILL.md of its own (an overlay)."""
    try:
        e = install.listing(home, install.tree_of(home, head)).get("skills")
        top = install.listing(home, e[2]) if e and e[1] == "tree" else {}
        return [s for s in skills if s in top and top[s][1] == "tree" and "SKILL.md" not in install.listing(home, top[s][2])]
    except install.InstallError as x: raise BundleError(f"HEAD's skills/ cannot be read ({x}); nothing was changed")


def run_checker(home, folder, kind, entries, man):
    inc = include_args(home, man["includes"], entries)
    r = subprocess.run([sys.executable, "-I", "-B", str(HERE.parent / "core/tools/check_bundle.py"), str(folder), "--tree", str(HERE.parent),
                        "--home", str(home), "--source", kind, *inc], capture_output=True, text=True)
    lines = [l for l in r.stdout.splitlines() if l.startswith(("FAIL ", "note "))]
    last = r.stdout.splitlines()[-1:] if r.stdout else []
    if r.returncode not in (0, 1) or not last or not last[0].startswith(f"check_bundle {folder.name}: "):
        raise BundleError(f"the bundle check did not answer whole (exit {r.returncode}): {(r.stdout + r.stderr).strip()[-300:]}")
    return r.returncode, lines


# ---- staging and placing ---------------------------------------------------------------------------------------------
MADE = []   # the bundles folder, when this run created it: removed again (only while empty) when nothing is added


def bundles_folder(home):
    d = home / FOLDER; k = strict(plainfile.kind, d)
    if k == "absent":
        try: os.mkdir(d, 0o755); MADE.append(d)
        except FileExistsError: pass
        k = strict(plainfile.kind, d)
    if k != "dir": raise BundleError(f"{d} is {plainfile.WHAT.get(k, k)}, not the bundles folder")
    return d


def stage(home, name, files, dirs):
    """The snapshot written into a folder of this run's own, <home>/bundles/.staging-<name>-<pid>-<random>/<name>/
    (install.Built: every write recorded as it is made). Returns (container, record)."""
    d = bundles_folder(home)
    while True:
        container = d / f".staging-{name}-{os.getpid()}-{secrets.token_hex(4)}"
        try: os.mkdir(container, 0o700); break
        except FileExistsError: continue
    try:
        rec = install.Built(container / name)
        for r in dirs: rec.makedirs(rec.path / r)
        for r, (data, mode) in sorted(files.items()):
            rec.makedirs((rec.path / r).parent); rec.new(rec.path / r, data, mode)
    except install.InstallError as e: raise BundleError(f"the bundle cannot be staged: {e}; {container} is kept as it is")
    return container, rec


def unstage(container, rec):
    """The staging folder removed, only while it is exactly what this run wrote (install.Built.discard); the bundles
    folder too, when this run made it and it is empty again."""
    left = rec.discard() if strict(plainfile.kind, rec.path) == "dir" else []
    if not left:
        try: os.rmdir(container)
        except OSError as e: return f"; {container} is left ({plainfile._why(e)})"
        for d in MADE:
            try: os.rmdir(d)
            except OSError: pass
        return ""
    return f"; {container} is kept: {install._left(left)}"


def place(home, name, container, rec):
    """The staged folder renamed to <home>/bundles/<name> where nothing is, then looked at: the folder this run made,
    exactly as it wrote it (the build's predicate)."""
    final = home / FOLDER / name
    if strict(plainfile.kind, final) != "absent": raise BundleError(f"{final} is there and bundles.yaml does not list it: move it aside first")
    try: rec.check()   # the staged copy, looked at whole immediately before the rename
    except install.InstallError as e: raise BundleError(f"the staged copy changed after it was checked ({e}); nothing was placed")
    try: plainfile.rename_new(rec.path, final)
    except OSError as e: raise BundleError(f"{name} cannot be placed at {final} ({plainfile._why(e)}); {container} is kept")
    rec.path = final
    try: s = os.lstat(final); same = (s.st_dev, s.st_ino) == rec.dirs[""]
    except OSError: same = False
    bad = ([] if same else [f"{final} is not the folder this run placed"]) or rec.differences()
    if bad: raise BundleError(f"what is at {final} is not what this run placed ({'; '.join(bad[:5])}); it is left there, not recorded")
    try: os.rmdir(container)
    except OSError as e: print(f"note: the staging folder {container} is left ({plainfile._why(e)})")
    return final


def dirty(home):
    """Every uncommitted path under bundles.yaml and bundles/ (changed, staged, untracked or ignored), from git's whole
    answer; a staging folder of a stopped run (bundles/.staging-*) aside: px bundle list names those."""
    out = git(home, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignored", "--", RECORD, FOLDER).stdout.decode(errors="replace")
    if out and not out.endswith("\0"): raise BundleError("git status: an answer cut short")
    items, rows = [], out.split("\0")[:-1] if out else []
    i = 0
    while i < len(rows):
        x = rows[i]; items.append((x[:2], x[3:])); i += 2 if x[:1] in "RC" else 1
    return [(c, q) for c, q in items if not q.startswith(f"{FOLDER}/.staging-")]


def head_record(home):
    """HEAD's bundles.yaml, its bytes as committed (None where HEAD has none), every object checked against its id."""
    try:
        h = install.rev(home, "HEAD"); e = install.listing(home, install.tree_of(home, h)).get(RECORD)
        if e is None: return h, None
        if e[1] != "blob": raise BundleError(f"HEAD's {RECORD} is not a file")
        return h, install.objects(home, [e[2]], "blob")[e[2]]
    except install.InstallError as x: raise BundleError(f"the home's HEAD cannot be read: {x}")


def note_path(home):
    """Where a run notes its intended change: <git dir>/praxis-bundle/ (never committed, never in the work tree)."""
    r = git(home, "rev-parse", "--absolute-git-dir"); d = r.stdout.decode().strip()
    if not d.startswith("/") or "\n" in d: raise BundleError("git rev-parse --absolute-git-dir: not one path")
    return Path(d) / "praxis-bundle"


def read_note(home, name):
    """(the note a run on `name` left, its bytes) or (None, None); a note that is not whole and parsed stops."""
    k, raw, _ = strict(plainfile.read, note_path(home) / f"{name}.json")
    if k == "absent": return None, None
    if k != "file": raise BundleError(f"{note_path(home) / (name + '.json')} is {plainfile.WHAT.get(k, k)}: move it aside")
    try: j = json.loads(raw.decode("utf-8"))
    except ValueError as e: raise BundleError(f"{note_path(home) / (name + '.json')} does not parse ({e}): move it aside")
    if not isinstance(j, dict) or set(j) != {"op", "name", "message", "base", "record", "sha256"} or j["name"] != name:
        raise BundleError(f"{note_path(home) / (name + '.json')} is not a px bundle note: move it aside")
    return j, raw


def write_note(home, name, op, message, base, record, h):
    d = note_path(home)
    if strict(plainfile.kind, d) == "absent":
        try: os.mkdir(d, 0o700)
        except FileExistsError: pass
    _, before = read_note(home, name)
    data = (json.dumps({"op": op, "name": name, "message": message, "base": hashlib.sha256(base).hexdigest() if base is not None else None,
                        "record": hashlib.sha256(record).hexdigest(), "sha256": h}, sort_keys=True) + "\n").encode()
    try: plainfile.replace(d / f"{name}.json", data, before, mode=0o600)
    except plainfile.Error as e: raise BundleError(f"the run's note {d / (name + '.json')} cannot be written ({e}); nothing was changed")


def drop_note(home, name):
    j, raw = read_note(home, name)
    if j is None: return
    try: plainfile.remove(note_path(home) / f"{name}.json", raw)
    except (plainfile.Error, OSError) as e: print(f"note: the run's note {note_path(home) / (name + '.json')} is left ({e})", file=sys.stderr)


def finish(home, name):
    """Nothing uncommitted under bundles.yaml and bundles/: True or False as there was a stopped run on `name` to finish.
    A run on `name` that stopped after its first write is finished here only when its note is there and the home holds
    exactly what it noted and nothing else: bundles.yaml byte for byte the record it meant to write, over HEAD's record
    as it read it; bundles/<name> its noted content (or absent, for a removal); no other uncommitted path; and the
    index holding no third version of either. Then those two paths are committed and checked in HEAD. Anything else
    uncommitted there is someone else's: refused, named, and left for a person."""
    d = dirty(home); j, _ = read_note(home, name)
    k, raw, _ = strict(plainfile.read, home / RECORD); _, base = head_record(home)
    if k not in ("file", "absent"): raise BundleError(f"{home / RECORD} is {plainfile.WHAT.get(k, k)}, not the bundles record")
    if (raw if k == "file" else None) != base and RECORD not in [q for _, q in d]:
        d = [(" M", RECORD)] + d   # the record against HEAD's, both read whole: git's answer alone never makes it clean
    if not d:
        if j is None: return False
        placed = placed_files(home, name)
        done = base is not None and hashlib.sha256(base).hexdigest() == j["record"] and (tree_hash(placed) if placed is not None else None) == j["sha256"]
        drop_note(home, name)   # its run stopped before its first write, or after its commit
        if done: print(f"a px bundle run on {name} ({j['op']}) stopped after its commit: HEAD holds exactly the change it noted, and it is complete")
        return done
    names = ", ".join(q for _, q in d[:8]) + (f" and {len(d) - 8} more" if len(d) > 8 else "")
    if j is None: raise BundleError(f"uncommitted changes in {names}: no stopped px bundle run on {name} made them; commit or move them first; nothing was changed")
    why = []
    if k != "file" or hashlib.sha256(raw).hexdigest() != j["record"]: why.append(f"{RECORD} is not the record the stopped run meant to write")
    if (hashlib.sha256(base).hexdigest() if base is not None else None) != j["base"]: why.append(f"HEAD's {RECORD} is not the one it read")
    placed = placed_files(home, name)
    if (tree_hash(placed) if placed is not None else None) != j["sha256"]: why.append(f"{FOLDER}/{name} is not what it placed")
    others = [q for _, q in d if q != RECORD and q != f"{FOLDER}/{name}" and not q.startswith(f"{FOLDER}/{name}/")]
    if others: why.append(f"other uncommitted paths: {', '.join(others[:6])}")
    third = set(git(home, "diff", "--cached", "--name-only", "-z", "--", RECORD, f"{FOLDER}/{name}").stdout.decode().split("\0")) & \
        set(git(home, "diff", "--name-only", "-z", "--", RECORD, f"{FOLDER}/{name}").stdout.decode().split("\0")) - {""}
    if third: why.append(f"the index holds another version of {', '.join(sorted(third)[:4])}")
    if why: raise BundleError(f"a px bundle run on {name} stopped before its commit, and the home is not exactly what it left ({'; '.join(why)}): "
                              f"uncommitted changes in {names}; nothing was changed")
    head, problems = installer_problems(home, {RECORD: raw, f"{FOLDER}/{name}": placed})   # the change it noted, on HEAD as it is now
    if problems:
        raise BundleError(f"a px bundle run on {name} ({j['op']}) stopped before its commit, and px install would refuse the home with its change; "
                          f"it is left uncommitted as it is (uncommitted changes in {names}), for a person to correct or undo; nothing was changed:\n  "
                          + "\n  ".join(seen(x) for x in problems) + (f"\n  {FIRST}" if any(x.endswith(ALREADY) for x in problems) else ""))
    c = commit(home, j["message"] + ", finished after a stopped run", name, raw, placed, head)
    drop_note(home, name)
    print(f"a px bundle run on {name} ({j['op']}) stopped before its commit; the home held exactly the change it noted, and it is now committed ({c})")
    return True


def ignored(home, name, files):
    """The paths of the snapshot git would leave out of a commit (its ignore rules alone, not the index)."""
    paths = [f"{FOLDER}/{name}/{r}" for r in sorted(files)]
    r = git(home, "check-ignore", "--no-index", "-z", "--stdin", check=False, literal=False, input=("\0".join(paths) + "\0").encode())
    if r.returncode not in (0, 1) or r.stderr.strip() or (r.stdout and not r.stdout.endswith(b"\0")):
        raise BundleError(f"git check-ignore did not answer whole (exit {r.returncode}): {r.stderr.decode(errors='replace').strip()[:200]}; whether the home ignores the bundle's files is not known")
    return [x[len(f"{FOLDER}/{name}/"):] for x in r.stdout.decode(errors="replace").split("\0") if x]


def commit(home, message, name, record, files, head):
    """bundles.yaml and bundles/<name> committed, then HEAD compared with what was written: the record's bytes, and the
    folder's every path, mode and byte (or its absence), and its parent: `head`, the HEAD the would-be build read. What
    git left out or changed is named, never called committed. Immediately before the commit HEAD and the record are read
    again (as_built): a home that changed since it was checked stops here, before the commit, as a stopped run."""
    paths = (RECORD, f"{FOLDER}/{name}")
    there = [x for x in paths if strict(plainfile.kind, home / x) != "absent"]   # a folder git rm took away is staged already
    if there: git(home, "add", "-A", "--", *there)
    staged = git(home, "diff", "--cached", "--name-only", "--", *paths).stdout.decode().split()
    if not staged: raise BundleError(f"git staged nothing of {', '.join(paths)}: nothing was committed")
    as_built(home, head, record, f"nothing was committed: this change is left uncommitted, as a stopped run's; the next px bundle run on {name} "
                                 f"checks it again on the home as it is then, and commits it only when px install would take it")
    git(home, "commit", "-q", "-m", message, "--", *paths)
    c = git(home, "rev-parse", "HEAD").stdout.decode().strip()
    _, rec = head_record(home); why = []
    try: parent = install.rev(home, f"{c}^1")
    except install.InstallError as x: raise BundleError(f"committed {c[:12]}, and its parent cannot be read ({x})")
    if parent != head: why.append(f"it was made on {parent[:12]}, not on {head[:12]} that was checked")
    if rec != record: why.append(f"HEAD's {RECORD} is not the record written")
    try: e = install.listing(home, install.tree_of(home, c)).get(FOLDER); held = e and install.listing(home, e[2]).get(name)
    except install.InstallError as x: raise BundleError(f"committed {c[:12]}, and its tree cannot be read ({x})")
    if files is None and held: why.append(f"HEAD still holds {FOLDER}/{name}")
    if files is not None:
        try: have = from_commit(home, c, f"{FOLDER}/{name}")[0] if held else {}
        except (BundleError, install.InstallError) as x: have = {}; why.append(str(x))
        lost = sorted(set(files) - set(have)); diff = sorted(r for r in set(files) & set(have) if files[r] != have[r]); extra = sorted(set(have) - set(files))
        if lost: why.append(f"left out: {', '.join(lost[:6])}")
        if diff: why.append(f"changed by git: {', '.join(diff[:6])}")
        if extra: why.append(f"not written: {', '.join(extra[:6])}")
    if why: raise BundleError(f"committed {c[:12]}, and HEAD is not what was written ({'; '.join(why)}); px install installs HEAD: "
                              f"`git -C {home} revert {c[:12]}` takes the commit back")
    return c[:12]


# ---- asking ----------------------------------------------------------------------------------------------------------
def yes_no(q, default=False):
    try: a = input(q).strip().lower()
    except EOFError: return False
    return default if not a else a in ("y", "yes")


def seen(text):
    """Text as shown: each character that is not printable (a control, line-separator or direction character) written
    as its escape, tab kept, so that what a terminal shows is what the file holds."""
    return "".join(c if c.isprintable() or c == "\t" else ascii(c)[1:-1] for c in str(text))


def show(man, brings, problems, notes, entries):
    inc = ", ".join(f"{x} ({'added' if x.split('@')[0] in entries else 'NOT added'})" for x in man["includes"]) or "none"
    print(f"{man['name']} {man['version']} ({man['scope']}{', ' + str(man['license']) if man.get('license') else ''}): {man['description']}")
    print(f"Adds: {len(brings['skills'])} skills, {len(brings['loaders'])} loaders, {len(brings['references'])} references, {len(brings['seats'])} seats. Includes: {inc}.")
    print(f"Checked: {len(problems)} problems." + (" Names: all new in this home." if not problems else ""))
    for x in problems: print(f"  FAIL {seen(x)}")
    for x in notes: print(f"  note {seen(x)}")
    words = len(man["body"].split())
    print(f"Instruction agents will read (bundle.md, {words} words):")
    for line in man["body"].strip("\n").splitlines(): print(f"  | {seen(line)}")


def needs_lines(home, man, s):
    notes, unmet = [], []
    mapped = tools_mapped(home)
    for t in man["tools"]: notes.append(f"needs tool {t}: {'mapped in tools.yaml' if t in mapped else 'not mapped in this home (its skills say what they cannot do at that step)'}")
    h = s.get("handles") if isinstance(s.get("handles"), dict) else {}
    for x in man["handles"]:
        k, _, n = x.partition(":"); node = h.get(k); there = isinstance(node, dict) and n in node if n else bool(node)
        notes.append(f"needs handle {x}: {'set' if there else 'not set in this home: set it in praxis.yaml before its skills write there'}")
    for x in man["extensions"]:
        if x not in EXTENSIONS: continue
        if connected(home, x, s): notes.append(f"needs extension {x}: used here")
        else: unmet.append(x)
    return notes, unmet


# ---- the verbs -------------------------------------------------------------------------------------------------------
def preflight(home, a):
    if os.environ.get("PRAXIS_INSTALLATION"):
        raise BundleError("a run that names an installation (PRAXIS_INSTALLATION) does not change the home's procedure; a person runs px bundle")
    if not (a.by or "").strip(): raise BundleError("say who adds it: --by <name> (it is recorded with the bundle)")
    outside(a.by, "--by", 80)
    if strict(plainfile.kind, home / ".git") == "absent": raise BundleError(f"the home {home} is not a git checkout: a bundle is committed in it")


def accept(home, man, brings, kind, entries, s, replacing=None):
    """The checks against this home (problems) and what it needs (notes, and the extensions this home does not use)."""
    problems = against_home(home, man, brings, entries, kind, replacing)
    notes, unmet = needs_lines(home, man, s)
    return problems, notes, unmet


def add(home, a):
    kind, where = parse_source(a.source, home)   # a git address: refused before anything is read
    preflight(home, a)
    raw, entries = read_record(home)
    s, _, _ = settings(home)
    files, dirs, source, pin = snapshot(kind, where, home)
    man = manifest(files); name = man["name"]; h = tree_hash(files)
    brings = parts(files); check_includes(man, entries)   # every name it brings, whole, before any use
    if kind == "tree" and name != where: raise BundleError(f"the tree's bundles/{where} names itself {name!r}")
    if finish(home, name): raw, entries = read_record(home)
    if name in entries:
        e = entries[name]
        if e["sha256"] == h and e["source"] == source:
            taken_as_it_is(home, f"{name} {e['version']} at {(e['commit'] or e['sha256'])[:12]} is already added; nothing to do")
            print(f"{name} {e['version']} at {(e['commit'] or e['sha256'])[:12]} is already added; nothing to do"); return 0
        raise BundleError(f"{name} is already added ({e['version']}, {e['source']}); to change it: px bundle update {name} {a.source}")
    writable(home, raw)
    left = ignored(home, name, files)
    if left: raise BundleError(f"this home's git ignores {', '.join(left[:6])}: a commit would leave {'it' if len(left) == 1 else 'them'} out; nothing was changed")
    container, rec = stage(home, name, files, dirs)
    try:
        rc, lines = run_checker(home, rec.path, kind, entries, man)
        rec.check()
        problems, notes, unmet = accept(home, man, brings, kind, entries, s)
        problems += [l[5:] for l in lines if l.startswith("FAIL ")]; notes += [l[5:] for l in lines if l.startswith("note ")]
        new = {**entries, name: {"version": man["version"], "scope": man["scope"], "source": source, "commit": pin, "sha256": h,
                                 "added": dt.date.today().isoformat(), "by": a.by.strip()}}
        head = None
        if not (problems or rc):
            head, wb = installer_problems(home, {RECORD: rendered(home, new), f"{FOLDER}/{name}": files}); problems += wb
            notes += [f"this home's skills/{x} will be composed into the bundle's skill {x} (the installer takes it as that skill's private overlay)"
                      for x in composed_into(home, head, brings["skills"])]
        show(man, brings, problems, notes, entries)
        if problems or rc: raise BundleError(f"{name} is refused ({len(problems)} problems); nothing was changed" + refused_because(problems))
        for x in unmet:
            if x in (a.without or []): print(f"  note needs extension {x}: not used here; added without it (--without {x})"); continue
            if a.yes: raise Ask(f"{name} needs the {x} extension, which this home does not use: --without {x} adds it anyway; nothing was changed")
            if not yes_no(f"{name} needs the {x} extension, which this home does not use; the skills stop at the step that needs it. Add anyway? [y/N] "):
                raise BundleError("not added; nothing was changed")
        print(TRUST)
        if not (a.yes or yes_no(f"Add {name} {man['version']} to this home? [y/N] ")): raise BundleError("not added; nothing was changed")
        msg = f"bundle: add {name} {man['version']}"
        as_built(home, head, raw, "nothing was changed")
        write_note(home, name, "add", msg, raw, rendered(home, new), h)
        final = place(home, name, container, rec)
    except BaseException:
        if strict(plainfile.kind, container) == "dir": print(f"note: staging{unstage(container, rec) or ' removed'}", file=sys.stderr)
        raise
    write_record(home, raw, new)
    c = commit(home, msg, name, rendered(home, new), files, head); drop_note(home, name)
    print(f"added {name} {man['version']}: placed in {final}, recorded in {home / RECORD}, committed in the home ({c}); these paths only")
    return offer_install(home, a, f"Next: give its skills to a role in roles/registry.yaml" + (f", or make a seat a role (roles/<id>/ROLE.md)" if parts(files)["seats"] else "") + ".")


def offer_install(home, a, nxt):
    go = False if a.no_install else (True if a.yes else yes_no("Install now (px install)? [Y/n] ", default=True))
    rc = 0
    if go:
        try: rc = install.install(home, Path.home(), by=a.by)
        except install.InstallError as e: print(f"px install: {e}"); rc = 1
    else: print("Not installed yet: it reaches agents at the next px install.")
    print(nxt); return rc


def update(home, a):
    typed = parse_source(a.source, home) if a.source else None   # a git address: refused before anything is read
    preflight(home, a)
    raw, entries = read_record(home)
    if a.name not in entries: raise BundleError(f"{a.name} is not added to this home (px bundle list)")
    if not a.source and git_address(entries[a.name]["source"]):
        raise BundleError(f"the record gives {a.name} the source {entries[a.name]['source']!r}: {NOT_YET}; nothing was read or changed")
    if finish(home, a.name):
        raw, entries = read_record(home)
        if a.name not in entries: raise BundleError(f"{a.name} is not added to this home: the stopped run was its removal")
    e = entries[a.name]; s, _, _ = settings(home)
    if typed: kind, where = typed
    else:
        src = e["source"] or ""
        if src == "tree": kind, where = "tree", a.name
        elif src.startswith("folder:"): kind, where = parse_source(src[len("folder:"):], home)
        else: raise BundleError(f"the recorded source of {a.name} does not read: {src!r}")
    files, dirs, source, pin = snapshot(kind, where, home)
    man = manifest(files); h = tree_hash(files)
    brings = parts(files); check_includes(man, entries)
    if man["name"] != a.name: raise BundleError(f"the source holds the bundle {man['name']!r}, not {a.name}")
    if h == e["sha256"] and source == e["source"]:
        taken_as_it_is(home, f"{a.name} {e['version']} is already at that content; nothing to do")
        print(f"{a.name} {e['version']} is already at that content; nothing to do"); return 0
    writable(home, raw)
    left = ignored(home, a.name, files)
    if left: raise BundleError(f"this home's git ignores {', '.join(left[:6])}: a commit would leave {'it' if len(left) == 1 else 'them'} out; nothing was changed")
    old = placed_files(home, a.name) or {}
    container, rec = stage(home, a.name, files, dirs); removed = False
    try:
        rc, lines = run_checker(home, rec.path, kind, entries, man)
        rec.check()
        problems, notes, unmet = accept(home, man, brings, kind, entries, s, replacing=a.name)
        problems += [l[5:] for l in lines if l.startswith("FAIL ")]; notes += [l[5:] for l in lines if l.startswith("note ")]
        problems += dropped(home, a.name, entries, old, brings)
        new = {**entries, a.name: {**e, "version": man["version"], "scope": man["scope"], "source": source, "commit": pin, "sha256": h, "by": a.by.strip()}}
        head = None
        if not (problems or rc): head, wb = installer_problems(home, {RECORD: rendered(home, new), f"{FOLDER}/{a.name}": files}); problems += wb
        show(man, brings, problems, notes, entries)
        added = sorted(set(files) - set(old)); gone = sorted(set(old) - set(files)); changed = sorted(r for r in set(files) & set(old) if files[r] != old[r])
        print(f"Changes: {e['version']} -> {man['version']}; files added {len(added)}, changed {len(changed)}, removed {len(gone)}")
        for r in added + changed + gone: print(f"  {'+' if r in added else '-' if r in gone else '~'} {seen(r)}")
        for r in [x for x in changed if x == "bundle.md"]:   # the instruction text, in full
            for line in difflib.unified_diff(old[r][0].decode("utf-8", "replace").splitlines(), files[r][0].decode("utf-8", "replace").splitlines(), f"before/{r}", f"after/{r}", lineterm=""):
                print(f"  {seen(line)}")
        if problems or rc: raise BundleError(f"{a.name} is refused ({len(problems)} problems); nothing was changed" + refused_because(problems))
        for x in unmet:
            if x in (a.without or []): continue
            if a.yes: raise Ask(f"{a.name} needs the {x} extension, which this home does not use: --without {x}; nothing was changed")
            if not yes_no(f"{a.name} needs the {x} extension, which this home does not use. Update anyway? [y/N] "): raise BundleError("not updated; nothing was changed")
        if not (a.yes or yes_no(f"Update {a.name} to {man['version']}? [y/N] ")): raise BundleError("not updated; nothing was changed")
        msg = f"bundle: update {a.name} to {man['version']}"
        as_built(home, head, raw, "nothing was changed")
        write_note(home, a.name, "update", msg, raw, rendered(home, new), h)
        git(home, "rm", "-r", "-q", "--", f"{FOLDER}/{a.name}")       # the committed folder, as committed (git refuses a changed file)
        removed = True
        if strict(plainfile.kind, home / FOLDER / a.name) != "absent":
            raise BundleError(f"{home / FOLDER / a.name} is still there after git rm (an untracked or ignored entry?)")
        final = place(home, a.name, container, rec)
    except BaseException:
        if strict(plainfile.kind, container) == "dir": print(f"note: staging{unstage(container, rec) or ' removed'}", file=sys.stderr)
        if removed: print(f"note: the earlier {a.name} was taken away by git rm and the new one is not placed; "
                          f"`git -C {home} restore --staged --worktree {FOLDER}/{a.name}` puts the committed one back", file=sys.stderr)
        raise
    write_record(home, raw, new)
    c = commit(home, msg, a.name, rendered(home, new), files, head); drop_note(home, a.name)
    print(f"updated {a.name} to {man['version']}: placed in {final}, recorded, committed in the home ({c}); these paths only")
    return offer_install(home, a, "")


def registry_lists(text):
    """Every name a role's `skills:` or `loaders:` lists, from a registry whose every line is accounted for: a comment,
    a key with its value, or an item of the block list above it. A flow list is read only when it closes on its own
    line; a line that is none of these (a list continued on the next line, say) is a ValueError, never skipped."""
    listed, block, opened = set(), None, None
    for i, line in enumerate(text.splitlines(), 1):
        s = re.sub(r"\s+#.*$", "", line).rstrip()
        if not s.strip() or s.lstrip().startswith("#"): continue
        ind = len(s) - len(s.lstrip())
        item = re.fullmatch(r"\s*- (.*)", s)
        m = re.fullmatch(r"\s*(?:- )?([A-Za-z_][\w-]*):(?:\s+(.*))?", s)
        if item and not m:
            if opened is None or ind <= opened[1]: raise ValueError(f"line {i}: a list item under no key")
            v = item.group(1).strip().strip("'\"")
            if opened[0] in ("skills", "loaders"):
                if not re.fullmatch(r"[\w.-]+", v): raise ValueError(f"line {i}: {v!r} is not a name")
                listed.add(v)
            continue
        if not m: raise ValueError(f"line {i}: {s.strip()!r} is not a key, a list item or a comment")
        k, v = m.group(1), (m.group(2) or "").strip()
        opened = (k, ind + (2 if s.lstrip().startswith("- ") else 0)) if not v else None
        if v.startswith("[") != v.endswith("]"): raise ValueError(f"line {i}: the list of {k} does not close on its line")
        if k in ("skills", "loaders") and v:
            if not (v.startswith("[") and v.endswith("]")) and not re.fullmatch(r"[\w.-]+", v): raise ValueError(f"line {i}: {k}: {v!r} is not a list of names")
            names = [x.strip().strip("'\"") for x in v.strip("[]").split(",") if x.strip()]
            if any(not re.fullmatch(r"[\w.-]+", x) for x in names): raise ValueError(f"line {i}: {k}: {v!r} is not a list of names")
            listed |= set(names)
    return listed


def blockers(home, name, entries):
    """What still depends on the bundle that the installer does not check: the registry, a role with a seat's id."""
    files = placed_files(home, name) or {}; b = parts(files)
    return cited(home, name, b), b


def cited(home, name, b):
    """What the installer does not check that names any of b's skills, loaders or seats: the registry (read whole), a
    role with a seat's id. (A bundle that includes it, and a {ref:} to its references, are the installer's: the
    would-be home's validation names them.)"""
    out = []
    k, raw, _ = strict(plainfile.read, home / "roles/registry.yaml")
    if k == "file":
        try: text = raw.decode("utf-8")
        except UnicodeDecodeError as e: raise BundleError(f"{home}/roles/registry.yaml is not UTF-8 text ({e}); whether a role uses the bundle is not known")
        try: listed = registry_lists(text)
        except ValueError as e: raise BundleError(f"{home}/roles/registry.yaml cannot be read whole ({e}); whether a role uses {name}'s skills is not known; nothing was changed")
        out += [f"roles/registry.yaml lists its skill or loader {x}" for x in b["skills"] + b["loaders"] if x in listed]
    roles = role_ids(home)
    out += [f"the role {x} has the id of its seat {x}" for x in b["seats"] if x in roles]
    return out


def dropped(home, name, entries, old, brings):
    """On update: what the old version brought and the new one does not, wherever the installer does not look for it
    (cited). An including bundle checked with the new version, and a {ref:} to a reference it drops, are the would-be
    home's validation's."""
    if not old: return []
    was = parts(old)
    gone = {k: sorted(set(was[k]) - set(brings[k])) for k in ("skills", "loaders", "references", "seats")}
    return [f"the new {name} no longer brings what is cited: {x}" for x in cited(home, name, {**gone, "aliases": {}})]


def remove(home, a):
    preflight(home, a)
    raw, entries = read_record(home)
    if a.name not in entries and read_note(home, a.name)[0] is None: raise BundleError(f"{a.name} is not added to this home (px bundle list)")
    if finish(home, a.name):
        raw, entries = read_record(home)
        if a.name not in entries:
            taken_as_it_is(home, f"removed {a.name}"); print(f"removed {a.name}"); return offer_install(home, a, "")
    if a.name not in entries: raise BundleError(f"{a.name} is not added to this home (px bundle list)")
    stop, b = blockers(home, a.name, entries)
    new = {n: e for n, e in entries.items() if n != a.name}
    head, wb = installer_problems(home, {RECORD: rendered(home, new), f"{FOLDER}/{a.name}": None}); stop += wb
    if stop: raise BundleError(f"{a.name} is still needed; nothing was changed:\n  " + "\n  ".join(stop) + (f"\n  {FIRST}" if refused_because(stop) else ""))
    writable(home, raw)
    placed = placed_files(home, a.name) or {}
    handles = manifest(placed)["handles"] if "bundle.md" in placed else []
    # what will be named as left behind, gathered before anything is written: nothing after the commit can fail
    overlays = [f"skills/{x}" for x in b["skills"] if strict(plainfile.is_dir, home / "skills" / x)]
    s, _, _ = settings(home); hs = s.get("handles") if isinstance(s.get("handles"), dict) else {}
    outs = [x for x in handles if x.startswith("out:") and isinstance(hs.get("out"), dict) and x[4:] in hs["out"]]
    if not (a.yes or yes_no(f"Remove {a.name} {entries[a.name]['version']} from this home? [y/N] ")): raise BundleError("not removed; nothing was changed")
    msg = f"bundle: remove {a.name}"
    as_built(home, head, raw, "nothing was changed")
    write_note(home, a.name, "remove", msg, raw, rendered(home, new), None)
    if strict(plainfile.kind, home / FOLDER / a.name) == "dir":
        git(home, "rm", "-r", "-q", "--", f"{FOLDER}/{a.name}")
    left = strict(plainfile.kind, home / FOLDER / a.name)
    if left != "absent": raise BundleError(f"{home / FOLDER / a.name} is still there after git rm ({left}: an untracked or ignored entry?); "
                                           f"`git -C {home} restore --staged --worktree {FOLDER}/{a.name}` puts the committed one back")
    write_record(home, raw, new)
    c = commit(home, msg, a.name, rendered(home, new), None, head); drop_note(home, a.name)
    print(f"removed {a.name}: its folder and its line, committed in the home ({c})")
    if overlays: print(f"  left as they are: this home's overlays {', '.join(overlays)}")
    if outs: print(f"  left as they are: the handles {', '.join(outs)} in praxis.yaml, and what was written there")
    return offer_install(home, a, "It leaves agents at the next px install; px rollback returns to an installation that has it.")


def listing(home, a):
    raw, entries = read_record(home)
    try: root = install.settings(home)[0]; cur = install._target(root / "current")
    except install.InstallError: root, cur = None, None
    inst = {}
    if cur is not None:
        try: inst = install._manifest(root / cur).get("bundles") or {}
        except install.InstallError as e: print(f"the current installation's manifest cannot be read: {e}")
    if not entries: print("no bundles added")
    for n, e in sorted(entries.items()):
        src = e["source"] or ""; pin = e["commit"] or e["sha256"]
        here = placed_files(home, n)
        if here is None: placed = "MISSING: no folder bundles/" + n
        elif tree_hash(here) == e["sha256"]: placed = "placed as added"
        else: placed = "changed since it was added (the home commit is what installs)"
        origin = ""
        if src.startswith("folder:"):
            p = Path(src[len("folder:"):])
            try: origin = "; source same" if walk_hash(p) == e["sha256"] else "; source differs (not taken)"
            except BundleError as x: origin = f"; source not readable ({str(x)[:80]})"
        state = ("installed" if (inst.get(n) or {}).get("sha256") == e["sha256"] else "added, not installed: run px install") if cur else "no installation"
        print(f"{n} {e['version']} ({e['scope']}) {src} [{pin[:12]}]: {placed}{origin}; {state}")
    for n in sorted(set(inst) - set(entries)): print(f"{n}: removed, still in the current installation until px install")
    for x in strict(plainfile.leftovers, home / RECORD): print(f"kept, left by a stopped run (never used again; move it aside): {x}")
    nd = note_path(home)
    for n in (strict(plainfile.names, nd) or []) if strict(plainfile.kind, nd) == "dir" else []:
        if n.endswith(".json"): print(f"a px bundle run on {n[:-5]} stopped; the next px bundle run on it finishes it or names what is in the way: {nd / n}")
        else: print(f"kept, left by a stopped run (never used again; move it aside): {nd / n}")
    d = home / FOLDER
    if strict(plainfile.kind, d) == "dir":
        for n in strict(plainfile.names, d) or []:
            if n.startswith(".staging-"): print(f"kept, left by a stopped run (never used again; move it aside): {d / n}")
            elif n not in entries: print(f"not listed, so not installed: {d / n}")
    return 0


def check_cmd(home, a):
    folder = Path(os.path.abspath(a.folder))
    _, entries = read_record(home)
    inc = []
    k, raw, _ = strict(plainfile.read, folder / "bundle.md")
    if k == "file":
        try: incs = manifest({"bundle.md": (raw, 0o644)})["includes"]
        except BundleError: incs = []
        inc = include_args(home, incs, entries)
    return subprocess.run([sys.executable, "-I", "-B", str(HERE.parent / "core/tools/check_bundle.py"), str(folder), "--tree", str(HERE.parent),
                           "--home", str(home), "--source", a.source, *inc]).returncode


def cli(argv, home):
    home = Path(os.environ.get("PRAXIS_HOME", home)).expanduser(); home = home.parent if home.suffix in (".yaml", ".yml") else home
    ap = argparse.ArgumentParser(prog="px bundle", description=__doc__.split("\n\n")[0] + "\n\n" + TRUST, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="verb", required=True)
    for v in ("add", "update", "remove"):
        p = sub.add_parser(v)
        if v == "add": p.add_argument("source")
        else: p.add_argument("name")
        if v == "update": p.add_argument("source", nargs="?")
        p.add_argument("--yes", action="store_true"); p.add_argument("--by"); p.add_argument("--no-install", action="store_true")
        p.add_argument("--without", action="append", choices=EXTENSIONS)
    sub.add_parser("list")
    p = sub.add_parser("check"); p.add_argument("folder"); p.add_argument("--source", choices=("folder", "tree"), default="folder")
    a = ap.parse_args(argv)
    if a.verb in ("update", "remove") and not NAME.fullmatch(a.name):
        print(f"px bundle {a.verb}: {a.name!r} is not a bundle's name (lower-case letters, digits and single hyphens); nothing was changed"); return 1
    try: return {"add": add, "update": update, "remove": remove, "list": listing, "check": check_cmd}[a.verb](home, a)
    except BundleError as e:
        print(f"px bundle {a.verb}: {e}"); return e.code
