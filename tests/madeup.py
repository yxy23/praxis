"""A made-up world for the plumbing, connect and setup tests: a made-up HOME in a temporary folder, a PATH that holds
only stand-in programs (each appends its arguments to calls.log and answers as little as it must), and px run as the
user runs it (`python3 -I -B adapters/praxis_cli.py ...`) with that HOME. Nothing outside the temporary folder is
read for the home or written. Standard library only."""
import hashlib, json, os, shutil, stat, subprocess, sys
from pathlib import Path

TREE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
GIT = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
       "GIT_CONFIG_NOSYSTEM": "1",
       "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "maintenance.auto", "GIT_CONFIG_VALUE_0": "false"}   # no repacking under a copy
ROLE = "---\nid: {id}\nname: {name}\n---\n# {name}\n\n## Responsibility\n\nKeeps the work moving for the principal.\n"
LOGGER = "#!/bin/sh\nprintf '%s\\n' \"{name} $*\" >> \"$STANDIN_LOG\"\n{rest}"


class World:
    def __init__(self, base, tree=TREE):
        self.base = Path(base).resolve(); self.tree = Path(tree); self.user = self.base / "user"; self.user.mkdir()
        self.home = self.user / "Praxis"; self.bin = self.base / "bin"; self.bin.mkdir(); self.log = self.base / "calls.log"
        self.extra = {}
        for name in ("claude", "codex"): self.standin(name)

    def standin(self, name, body=""):
        """A stand-in program on PATH: logs each call to calls.log, then runs `body` (sh)."""
        p = self.bin / name; p.write_text(LOGGER.format(name=name, rest=body)); p.chmod(0o755); return p

    def python_standin(self, name, code, env=None):
        """A stand-in written in Python (`code`), logged the same way first."""
        p = self.bin / name
        p.write_text(f"#!/bin/sh\nprintf '%s\\n' \"{name} $*\" >> \"$STANDIN_LOG\"\nexec {sys.executable} -I -B {self.base / (name + '.py')} \"$@\"\n")
        (self.base / (name + ".py")).write_text(code); p.chmod(0o755); self.extra.update(env or {}); return p

    def calls(self, name=None):
        lines = self.log.read_text().splitlines() if self.log.exists() else []
        return [l for l in lines if name is None or l.split(" ", 1)[0] == name]

    def env(self, **extra):
        return {"HOME": str(self.user), "USER": "tester", "PATH": f"{self.bin}:/usr/bin:/bin", "LANG": "en_GB.UTF-8",
                "STANDIN_LOG": str(self.log), "TMPDIR": str(self.base / "tmp"), **GIT, **self.extra, **extra}

    def run(self, *argv, cwd=None, input=None, **extra):
        (self.base / "tmp").mkdir(exist_ok=True); record = os.environ.get("PRAXIS_TRANSCRIPT")
        before = self.listing() if record else None
        r = subprocess.run(list(map(str, argv)), capture_output=True, text=True, env=self.env(**extra), cwd=cwd, input=input, timeout=900)
        if record: self.transcribe(record, argv, r.returncode, World.written(before, self.listing()))
        return r.returncode, r.stdout + r.stderr

    def transcribe(self, record, argv, rc, written):
        """With PRAXIS_TRANSCRIPT=FILE: one JSON line per command run: the test, the command (paths shown from HOME), its
        exit code and every path under the made-up HOME it created, changed or removed."""
        import inspect
        case = next((f"{type(f.frame.f_locals.get('self')).__name__}.{f.function}" for f in inspect.stack() if f.function.startswith("test")), "?")
        show = lambda x: str(x).replace(str(self.user), "~").replace(sys.executable, "python3")
        args = [show(a) for a in argv]
        if len(args) > 3 and args[:3] == ["python3", "-I", "-B"]: args = (["px"] if args[3].endswith("adapters/praxis_cli.py") else [args[3].split("/", 1)[-1]]) + args[4:]
        with open(record, "a") as fh: fh.write(json.dumps({"case": case, "command": args, "exit": rc, "written": written}) + "\n")

    def px(self, *a, input=None, **extra):
        return self.run(sys.executable, "-I", "-B", self.tree / "adapters/praxis_cli.py", *a, input=input, **extra)

    def git(self, repo, *a):
        return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, env=self.env())

    def make_home(self, home=None, maps=None, primary=False, name="Alex", git=False):
        """A small home: one role (coordinator, `name`), its registry entry, the principal's names and `maps`
        ({file under bots/: text})."""
        h = Path(home or self.home)
        for d in ("roles/coordinator", "bots", "context", "memory", "state"): (h / d).mkdir(parents=True, exist_ok=True)
        (h / "praxis.yaml").write_text(f"home: {h}\nprincipal:\n  name: Robin\n  full_name: Robin Example\n  they: they\n  their: their\n  machine: desk\n")
        (h / "roles/coordinator/ROLE.md").write_text(ROLE.format(id="coordinator", name=name))
        (h / "roles/registry.yaml").write_text(f"roles:\n  - id: coordinator\n    name: {name}\n    skills: []\n    loaders: []\n")
        (h / "context/ENTRY.md").write_text("# Entry\n\nRead this first.\n")
        for f, t in (maps or {}).items(): (h / "bots" / f).write_text(t)
        if primary: (h / "state/primary").write_text("This machine is the primary one.\n")
        if git:
            (h / ".gitignore").write_text("state/\nbin/\n.claude/\n.agents/\nAGENTS.md\nCLAUDE.md\n")
            self.git(h, "init", "-q", "-b", "main"); self.git(h, "add", "-A"); self.git(h, "commit", "-qm", "home")
        return h

    def source(self):
        """An installable copy of this tree: its files (not .git, not caches) in a git repository on main, as a clone."""
        src = self.user / "praxis-source"
        shutil.copytree(self.tree, src, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"))
        self.git(src, "init", "-q", "-b", "main"); self.git(src, "add", "-A"); self.git(src, "commit", "-qm", "source")
        self.tree = src; return src

    def installed_home(self, maps=None, primary=True):
        """A home committed and installed from source() (which px is then run from), and synced once."""
        if self.tree == TREE: self.source()
        h = self.make_home(maps=maps, primary=primary)
        with open(h / "praxis.yaml", "a") as f: f.write(f"install:\n  root: ~/.local/share/praxis/install\n  source: {self.tree}\n")
        (h / ".gitignore").write_text("state/\nbin/\n.claude/\n.agents/\nAGENTS.md\nCLAUDE.md\n")
        self.git(h, "init", "-q", "-b", "main"); self.git(h, "add", "-A"); self.git(h, "commit", "-qm", "home")
        for cmd in (("install", "--by", "tester"), ("sync",)):
            rc, out = self.px(*cmd)
            assert rc == 0, (cmd, out)
        return h

    def current(self):
        """The id and home commit of the current installation."""
        cur = self.user / ".local/share/praxis/install/current"
        if not cur.is_symlink(): return None, None
        m = json.loads((cur / "MANIFEST.json").read_text()); return m["id"], m.get("home_commit")

    def head(self, repo=None):
        return self.git(repo or self.home, "rev-parse", "HEAD").stdout.strip()

    def listing(self, root=None):
        """{relative path: (kind, sha256 or link target, mode)} of everything under the made-up HOME (or `root`)."""
        root = Path(root or self.user); out = {}
        for d, dirs, files in os.walk(root):
            for n in dirs + files:
                p = Path(d) / n; rel = p.relative_to(root).as_posix(); s = os.lstat(p)
                if "/.git/" in f"/{rel}/" and not rel.endswith("/.git"): continue
                if stat.S_ISLNK(s.st_mode): out[rel] = ("link", os.readlink(p), 0)
                elif stat.S_ISDIR(s.st_mode): out[rel] = ("dir", "", stat.S_IMODE(s.st_mode))
                else: out[rel] = ("file", hashlib.sha256(p.read_bytes()).hexdigest(), stat.S_IMODE(s.st_mode))
            dirs[:] = [x for x in dirs if not os.path.islink(os.path.join(d, x)) and x != ".git"]
        return out

    @staticmethod
    def written(before, after):
        """The paths created, changed or removed between two listings, sorted."""
        return sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))


def hermes_standin(world):
    """The Hermes stand-in of test_hermes_build (profile list, show, create, config set and get), profiles under
    <base>/hermes."""
    from test_hermes_build import STANDIN
    (world.base / "hermes/profiles").mkdir(parents=True, exist_ok=True)
    return world.python_standin("hermes", STANDIN, {"FAKE_HERMES": str(world.base / "hermes")})
