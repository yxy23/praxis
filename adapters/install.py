#!/usr/bin/env python3
"""The pinned installation: what the agents run is one installed copy, built from one commit of the code tree and one
commit of the home, never the live checkout or the live home folder.

  px install --by NAME [COMMIT] [--home COMMIT]
                        build a complete installation beside the current one from COMMIT of the code tree (default:
                        the tip of its `main`; any other commit must already be on `main`, where changes arrive by
                        pull request) and COMMIT of the home (default: its HEAD; uncommitted changes are not installed,
                        and are named), validate all of it, then switch to it in one step and point the doorways at
                        it. NAME, who installs, goes into the record. Exit 0 only when switched.
  px install --check [COMMIT] [--home COMMIT]   build and validate in a scratch folder, report, switch nothing.
  px rollback --by NAME switch back to the previous installation in one step. An install or rollback stopped at any
                        point of its switch is finished or put back by the next one (switch.json records the pair,
                        written before the new installation is placed). An install's switch ends with the launcher,
                        written and read back inside the same record: a stop or failure after `current` moved is
                        reported as switched and not finished, and the next px install finishes it first, the next px
                        rollback finishes it and then returns, so `previous` stays what it was. A completed switch is
                        recorded (last-switch.json) before its journal goes, and the same request asked again is
                        recognised: a px install of the two commits the current installation holds, whole and with
                        every doorway as installed, installs nothing (and one stopped once its installation was placed
                        is finished, not built again). A px rollback is one step back each time it is asked, so it is
                        not safe to repeat blindly: after a rollback whose answer was lost, asking again steps back
                        again and can make active the installation just left. First read current, previous and the
                        last switch with px status, and stop if that read is incomplete.
  px status             (after the usual counts) which installation is current, since when, by whom, from which
                        commits and pull requests; whether any installed file or doorway differs from the manifest
                        (the word DIFFERS); whether the code tree or the home has moved ahead of it.

Layout, under `install: root:` (outside the code tree, the home and the knowledge store):

  current -> installs/<id>      the one link every doorway goes through; switching is one rename of this link
  previous -> installs/<id>     the installation `px rollback` returns to
  installs/<id>/                id = <UTC time>-<commit>; never changed once placed
    code/                       the code tree at the commit (git archive)
    homeproc/                   the home's procedure at the home commit (git archive of PINNED): private skills,
                                private rules, placement maps, skill data, private references, home tools, settings
    skills/<name>/              the effective skills: real files, composed with the home's private rules
    MANIFEST.json               both commits, who installed, the pull requests that brought the code in, the hash of
                                every installed file, the hash of every home file composed in, each composition
  switch.json                   the journal of a switch under way: the pair it starts from and the pair it makes
  last-switch.json              the record of the last switch completed: which, from and to which pair, by whom
  log.jsonl                     one line per install, switch, rollback and difference found
<home>/bin/px                   the launcher, generated at each install: `python3 -I -B <root>/current/code/adapters/
                                praxis_cli.py`, so no px command writes bytecode into an installation

Every doorway folder (<home>/.claude/skills, <home>/.agents/skills, ~/.claude/skills, ~/.agents/skills) holds, for
each name, one link `<name> -> <root>/current/skills/<name>`. A run that loads a skill reads it through `current` once;
the text it gets names its own installation's folder, so the rest of the run reads the same installation.

Nothing here stops an agent from writing into an installation. An edit there is found instead: every `px status` and
every `px install` compares the installed files and the doorways with the manifest and says what differs.
"""
import argparse, datetime as dt, fcntl, hashlib, json, os, re, secrets, shutil, stat, subprocess, sys
from pathlib import Path
# where this file is, every link resolved; a link that cannot be read stops here (never \"not a link\")
HERE = Path(os.path.realpath(__file__, strict=True) if sys.version_info >= (3, 10) else Path(__file__).resolve(strict=True)).parent
sys.path.insert(0, str(HERE))
import skill_plan as sp
import publish   # one-step replacement of a published entry (the doorway builders' own module)
import plainfile # the strict look: absent only when established through the folder, any other failure stops
from compose import compose, ComposeError, sha, GEN

# The home's procedure served from the installation: exported from the home commit into installs/<id>/homeproc/.
PINNED = ("skills", "references", "tools", "context/loaders", "praxis.yaml", "tools.yaml")
# The home's procedure still read live from the home folder in this version (nothing builds their doorways from an
# installation yet); px status names any change in them since the installed home commit.
LIVE_PROCEDURE = ("roles", "routines", "context", "models.yaml", "AGENTS.md", "CLAUDE.md", "bots")
# This machine's own settings, kept out of the home's history (.gitignore) and read live; an install records their hash
# and px status names a change since. engine.json: the workflow engine's interpreter, accounts and routes.
MACHINE = ("engine.json",)
# Everything else in the home is data, read and written live: memory/, state/, records/, bin/.
KEEP = {"orca-cli", "orca-computer-use", "computer-use", "find-skills", "synced", "_manifest.jsonl"}   # other products' entries
DOORS = (".claude/skills", ".agents/skills")
LAUNCHER_MARK = "# generated: the praxis command"
# The px launcher. -I: no PYTHON* variable, user site or current folder reaches the installed code; -B: Python writes
# no bytecode beside what it imports, so an installation stays as its manifest lists it.
LAUNCHER = "#!/bin/sh\n" + LAUNCHER_MARK + "\nexec python3 -I -B \"{root}/current/code/adapters/praxis_cli.py\" \"$@\"\n"
PR = (re.compile(r"^Merge pull request #(\d+)\b"), re.compile(r"\(#(\d+)\)\s*$"))


class InstallError(Exception):
    pass


class Switched(InstallError):
    """`current` was moved and the switch is not finished: its journal is kept for the next install or rollback."""


def _parse_yaml():
    sys.path.insert(0, str(HERE.parent / "core/tools")); from praxis_home import parse_yaml
    return parse_yaml


def stop_at(stage):
    """Rehearsal hook: PRAXIS_INSTALL_STOP_AT=<stage> ends the process at that point without any cleanup, as a kill
    would. Stages: exported, composed, manifested, journal, placed, previous, switched, doorways, launcher,
    launcher-written, launcher-replaced, launcher-read, marked, done (install); rollback-journal, rollback-current,
    marked, done (rollback)."""
    if os.environ.get("PRAXIS_INSTALL_STOP_AT") == stage:
        print(f"[stop at {stage}]", flush=True); os._exit(9)


def settings(home, commit=None, data=None):
    """root, source and required from `install:` in the home's praxis.yaml: the working copy's (read strictly), or the
    bytes `data` read from a home commit by blob() (an install takes its settings from the commit it installs)."""
    where = f"{home}/praxis.yaml" + (f" in commit {commit[:12]}" if commit else "")
    try:
        if data is None: s = sp.settings(home)
        else:
            s = _parse_yaml()(data.decode("utf-8"))
            if not isinstance(s, dict): raise ValueError("not a mapping")
    except Exception as e: raise InstallError(f"{where} cannot be read: {e}")
    node = s.get("install") or {}
    if not isinstance(node, dict): raise InstallError("install: in praxis.yaml must be a mapping")
    root = node.get("root"); source = node.get("source"); req = node.get("required") or {}
    if not root: raise InstallError("praxis.yaml has no install: root: (the folder that holds the installations)")
    if not isinstance(req, dict) or any(not isinstance(v, list) for v in req.values()):
        raise InstallError("install: required: must map a skill name to a list of files in its private folder")
    branch = node.get("branch") or "main"
    return Path(str(root)).expanduser(), (Path(str(source)).expanduser() if source else None), req, str(branch)


def git(repo, *a, binary=False, input=None):
    """What git answered on standard output, when it exited 0 and wrote nothing to standard error (a warning is not
    an answer); otherwise an InstallError."""
    r = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, input=input)
    if r.returncode or r.stderr.strip():
        raise InstallError(f"git {' '.join(a)[:120]}: exit {r.returncode}: {r.stderr.decode(errors='replace').strip()[:300]}")
    return r.stdout if binary else r.stdout.decode()


def git_lines(repo, *a):
    """The lines of a git answer that is whole: empty, or every line ended (an answer cut inside a line is refused)."""
    out = git(repo, *a)
    if out and not out.endswith("\n"): raise InstallError(f"git {' '.join(a)[:120]}: an answer cut short")
    return out.split("\n")[:-1] if out else []


def git_count(repo, *a):
    """`git rev-list --count` of the same range: one whole line, a number."""
    out = git_lines(repo, "rev-list", "--count", *a)
    if len(out) != 1 or not out[0].isdigit(): raise InstallError(f"git rev-list --count {' '.join(a)[:120]}: not a count")
    return int(out[0])


COMMIT_ID = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")


def rev(repo, ref):
    """The one commit `ref` names in repo: `git rev-parse --verify` exited 0, wrote nothing to standard error (a
    warning, such as an ambiguous name, is not an answer) and answered one full commit id."""
    r = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", f"{ref}^{{commit}}"], capture_output=True)
    out, err = r.stdout.decode(errors="replace").strip(), r.stderr.decode(errors="replace").strip()
    if r.returncode or err or not COMMIT_ID.match(out):
        raise InstallError(f"{ref} in {repo} does not name one commit (git rev-parse: exit {r.returncode}{': ' + err[:200] if err else ''})")
    return out


def is_ancestor(repo, a, b):
    """Whether commit a is reachable from b: `git rev-list --count b..a` is 0, an answer that is one whole line, a
    number (exit 0, nothing on standard error). Any other answer is not known, an InstallError; a failed or empty
    answer never reads as yes or as no."""
    try: return git_count(repo, f"{b}..{a}") == 0
    except InstallError as e: raise InstallError(f"whether {a[:12]} is on {b} is not known: {e}")


def _walk(root):
    """plainfile.walk, its failure an InstallError: an inventory is complete or there is none."""
    try: return plainfile.walk(root)
    except plainfile.Error as e: raise InstallError(f"{root} cannot be listed whole: {e}")


