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
- build folder: two cases the foreign-state steps pass over, through px install and px install --check: ordinary
  foreign text right after the build creates its manifest, at the manifest and at a file it lists. The text must be
  there afterwards, the command must refuse naming the folder it keeps, and current and previous must be unchanged;
  what this leaves out is printed with the counts.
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
import builtins, errno, io, json, os, signal, subprocess, sys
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
            try: log({"ev": "fault" if n == AT else "r", "n": n, "op": name, "site": site(), "path": p(a[0]) if a and not isinstance(a[0], int) else ""})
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
        if name in ("symlink", "mkdir"): special(name, a[1] if name == "symlink" else a[0], False)
        r = f(*a, **k); wrote(name, a[1] if name in ("rename", "replace", "symlink") else a[0]); return r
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
    timed = special("os.open", path, True)
    try:
        if flags & WF: fd = R["open"](path, flags, *a, **k); wrote("os.open-w", path); return fd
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
GIT = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com", "GIT_CONFIG_NOSYSTEM": "1"}
LEFT = re.compile(r"(\.staging-ID|\.praxis-new-|\.tmp-P-R|\.praxis-staging|\.praxis-tmp)")


class World:
    """One made-up world at a fixed path, its states kept as copies to start each run from."""

    def __init__(self, base):
        self.W = base; self.w = base / "w"; self.half = base / "half"; self.half.mkdir(parents=True)
        self.pyw = base / "pyw"; inj = base / "inject.py"; inj.write_text(INJECT)
        self.pyw.write_text(f"#!/bin/sh\nexec {sys.executable} -I -B {inj} \"$@\"\n"); self.pyw.chmod(0o755)
        u = self.w / "user"; self.src, self.home, self.root = u / "praxis-source", u / "Praxis", u / ".local/share/praxis/install"
        for d in ("adapters", "core/tools", "extensions/hermes", "core/skills/alpha/references", "core/skills/beta"): (self.src / d).mkdir(parents=True)
        for f in sorted((TREE / "adapters").iterdir()):
            if f.is_file() and f.suffix in (".py", ".md"): shutil.copyfile(f, self.src / "adapters" / f.name)
        for f in ("check.py", "praxis_home.py", "check_release.py"): shutil.copyfile(TREE / "core/tools" / f, self.src / "core/tools" / f)
        shutil.copyfile(TREE / "extensions/hermes/build.py", self.src / "extensions/hermes/build.py")
        for n in ("alpha", "beta"): (self.src / "core/skills" / n / "SKILL.md").write_text(SKILL.format(n=n))
        (self.src / "core/skills/alpha/references/steps.md").write_text("# Steps\n\nStep one.\n")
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
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); base = Path(cls.tmp.name).resolve(); cls.worlds = [None] * LANES
        def make(i): cls.worlds[i] = World(base / f"lane-{i}")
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
        print(f"\n  faults {cmd} {state}: {len(seen)} call sites, {len(jobs)} runs, {len(bad)} unsafe", end=" ", file=sys.stderr)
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
        print(f"\n  stops {cmd} {state}: {len(ms)} writes, {len(bad)} unsafe", end=" ", file=sys.stderr)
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
        print(f"\n  foreign state {cmd} {state}: {len(seen)} names, {len(jobs)} runs, {len(bad)} unsafe", end=" ", file=sys.stderr)
        self.assertEqual(bad, [])

    def test_install_foreign_state(self): self.foreign("install", "S2")
    def test_recovery_foreign_state(self): self.foreign("install", "S3")
    def test_rollback_foreign_state(self): self.foreign("rollback", "S2")
    def test_sync_foreign_state(self): self.foreign("sync", "S2")

    # The steps above pass over the build folder (every key with the build's ID, and every temporary). Two of its
    # cases, bounded: ordinary foreign text right after the build creates its manifest (the stop_at("manifested")
    # point) at the manifest the run then completes, and at a file the manifest lists, which a refusal's clean-up
    # then reaches. What this still leaves out is printed with the counts.
    BUILD = ("MANIFEST.json", "skills/alpha/SKILL.md")
    NOT_COVERED = ("the build folder's other entries; its folders; links, folders or special objects at these two names (a FIFO, "
                   "a link and a hard link at the manifest are the special-object sweep's); a value put at another moment (during the "
                   "export or the composition, before the manifest exists, when the build takes what is in its folder as its own; "
                   "between the last look and the placing rename; after it); the states other than S2; the interval between a "
                   "step's last look and its rename or unlink")

    def build_folder(self, cmd, state):
        c0 = self.controls(cmd, state)[0]; w0 = self.worlds[0]
        made = [e["m"] for e in c0["writes"] if e["op"] == "os.open-w" and w0.key(e["path"]).endswith("/.staging-ID/MANIFEST.json")]
        self.assertEqual(len(made), 1, f"{cmd} {state}: the control creates its build's manifest once")
        def work(w, rel):
            w.restore(state); pair = lambda: {n: os.readlink(w.root / n) for n in ("current", "previous")}; before = pair()
            data = f"a third value at the build's {rel}, not this build's\n"
            rc, out, ev = w.run(cmd, extra={"SW_PUT_AFTER": str(made[0]), "SW_PUT": json.dumps({"under": rel, "kind": "file", "data": data})})
            put = [e for e in ev if e["ev"] == "put"]; what = f"{cmd} {state}: foreign text at the build folder's {rel}"
            if not put: return f"{what}: not put (the build's manifest was not created)"
            path = put[0]["path"]; stage = path[: -len(rel) - 1]
            try: kept = not os.path.islink(path) and Path(path).read_text() == data
            except OSError: kept = False
            if not kept: return f"{what}: replaced or removed (exit {rc}): {out[-300:]}"
            if rc == 0: return f"{what}: the command ended 0: {out[-300:]}"
            if stage not in out: return f"{what}: the refusal does not name the folder it keeps: {out[-300:]}"
            if pair() != before: return f"{what}: current or previous changed"
            return None
        bad = [r for r in self.lanes(list(self.BUILD), work) if r]
        print(f"\n  build folder {cmd} {state}: {len(self.BUILD)} names, {len(self.BUILD)} runs, {len(bad)} unsafe; not covered: {self.NOT_COVERED}", end=" ", file=sys.stderr)
        self.assertEqual(bad, [])

    def test_install_build_folder(self): self.build_folder("install", "S2")
    def test_check_build_folder(self): self.build_folder("check", "S2")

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
        print(f"\n  special objects {cmd} {state}: {len(jobs) // 3} names, {len(jobs)} runs, {len(bad)} unsafe", end=" ", file=sys.stderr)
        self.assertEqual(bad, [])

    def test_install_special_objects(self): self.special("install", "S2")
    def test_recovery_special_objects(self): self.special("install", "S3")
    def test_rollback_special_objects(self): self.special("rollback", "S2")
    def test_sync_special_objects(self): self.special("sync", "S2")


if __name__ == "__main__":
    unittest.main()
