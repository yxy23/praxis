"""A bounded read-fault sweep, stop sweep, foreign-state sweep, build-folder sweep and special-object sweep of px
install, px rollback and px sync, kept with the code so that the property stays checked (the full sweeps, every call faulted in every way, are kept with the change's evidence).

A made-up world in a temporary folder: a source repository built from this tree's adapters, core/tools and the Hermes
builder with two made-up skills, a home repository, an installation root with two installations, the user-level
doorway folders. Each command runs as px runs it (`python3 -I -B adapters/praxis_cli.py CMD`), every Python process
it starts instrumented the same way (a wrapper set as sys.executable), and:

- faults: the first call of every call site (lstat, stat, listdir, scandir, readlink, a file opened for reading, a
  program's answer; a site is the deciding line, with the line of the shared helper it calls) is made to fail (EIO;
  a program: exit 1 and nothing), and, where an answer can be cut rather than missing (a listing, a link, a
  program's output), to answer nothing or half. A run that then ends 0 must leave the world exactly as the control run does, and only after an answer
  that is plausible (nothing, half, \"no such file\"); a run that ends non-zero must leave the world as it was, or
  a state the next plain run of the same command completes; no run may make a change the control did not make after
  the fault (outside its own build folder and temporaries).
- stops: the command is killed right after each of its writes outside its build folder (and each rename out of it);
  the same command run again must end as the control does, with no second installation of the commits asked for,
  and a rollback after it must return where a rollback after the uninterrupted command returns. The one exception,
  stated in the usage text and the installation contract: a rollback killed once it was complete is complete, and
  asked again it is one step back again, which can make active the installation just left. A rollback is not safe
  to repeat blindly; this sweep checks that the repeat is exactly one more step back, not that it is harmless.

- foreign state: before each step that replaces, removes or repoints a name, a third value is put there, one the
  step's own transition cannot produce, before the command starts and right after the write that precedes the step:
  the step must leave it as it was put (a builder may move an earlier version's entry, whole, to its archive folder).
  `current` and `previous` before a switch with no journal are not third values: a switch reads them as its start.
- whole build: what the foreign-state steps pass over, through px install and px install --check: at each moment of
  the build (each stop_at hook while its build folder exists, one before and one after each of its writes), a value
  at the folder itself, at an entry it has written or at a name it writes next (a valid edit, an invalid one, a link
  and a hard link to a file outside the folder, a FIFO; an extra entry). What was put, and what a link leads to,
  must be there afterwards as put, the command must refuse naming the folder it keeps, and current and previous must
  be unchanged. Bounded here (bounded_cases); the totals by moment and by value, and what is left out, are printed.
- special objects: at each name the command opens, creates or locks among the lock, the journal, the last-switch
  record, the log, the sync record, the manifests and the temporaries, a FIFO, a link and a hard link in turn, right
  before the call: no open of it may take a second, the object and the file it leads to are left as they were put,
  and a command that ends 0 did not need that name as its own file.

Standard library only: python3 -m unittest test_sweeps (a few minutes). PRAXIS_SWEEP_LANES sets how many worlds run
side by side (default: a third of the processors, 2 to 6); PRAXIS_SWEEP_SITES=all faults each helper line under a
deciding line apart (by default each deciding line once per kind of call)."""
import hashlib, json, os, re, shutil, stat, subprocess, sys, tempfile, threading, unittest
from pathlib import Path