def _strict(f):
    def g(*a, **k):
        try: return f(*a, **k)
        except plainfile.Error as e: raise InstallError(str(e))
    g.__doc__ = f"plainfile.{f.__name__}, its failure an InstallError: what is there is not known, so nothing is decided from it."
    return g


_real, _is_file, _is_dir, _text, _names_in = (_strict(f) for f in (plainfile.real, plainfile.is_file, plainfile.is_dir, plainfile.text, plainfile.names))


def files_of(root, walked=None):
    """{relative path: sha256} of every file under root but its top MANIFEST.json, every folder listed and every entry
    looked at strictly (plainfile.walk; or `walked`, that walk's answer already had); a link or anything that is not
    a file or a folder is an error (an installation holds files), and an entry that cannot be read refuses the whole
    inventory."""
    out = {}
    for rel, e in sorted((_walk(root) if walked is None else walked).items()):
        if e[0] == "link": raise InstallError(f"a link inside the installation: {Path(root) / rel}")
        if e[0] == "other": raise InstallError(f"neither a file nor a folder inside the installation: {Path(root) / rel}")
        if e[0] == "file" and rel != "MANIFEST.json": out[rel] = e[1]
    return out


def home_inputs(home, req):
    """The home files composed into, or required by, an installation, with their hashes (from one strict walk of the
    home procedure this run exported)."""
    files = {r: e[1] for r, e in _walk(home).items() if e[0] == "file"}; out = {}
    private = {r.split("/")[1] for r in files if r.startswith("skills/") and r.count("/") == 2 and r.endswith("/SKILL.md")}
    for r, h in files.items():
        parts = r.split("/")
        if r == "praxis.yaml": out[r] = h
        elif parts[0] == "skills" and len(parts) == 3 and parts[2] in ("rules.private.md", "placement.yaml"): out[r] = h
        elif parts[0] == "skills" and len(parts) >= 3 and parts[1] in private and parts[2] != "data" and "__pycache__" not in parts and parts[-1] != ".DS_Store": out[r] = h
        elif parts[:2] == ["context", "loaders"] and len(parts) >= 4 and "__pycache__" not in parts and parts[-1] != ".DS_Store": out[r] = h
    for skill, rels in req.items():
        for rel in rels:
            if f"skills/{skill}/{rel}" in files: out[f"skills/{skill}/{rel}"] = files[f"skills/{skill}/{rel}"]
    return dict(sorted(out.items()))


def machine_settings(home):
    """{name: sha256 or None} of this machine's settings files in the home (MACHINE), as they are now: None only when
    the file is established absent; one that cannot be read, or is not a plain file, is an InstallError."""
    out = {}
    for n in MACHINE:
        try: k, raw, _ = plainfile.read(home / n)
        except plainfile.Unknown as e: raise InstallError(str(e))
        if k not in ("file", "absent"): raise InstallError(f"{home / n} is not a plain file")
        out[n] = sha(raw) if k == "file" else None
    return out


def check_required(home, req):
    """A configured home declares the private files its skills cannot do without. Missing, empty or unreadable is an
    error before anything changes; a JSON file must parse to an object. A file that cannot be looked at or read
    stops the install (InstallError), never reads as missing or present."""
    bad = []
    for skill, rels in sorted(req.items()):
        for rel in rels:
            f = home / "skills" / skill / str(rel)
            try: k, raw, _ = plainfile.read(plainfile.real(f), any_links=True)
            except plainfile.Error as e: raise InstallError(f"a required private file cannot be read: {e}")
            if k != "file" or not raw: bad.append(f"required private file missing or empty: skills/{skill}/{rel}"); continue
            if f.suffix == ".json":
                try:
                    if not isinstance(json.loads(raw.decode("utf-8")), dict): bad.append(f"required private file is not a JSON object: skills/{skill}/{rel}")
                except ValueError as e: bad.append(f"required private file does not parse: skills/{skill}/{rel}: {e}")
    return bad


# Git's objects, read so that every answer proves itself: an object's id is the hash of its content, so a commit, a
# tree listing and a file's bytes are taken only when they hash to the id asked for. An answer that failed, warned,
# was cut short or is empty does not hash to it, and is refused.

def _algo(oid):
    if not COMMIT_ID.match(oid): raise InstallError(f"{oid[:80]!r} is not an object id")
    return hashlib.sha1 if len(oid) == 40 else hashlib.sha256


def _hash(kind, data, oid):
    return _algo(oid)(kind.encode() + b" " + str(len(data)).encode() + b"\0" + data).hexdigest()


def objects(repo, oids, kind):
    """{oid: content} of the objects of one kind (`blob`, `commit`), from one `git cat-file --batch`, each checked."""
    oids = list(dict.fromkeys(oids)); out = {}
    if not oids: return out
    raw = git(repo, "cat-file", "--batch", binary=True, input=("\n".join(oids) + "\n").encode()); at = 0
    for oid in oids:
        end = raw.find(b"\n", at)
        head = raw[at:end].decode(errors="replace").split(" ") if end >= 0 else []
        if len(head) != 3 or head[0] != oid or head[1] != kind or not head[2].isdigit():
            raise InstallError(f"git cat-file did not answer the {kind} {oid[:12]} of {repo} ({' '.join(head)[:80]!r})")
        n = int(head[2]); data = raw[end + 1:end + 1 + n]
        if len(data) != n or raw[end + 1 + n:end + 2 + n] != b"\n" or _hash(kind, data, oid) != oid:
            raise InstallError(f"the {kind} {oid[:12]} of {repo} as git answered it does not hash to its id")
        out[oid] = data; at = end + 2 + n
    if at != len(raw): raise InstallError(f"git cat-file answered more than was asked, in {repo}")
    return out


def tree_of(repo, commit):
    """The id of the tree a commit records, from the commit object itself (checked by its hash)."""
    body = objects(repo, [commit], "commit")[commit]
    m = re.match(rb"tree ([0-9a-f]{40}|[0-9a-f]{64})\n", body)
    if not m: raise InstallError(f"the commit {commit[:12]} of {repo} names no tree")
    return m.group(1).decode()


def _mode(m):
    return m.lstrip("0") or "0"


def _tree_id(entries, like):
    """The id of a tree with these direct entries [(mode, name, oid)], in git's order (a folder sorts as name + /)."""
    key = lambda e: e[1].encode() + (b"/" if _mode(e[0]) == "40000" else b"")
    body = b"".join(_mode(m).encode() + b" " + n.encode() + b"\0" + bytes.fromhex(o) for m, n, o in sorted(entries, key=key))
    return _hash("tree", body, like)


def listing(repo, tree, recursive=False):
    """{path: (mode, type, oid)} of a tree, `git ls-tree -z` (with recursive: -r -t, every folder below it), taken only
    when every folder in it, rebuilt from the answer, hashes to the id the answer or its parent gives, and the top to
    `tree`."""
    raw = git(repo, "ls-tree", "-z", *(["-r", "-t"] if recursive else []), tree)
    if raw and not raw.endswith("\0"): raise InstallError(f"git ls-tree {tree[:12]} in {repo}: an answer cut short")
    out = {}
    for rec in raw.split("\0")[:-1] if raw else []:
        m = re.fullmatch(r"(\d{6}) (blob|tree|commit) ([0-9a-f]{40}|[0-9a-f]{64})\t(.+)", rec, re.S)
        if not m or m.group(4) in out: raise InstallError(f"git ls-tree {tree[:12]} in {repo}: a line that does not read: {rec[:80]!r}")
        out[m.group(4)] = (m.group(1), m.group(2), m.group(3))
    kids = {}
    for path, (mode, _, oid) in out.items():
        parent, _, name = path.rpartition("/"); kids.setdefault(parent, []).append((mode, name, oid))
    for folder in [""] + [p for p, e in out.items() if e[1] == "tree"]:
        want = tree if folder == "" else out[folder][2]
        if (folder == "" or recursive) and _tree_id(kids.get(folder, []), want) != want:
            raise InstallError(f"git ls-tree {tree[:12]} in {repo}: the listing of {folder or 'its top'} does not hash to its id")
    return out


def blob(repo, commit, path):
    """The bytes of `path` in `commit`, or None where the commit's listings show there is none."""
    tree = tree_of(repo, commit); parts = path.split("/")
    for i, part in enumerate(parts):
        e = listing(repo, tree).get(part)
        if e is None: return None
        if i == len(parts) - 1:
            if e[1] != "blob" or e[0] == "120000": raise InstallError(f"{path} in commit {commit[:12]} of {repo} is not a file")
            return objects(repo, [e[2]], "blob")[e[2]]
        if e[1] != "tree": return None
        tree = e[2]


def export(repo, commit, dest, paths=()):
    """The files of `commit` (only `paths`, each as a whole, when given) written into dest, each checked against its
    id; a link or a submodule in it is an error: an installation holds files only. Nothing is read back from dest."""
    top = tree_of(repo, commit); items = {}
    if not paths: items = listing(repo, top, recursive=True)
    for p in paths:
        parts, tree, e = p.split("/"), top, None
        for n, part in enumerate(parts):
            e = listing(repo, tree).get(part)
            if e is None: break
            if n < len(parts) - 1:
                if e[1] != "tree": e = None; break
                tree = e[2]
        if e is None: continue                                       # its listings show it is not in this commit
        items[p] = e
        if e[1] == "tree": items.update({f"{p}/{k}": v for k, v in listing(repo, e[2], recursive=True).items()})
    for path, (mode, kind, _) in items.items():
        if mode == "120000" or kind == "commit": raise InstallError(f"commit {commit[:12]} of {repo} holds a link or a submodule ({path}); not installable")
        if path.startswith("/") or ".." in path.split("/"): raise InstallError(f"commit {commit[:12]} of {repo} names a path outside its folder ({path}); not installable")
    data = objects(repo, [e[2] for e in items.values() if e[1] == "blob"], "blob"); made = set()
    for path in sorted(items):
        mode, kind, oid = items[path]; rel = Path(path)
        for d in [*reversed(list(rel.parents)[:-1]), *([rel] if kind == "tree" else [])]:   # folders made here, in order
            if d not in made: os.mkdir(Path(dest) / d); made.add(d)
        if kind == "tree": continue
        fd = os.open(Path(dest) / rel, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            view = memoryview(data[oid])
            while view: view = view[os.write(fd, view):]
            os.fchmod(fd, 0o755 if mode == "100755" else 0o644)
        finally: os.close(fd)


def pull_requests(source, commit, since, branch):
    """What can be read on this machine, without the hosting service: the commit on the first-parent line of `branch`
    that brought `commit` in, and every first-parent commit from `since` (the code commit installed before, when it is
    an ancestor) to `commit`, each with the pull request its subject names (`Merge pull request #N` for a merge,
    `(#N)` for a squash). A fast-forward or rebased merge leaves no number, and the record says none. Each list is taken
    only whole: every line ended and read, and as many as `git rev-list --count` counts for the same range."""
    def num(s):
        for r in PR:
            m = r.search(s or "")
            if m: return int(m.group(1))
        return None
    def ids(*a):
        out = git_lines(source, "rev-list", *a)
        if len(out) != git_count(source, *a) or not all(COMMIT_ID.match(x) for x in out):
            raise InstallError(f"git rev-list {' '.join(a)[:120]}: not a whole list of commits")
        return out
    line = set(ids("--first-parent", branch))
    later = ids("--first-parent", "--ancestry-path", f"{commit}..{branch}")
    brought = commit if commit in line else (later[-1] if later else None)
    rows = []
    args = [f"{since}..{commit}"] if since and since != commit and is_ancestor(source, since, commit) else ["-1", commit]
    got = git_lines(source, "log", "--first-parent", "--format=%H%x1f%s", "--max-count=200", *args)
    if len(got) != git_count(source, "--first-parent", "--max-count=200", *args): raise InstallError("git log: not a whole list of commits")
    for row in got:
        h, _, s = row.partition("\x1f")
        if not COMMIT_ID.match(h) or not _: raise InstallError(f"git log: a line that does not read: {row[:80]!r}")
        rows.append({"commit": h, "subject": s, "pull_request": num(s)})
    b = None
    if brought:
        s = git_lines(source, "log", "-1", "--format=%s", brought)
        if len(s) != 1: raise InstallError(f"git log -1 {brought[:12]}: not one subject")
        b = {"commit": brought, "subject": s[0], "pull_request": num(s[0])}
    return {"branch": branch, "since": since, "brought_in_by": b, "commits": rows,
            "read_from": "commit subjects on this machine; no number means a direct, fast-forward or rebased commit"}


REF = re.compile(r"\{ref:([a-z0-9][a-z0-9-]*)\}")


def _inside(path, base):
    """`path` is `base` or lies under it, compared by whole path components after normalising (never as a string
    prefix: a sibling folder `<base>-other` is not inside `<base>`)."""
    p, b = Path(os.path.normpath(str(path))), Path(os.path.normpath(str(base)))
    return p == b or b in p.parents


def _into(value, final, root, sources, homes):
    """Where a place the home's settings name is in the installation at `final`: under `<root>/current` (the same
    path in this installation), in the source checkout (its code/), or in the home's pinned procedure (homeproc/).
    None for a place outside all of them."""
    p = Path(os.path.normpath(os.path.expanduser(str(value))))
    if _inside(p, root / "current"): return final / p.relative_to(root / "current")
    for s in sources:
        if _inside(p, s): return final / "code" / p.relative_to(s)
    for h in homes:
        if _inside(p, h):
            rel = p.relative_to(h).as_posix()
            if any(rel == x or rel.startswith(x + "/") for x in PINNED): return final / "homeproc" / rel
    return None


def ref_map(hsrc, home, source, stage, final):
    """{ref:<name>} in this installation, from the home commit's own `handles: ref:` (praxis.yaml): the public default
    (`root`, else the tree's core/references) and every name the home maps elsewhere, each moved to where it is in
    this installation. Returns (default folder, {name: file}, problems); a place outside the installation is a problem."""
    t = _text(hsrc / "praxis.yaml") if _is_file(hsrc / "praxis.yaml") else None
    try: s = _parse_yaml()(t) if t is not None else {}
    except Exception as e: raise InstallError(f"not installable: the home commit's praxis.yaml does not parse: {e}")
    node = ((s.get("handles") or {}) if isinstance(s, dict) else {}).get("ref") or {}
    node = node if isinstance(node, dict) else {"root": node}
    root = final.parent.parent
    homes = [home, _real(home)] + ([Path(os.path.expanduser(str(s["home"])))] if isinstance(s, dict) and s.get("home") else [])
    sources = [source, _real(source)]
    default, problems, named = final / "code/core/references", [], {}
    if node.get("root"):
        default = _into(node["root"], final, root, sources, homes)
        if default is None: problems.append(f"praxis.yaml handles.ref.root names {node['root']}, outside this installation")
        elif not _is_dir(stage / default.relative_to(final)): problems.append(f"praxis.yaml handles.ref.root is {default}, not a folder in this installation")
    for n, v in sorted(node.items()):
        if n == "root" or v is None: continue
        dest = _into(v, final, root, sources, homes)
        if dest is None: problems.append(f"{{ref:{n}}} is {v} in praxis.yaml, outside this installation"); continue
        if not _is_file(stage / dest.relative_to(final)): problems.append(f"{{ref:{n}}} is {dest}, which the installation does not have")
        named[str(n)] = dest
    return default, named, problems


def refs_used(*folders):
    """The reference names a skill's text uses (every .md of its folders)."""
    out = set()
    for d in folders:
        if d is not None and _is_dir(d):
            for rel, e in _walk(_real(d)).items():
                if e[0] == "file" and rel.endswith(".md"): out |= set(REF.findall(_text(Path(d) / rel, errors="replace")))
    return out


def refs(used, rmap, stage, final):
    """The line that pins `{ref:<name>}` for a skill to this installation (the public default, and each name it uses
    that the home maps elsewhere), and the problems: a name it uses that the installation does not have."""
    if not used or rmap[0] is None: return "", []
    default, named, _ = rmap; problems = []
    for n in sorted(used - set(named)):
        if not _is_file(stage / default.relative_to(final) / f"{n}.md"): problems.append(f"{{ref:{n}}} is {default}/{n}.md, which the installation does not have")
    line = f" In this installation `{{ref:<name>}}` is `{default}/<name>.md`"
    own = [f"`{{ref:{n}}}` is `{named[n]}`" for n in sorted(used & set(named))]
    return line + (", except: " + "; ".join(own) if own else "") + ".", problems


def current_line(final):
    """The line that holds a run to the installation it loaded: the home's settings name `<root>/current/...`, which
    an install may move; this run reads the same paths in its own installation."""
    return (f" Where this home's settings (`praxis.yaml`, `tools.yaml`) or its text name a path under "
            f"`{final.parent.parent}/current/`, this run uses the same path in `{final}`: the installation is resolved "
            f"once, when the skill is loaded.")


def pins(hsrc, n, final):
    """The line that pins a skill's data and the home's tools to this installation."""
    out = ""
    if _is_dir(hsrc / "skills" / n / "data"): out += f" Its data, `{{skill:data}}`, is `{final}/homeproc/skills/{n}/data` in this installation."
    if _is_dir(hsrc / "tools"): out += f" The home's tools are in `{final}/homeproc/tools`."
    return out


def build(home, source, commit, home_commit, stage, final, req):
    """Build and validate an installation in `stage` (a folder this run created) that will live at `final`, from the
    code commit and the home commit. `req`: the required private files, from the home commit's own settings (read
    from the commit, once, by install). Raises InstallError before anything outside `stage` changes. Returns the
    manifest, the exact bytes written as its MANIFEST.json and the folders the build made."""
    code = stage / "code"; code.mkdir(); export(source, commit, code)
    hsrc = stage / "homeproc"; hsrc.mkdir(); export(home, home_commit, hsrc, PINNED); stop_at("exported")
    problems, notes = [], []
    if not _is_file(code / "adapters/install.py"):
        notes.append(f"commit {commit[:12]} has no installer of its own: run px install and px rollback from the source checkout, and not px sync from it")
    try: plan = sp.plan(hsrc, code)
    except (plainfile.Error, OSError, ValueError) as e: raise InstallError(f"not installable: the skill map cannot be read: {e}")
    problems += [f"skill map: {x}" for x in plan["fatal"]]
    problems += check_required(hsrc, req)
    for skill in req:
        if not _is_dir(hsrc / "skills" / skill): problems.append(f"install: required: names {skill}, which has no folder in the home's skills/")
    for label, where in (("code", code), ("home", hsrc)):   # the contract checks, as px check runs them
        r = subprocess.run([sys.executable, "-I", "-B", str(code / "core/tools/check.py"), str(where)], capture_output=True, text=True,
                           env={k: v for k, v in os.environ.items() if k != "PYTHONOPTIMIZE"})
        if r.returncode: problems.append(f"contract check of the {label} commit: " + ((r.stdout + r.stderr).strip().splitlines() or ["failed"])[-1])
        elif r.stdout.split("\n")[-2:] != ["checked; files with problems: 0", ""] or r.stderr.strip():   # its answer, whole
            problems.append(f"contract check of the {label} commit: answered without its last line (cut short or warned?)")
    if problems: raise InstallError("not installable:\n  " + "\n  ".join(problems))
    py = _parse_yaml(); compositions = {}; final_skills = final / "skills"; skills = stage / "skills"; skills.mkdir()
    extra = f"Installation `{final.name}`, core `{commit[:12]}`, home `{home_commit[:12]}`."
    def overlay_of(n):
        o = hsrc / "skills" / n
        return o if _is_dir(o) and not _is_file(o / "SKILL.md") else None
    # {ref:<name>} as the home commit maps it, checked: every name a skill or loader uses is a file in the installation.
    rmap = ref_map(hsrc, home, source, stage, final); problems = list(rmap[2]); ref_lines = {}
    for n, src in [*plan["skills"].items(), *plan["door_src"].items(), *((n, s[2]) for n, s in plan["stubs"].items() if len(s) > 2)]:
        ref_lines[n], bad = refs(refs_used(src, overlay_of(n)), rmap, stage, final)
        problems += [f"skills/{n}: {x}" for x in bad]
    if problems: raise InstallError("not installable:\n  " + "\n  ".join(sorted(set(problems))))
    try:
        for n, src in sorted(plan["skills"].items()):   # a private skill is its own overlay: every file but its data
            ov = src if src.is_relative_to(hsrc) else overlay_of(n)
            compositions[n] = compose(n, src, skills / n, ov, pinned=final_skills / n,
                                      header_extra=extra + ref_lines[n] + pins(hsrc, n, final) + current_line(final), parse_yaml=py)
        for n in sorted(plan["doors"]):
            public = plan["public_of"][n]; src = plan["door_src"][n]
            note = (f"In this home the public `{public}` skill is called `{n}`, and its private overlay, lessons and records are kept "
                    f"under that name: `{{skill:{n}}}`, `{{memory:skills}}/{n}.md` and `{{state}}/{n}/`.")
            compositions[n] = compose(n, src, skills / n, overlay_of(n), rename=(public, note), pinned=final_skills / n,
                                      header_extra=extra + ref_lines[n] + pins(hsrc, n, final) + current_line(final), parse_yaml=py)
        for n, stub in sorted(plan["stubs"].items()):
            desc, text, srcdir = (*stub, None)[:3]; d = skills / n; d.mkdir()
            if srcdir is not None:   # a loader: its folder, installed, and the stub pointing at the installed LOADER.md
                for r, e in sorted(_walk(srcdir).items()):
                    rel = Path(r)
                    if "__pycache__" in rel.parts or rel.name == ".DS_Store": continue
                    if e[0] in ("link", "other"): raise InstallError(f"{srcdir / rel} is a link; an installation holds files only")
                    if e[0] == "dir": (d / rel).mkdir(parents=True, exist_ok=True)
                    else: (d / rel).parent.mkdir(parents=True, exist_ok=True); _copy(srcdir / rel, d / rel)
                text = text.replace(str(srcdir / "LOADER.md"), str(final_skills / n / "LOADER.md"))
            (d / "SKILL.md").write_text(sp.stub_body(n, desc) + f"{GEN}\n\n{text} ({extra}{ref_lines.get(n, '')}{current_line(final) if srcdir is not None else ''}"
                                        f" This skill's files are in `{final_skills / n}`.)\n", encoding="utf-8")
            compositions[n] = {"skill": n, "stub": True, "loader": str(srcdir.relative_to(stage)) if srcdir and srcdir.is_relative_to(stage) else str(srcdir) if srcdir else None}
    except ComposeError as e:
        raise InstallError(f"not installable: {e}")
    compositions = json.loads(json.dumps(compositions).replace(str(stage), str(final)))   # name where the sources will be
    stop_at("composed")
    # The whole installation, checked as a doorway reader would see it.
    names = _names_in(skills) or []
    problems = []
    by_front = {}
    for n in names:
        f = skills / n / "SKILL.md"
        if not _is_file(f): problems.append(f"{n}: no SKILL.md"); continue
        front, _ = sp.fm(f); fn = sp.field(front, "name")
        if fn != n: problems.append(f"{n}: frontmatter name is {fn!r}")
        by_front.setdefault(fn, []).append(n)
    for fn, ns in by_front.items():
        if len(ns) > 1: problems.append(f"name {fn} is declared by {ns}: a lookup by name would be ambiguous")
    src_forms = {str(source), str(_real(source)), str(stage)}
    try: src_forms.add("~/" + _real(source).relative_to(Path.home()).as_posix())
    except ValueError: pass
    home_text = {}   # a skill's own words from the home (a private skill, or a public skill's overlay), installed as written
    def from_home(n, form):
        if n not in home_text:
            d = hsrc / "skills" / n
            home_text[n] = "".join(_text(d / r, errors="replace") for r, e in sorted(_walk(d).items()) if e[0] == "file" and r.split("/")[0] != "data") if _is_dir(d) else ""
        return form != str(stage) and re.search(re.escape(form) + r"(?![\w-])", home_text[n])
    for r, e in sorted(_walk(skills).items()):
        p = skills / r
        if e[0] == "file" and p.suffix in (".md", ".py", ".sh", ".json", ".yaml", ".yml", ".txt"):
            t = _text(p, errors="replace"); n = p.relative_to(skills).parts[0]
            for form in src_forms:
                if re.search(re.escape(form) + r"(?![\w-])", t):
                    if from_home(n, form): notes.append(f"{p.relative_to(stage)}: the home's own text for {n} names the source checkout ({form}); that path is read live, not from this installation")
                    else: problems.append(f"{p.relative_to(stage)} names the source checkout or the build folder ({form})")
    if problems: raise InstallError("not installable:\n  " + "\n  ".join(problems))
    try: walked = _walk(stage); files = files_of(stage, walked)        # a link, another object or a failed look in it
    except InstallError as e: raise Kept(f"{e}; nothing was switched, and the build folder {stage} is kept as it is")
    folders = sorted(r for r, e in walked.items() if e[0] == "dir")   # what this build made, listed once
    manifest = {"schema": 2, "id": final.name, "core_commit": commit, "home_commit": home_commit, "source": str(source), "home": str(home),
                "built_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                "installer_sha256": sha("".join(_text(HERE / f) for f in ("install.py", "compose.py", "skill_plan.py")).encode()),
                "notes": notes, "names": names, "files": files, "home_inputs": home_inputs(hsrc, req), "required": req,
                "pinned_home_paths": list(PINNED), "compositions": compositions}
    raw = (json.dumps(manifest, indent=1, sort_keys=True) + "\n").encode("utf-8")
    _write_new(stage / "MANIFEST.json", raw)
    stop_at("manifested")
    return manifest, raw, folders   # the manifest's bytes as this build wrote them, kept from here: never read back as its own


class Kept(InstallError):
    """A refusal that keeps the build folder as it is: something in it is not what this run made there."""


def _write_new(path, data, mode=0o644):
    """`data` as a new file at `path`, created here: never over an entry (a FIFO, a link, a file another run made), never
    followed, never blocking. Kept, naming the build folder, when the name is taken."""
    try: fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, mode)
    except OSError as e: raise Kept(f"{path} cannot be created as a new file ({plainfile._why(e)}); what is there is left as it is, and the build folder {Path(path).parent} is kept")
    try:
        view = memoryview(data)
        while view: view = view[os.write(fd, view):]
    finally: os.close(fd)