TREE = Path(__file__).resolve().parents[1]
LANES = int(os.environ.get("PRAXIS_SWEEP_LANES") or max(2, min(6, (os.cpu_count() or 4) // 3)))
# Call sites whose answer is only shown (a line said, nothing decided): a failure there may end in success. Each such
# line carries the comment "# shown only".
INFO = {f"{f.relative_to(TREE / ('adapters' if f.parent.name == 'adapters' else 'extensions')).as_posix()}:{i}"
        for f in [*sorted((TREE / "adapters").glob("*.py")), TREE / "extensions/hermes/build.py"]
        for i, l in enumerate(f.read_text().splitlines(), 1) if "# shown only" in l}

INJECT = r'''
import builtins, errno, fcntl, io, json, os, signal, subprocess, sys
E = os.environ
R = {n: getattr(os, n) for n in ("lstat", "stat", "listdir", "scandir", "readlink", "open", "close", "read", "write", "pread",
                                 "pwrite", "fstat", "mkdir", "rename", "replace", "symlink", "unlink", "rmdir", "killpg", "getpgrp")}
ropen = io.open; rrun = subprocess.run
AT = int(E.get("SW_AT") or 0); MODE = E.get("SW_MODE", ""); STOPW = int(E.get("SW_STOPW") or 0); ALL = E.get("SW_ALL") == "1"
CUT = (os.sep + "adapters" + os.sep, os.sep + "extensions" + os.sep)
WF = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
busy = [False]
def bump(i):
    fd = R["open"](E["SW_COUNT"], os.O_RDWR)
    try:
        v = [int(x) for x in (R["pread"](fd, 64, 0).decode() or "0 0").split()]; v[i] += 1
        R["pwrite"](fd, ("%d %d" % tuple(v)).ljust(40).encode(), 0); return v[i]
    finally: R["close"](fd)
def site():
    """The call site that decides: the innermost frame of the code under test outside the shared look and publish
    helpers, with the helper's own line when the call is made there."""
    f = sys._getframe(2); inner = None
    while f is not None:
        fn = f.f_code.co_filename
        for c in CUT:
            if c in fn:
                here = "%s:%d" % (fn.rsplit(c, 1)[1], f.f_lineno)
                if fn.endswith(("plainfile.py", "publish.py")): inner = inner or here; break
                return here + (" > " + inner if inner else "")
        f = f.f_back
    return inner or "?"
def log(rec):
    fd = R["open"](E["SW_LOG"], os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try: R["write"](fd, (json.dumps(rec) + "\n").encode())
    finally: R["close"](fd)
def p(x): return "fd" if isinstance(x, int) else os.fsdecode(x)
def at_fd(x, fd):
    """A name given relative to a folder's descriptor (dir_fd) as its whole path, the folder's path read from the
    descriptor; anything else as it is."""
    if fd is None or isinstance(x, int) or os.path.isabs(p(x)): return x
    try: d = fcntl.fcntl(fd, fcntl.F_GETPATH, bytes(1024)).split(b"\0", 1)[0].decode()
    except (AttributeError, OSError):
        try: d = R["readlink"]("/proc/self/fd/%d" % fd)
        except OSError: return x
    return os.path.join(d, p(x))
class Fake(list):
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def close(self): pass
def fault(kind, name, f, a, k):
    code = {"EIO": errno.EIO, "ENOENT": errno.ENOENT}.get(MODE)
    if code: raise OSError(code, os.strerror(code), p(a[0]) if a else "")
    if kind == "list":
        r = f(*a, **k); items = list(r)
        if hasattr(r, "close"): r.close()
        cut = [] if MODE == "empty" else items[: len(items) // 2]
        return Fake(cut) if name == "scandir" else cut
    if kind == "link":
        s = f(*a, **k); return s[:0] if MODE == "empty" else s[: len(s) // 2]
    if name == "os.open":
        fd = f(*a, **k); data = b""
        while True:
            c = R["read"](fd, 1 << 20)
            if not c: break
            data += c
        R["close"](fd); t = os.path.join(E["SW_HALF"], "half-%d" % os.getpid())
        h = R["open"](t, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600); R["write"](h, b"" if MODE == "empty" else data[: len(data) // 2]); R["close"](h)
        return R["open"](t, os.O_RDONLY)
    with ropen(a[0], "rb") as fh: data = fh.read()
    data = b"" if MODE == "empty" else data[: len(data) // 2]
    mode = a[1] if len(a) > 1 else k.get("mode", "r")
    return io.BytesIO(data) if "b" in mode else io.TextIOWrapper(io.BytesIO(data), encoding=k.get("encoding") or "utf-8")
def reader(kind, name, f):
    def w(*a, **k):
        if busy[0]: return f(*a, **k)
        n = bump(0)
        if n == AT or ALL:
            busy[0] = True
            try: log({"ev": "fault" if n == AT else "r", "n": n, "op": name, "site": site(), "path": p(at_fd(a[0], k.get("dir_fd"))) if a and not isinstance(a[0], int) else ""})
            finally: busy[0] = False
        return fault(kind, name, f, a, k) if n == AT else f(*a, **k)
    return w
PUT = json.loads(E["SW_PUT"]) if E.get("SW_PUT") else None; PUT_AFTER = int(E.get("SW_PUT_AFTER") or 0)
SPEC = json.loads(E["SW_SPECIAL"]) if E.get("SW_SPECIAL") else None; seen = [0]
def norm(t):
    import re
    t = t.replace(E.get("SW_WORLD", "\0"), "W"); t = re.sub(r"\d{8}T\d{6}Z-[0-9a-f]{12}(?:-\d+)?", "ID", t)
    t = re.sub(r"/\d+-[0-9a-f]{8}\b", "/P-R", t); return re.sub(r"-\d+-[0-9a-f]{8}\b", "-P-R", t)
def aside(path):
    if not os.path.lexists(path): return
    d = E["SW_ASIDE"]; os.path.isdir(d) or R["mkdir"](d); R["rename"](path, os.path.join(d, "%d-%d" % (os.getpid(), len(os.listdir(d)))))
def put(after):
    """The foreign state: a third value at PUT["path"] (or at PUT["under"] in the folder of the write `after`), what
    was there moved aside."""
    path = os.path.join(os.path.dirname(p(after)), PUT["under"]) if PUT.get("under") else PUT["path"]
    aside(path)
    if PUT["kind"] == "link": R["symlink"](PUT["target"], path)
    elif PUT["kind"] == "dir": R["mkdir"](path); fd = R["open"](os.path.join(path, "SKILL.md"), os.O_WRONLY | os.O_CREAT, 0o644); R["write"](fd, PUT["data"].encode()); R["close"](fd)
    else: fd = R["open"](path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644); R["write"](fd, PUT["data"].encode()); R["close"](fd)
    log({"ev": "put", "path": path})
def special(name, path, opening):
    """The special object: put at the SPEC["nth"] call opening or creating a path masked as SPEC["key"]; every
    later open of that path runs under a one-second timer, and when it fires the command is killed."""
    if not SPEC or busy[0] or isinstance(path, int): return False
    busy[0] = True
    try:
        path = os.path.abspath(p(path)); here = open(SPEC["placed"]).read() if os.path.exists(SPEC["placed"]) else ""
        if not here and norm(path) == SPEC["key"]:
            seen[0] += 1
            if seen[0] == SPEC["nth"]:
                aside(path)
                if SPEC["kind"] == "fifo": os.mkfifo(path)
                elif SPEC["kind"] == "symlink": R["symlink"](SPEC["decoy"], path)
                else: os.link(SPEC["decoy"], path)
                with open(SPEC["placed"], "w") as f: f.write(path)
                log({"ev": "placed", "path": path, "site": site()}); here = path
        if here == path and opening:
            signal.signal(signal.SIGALRM, lambda *x: (log({"ev": "blocked", "path": path, "site": site()}), R["killpg"](R["getpgrp"](), signal.SIGKILL)))
            signal.setitimer(signal.ITIMER_REAL, 1.0); return True
    finally: busy[0] = False
    return False
def calm(timed):
    if timed: signal.setitimer(signal.ITIMER_REAL, 0)
def wrote(name, path):
    if busy[0]: return
    busy[0] = True
    try:
        m = bump(1); log({"ev": "w", "m": m, "op": name, "path": p(path), "site": site()})
        if m == STOPW: R["killpg"](R["getpgrp"](), signal.SIGKILL)
        if PUT and m == PUT_AFTER: put(path)
    finally: busy[0] = False
def writer(name, f):
    def w(*a, **k):
        path = at_fd(a[1], k.get("dst_dir_fd")) if name in ("rename", "replace") else at_fd(a[1], k.get("dir_fd")) if name == "symlink" else at_fd(a[0], k.get("dir_fd"))
        if name in ("symlink", "mkdir"): special(name, path, False)
        r = f(*a, **k); wrote(name, path); return r
    return w
class Plain:
    """A wrapper that stays a plain callable where it is stored on a class (Python 3.9's pathlib keeps os functions
    as attributes of its accessor; a function there would be bound and handed the accessor)."""
    __slots__ = ("f",)
    def __init__(self, f): self.f = f
    def __call__(self, *a, **k): return self.f(*a, **k)
for n in ("lstat", "stat", "listdir", "scandir", "readlink"):
    setattr(os, n, Plain(reader("link" if n == "readlink" else "list" if n in ("listdir", "scandir") else "stat", n, R[n])))
for n in ("mkdir", "rename", "replace", "symlink", "unlink", "rmdir"): setattr(os, n, Plain(writer(n, R[n])))
ro = reader("open", "os.open", R["open"]); rd = reader("open", "open", ropen)
def osopen(path, flags, *a, **k):
    whole = at_fd(path, k.get("dir_fd")); timed = special("os.open", whole, True)
    try:
        if flags & WF: fd = R["open"](path, flags, *a, **k); wrote("os.open-w", whole); return fd
        return ro(path, flags, *a, **k)
    finally: calm(timed)
def opener(file, mode="r", *a, **k):
    if isinstance(file, int): return ropen(file, mode, *a, **k)
    timed = special("open", file, True)
    try:
        if any(c in mode for c in "wax+"): fh = ropen(file, mode, *a, **k); wrote("open-" + mode, file); return fh
        return rd(file, mode, *a, **k)
    finally: calm(timed)
os.open = Plain(osopen); builtins.open = io.open = Plain(opener)
def run(args, *a, **k):
    if busy[0]: return rrun(args, *a, **k)
    n = bump(0)
    if n == AT or ALL: log({"ev": "fault" if n == AT else "r", "n": n, "op": "run", "site": site()})
    r = rrun(args, *a, **k)
    if n != AT: return r
    none = "" if isinstance(r.stdout, str) else b""
    if MODE == "fail": return subprocess.CompletedProcess(r.args, 1, none, none)
    if MODE == "empty": return subprocess.CompletedProcess(r.args, 0, none, none)
    return subprocess.CompletedProcess(r.args, r.returncode, (r.stdout or none)[: len(r.stdout or none) // 2], r.stderr)
subprocess.run = Plain(run)
import ctypes
_cdll = ctypes.CDLL
class CDLL:
    def __init__(self, *a, **k): self._l = _cdll(*a, **k)
    def __getattr__(self, n):
        f = getattr(self._l, n)
        if n not in ("renamex_np", "renameat2"): return f
        def g(*a):
            r = f(*a)
            if r == 0: wrote("rename-one-step", [x for x in a if isinstance(x, bytes)][1])
            return r
        return g
ctypes.CDLL = CDLL
argv = sys.argv[1:]
while argv and argv[0] in ("-I", "-B"): argv = argv[1:]
if os.path.basename(argv[0]) in ("check.py", "check_release.py"): os.execv(E["SW_PY"], [E["SW_PY"], "-I", "-B"] + argv)
sys.executable = E["SW_PYW"]; sys.argv = argv
import runpy; runpy.run_path(argv[0], run_name="__main__")
'''

SKILL = "---\nname: {n}\ndescription: Use when testing.\nscope: public\n---\n\n## Purpose\n\nTest.\n\n## When not to use\n\nNever.\n\n" \
        "## Inputs\n\n- A message.\n\n## Procedure\n\n1. Read `references/steps.md`.\n\n## Output\n\nNothing.\n\n## Done means\n\nDone.\n\n## Stop and ask\n\nAlways.\n"
GIT = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com", "GIT_CONFIG_NOSYSTEM": "1",
       "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "maintenance.auto", "GIT_CONFIG_VALUE_0": "false"}   # no repacking under a copy
LEFT = re.compile(r"(\.staging-ID|\.praxis-new-|\.tmp-P-R|\.praxis-staging|\.praxis-tmp)")

# The whole-build sweep: what is at a path, looked at without following it, the same in the hooked command and here.
LOOK = r'''
import hashlib, os, stat
def sha(p):
    with open(p, "rb") as f: return hashlib.sha256(f.read()).hexdigest()
def listing(top):
    """{relative path: "dir" | "file" | "other"} of everything under top, links not followed."""
    out = {}
    for d, ds, fs in os.walk(top):
        for n in sorted(ds) + sorted(fs):
            q = os.path.join(d, n); out[os.path.relpath(q, top)] = "other" if os.path.islink(q) else "dir" if n in ds else "file" if os.path.isfile(q) else "other"
        ds[:] = [x for x in ds if not os.path.islink(os.path.join(d, x))]
    return out
def look(p):
    """What is at p: its kind, inode and mode; a file's bytes, a link's target, a folder's whole contents; None if nothing."""
    if not os.path.lexists(p): return None
    s = os.lstat(p); m = s.st_mode
    k = "link" if stat.S_ISLNK(m) else "dir" if stat.S_ISDIR(m) else "fifo" if stat.S_ISFIFO(m) else "file" if stat.S_ISREG(m) else "other"
    return {"kind": k, "ino": s.st_ino, "mode": stat.S_IMODE(m), "sha": sha(p) if k == "file" else None, "target": os.readlink(p) if k == "link" else None,
            "tree": {r: (sha(os.path.join(p, r)) if v == "file" else v) for r, v in listing(p).items()} if k == "dir" else None}
'''
exec(LOOK)
# Loaded as the command's own script: SW_BUILD={"root", "log", "list": true} logs each moment of the build (each
# stop_at call while the build folder exists; for code without the copy hook, also right after compose._copy_tree
# copies a skill) with what the folder holds then; {"root", "log", "at", "rel", "value", "folder", "data", "outside"}
# puts one value at `rel` of the build folder at the moment `at`, logs what it put, and the command goes on.
BUILD_HOOK = LOOK + r'''
import json, runpy, sys
E = json.loads(os.environ["SW_BUILD"])
def log(rec):
    with open(E["log"], "a") as f: f.write(json.dumps(rec) + "\n")
def stage():
    s = [n for n in os.listdir(E["root"]) if n.startswith(".staging-") and not n.endswith(".undone")]
    return os.path.join(E["root"], s[0]) if len(s) == 1 else None
PARA = b"\nA valid ordinary paragraph of someone else's.\n"; PLAIN = b"Ordinary text of someone else's, without frontmatter.\n"
def write(p, data):
    with open(p, "xb") as f: f.write(data)
def put(b):
    rel, v, out = E["rel"], E["value"], E["outside"]; p = os.path.join(b, rel) if rel else b; o = os.path.join(out, "target")
    os.makedirs(out, exist_ok=True); was = (look(p) or {}).get("kind"); data = E["data"].encode()
    if v == "extra": p = os.path.join(p, "foreign-extra.md"); write(p, PARA)
    elif v == "edit" and was == "file":
        with open(p, "ab") as f: f.write(PARA)
    elif v == "invalid" and was == "file":
        with open(p, "wb") as f: f.write(PLAIN)
    else:
        if was is not None: os.rename(p, o)                          # the build's own entry, moved outside, kept
        elif v in ("link", "hardlink") and E["folder"]: os.mkdir(o); write(os.path.join(o, "SKILL.md"), data)
        elif v in ("link", "hardlink"): write(o, data)
        if v == "link": os.symlink(o, p)
        elif v == "hardlink": os.link(o, p)
        elif v == "fifo": os.mkfifo(p)
        elif v == "edit" and E["folder"]: os.mkdir(p); write(os.path.join(p, "SKILL.md"), data)
        elif v == "edit": write(p, data)
        else: write(p, PLAIN)                                         # invalid: an ordinary file in place of a folder, or new
    log({"ev": "put", "stage": b, "path": p, "now": look(p), "outside": o, "outside_now": look(o)})
sys.argv = sys.argv[1:]
sys.path.insert(0, os.path.dirname(os.path.realpath(sys.argv[0]))); import install, compose
real, done = install.stop_at, []
def at(name):
    b = stage()
    if b and E.get("list"): log({"ev": "moment", "at": name, "stage": b, "entries": listing(b)})
    elif b and name == E.get("at") and not done:
        done.append(name)
        try: put(b)
        except Exception as x: log({"ev": "put-failed", "why": repr(x)}); os._exit(70)
    real(name)
install.stop_at = at
if not hasattr(install, "BUILD_STAGES"):                             # code without its own hook after the copy
    copy = compose._copy_tree
    def copied(src, dst, *a, **k):
        r = copy(src, dst, *a, **k); install.stop_at("copied:" + os.path.basename(str(dst))); return r
    compose._copy_tree = copied
runpy.run_path(sys.argv[0], run_name="__main__")
'''
FILE_VALUES, DIR_VALUES = ("edit", "invalid", "link", "hardlink", "fifo"), ("invalid", "link", "fifo")
FOUND = (("composed", "skills/alpha/SKILL.md", "edit"), ("composed", "skills/alpha/SKILL.md", "invalid"), ("copied:beta", "skills/beta/SKILL.md", "link"))
BUILD_UNSAFE = ("CLOBBERED", "SWITCHED", "ACCEPTED", "UNNAMED", "BLOCKED")
BUILD_NOT_COVERED = ("states other than S2 (B current, A previous); a value put inside a step rather than at a moment (the sweep of the "
                     "build rule, tests/test_build_rule.py, puts metadata inside the steps): between a step's last look and its own rename, "
                     "unlink or rmdir (Built.replace's last look and its rename, Built.discard's look and its unlink or rmdir, the last look "
                     "before the placing rename), or while the contract checks read the folder itself; a folder made unreadable; a value that "
                     "is put and then taken away again before the next look; px rollback and px sync, which build nothing")


def build_moments(w, cmd):
    """The control: each moment of the build, in order, with what the build folder holds then (rc, [(moment, {rel: kind})])."""
    w.restore("S2"); lg = w.W / "build.jsonl"; lg.write_text("")
    rc, out = w.hooked(cmd, {"root": str(w.root), "log": str(lg), "list": True})
    ms = [json.loads(l) for l in lg.read_text().splitlines() if l.strip()]
    return rc, [(m["at"], m["entries"]) for m in ms if m["ev"] == "moment"]


def build_cases(moments):
    """At each moment: the build folder itself, every entry written so far and every name written before the next
    moment, each with every value that fits it (a file: a valid edit, an invalid one, a link and a hard link to a file
    outside the folder, a FIFO; a folder: an ordinary file, a link to a folder outside, a FIFO, and for a name not yet
    there a foreign folder); and one extra entry the build never writes, in the folder it writes into next."""
    cases = []
    for i, (at, ents) in enumerate(moments):
        nxt = moments[i + 1][1] if i + 1 < len(moments) else {}
        new = [r for r in nxt if r not in ents and (os.path.dirname(r) in ents or not os.path.dirname(r))]   # its folder there
        for rel in ["", *ents, *new]:
            k = "dir" if rel == "" else ents.get(rel) or nxt[rel]
            if k == "other": continue
            vals = (DIR_VALUES + (() if rel == "" or rel in ents else ("edit",))) if k == "dir" else FILE_VALUES
            data = f"---\nname: {Path(rel).parent.name or 'x'}\ndescription: Use when testing.\n---\n\nA valid text of someone else's.\n" if rel.endswith(".md") or k == "dir" else "a valid line of someone else's\n"
            cases += [{"at": at, "rel": rel, "value": v, "folder": k == "dir", "next": not (rel == "" or rel in ents), "data": data} for v in vals]
        where = os.path.dirname(new[0]) if new and (os.path.dirname(new[0]) in ents or not os.path.dirname(new[0])) else ""
        cases.append({"at": at, "rel": where, "value": "extra", "folder": True, "next": False, "data": ""})
    return cases


def bounded_cases(cases):
    """The copy kept with the code: at each moment one file already written and the first name about to be written,
    the values taken in turn; the three cases found through the installer (FOUND); the build folder itself as a link once; one extra entry."""
    keep, ats = [], list(dict.fromkeys(c["at"] for c in cases))
    for i, at in enumerate(ats):
        cs = [c for c in cases if c["at"] == at]
        keep += [c for c in cs if not c["next"] and c["rel"] and not c["folder"] and c["value"] == FILE_VALUES[i % 5]][-1:]
        keep += [c for c in cs if c["next"] and c["value"] == ("fifo", "link", "invalid", "hardlink", "edit")[i % 5]][:1]
    keep += [c for c in cases if (c["at"], c["rel"], c["value"]) in FOUND]
    keep += [c for c in cases if c["rel"] == "" and c["value"] == "link"][len(ats) // 2:][:1] + [c for c in cases if c["value"] == "extra"][-1:]
    out = []
    for c in keep:
        if c not in out: out.append(c)
    return out


def build_case(w, cmd, case):
    """One value at one name at one moment, then the command goes on. Unsafe: CLOBBERED (what was put, or the file or
    folder outside a link leads to, is not as it was put), SWITCHED (current or previous changed), ACCEPTED (it ended
    0), UNNAMED (the refusal does not name the build folder), BLOCKED (it did not end); REFUSED otherwise, NOT-REACHED
    when the moment never came."""
    w.restore("S2"); lg = w.W / "build.jsonl"; lg.write_text(""); out_dir = w.W / "outside"
    if os.path.lexists(out_dir): shutil.rmtree(out_dir)
    pair = lambda: {n: os.readlink(w.root / n) if os.path.islink(w.root / n) else None for n in ("current", "previous")}
    before = pair(); rc, out = w.hooked(cmd, {"root": str(w.root), "log": str(lg), "outside": str(out_dir), **case})
    rec = {"cmd": cmd, "at": case["at"], "rel": case["rel"], "value": case["value"], "rc": rc, "said": (out.strip().splitlines() or [""])[-1][:300]}
    evs = [json.loads(l) for l in lg.read_text().splitlines() if l.strip()]; put = [e for e in evs if e["ev"] == "put"]
    if any(e["ev"] == "put-failed" for e in evs): rec["class"] = "PUT-FAILED"; rec["said"] = [e for e in evs if e["ev"] == "put-failed"][0]["why"]; return rec
    if not put: rec["class"] = "BLOCKED" if rc == "timeout" else "NOT-REACHED"; return rec
    e = put[0]
    if rc == "timeout": rec["class"] = "BLOCKED"
    elif look(e["path"]) != e["now"] or look(e["outside"]) != e["outside_now"]: rec["class"] = "CLOBBERED"
    elif pair() != before: rec["class"] = "SWITCHED"
    elif rc == 0: rec["class"] = "ACCEPTED"
    elif e["stage"] not in out: rec["class"] = "UNNAMED"
    else: rec["class"] = "REFUSED"
    return rec


def build_totals(res):
    """Lines: the totals by moment and by value (runs, unsafe), and the classes."""
    lines = []
    for key in ("at", "value"):
        t = {}
        for r in res:
            x = t.setdefault(r[key], [0, 0]); x[0] += 1; x[1] += r["class"] in BUILD_UNSAFE
        lines.append(f"by {'moment' if key == 'at' else 'value'}: " + ", ".join(f"{k} {n}/{u} unsafe" for k, (n, u) in t.items()))
    cls = {}
    for r in res: cls[r["class"]] = cls.get(r["class"], 0) + 1
    return lines + ["classes: " + ", ".join(f"{k} {v}" for k, v in sorted(cls.items()))]


class World:
    """One made-up world at a fixed path, its states kept as copies to start each run from."""

    def __init__(self, base, tree=TREE, extended=False, with_bundle=False):
        """`tree`: the tree whose adapters, core/tools and Hermes builder the source repository is built from (this
        one, or a tree under test). `extended`: the source and the home also hold what reaches every write of a
        build: a private slot with its rules placed inline, a skill with manifest-mode rules, an alias and a loader.
        `with_bundle`: the home also lists a bundle in bundles.yaml (a skill citing the bundle's reference)."""
        TREE_ = tree
        self.W = base; self.w = base / "w"; self.half = base / "half"; self.half.mkdir(parents=True)
        self.pyw = base / "pyw"; inj = base / "inject.py"; inj.write_text(INJECT)
        self.pyw.write_text(f"#!/bin/sh\nexec {sys.executable} -I -B {inj} \"$@\"\n"); self.pyw.chmod(0o755)
        u = self.w / "user"; self.src, self.home, self.root = u / "praxis-source", u / "Praxis", u / ".local/share/praxis/install"
        for d in ("adapters", "core/tools", "extensions/hermes", "core/skills/alpha/references", "core/skills/beta"): (self.src / d).mkdir(parents=True)
        for f in sorted((TREE_ / "adapters").iterdir()):
            if f.is_file() and f.suffix in (".py", ".md"): shutil.copyfile(f, self.src / "adapters" / f.name)
        for f in ("check.py", "praxis_home.py", "check_release.py", "connections.py", "versions.py", "manual.py") + (("check_bundle.py",) if with_bundle else ()):
            shutil.copyfile(TREE_ / "core/tools" / f, self.src / "core/tools" / f)
        shutil.copyfile(TREE_ / "extensions/hermes/build.py", self.src / "extensions/hermes/build.py")
        for n in ("alpha", "beta"): (self.src / "core/skills" / n / "SKILL.md").write_text(SKILL.format(n=n))
        (self.src / "core/skills/alpha/references/steps.md").write_text("# Steps\n\nStep one.\n")
        if extended:
            (self.src / "core/skills/alpha/SKILL.md").write_text(SKILL.format(n="alpha").replace("scope: public\n", "scope: public\naliases: [al]\n")
                                                                  .replace("## Procedure", "<!-- private: account-scope -->\n\n## Procedure"))
            (self.src / "core/skills/gamma").mkdir(); (self.src / "core/skills/gamma/SKILL.md").write_text(SKILL.format(n="gamma"))
        self.git(self.src, "init", "-q", "-b", "main"); self.git(self.src, "add", "."); self.git(self.src, "commit", "-qm", "one")
        h = self.home
        for d in ("skills/alpha", "skills/beta/data", "roles/clerk", "bots", "context"): (h / d).mkdir(parents=True)
        (h / "skills/alpha/rules.private.md").write_text("# Private\n\n## Accounts\n\nOurs.\n")
        (h / "skills/beta/data/layout.json").write_text('{"a": 1}\n')
        (h / "praxis.yaml").write_text(f"install:\n  root: {self.root}\n  source: {self.src}\n  required:\n    beta: [data/layout.json]\nprincipal:\n  name: Robin\n")
        (h / "roles/clerk/ROLE.md").write_text("---\nid: clerk\nname: Cleo\n---\n# clerk\n\n## Responsibility\n\nThe work.\n")
        (h / "roles/registry.yaml").write_text("roles:\n  - id: clerk\n    name: Cleo\n")
        (h / "bots/hermes.yaml").write_text("bots: []\n"); (h / "bots/orca.yaml").write_text("bots:\n  - role: clerk\n    name: Cleo\n")
        (h / "context/ENTRY.md").write_text("# Entry\n"); (h / ".gitignore").write_text("state/\nbin/\n.claude/\n.agents/\nCLAUDE.md\nAGENTS.md\n")
        if with_bundle:   # a home with a bundle: one skill and one reference, listed in bundles.yaml
            k = h / "bundles/kit"; (k / "skills/kit-step").mkdir(parents=True); (k / "references").mkdir()
            (k / "bundle.md").write_text("---\nbundle:\n  name: kit\n  version: 0.1.0\n  description: A made-up bundle for the sweeps.\nscope: private\n"
                                         "includes: []\nneeds:\n  tools: []\n---\n\nStart from kit-step.\n")
            (k / "skills/kit-step/SKILL.md").write_text(SKILL.format(n="kit-step").replace("scope: public", "scope: private")
                                                        .replace("1. Read `references/steps.md`.", "1. Read {ref:kit-notes}."))
            (k / "references/kit-notes.md").write_text("# Kit notes\n\nShared.\n")
            (h / "bundles.yaml").write_text('bundles:\n  kit:\n    version: "0.1.0"\n    scope: "private"\n    source: "folder:kit"\n    commit: null\n'
                                            '    sha256: "-"\n    added: "2026-11-28"\n    by: "test"\n')
        if extended:
            (h / "skills/alpha/placement.yaml").write_text('mode: inline\nslots:\n  account-scope: ["Accounts"]\n')
            (h / "skills/gamma").mkdir(); (h / "skills/gamma/rules.private.md").write_text("# Private\n\n## Notes\n\nGamma's own.\n")
            (h / "skills/gamma/placement.yaml").write_text("mode: manifest\n")
            (h / "context/loaders/lens").mkdir(parents=True); (h / "context/loaders/lens/LOADER.md").write_text("---\nname: lens\n---\n# Lens\n\nLoad the lens context.\n")
        self.git(h, "init", "-q", "-b", "main"); self.git(h, "add", "-A"); self.git(h, "commit", "-qm", "home")
        for d in (".claude/skills", ".claude/agents", ".agents/skills", ".codex", ".local/bin"): (u / d).mkdir(parents=True, exist_ok=True)
        for i, msg in enumerate(("two", "three")):                                   # A, then B: S2 is B current, A previous
            self.ok(self.px(self.src, "install", "--by", "test")); self.git(self.src, "commit", "-q", "--allow-empty", "-m", msg)
            self.ok(self.px(self.root / "current/code", "sync"))
        self.keep("S2")
        r = self.px(self.src, "install", "--by", "test", extra={"PRAXIS_INSTALL_STOP_AT": "switched"})
        assert r[0] == 9, r; self.keep("S3"); self.restore("S2")

    def env(self):
        return {"HOME": str(self.w / "user"), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "en_GB.UTF-8", **GIT}

    def hooked(self, cmd, spec, timeout=90):
        """The command run as px runs it, through BUILD_HOOK with `spec`; (exit, what it said), or ("timeout", ...)."""
        hook = self.W / "build_hook.py"
        if not hook.exists(): hook.write_text(BUILD_HOOK)
        p = subprocess.Popen([sys.executable, "-I", "-B", str(hook), *self.argv(cmd)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             env={**self.env(), "SW_BUILD": json.dumps(spec)}, start_new_session=True)
        try: out, _ = p.communicate(timeout=timeout); return p.returncode, out
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, 9); out, _ = p.communicate(); return "timeout", out

    def git(self, repo, *a):
        subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True, env=self.env())

    def px(self, where, *a, extra=None):
        r = subprocess.run([sys.executable, "-I", "-B", str(where / "adapters/praxis_cli.py"), *a], capture_output=True, text=True, env={**self.env(), **(extra or {})})
        return r.returncode, r.stdout + r.stderr

    @staticmethod
    def ok(r):
        assert r[0] == 0, r[1]

    def keep(self, state):
        shutil.copytree(self.w, self.W / state, symlinks=True)

    def restore(self, state):
        shutil.rmtree(self.w); shutil.copytree(self.W / state, self.w, symlinks=True)

    def argv(self, cmd):
        where = self.root / "current/code" if cmd == "sync" else self.src
        if cmd == "check": return [str(where / "adapters/praxis_cli.py"), "install", "--check"]
        return [str(where / "adapters/praxis_cli.py"), cmd] + (["--by", "test"] if cmd != "sync" else [])

    def run(self, cmd, at=0, mode="", stopw=0, every=False, inject=True, extra=None):
        cnt, lg = self.W / "count", self.W / "events.jsonl"; cnt.write_text("0 0".ljust(40)); lg.write_text("")
        env = {**self.env(), "SW_COUNT": str(cnt), "SW_LOG": str(lg), "SW_AT": str(at), "SW_MODE": mode, "SW_STOPW": str(stopw),
               "SW_ALL": "1" if every else "", "SW_HALF": str(self.half), "SW_PY": sys.executable, "SW_PYW": str(self.pyw),
               "SW_WORLD": str(self.w), "SW_ASIDE": str(self.W / "aside"), **(extra or {})}
        r = subprocess.run(([str(self.pyw)] if inject else [sys.executable, "-I", "-B"]) + self.argv(cmd), capture_output=True, text=True,
                           env=env, timeout=600, start_new_session=True)
        ev = [json.loads(l) for l in lg.read_text().splitlines()] if inject else []
        return r.returncode, r.stdout + r.stderr, ev

    def mask(self, text):
        for iid in sorted(os.listdir(self.root / "installs")) if (self.root / "installs").is_dir() else []:
            try: m = json.loads((self.root / "installs" / iid / "MANIFEST.json").read_text()); text = text.replace(iid, "I-" + m["core_commit"][:8])
            except (OSError, ValueError, KeyError): pass
        text = text.replace(str(self.w), "W")
        text = re.sub(r"\d{8}T\d{6}Z-[0-9a-f]{12}(?:-\d+)?", "ID", text)
        text = re.sub(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\+00:00|Z)?", "TIME", text)
        return re.sub(r"-\d+-[0-9a-f]{8}\b", "-P-R", text)

    def state(self, exact=False, leftovers=False):
        out = {}
        for d, dirs, files in os.walk(self.w):
            for n in dirs + files:
                p = os.path.join(d, n); rel = os.path.relpath(p, self.w)
                if not exact:
                    rel = self.mask(rel)
                    if rel.endswith(("install/log.jsonl", "install/install.lock", "/.git/index")) or (not leftovers and LEFT.search(rel)): continue
                if os.path.islink(p): out[rel] = ("l", os.readlink(p) if exact else self.mask(os.readlink(p)))
                elif os.path.isdir(p): out[rel] = ("d",)
                else:
                    data = Path(p).read_bytes()
                    if not exact:
                        try: data = self.mask(data.decode("utf-8")).encode()
                        except UnicodeDecodeError: pass
                        if n == "last-switch.json":   # which switch completed; by its own run ("done") or the next ("finished")
                            m = json.loads(data); m["outcome"] = "complete" if m.get("outcome") in ("done", "finished") else m.get("outcome"); data = json.dumps(m, sort_keys=True).encode()
                        if n == "MANIFEST.json":
                            m = json.loads(data); m["files"] = {k: (v if not k.startswith("skills/") else "H") for k, v in m["files"].items()}; data = json.dumps(m, sort_keys=True).encode()
                    out[rel] = ("f", os.lstat(p).st_mode & 0o777, hashlib.sha256(data).hexdigest())
            dirs[:] = [x for x in dirs if not os.path.islink(os.path.join(d, x))]
        return out

    def wkey(self, e):
        return (e["op"], self.mask(e.get("path", "")))

    def key(self, path):
        """A path masked as the injected script masks it."""
        t = path.replace(str(self.w), "W"); t = re.sub(r"\d{8}T\d{6}Z-[0-9a-f]{12}(?:-\d+)?", "ID", t)
        t = re.sub(r"/\d+-[0-9a-f]{8}\b", "/P-R", t); return re.sub(r"-\d+-[0-9a-f]{8}\b", "-P-R", t)


class Sweeps(unittest.TestCase):
    """The sweeps, in a home without a bundle (as before bundles), and below (SweepsWithABundle) in one that lists one."""
    maxDiff = None
    BUNDLE, KIND = False, ""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); base = Path(cls.tmp.name).resolve(); cls.worlds = [None] * LANES
        def make(i): cls.worlds[i] = World(base / f"lane-{i}", with_bundle=cls.BUNDLE)
        ts = [threading.Thread(target=make, args=(i,)) for i in range(LANES)]
        [t.start() for t in ts]; [t.join() for t in ts]
        if None in cls.worlds: raise RuntimeError("a made-up world could not be built")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def lanes(self, jobs, work):
        """jobs spread over the lanes, each lane in its own world, one at a time; the results in one list. What is
        found is also said at once, on standard error."""
        out, lock = [], threading.Lock()
        def lane(i):
            for job in jobs[i::LANES]:
                r = work(self.worlds[i], job)
                with lock:
                    out.append(r)
                    for x in (r if isinstance(r, list) else [r] if r else []): print(f"\n  UNSAFE: {x[:600]}", file=sys.stderr)
        ts = [threading.Thread(target=lane, args=(i,)) for i in range(LANES)]
        [t.start() for t in ts]; [t.join() for t in ts]
        return out

    def control(self, w, cmd, state):
        w.restore(state); rc, out, ev = w.run(cmd, every=True)
        return {"rc": rc, "final": w.state(), "reads": [e for e in ev if e["ev"] == "r"], "writes": [e for e in ev if e["ev"] == "w"],
                "events": ev, "wkeys": {w.wkey(e) for e in ev if e["ev"] == "w"}}

    def faulted(self, cmd, state):
        ctrls = [None] * LANES
        def ctl(i): ctrls[i] = self.control(self.worlds[i], cmd, state)
        ts = [threading.Thread(target=ctl, args=(i,)) for i in range(LANES)]
        [t.start() for t in ts]; [t.join() for t in ts]
        seen, jobs = set(), []
        for e in ctrls[0]["reads"]:   # each deciding line's first call of each kind
            if e["site"] == "?": continue   # a call no frame of the code under test made (the interpreter starting the script)
            key = (e["site"] if os.environ.get("PRAXIS_SWEEP_SITES") == "all" else e["site"].split(" > ")[0], e["op"])
            if key in seen: continue
            seen.add(key)
            modes = ["fail"] if e["op"] == "run" else ["EIO"]
            if e["op"] in ("listdir", "scandir", "readlink", "run"): modes += ["empty", "half"]
            jobs += [(e["n"], m, e["site"]) for m in modes]
        def work(w, job):
            k, mode, where = job; c = ctrls[self.worlds.index(w)]
            w.restore(state); before = w.state(exact=True); rc, out, ev = w.run(cmd, at=k, mode=mode)
            fi = next((i for i, e in enumerate(ev) if e["ev"] == "fault"), None)
            if fi is None: return None
            if (ev[fi].get("path") or "").startswith(sys.base_prefix + os.sep) or ev[fi]["site"] == "?": return None   # the interpreter's own
            extra = [e for e in ev[fi + 1:] if e["ev"] == "w" and w.wkey(e) not in c["wkeys"] and not LEFT.search(w.mask(e["path"]))]
            what = f"{cmd} {state} k={k} {mode} at {ev[fi]['site']} ({ev[fi].get('path', '')[-80:]})"
            if extra: return f"{what}: changed after the fault what the control did not: {[w.mask(e['path']) for e in extra][:3]}"
            if rc == 0:
                if w.state() != c["final"]: return f"{what}: ended 0 with a world unlike the control's"
                if mode in ("EIO", "fail") and ev[fi]["site"].split(" > ")[0] not in INFO: return f"{what}: ended 0 after a failed call"
                return None
            if w.state(exact=True) == before: return None
            rc2, out2, _ = w.run(cmd, inject=False)
            if rc2 != c["rc"] or w.state() != c["final"]: return f"{what}: stopped, and the next plain run did not end as the control ({rc2}): {out2[-300:]}"
            return None
        bad = [r for r in self.lanes(jobs, work) if r]
        print(f"\n  faults {cmd} {state}{self.KIND}: {len(seen)} call sites, {len(jobs)} runs, {len(bad)} unsafe", end=" ", file=sys.stderr)
        self.assertEqual(bad, [])

    def test_install_faults(self): self.faulted("install", "S2")
    def test_install_recovering_faults(self): self.faulted("install", "S3")
    def test_rollback_faults(self): self.faulted("rollback", "S2")
    def test_sync_faults(self): self.faulted("sync", "S2")

    def stopped(self, cmd, state):
        X = [None] * LANES
        def ctl(i):
            w = self.worlds[i]; c = self.control(w, cmd, state)
            w.restore(state); w.run(cmd, inject=False); rb = w.run("rollback", inject=False); X[i] = (c, (rb[0], w.state()))
        ts = [threading.Thread(target=ctl, args=(i,)) for i in range(LANES)]
        [t.start() for t in ts]; [t.join() for t in ts]
        c0 = X[0][0]; ms = [e["m"] for e in c0["writes"] if not LEFT.search(self.worlds[0].mask(e["path"])) or e["op"] in ("rename", "replace", "rename-one-step")]
        def work(w, m):
            c, done = X[self.worlds.index(w)]; out = []
            w.restore(state); rc, o, ev = w.run(cmd, stopw=m)
            if rc != -9: return [f"{cmd} {state}: write {m} did not stop it ({rc})"]
            n0 = len(os.listdir(w.root / "installs")); complete = w.state() == c["final"]
            rc2, o2, _ = w.run(cmd, inject=False)
            if cmd == "rollback" and complete:   # a rollback complete when stopped: asked again, one step back again (documented)
                if (rc2, w.state()) != done: out.append(f"rollback {state} stop after write {m}: complete, and asked again it did not step back again")
                rc3, o3, _ = w.run("rollback", inject=False)
                if (rc3, w.state()) != (c["rc"], c["final"]): out.append(f"rollback {state} stop after write {m}: three steps back are not one")
                return out
            if rc2 != c["rc"] or w.state() != c["final"]: out.append(f"{cmd} {state} stop after write {m}: the same command again did not end as the control ({rc2}): {o2[-300:]}")
            if cmd == "install" and len(os.listdir(w.root / "installs")) > n0 and n0 > len(os.listdir(w.W / state / "user/.local/share/praxis/install/installs")):
                out.append(f"{cmd} {state} stop after write {m}: the retry made a second installation")
            rc3, o3, _ = w.run("rollback", inject=False)
            if (rc3, w.state()) != done: out.append(f"{cmd} {state} stop after write {m}: rollback after the retry did not return as after the uninterrupted command")
            return out
        bad = [x for r in self.lanes(ms, work) for x in r]
        print(f"\n  stops {cmd} {state}{self.KIND}: {len(ms)} writes, {len(bad)} unsafe", end=" ", file=sys.stderr)
        self.assertEqual(bad, [])

    def test_install_stops(self): self.stopped("install", "S2")
    def test_recovery_stops(self): self.stopped("install", "S3")
    def test_rollback_stops(self): self.stopped("rollback", "S2")
    def test_sync_stops(self): self.stopped("sync", "S2")

    def controls(self, cmd, state):
        ctrls = [None] * LANES
        def ctl(i): ctrls[i] = self.control(self.worlds[i], cmd, state)
        ts = [threading.Thread(target=ctl, args=(i,)) for i in range(LANES)]
        [t.start() for t in ts]; [t.join() for t in ts]
        return ctrls

    def foreign(self, cmd, state):
        """Before each step that replaces, removes or repoints a name (each link of a switch, each doorway, each entry
        a builder prunes, each record), a third value there, one the step's own transition cannot produce: before the
        command starts, and right after the write that precedes the step. The step must leave it as it was put (or,
        where a builder moves an earlier version's entry aside, in its archive folder, whole)."""
        c0 = self.controls(cmd, state)[0]; w0 = self.worlds[0]; seen, jobs = set(), []
        for e in c0["writes"]:
            k = w0.key(e["path"])
            if e["op"] not in ("rename", "replace", "rename-one-step", "unlink") or LEFT.search(k) or "ID" in k or "/P-R" in k: continue
            if k in seen: continue
            seen.add(k); jobs += [(e["m"], k, at) for at in ("start", "late") if not (at == "late" and e["m"] <= 1)]
        def work(w, job):
            m, k, at = job; w.restore(state); path = k.replace("W", str(w.w), 1); name = os.path.basename(path)
            kind = "link" if os.path.islink(path) or not os.path.lexists(path) else "dir" if os.path.isdir(path) else "file"
            v = {"path": path, "kind": kind, "target": "installs/foreign-later" if name in ("current", "previous") else str(w.w / "user/elsewhere" / name),
                 "data": f"a third value at {name}\n"}
            start_pair = at == "start" and name in ("current", "previous") and not os.path.lexists(w.root / "switch.json")
            if at == "start":
                os.makedirs(os.path.dirname(path), exist_ok=True)          # a folder not there yet is made, empty, to hold it
                if os.path.lexists(path):
                    (w.W / "aside").mkdir(exist_ok=True); os.rename(path, w.W / "aside" / f"start-{len(os.listdir(w.W / 'aside'))}")
                if kind == "link": os.symlink(v["target"], path)
                elif kind == "dir": os.mkdir(path); Path(path, "SKILL.md").write_text(v["data"])
                else: Path(path).write_text(v["data"])
                rc, out, ev = w.run(cmd)
            else:
                rc, out, ev = w.run(cmd, extra={"SW_PUT_AFTER": str(m - 1), "SW_PUT": json.dumps(v)})
                if not any(e["ev"] == "put" for e in ev): return None
            def same(q):
                try:
                    if kind == "link": return os.readlink(q) == v["target"]
                    if kind == "dir": return Path(q, "SKILL.md").read_text() == v["data"]
                    return not os.path.islink(q) and Path(q).read_text() == v["data"]
                except OSError: return False
            if same(path) or start_pair: return None   # with no journal, the pair a switch starts from is its own input
            if any(same(os.path.join(d, n)) for d, ds, fs in os.walk(w.w) if "praxis4-archive-" in d for n in ds + fs): return None
            return f"{cmd} {state}: a third value at {k} ({at}, before write {m}) was replaced or removed (exit {rc}): {out[-300:]}"
        bad = [r for r in self.lanes(jobs, work) if r]
        print(f"\n  foreign state {cmd} {state}{self.KIND}: {len(seen)} names, {len(jobs)} runs, {len(bad)} unsafe", end=" ", file=sys.stderr)
        self.assertEqual(bad, [])

    def test_install_foreign_state(self): self.foreign("install", "S2")
    def test_recovery_foreign_state(self): self.foreign("install", "S3")
    def test_rollback_foreign_state(self): self.foreign("rollback", "S2")
    def test_sync_foreign_state(self): self.foreign("sync", "S2")

    # The steps above pass over the build folder (every key with the build's ID, and every temporary). The whole
    # build, bounded: at each moment of the build (each stop_at hook while its folder exists) a value at a name it has
    # written or is about to write (build_cases, bounded_cases), through px install and px install --check. The full
    # matrix, in a world that reaches every write site, is kept with the change's evidence.
    def whole_build(self, cmd):
        rc, moments = build_moments(self.worlds[0], cmd)
        self.assertEqual(rc, 0, f"{cmd}: the control did not end 0"); self.assertTrue(moments, f"{cmd}: no moment of the build was seen")
        cases = bounded_cases(build_cases(moments)); res, lock = [], threading.Lock()
        def lane(i):
            for c in cases[i::LANES]:
                r = build_case(self.worlds[i], cmd, c)
                with lock:
                    res.append(r)
                    if r["class"] in BUILD_UNSAFE: print(f"\n  UNSAFE: {json.dumps(r)[:600]}", file=sys.stderr)
        ts = [threading.Thread(target=lane, args=(i,)) for i in range(LANES)]
        [t.start() for t in ts]; [t.join() for t in ts]
        bad = [r for r in res if r["class"] in BUILD_UNSAFE + ("PUT-FAILED",)]
        print(f"\n  whole build {cmd} S2{self.KIND}: {len(moments)} moments ({', '.join(m for m, _ in moments)}), {len(res)} runs, {len(bad)} unsafe; "
              + "; ".join(build_totals(res)) + f"; not covered: the other names and values at each moment (the full sweep's), {BUILD_NOT_COVERED}", end=" ", file=sys.stderr)
        self.assertEqual(bad, [])
        self.assertTrue(all(any((r["at"], r["rel"], r["value"]) == h and r["class"] == "REFUSED" for r in res) for h in FOUND), "the three cases found through the installer were not all run and refused")

    def test_install_build_folder(self): self.whole_build("install")
    def test_check_build_folder(self): self.whole_build("check")

    FIXED = re.compile(r"/(install\.lock|switch\.json|last-switch\.json|log\.jsonl|MANIFEST\.json|last-sync\.json)$")
    TEMP = re.compile(r"(\.tmp-P-R$|\.praxis-new-P-R$|/\.praxis-staging(/[^/]+)?$|/\.praxis-staging/[^/]+/P-R(/[^/]+)?$|/\.staging-ID$)")

    def special(self, cmd, state):
        """At each name the command opens, creates or locks among the lock, the journal, the last-switch record, the
        log, the sync record, each manifest and each temporary's name, a FIFO, a link and a hard link in turn, put
        right before the call: no open of it may take a second, and the object and the file it leads to must be left
        as they were put. A command that ends 0 must not have needed that name as its own file."""
        ctrls = self.controls(cmd, state); c0 = ctrls[0]; w0 = self.worlds[0]; count, seen, jobs = {}, set(), []
        own = {w0.mask(os.path.relpath(os.path.join(d, n), w0.w)) for d, ds, fs in os.walk(w0.w) for n in fs
               if not os.path.islink(os.path.join(d, n))}   # every ordinary file the control ends with, the lock and the log too
        for e in c0["events"]:
            if not ((e["ev"] == "r" and e["op"] in ("open", "os.open")) or (e["ev"] == "w" and (e["op"] == "os.open-w" or e["op"].startswith("open-") or e["op"] in ("symlink", "mkdir")))): continue
            path = os.path.abspath(e["path"]); k = w0.key(path); count[k] = count.get(k, 0) + 1
            if not (self.FIXED.search(k) or self.TEMP.search(k)) or "/.staging-ID/" in k and not k.endswith("/MANIFEST.json"): continue
            if (k, count[k] > 1) in seen: continue
            seen.add((k, count[k] > 1)); jobs += [(k, count[k], kind) for kind in ("fifo", "symlink", "hardlink")]
        def work(w, job):
            k, nth, kind = job; w.restore(state); decoy, placed = w.W / "decoy", w.W / "placed"; decoy.write_bytes(b"decoy\n")
            if placed.exists(): placed.unlink()
            rc, out, ev = w.run(cmd, extra={"SW_SPECIAL": json.dumps({"key": k, "nth": nth, "kind": kind, "decoy": str(decoy), "placed": str(placed)})})
            pe = [e for e in ev if e["ev"] == "placed"]
            if not pe: return None
            path, what = pe[0]["path"], f"{cmd} {state}: a {kind} at {k} (call {nth}, {pe[0]['site']})"
            if any(e["ev"] == "blocked" for e in ev) or rc == -9: return f"{what}: an open of it did not return within a second"
            try:
                s = os.lstat(path)
                ok = stat.S_ISFIFO(s.st_mode) if kind == "fifo" else os.readlink(path) == str(decoy) if kind == "symlink" else s.st_ino == os.lstat(decoy).st_ino
            except OSError: ok = False
            if not ok: return f"{what}: replaced or removed (exit {rc})"
            if decoy.read_bytes() != b"decoy\n": return f"{what}: written through"
            if rc == 0 and w.mask(os.path.relpath(path, w.w)) in own: return f"{what}: the command ended 0 with its own file there a {kind}: {out[-200:]}"
            return None
        bad = [r for r in self.lanes(jobs, work) if r]
        print(f"\n  special objects {cmd} {state}{self.KIND}: {len(jobs) // 3} names, {len(jobs)} runs, {len(bad)} unsafe", end=" ", file=sys.stderr)
        self.assertEqual(bad, [])

    def test_install_special_objects(self): self.special("install", "S2")
    def test_recovery_special_objects(self): self.special("install", "S3")
    def test_rollback_special_objects(self): self.special("rollback", "S2")
    def test_sync_special_objects(self): self.special("sync", "S2")


class SweepsWithABundle(Sweeps):
    """Every sweep above again, in a home whose bundles.yaml lists a bundle."""
    BUNDLE, KIND = True, " (a home with a bundle)"


if __name__ == "__main__":
    unittest.main()