def _copy(a, b):
    """The file a, read strictly, written as a new file b (created here; never one that exists), its mode kept."""
    try: k, raw, st = plainfile.read(_real(a), any_links=True)
    except plainfile.Error as e: raise InstallError(str(e))
    if k != "file": raise InstallError(f"{a} is not a plain file")
    fd = os.open(b, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view: view = view[os.write(fd, view):]
        os.fchmod(fd, st.st_mode & 0o777)
    finally: os.close(fd)


def launcher(home, root, write=True):
    """<home>/bin/px as this installer generates it, put in place by plainfile.replace: a temporary of this run's own,
    renamed over the launcher only while it is still the text judged here, its mode kept, then read back; only over a
    launcher this installer generated, or where it is established that there is none (plainfile.read): a look that
    fails stops the write (InstallError). A temporary a stopped run left beside it is kept and named. Returns what was
    found or done, in words."""
    px = home / "bin/px"; want = LAUNCHER.format(root=root)
    try: k, raw, _ = plainfile.read(px)
    except plainfile.Unknown as e:
        if not write: return f"cannot be read ({e})"
        raise InstallError(f"the launcher {px} cannot be read ({e}); left as it is")
    if k not in ("file", "absent"): return f"{px} is not a plain file; left as it is"
    have = raw.decode("utf-8", errors="replace") if raw is not None else None
    if have == want: return "as generated"
    if have is not None and LAUNCHER_MARK not in have.splitlines()[:3]:
        return f"{px} was not generated by px install; left as it is (it should start Python with -I -B)"
    if not write: return f"{'an earlier generated text' if have else 'none'}; the next px install writes it"
    px.parent.mkdir(parents=True, exist_ok=True)
    try: plainfile.replace(px, want.encode("utf-8"), raw, mode=0o755, stop=lambda s: stop_at("launcher-" + s))
    except plainfile.Error as e: raise InstallError(f"the launcher {px}: {e}")
    try: kept = plainfile.leftovers(px); left = f"; kept, left by a stopped run: {', '.join(p.name for p in kept)}" if kept else ""   # shown only
    except plainfile.Unknown as e: left = f"; whether a stopped run left a temporary beside it cannot be told ({e})"
    return ("replaced the earlier generated text" if have else "written") + left


def finish_launcher(home, root):
    """An install's last step inside its switch: the launcher written (or found as generated) and read back, then the
    outcome recorded in log.jsonl; the journal goes only after this."""
    stop_at("launcher")
    done = launcher(home, root)
    stop_at("launcher-read")
    _log(root, event="launcher", path=str(home / "bin/px"), outcome=done)
    return done


def _manifest(inst):
    """The manifest of an installation, read strictly (plainfile): an InstallError when it cannot be read, is not a
    plain file, does not parse or is not of its form. Never \"no manifest\" for a look that failed."""
    try: k, raw, _ = plainfile.read(Path(inst) / "MANIFEST.json")
    except plainfile.Error as e: raise InstallError(f"the manifest of {inst} cannot be read: {e}")
    if k != "file": raise InstallError(f"{inst} has no manifest ({'none' if k == 'absent' else WHAT.get(k, k)})")
    try: m = json.loads(raw.decode("utf-8"))
    except ValueError as e: raise InstallError(f"the manifest of {inst} does not parse: {e}")
    if not isinstance(m, dict) or not isinstance(m.get("files"), dict) or not isinstance(m.get("names"), list):
        raise InstallError(f"the manifest of {inst} is not of its form")
    return m


WHAT = plainfile.WHAT


def _commits(inst):
    m = _manifest(inst); return (m.get("core_commit"), m.get("home_commit"))


def verify(inst):
    """What differs between an installation and its manifest: [] when every file it lists is present with its
    recorded hash and nothing else is there. The answer rests on a whole inventory (files_of): a manifest or an entry
    that cannot be read raises InstallError, and is never \"nothing differs\"."""
    m = _manifest(inst); now = files_of(inst)
    out = [f"changed: {k}" for k in m["files"] if k in now and now[k] != m["files"][k]]
    out += [f"missing: {k}" for k in m["files"] if k not in now] + [f"not in the manifest: {k}" for k in now if k not in m["files"]]
    return out


def _differences(stage, own):
    """What in a build folder is not what this run wrote there, in verify()'s words (changed, not in the manifest,
    missing), and any folder it did not make or entry that is neither a file nor a folder. `own`: the sha256 of each
    file the run wrote (its manifest's included) and the folders it made, kept in memory from when it wrote them. A
    folder that cannot be listed whole is itself a difference, never \"nothing differs\"."""
    try: now = plainfile.walk(stage)
    except plainfile.Error as e: return [f"the build folder cannot be listed whole: {e}"]
    out = []
    for rel, e in sorted(now.items()):
        if e[0] == "file":
            if rel not in own["files"]: out.append(f"not in the manifest: {rel}")
            elif e[1] != own["files"][rel]: out.append(f"changed: {rel}")
        elif e[0] == "dir":
            if rel not in own["dirs"]: out.append(f"a folder this build did not make: {rel}")
        else: out.append(f"{WHAT.get(e[0], e[0])} this build did not make: {rel}")
    return out + [f"missing: {rel}" for rel in sorted(own["files"]) if now.get(rel, ("",))[0] != "file"]


def _discard(stage, own):
    """Remove this run's build folder only when every entry in it is one this run wrote, with the bytes it wrote
    (_differences finds nothing but what is missing). Nothing is removed wholesale: each file is read again and
    unlinked only while it holds those bytes, each folder removed by rmdir once empty, deepest first, the build folder
    last. Returns [] when it is gone; otherwise what in it is not the run's own, and what is left is kept as it is."""
    bad = [x for x in _differences(stage, own) if not x.startswith("missing: ")]
    if bad: return bad
    try:
        for rel, h in sorted(own["files"].items()):
            k, data, _ = plainfile.read(stage / rel, any_links=True)
            if k == "absent": continue
            if k != "file" or sha(data) != h: return [f"changed: {rel}"]
            os.unlink(stage / rel)
        for rel in sorted(own["dirs"], key=lambda r: (-r.count("/"), r)) + [""]:
            try: os.rmdir(stage / rel if rel else stage)
            except FileNotFoundError: pass
    except plainfile.Error as e: return [str(e)]
    except OSError as e: return [f"{e.filename}: {plainfile._why(e)}"]
    return []


def _flush(root):
    """Every file and folder of a built installation on disk before it is placed (its whole inventory, strictly)."""
    for rel in [*sorted(_walk(root)), ""]:
        p = Path(root) / rel if rel else Path(root)
        try:
            fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)   # never waits on what is not a file or folder
            try:
                s = os.fstat(fd)
                if not (stat.S_ISREG(s.st_mode) or stat.S_ISDIR(s.st_mode)):
                    raise Kept(f"{p} is {WHAT.get(plainfile._kind(s), plainfile._kind(s))}, not what the build wrote; nothing was switched, and the build folder {root} is kept as it is")
                os.fsync(fd)
            finally: os.close(fd)
        except OSError as e: raise Kept(f"{p} cannot be put on disk ({plainfile._why(e)}); nothing was switched, and the build folder {root} is kept as it is")


def _tgt(p):
    """plainfile.target, its failure an InstallError."""
    try: return plainfile.target(p)
    except plainfile.Error as e: raise InstallError(str(e))


def _link(path, target, expect):
    """Point `path` at `target` in one step: a new link under a name no other run holds (a link is created only where
    there is no entry; one a stopped run left is kept), renamed over the old one only while `path` still points where
    it was read to point (`expect`; None: established absent) and the new link still points at `target`."""
    while True:
        tmp = path.parent / f".{path.name}.tmp-{os.getpid()}-{secrets.token_hex(4)}"
        try: tmp.symlink_to(target); break
        except FileExistsError: continue
    now = _target(path)
    if _tgt(tmp) != str(target): raise InstallError(f"the new link {tmp} does not read back as {target}; it is kept")
    if now != expect:
        raise InstallError(f"{path} points to {now}, not to {expect} as it was read to; left as it is; the new link {tmp.name} is kept")
    os.replace(tmp, path)


def _append_fd(p, what):
    """A descriptor for appending to `p` (the log, the install lock): an ordinary file with one link, or created here.
    An existing entry of any other kind (a FIFO, a link, a folder, a device, a file with another link) is refused
    before any open; the open neither blocks nor follows a link; the descriptor opened must be an ordinary file with
    one link that the name still holds, the file looked at. InstallError otherwise, and the entry is left as it is."""
    try: s0 = plainfile._lstat(p)
    except plainfile.Unknown as e: raise InstallError(f"{e}; nothing was changed")
    if s0 is not None and (not stat.S_ISREG(s0.st_mode) or s0.st_nlink != 1):
        raise InstallError(f"{p} is {WHAT.get('links' if stat.S_ISREG(s0.st_mode) else plainfile._kind(s0), 'not a plain file')}, not {what}; it is left as it is, and nothing was changed")
    try: fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, 0o644)
    except OSError as e: raise InstallError(f"{p} cannot be opened as {what} ({plainfile._why(e)}); it is left as it is, and nothing was changed")
    try:
        s1 = os.fstat(fd); s2 = os.lstat(p)
        if not stat.S_ISREG(s1.st_mode) or s1.st_nlink != 1 or (s1.st_dev, s1.st_ino) != (s2.st_dev, s2.st_ino) \
                or (s0 is not None and (s0.st_dev, s0.st_ino) != (s1.st_dev, s1.st_ino)):
            raise InstallError(f"{p} is not the ordinary file it was looked at as {what} (changed while it was opened); it is left as it is, and nothing was changed")
    except OSError as e:
        os.close(fd); raise InstallError(f"{p} cannot be looked at again ({plainfile._why(e)}); nothing was changed")
    except InstallError:
        os.close(fd); raise
    return fd


def _log(root, **kv):
    """One line appended to <root>/log.jsonl, through _append_fd."""
    line = (json.dumps({"time": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), **kv}) + "\n").encode("utf-8")
    fd = _append_fd(root / "log.jsonl", "the log")
    try:
        view = memoryview(line)
        while view: view = view[os.write(fd, view):]
    finally: os.close(fd)


JOURNAL = "switch.json"
# The durable record of the last switch that completed: which request (op, the pair it started from and the pair it
# made) and how (done; or, by a later run, finished or undone). Written before the journal goes, so that a stop at any
# point leaves the journal (the next run finishes it again, which changes nothing) or this record.
DONE = "last-switch.json"
# What a stopped run leaves in the root: its build folder, its link and record temporaries. Kept, never used again.
LEFT = (".staging-", ".current.tmp-", ".previous.tmp-", f".{JOURNAL}.tmp-", f".{JOURNAL}{plainfile.NEW}", f".{DONE}{plainfile.NEW}")


def _journal(root, op, before, after):
    """Record, before anything of the switch is placed, the pair of links a switch starts from and the pair it
    makes, so that a switch stopped at any point can be finished or undone (recover). Written in one step, on disk,
    where it is established that there is none (plainfile.replace, from a temporary of this run's own). Returns the
    bytes written: the journal goes only while it still holds them."""
    data = json.dumps({"op": op, "from": before, "to": after, "time": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}).encode("utf-8")
    try: plainfile.replace(root / JOURNAL, data, None)
    except plainfile.Error as e: raise InstallError(f"the switch cannot be recorded: {e}")
    return data


def interrupted(root):
    """The switch an install or rollback began and did not finish, as its journal records it (with its bytes, under
    \"bytes\"), or None when the journal is established absent. A journal that cannot be looked at or read is an
    interrupted switch, unreadable."""
    f = Path(root) / JOURNAL
    try: k, raw, _ = plainfile.read(f)
    except plainfile.Unknown as e: return {"op": "unknown", "unreadable": True, "why": str(e)}
    if k == "absent": return None
    try: j = json.loads(raw.decode("utf-8")) if k == "file" else None
    except ValueError: j = None
    if not isinstance(j, dict) or not isinstance(j.get("from"), dict) or not isinstance(j.get("to"), dict): return {"op": "unknown", "unreadable": True}
    j["bytes"] = raw.decode("utf-8"); return j


def _record(raw):
    """The record of a switch in `raw` (DONE's bytes), or None when they are not one: a JSON object naming its op."""
    try: m = json.loads(raw.decode("utf-8"))
    except (ValueError, AttributeError): return None
    return m if isinstance(m, dict) and m.get("op") in ("install", "rollback") else None


def last_switch(root):
    """The record of the last completed switch (DONE), or None when it is established absent; InstallError when it
    cannot be read or is not a record of a switch. An install or a rollback reads it before its switch begins: a file
    there that is not such a record is left as it is, and nothing is switched."""
    try: k, raw, _ = plainfile.read(Path(root) / DONE)
    except plainfile.Error as e: raise InstallError(f"the record of the last switch cannot be read: {e}")
    if k == "absent": return None
    m = _record(raw) if k == "file" else None
    if m is None: raise InstallError(f"{Path(root) / DONE} is not a record of a switch; it is left as it is: move it aside")
    return m


def _done(root, j, outcome, who):
    """A switch completed: its record (DONE) written, then its journal removed, only while it still holds the bytes
    this run read or wrote. Raises Switched when either cannot be done: the journal is then kept for the next run."""
    rec = {"op": j["op"], "outcome": outcome, "from": j["from"], "to": j["to"], "by": who,
           "time": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
    try:
        k, raw, _ = plainfile.read(root / DONE)
        if k not in ("file", "absent"): raise plainfile.Refused(f"{root / DONE} is {WHAT.get(k, k)}")
        if k == "file" and _record(raw) is None: raise plainfile.Refused(f"{root / DONE} is not a record of a switch; left as it is")
        plainfile.replace(root / DONE, json.dumps(rec).encode("utf-8"), raw)
        stop_at("marked")
        plainfile.remove(root / JOURNAL, j["bytes"].encode("utf-8"))
    except (plainfile.Error, OSError) as e:
        raise Switched(f"the {j['op']} is {outcome}, and its record cannot be written or its journal removed: {e}. "
                       f"The journal {root / JOURNAL} is kept: the next px install or px rollback records it")
    stop_at("done")


def _kind(p):
    """plainfile.kind, its failure an InstallError: what is there is not known, so nothing is decided from it."""
    try: return plainfile.kind(p)
    except plainfile.Unknown as e: raise InstallError(str(e))


def _target(p):
    """Where the link p points (read strictly, twice, the same); None only when p is established absent."""
    try: return plainfile.target(p)
    except plainfile.NotALink as e: raise InstallError(str(e))
    except plainfile.Error as e: raise InstallError(str(e))


def _pair(root):
    return {k: _target(root / k) for k in ("current", "previous")}


def _states(j):
    """The pairs of links (current, previous) that the switch this journal records, and its own interrupted recovery,
    can leave: the pair it starts from, the pair after its first link change, and the pair it makes. An install moves
    `previous` first and then `current`; a rollback moves `current` first and then `previous`; a recovery that finishes
    or undoes either passes through the same pairs. None when the journal is not of that form."""
    f, t = j.get("from"), j.get("to")
    if j.get("op") not in ("install", "rollback") or not all(isinstance(x, dict) for x in (f, t)): return None
    if not all(x.get(k) is None or isinstance(x.get(k), str) for x in (f, t) for k in ("current", "previous")): return None
    first = (f.get("current"), t.get("previous")) if j["op"] == "install" else (t.get("current"), f.get("previous"))
    return {(f.get("current"), f.get("previous")), first, (t.get("current"), t.get("previous"))}


def recover(home, user_home, root, sources, who, forward=None):
    """Finish or undo a switch that was stopped, then record which (DONE) before its journal goes. Replacing
    `current` is the one step that switches, so it decides: when `current` already names the switch's new
    installation, the switch is finished (previous, then the doorways, and for an install the launcher); when it does
    not, the links are put back as they were before it began (previous; current was never changed), the installation
    an undone install had placed is moved out of installs/ (kept as .staging-<id>.undone, never used again), and the
    doorways follow `current`. One case is finished although `current` was not moved: an install asked for again (`forward`:
    the two commits asked for) whose journal names an installation of those two commits that is placed and whole, so
    that the retry does not build a second installation of them. Returns (outcome, op): "finished" or "undone", and
    the operation that was interrupted; None when no switch was (its journal established absent)."""
    j = interrupted(root)
    if j is None: return None
    if j.get("unreadable"): raise InstallError(f"an interrupted switch is recorded in {root / JOURNAL}, which cannot be read{' (' + j['why'] + ')' if j.get('why') else ''}; compare current and previous with log.jsonl and move the file aside")
    # Before anything is changed: both links must hold a pair that this switch, or its own interrupted recovery,
    # can leave. Any other value was put there by something else (a later switch, a person); it is left as it is,
    # with the journal.
    states, pair = _states(j), _pair(root)
    if states is None: raise InstallError(f"an interrupted switch is recorded in {root / JOURNAL}, which is not of its form; compare current and previous with log.jsonl and move the file aside")
    if (pair["current"], pair["previous"]) not in states:
        raise InstallError(f"an interrupted {j['op']} is recorded in {root / JOURNAL} (from current {j['from'].get('current') or 'none'}, previous "
                           f"{j['from'].get('previous') or 'none'}; to current {j['to'].get('current') or 'none'}, previous {j['to'].get('previous') or 'none'}), "
                           f"and current is {pair['current'] or 'none'}, previous {pair['previous'] or 'none'}: a pair that switch neither starts from, "
                           f"passes through nor makes. Both links and the journal are left as they are; compare them with log.jsonl and "
                           f"last-switch.json, then move the journal aside")
    now = pair["current"]
    outcome = "finished" if now == j["to"]["current"] else "undone"
    if outcome == "undone" and forward and j["op"] == "install" and j["to"]["current"] and _kind(root / j["to"]["current"]) == "dir":
        if _commits(root / j["to"]["current"]) == tuple(forward) and not verify(root / j["to"]["current"]): outcome = "finished"
    want = j["to"] if outcome == "finished" else j["from"]; px = ""
    try:
        for k in ("previous", "current"):
            now = _target(root / k)
            if want[k] and now != want[k]: _link(root / k, want[k], now)
        if not want["previous"] and _target(root / "previous") is not None:   # there was none before
            plainfile.remove(root / "previous", _target(root / "previous"))
        new = j["to"]["current"] if j["op"] == "install" else None
        if outcome == "undone" and new and new not in (want["current"], want["previous"]) and _kind(root / new) == "dir":
            aside = root / f".staging-{Path(new).name}.undone"   # placed by the stopped run, never current: kept, named, never used
            plainfile.rename_new(root / new, aside); px = f"; the installation it had placed is kept as {aside.name}"
        changes = reconcile(home, user_home, root, _names(root), sources, prune=True) if _target(root / "current") is not None else []
        if outcome == "finished" and j["op"] == "install": px = f"; launcher {home / 'bin/px'}: {finish_launcher(home, root)}"
        _log(root, event="recovered", op=j["op"], outcome=outcome, by=who, switch={k: v for k, v in j.items() if k != "bytes"}, now=_pair(root))
        _done(root, j, outcome, who)
    except (InstallError, plainfile.Error, OSError) as e:
        try: p = _pair(root)
        except InstallError: p = {"current": "not readable", "previous": "not readable"}
        raise Switched(f"an interrupted {j['op']} is being {outcome} (current {p['current'] or 'none'}, previous {p['previous'] or 'none'}) "
                       f"and is not done: {e}. Its journal {root / JOURNAL} is kept: the next px install or px rollback goes on with it")
    p = _pair(root)
    print(f"an interrupted {j['op']} was {outcome}: current {Path(p['current']).name if p['current'] else 'none'}, "
          f"previous {Path(p['previous']).name if p['previous'] else 'none'}; doorway changes: {len(changes)}{px}")
    return outcome, j["op"]


def doorway_folders(home, user_home):
    return [home / d for d in DOORS] + [user_home / d for d in DOORS]


def _ours(p, root, home, sources):
    """An entry of a doorway folder that Praxis made: a link to a place inside the installation root, the home or the
    source checkout (by path containment; a relative link is read from its folder), or a generated skill folder.
    Every look is strict: one that fails raises InstallError, never \"not ours\"."""
    k = _kind(p)
    if k == "link":
        t = os.path.join(p.parent, _tgt(p))
        return any(_inside(t, x) for x in (root, home, *sources))
    f = p / "SKILL.md"
    return k == "dir" and _is_file(f) and "<!-- generated by praxis adapters/" in _text(f, errors="replace")


def doorway_conflicts(home, user_home, root, names, sources):
    """Names the doorways must carry that a foreign entry already holds: an error before any change."""
    out = []
    for d in doorway_folders(home, user_home):
        for n in names:
            p = d / n
            if _kind(p) != "absent" and not _ours(p, root, home, sources) and n not in KEEP:
                out.append(f"{p} is not Praxis's and holds a name the installation needs")
    return out


def doorway_differences(home, user_home, root, names, sources):
    """What in the doorway folders differs from `<name> -> <root>/current/skills/<name>` for each installed name;
    every look strict (a failed one raises InstallError)."""
    out = []
    for d in doorway_folders(home, user_home):
        for n in names:
            p = d / n; want = str(root / "current/skills" / n)
            if n in KEEP and not _ours(p, root, home, sources): continue
            k = _kind(p)
            if k == "absent": out.append(f"doorway missing: {p}")
            elif k != "link": out.append(f"doorway is a folder, not the link into the installation: {p}")
            elif _tgt(p) != want: out.append(f"doorway points elsewhere: {p} -> {_tgt(p)}")
        if _is_dir(d):
            for name in _names_in(d) or []:
                p = d / name
                if not name.startswith(".") and name not in KEEP and name not in names and _ours(p, root, home, sources):
                    out.append(f"doorway for a name the installation does not have: {p}")
    return out


def reconcile(home, user_home, root, names, sources, *, prune):
    """Make each doorway folder hold `<name> -> <root>/current/skills/<name>` for every name; with prune, remove the
    entries Praxis generated that are no longer wanted. Foreign entries are never touched. Each entry is replaced in
    one step (publish.py: a link prepared in a staging folder of this run's own, then one rename over the entry looked
    at, or one exchange where it is a generated folder), so a stop at any point leaves every name holding its old entry
    or the new link; a stale entry goes by one unlink, or one rename into staging. Every look is strict, and what a
    stopped run left in staging is kept and never used again."""
    changes = []
    try:
        for d in doorway_folders(home, user_home):
            d.mkdir(parents=True, exist_ok=True); stage = publish.staging(d)
            for n in names:
                p = d / n; want = root / "current/skills" / n; k = _kind(p)
                if k == "link" and _tgt(p) == str(want): continue
                if k != "absent" and not _ours(p, root, home, sources): continue
                publish.put(publish.link(stage / n, want), p, was=(k, _tgt(p) if k == "link" else None))
                changes.append(f"link {p}")
            if prune:
                for name in _names_in(d) or []:
                    p = d / name
                    if name.startswith(".") or name in KEEP or name in names: continue
                    if _ours(p, root, home, sources):
                        k = _kind(p); publish.retire(p, was=(k, _tgt(p) if k == "link" else None)); changes.append(f"remove {p}")
            publish.done(d)
    except plainfile.Error as e: raise InstallError(str(e))
    return changes


class _OneAtATime:
    """One install or rollback at a time: an advisory file lock that orders installers, released however the holder
    ends. It is no barrier to anything else. The lock file is opened through _append_fd (an ordinary file with one
    link, or created here; anything else refused before any open; the open never blocks or follows), and is never
    replaced or removed: a held lock stays with its file."""
    def __init__(self, root):
        self.f = os.fdopen(_append_fd(root / "install.lock", "the install lock"), "a")
    def __enter__(self):
        try: fcntl.flock(self.f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError: self.f.close(); raise InstallError("another install or rollback is running")
        return self
    def __exit__(self, *exc): self.f.close()


def _names(root):
    """The skill names of the current installation, from its manifest read strictly; [] only when `current` is
    established absent."""
    t = _target(root / "current")
    return _manifest(root / t)["names"] if t is not None else []


def _who(by):
    by = (by or "").strip()
    if not by: raise InstallError("say who installs: --by <name> (it is recorded with the installation)")
    return f"{by} (as {os.environ.get('USER', '?')})"


def _uncommitted(home, home_commit, paths):
    """Home files under `paths` whose working copy differs from home_commit (changed, added, removed or untracked):
    shown and recorded only, never deciding anything."""
    out = set(x for x in git_lines(home, "diff", "--name-only", home_commit, "--", *paths) if x)
    out |= set(x for x in git_lines(home, "ls-files", "--others", "--exclude-standard", "--", *paths) if x)
    return sorted(out)


def install(home, user_home, ref=None, check_only=False, *, home_ref=None, by=None):
    who = (by or "check") if check_only else _who(by)
    if not (home / ".git").exists(): raise InstallError(f"the home {home} is not a git checkout: an installation names the home commit it was built from")
    home_commit = rev(home, home_ref or "HEAD")
    root, source, req, branch = settings(home, home_commit, blob(home, home_commit, "praxis.yaml") or b"")
    source = source or HERE.parent
    if not (source / ".git").exists(): raise InstallError(f"the source {source} is not a git checkout")
    commit = rev(source, ref or branch)
    if not is_ancestor(source, commit, branch):
        raise InstallError(f"commit {commit[:12]} is not on {branch} of {source}: a change reaches an installation through a pull request merged into {branch}")
    root.mkdir(parents=True, exist_ok=True); (root / "installs").mkdir(exist_ok=True)
    with _OneAtATime(root):
        return _install(home, user_home, root, source, req, commit, home_commit, branch, check_only, who)


def _install(home, user_home, root, source, req, commit, home_commit, branch, check_only, who):
    sources = [source, _real(source)]
    if check_only and interrupted(root): print(f"note: an interrupted switch is recorded in {root / JOURNAL}; the next px install or px rollback finishes or undoes it")
    elif not check_only:
        # A switch stopped earlier is finished or undone first (finished, when it is this same request and its
        # installation is placed and whole). Then the request is recognised: when the current installation is of the
        # two commits asked for, the install was done (perhaps by a run whose answer was lost) and nothing more is.
        recover(home, user_home, root, sources, who, forward=(commit, home_commit))
        t = _target(root / "current")
        if t is not None and _commits(root / t) == (commit, home_commit) and not verify(root / t) \
                and not doorway_differences(home, user_home, root, _names(root), sources):
            print(f"installed {Path(t).name}: core {commit[:12]} and home {home_commit[:12]} is the current installation, the one asked for; "
                  f"nothing more to install (previous: {Path(_target(root / 'previous') or 'none').name})")
            return 0
    if not check_only: last_switch(root)                              # a record that is not one stops the install here
    left = [n for n in (_names_in(root) or []) if n.startswith(LEFT)]
    if left: print(f"kept, left by a stopped run (never used again; move them aside when no longer needed): {', '.join(left)}")
    cur = root / "current"; before = _pair(root); prev_target = before["current"]   # looked at before anything is placed
    iid = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + commit[:12]
    n = 1
    while True:   # a name no installation and no build has: the build folder is created here, by this run, or not at all
        x = iid + (f"-{n}" if n > 1 else ""); stage = root / f".staging-{x}"
        if _kind(root / "installs" / x) == "absent" and _kind(stage) == "absent":
            try: os.mkdir(stage); break
            except FileExistsError: pass
        n += 1
    iid = x; final = root / "installs" / iid
    try:
        m, raw, folders = build(home, source, commit, home_commit, stage, final, req)
    except Kept: raise                                                # something in it is not this run's: kept, named
    except FileExistsError as e:                                      # a name the build creates new was already taken
        raise Kept(f"{e.filename} was there before this build created it: nothing was switched, and the build folder {stage} is kept as it is") from e
    except BaseException:
        shutil.rmtree(stage)                                          # the build's own refusal, before it has a manifest
        raise
    # What this run wrote in its build folder, kept in memory from when it wrote it: the sha256 of each file (its
    # manifest's, as last written, included) and the folders it made. The folder is removed only while it holds
    # nothing else (_discard); never read back from the folder as the run's own.
    own = {"files": {**m["files"], "MANIFEST.json": sha(raw)}, "dirs": set(folders)}
    try:
        since = _manifest(root / prev_target).get("core_commit") if prev_target else None
        m["pull_requests"] = pull_requests(source, commit, since, branch); m["installed_by"] = who
        m["machine_settings"] = machine_settings(home)      # read live, not installed: recorded to show a later change
        # Completed only over the bytes the build wrote (raw, kept since): a manifest that no longer holds them is not
        # this build's, and nothing is switched.
        done = (json.dumps(m, indent=1, sort_keys=True) + "\n").encode("utf-8")
        try: plainfile.replace(stage / "MANIFEST.json", done, raw)
        except plainfile.Error as e: raise Kept(f"the manifest of the build cannot be completed over the bytes the build wrote: {e}; nothing was switched, and the build folder {stage} is kept as it is")
        own["files"]["MANIFEST.json"] = sha(done)
        bad = _differences(stage, own)                                # against what this run wrote, not what is there
        if any(not x.startswith("missing: ") for x in bad):
            raise Kept(f"the build folder {stage} holds what this build did not write, or not as it wrote it ({'; '.join(bad[:5])}); nothing was switched, and it is kept as it is")
        if bad: raise InstallError("the built installation does not match its manifest:\n  " + "\n  ".join(bad[:20]))
        conflicts = doorway_conflicts(home, user_home, root, m["names"], sources)
        if conflicts: raise InstallError("doorways:\n  " + "\n  ".join(conflicts))
    except Kept: raise                                                # something in it is not this run's: kept, named
    except BaseException as e:
        left = _discard(stage, own)                                   # only what this run wrote, as it wrote it
        if left:
            why = f"the build folder {stage} is kept as it is: it holds what this run cannot show to be its own ({'; '.join(left[:5])})"
            if isinstance(e, Exception): raise Kept(f"{e}; {why}") from e
            print(why, file=sys.stderr)
        raise
    left_out = _uncommitted(home, home_commit, PINNED)
    if check_only:
        left = _discard(stage, own)
        if left: raise Kept(f"core {commit[:12]} and home {home_commit[:12]} built and validated, and then the build folder {stage} held what this run "
                            f"cannot show to be its own ({'; '.join(left[:5])}): it is kept as it is; nothing was switched")
        print(f"install --check: core {commit[:12]} and home {home_commit[:12]} build and validate: {len(m['names'])} skills, {len(m['files'])} files; nothing switched")
        if left_out: print(f"  the home's working copy differs from home {home_commit[:12]} in ({len(left_out)}): " + ", ".join(left_out[:12]) + "; those changes are not installed")
        return 0
    # The installation being replaced, compared with its manifest: an edit made in it is named and recorded. A
    # comparison that cannot be made whole stops the install before anything is placed.
    if prev_target:
        drift = verify(root / prev_target) + doorway_differences(home, user_home, root, _names(root), sources)
        if drift:
            print(f"the current installation {Path(prev_target).name} DIFFERS from its manifest ({len(drift)}): " + "; ".join(drift[:8]))
            _log(root, event="difference", installation=Path(prev_target).name, found_by="install", differences=drift[:200])
    _flush(stage)
    to = {"current": f"installs/{iid}", "previous": prev_target or before["previous"]}
    journal = _journal(root, "install", before, to); stop_at("journal")      # placing the installation is inside the switch
    try: plainfile.rename_new(stage, final)
    except OSError as e:
        raise InstallError(f"the built installation cannot be placed at {final} ({plainfile._why(e)}); the build folder {stage} and the journal "
                           f"{root / JOURNAL} are kept: the next px install or px rollback undoes the switch")
    stop_at("placed")
    added = reconcile(home, user_home, root, m["names"], sources, prune=False) if prev_target else []   # new names first; they resolve at the switch
    if prev_target: _link(root / "previous", prev_target, before["previous"])
    stop_at("previous")
    _link(cur, f"installs/{iid}", prev_target); stop_at("switched")
    pr = (m["pull_requests"].get("brought_in_by") or {}).get("pull_request")
    try:   # from here the install is switched: what fails is reported as such, and the journal stays for the next run
        _log(root, event="switch", to=iid, commit=commit, home_commit=home_commit, pull_request=pr, by=who, previous=prev_target,
             not_installed_uncommitted=left_out[:200])
        changes = reconcile(home, user_home, root, m["names"], sources, prune=True); stop_at("doorways")
        px_done = finish_launcher(home, root)
        _done(root, {"op": "install", "from": before, "to": to, "bytes": journal.decode("utf-8")}, "done", who)
    except (InstallError, plainfile.Error, OSError) as e:
        raise Switched(f"switched to {iid} (previous: {Path(prev_target).name if prev_target else 'none'}), and the switch is not finished: {e}. "
                       f"Its journal {root / JOURNAL} is kept: the next px install or px rollback finishes it first, and previous stays as it is")
    print(f"installed {iid}: core {commit[:12]} ({'pull request #' + str(pr) if pr else 'no pull request number in its subject'}), "
          f"home {home_commit[:12]}, by {who}; {len(m['names'])} skills, {len(m['files'])} files; "
          f"previous: {Path(prev_target).name if prev_target else 'none'}; doorway changes: {len(added) + len(changes)}")
    print(f"  launcher {home / 'bin/px'}: {px_done}")
    if left_out: print(f"  the home's working copy differs from home {home_commit[:12]} in ({len(left_out)}): " + ", ".join(left_out[:12]) + (" ..." if len(left_out) > 12 else "") + "; those changes are not installed")
    for x in m.get("notes", []): print(f"  note: {x}")
    for comp in m["compositions"].values():
        for w in comp.get("warnings", []): print(f"  {comp['skill']}: {w}")
    return 0


def rollback(home, user_home, *, by=None):
    root, source, _, _ = settings(home); source = source or HERE.parent; who = _who(by)
    if _kind(root) != "dir": raise InstallError(f"there is no installation under {root} to return from")
    with _OneAtATime(root):
        return _rollback(home, user_home, root, source, who)


def _rollback(home, user_home, root, source, who):
    """Return to the previous installation in one step. A rollback stopped earlier is finished, and is the rollback
    asked for (it is not taken back by a second step). One that completed is complete: asked again, `px rollback` is
    one step back again, as documented; the record of the last switch (DONE, shown by status) tells which was done."""
    cur, prev = root / "current", root / "previous"; sources = [source, _real(source)]
    if recover(home, user_home, root, sources, who) == ("finished", "rollback"):
        return 0                                                      # the rollback that was stopped is the one asked for
    last_switch(root)                                                 # a record that is not one stops the rollback here
    pair = _pair(root)
    was, back = pair["current"], pair["previous"]
    if not back or _kind(root / back) != "dir": raise InstallError("there is no previous installation to return to")
    if not was: raise InstallError(f"there is no current installation under {root}")
    bad = verify(root / back)
    if bad: raise InstallError("the previous installation is not whole:\n  " + "\n  ".join(bad[:20]))
    journal = _journal(root, "rollback", {"current": was, "previous": back}, {"current": back, "previous": was}); stop_at("rollback-journal")
    _link(cur, back, was); stop_at("rollback-current")
    try:   # from here the rollback is switched
        _link(prev, was, back)
        _log(root, event="rollback", to=Path(back).name, previous=was, by=who)
        changes = reconcile(home, user_home, root, _names(root), sources, prune=True)
        _done(root, {"op": "rollback", "from": {"current": was, "previous": back}, "to": {"current": back, "previous": was},
                     "bytes": journal.decode("utf-8")}, "done", who)
    except (InstallError, plainfile.Error, OSError) as e:
        raise Switched(f"switched back to {Path(back).name}, and the rollback is not finished: {e}. "
                       f"Its journal {root / JOURNAL} is kept: the next px install or px rollback finishes it first")
    print(f"rolled back to {Path(back).name}; {Path(was).name} is now the previous installation; by {who}; doorway changes: {len(changes)}"); return 0


def status(home, user_home=None):
    user_home = user_home or Path.home()
    try: root, source, req, _ = settings(home)
    except InstallError as e: print(f"installation: none ({e})"); return 0
    cur = root / "current"
    j = interrupted(root)
    if j is not None:
        p = _pair(root)
        print(f"interrupted: a {j.get('op', 'switch')} was stopped between its link changes ({root / JOURNAL}); current "
              f"{Path(p['current']).name if p['current'] else 'none'}, previous {Path(p['previous']).name if p['previous'] else 'none'}; "
              "the next px install or px rollback finishes it or puts it back")
    try:
        last = last_switch(root)
        if last: print(f"last switch: {last.get('op')} {last.get('outcome')} {last.get('time')} by {last.get('by')}, to current "
                       f"{Path((last.get('to') or {}).get('current') or 'none').name}, previous {Path((last.get('to') or {}).get('previous') or 'none').name}")
    except InstallError as e: print(f"last switch: not readable ({e})")
    if not cur.is_symlink(): print(f"installation: none yet under {root}; the doorways point at the source tree"); return 0
    inst = root / os.readlink(cur); m = json.loads((inst / "MANIFEST.json").read_text())
    since = dt.datetime.fromtimestamp(cur.lstat().st_mtime, dt.timezone.utc).isoformat(timespec="seconds")
    prev = root / "previous"; prs = m.get("pull_requests") or {}; b = prs.get("brought_in_by") or {}; branch = prs.get("branch") or "main"
    print(f"installation: {m['id']} current since {since}, installed by {m.get('installed_by', 'not recorded')}; "
          f"previous: {Path(os.readlink(prev)).name if prev.is_symlink() else 'none'}")
    print(f"  core {m['core_commit'][:12]} on {branch}"
          + (f", brought in by {b['commit'][:12]} (pull request #{b['pull_request']})" if b.get("pull_request") else
             f", brought in by {b['commit'][:12]} (no pull request number)" if b.get("commit") else "")
          + f"; home {(m.get('home_commit') or 'not recorded')[:12]}")
    src = Path(m["source"]); sources = [src, src.resolve()]
    try: bad = verify(inst) + doorway_differences(home, user_home, root, m["names"], sources)
    except InstallError as e: bad = [f"cannot be compared whole ({e})"]
    if bad:
        print(f"  installation DIFFERS from its manifest ({len(bad)}): " + "; ".join(bad[:8]) + (" ..." if len(bad) > 8 else ""))
        try: _log(root, event="difference", installation=m["id"], found_by="status", differences=bad[:200])
        except (OSError, InstallError): pass
    else: print(f"  installation: all {len(m['files'])} files and every doorway as installed")
    print(f"  launcher {home / 'bin/px'}: {launcher(home, root, write=False)}")
    try:
        head = rev(src, branch); dirty = bool(git(src, "status", "--porcelain"))
        if head == m["core_commit"]: s = f"{branch} is at the installed commit"
        else:
            ahead = git_count(src, f"{m['core_commit']}..{head}")
            s = (f"{branch} {head[:12]} is {ahead} commit(s) past the installed one" if is_ancestor(src, m["core_commit"], head)
                 else f"{branch} {head[:12]} does not contain the installed commit")
        print(f"  code tree {src}: {s}{'; uncommitted changes in the checkout' if dirty else ''}")
    except InstallError as e: print(f"  code tree {src}: not readable ({e})")
    hc = m.get("home_commit")
    if hc and (home / ".git").exists():
        try:
            head = rev(home, "HEAD")
            if head == hc: h = "is the installed commit"
            elif is_ancestor(home, hc, head): h = f"{head[:12]} is {git_count(home, f'{hc}..{head}')} commit(s) past the installed one"
            else: h = f"{head[:12]} does not contain the installed commit {hc[:12]}"
            pinned = _uncommitted(home, hc, PINNED); live = _uncommitted(home, hc, LIVE_PROCEDURE)
            print(f"  home: HEAD {h}")
            print("  home procedure served from the installation: " +
                  ("unchanged since the installed commit" if not pinned else f"{len(pinned)} changed, not live until installed: " + ", ".join(pinned[:12]) + (" ..." if len(pinned) > 12 else "")))
            print("  home procedure still read live (" + ", ".join(LIVE_PROCEDURE) + "): " +
                  ("unchanged since the installed commit" if not live else f"{len(live)} changed: " + ", ".join(live[:12]) + (" ..." if len(live) > 12 else "")))
            if "machine_settings" in m:
                moved = [n for n, h in machine_settings(home).items() if h != m["machine_settings"].get(n)]
                print("  this machine's settings, read live (" + ", ".join(MACHINE) + "): " +
                      ("unchanged since the install" if not moved else "changed since the install: " + ", ".join(moved)))
        except InstallError as e: print(f"  home: not readable ({e})")
    return 0


ROLLBACK_HELP = ("Switch back to the previous installation in one step, and point the doorways at it. A rollback is one step back "
                 "each time it is asked, so it is not safe to repeat blindly: after a rollback whose answer was lost, asking "
                 "again steps back again and can make active the installation just left. First read current, previous and the "
                 "last switch with px status, and stop if that read is incomplete.")


def cli(argv, home, legacy):
    """px's entry for install, rollback, status and sync. Returns None when px should go on as before."""
    home = Path(os.environ.get("PRAXIS_HOME", home)).expanduser(); home = home.parent if home.suffix in (".yaml", ".yml") else home
    user_home = Path.home(); cmd = argv[0]
    try:
        if cmd == "install":
            ap = argparse.ArgumentParser(prog="px install"); ap.add_argument("commit", nargs="?"); ap.add_argument("--check", action="store_true")
            ap.add_argument("--home", dest="home_ref"); ap.add_argument("--by")
            a = ap.parse_args(argv[1:]); return install(home, user_home, a.commit, a.check, home_ref=a.home_ref, by=a.by)
        if cmd == "rollback":
            ap = argparse.ArgumentParser(prog="px rollback", description=ROLLBACK_HELP); ap.add_argument("--by"); a = ap.parse_args(argv[1:])
            return rollback(home, user_home, by=a.by)
        if cmd == "status": legacy["status"](); return status(home, user_home)
        if cmd == "sync":
            try: inst = sp.installed(home)
            except (plainfile.Error, ValueError) as e: raise InstallError(f"whether this home runs from an installation cannot be told ({e}); nothing was synced")
            if inst is None: return None                              # no installation: px sync as before
            rc = legacy["sync"](); root, source, _, _ = settings(home); source = source or HERE.parent
            ch = reconcile(home, user_home, root, _names(root), [source, _real(source)], prune=True)
            print(f"skill doorways: from installation {Path(_target(root / 'current')).name}; changes: {len(ch)}"); return rc
    except InstallError as e:
        print(f"px {cmd}: {e}\nnothing was switched." if cmd in ("install", "rollback") and not isinstance(e, Switched) else f"px {cmd}: {e}"); return 1
    return None


if __name__ == "__main__":
    sys.exit(cli(sys.argv[1:] or ["status"], Path.home() / "Praxis", {"status": lambda: 0, "sync": lambda: 0}) or 0)
