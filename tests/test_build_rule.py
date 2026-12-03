"""The rule of the build phase, swept by moment, name and value through px install and px install --check.

The rule (adapters/install.py, Built): one predicate decides whether an entry of the build folder is this run's own, at
every look that leads to keeping, replacing, placing or removing it. A file: a plain file of one link with the bytes
and mode recorded for it, this user's, with the flags it was created with and no extended access-control list. A
folder: the one this run created there (device and inode), with the mode and flags it was created with, this user's,
no extended access-control list. Anything else keeps the folder, named.

This sweep puts another program's change at each such moment, on each name the build holds then, with each value, and
lets the command go on:

- moments: every step boundary while the build folder exists (each stop_at hook); inside Built.replace, before its first
  look and before its last look; inside the clean-up (Built.discard), before each read of a file after its comparison
  found nothing, and before each folder's removal; right after the placing rename, before anything else; inside
  Built.mkdir and at the build folder's creation, between the folder's creation and the look that takes its identity.
- names: the build folder itself, each folder and each file the record holds at that moment (the destination and its
  folder inside a replacement; the file or folder about to go inside the clean-up; the folder just made inside mkdir).
- values: a file's bytes, its mode, an access-control entry, a flag (nodump); a folder's mode, an access-control entry,
  a flag; inside mkdir, another program's empty folder renamed in with another mode, with an access-control entry, or
  with a flag.

Each run is classified: REFUSED (safe: a refusal that names the folder where what was put now is, the value there as
put, current and previous unchanged), or ACCEPTED (it ended 0), CLOBBERED (what was put is gone or not as put),
SWITCHED (current or previous moved), UNNAMED (the refusal does not name where it is); NOT-REACHED when the moment did
not come in that command. Totals are printed by moment, by name and by value.

Not swept here, stated: a change of owner or group (needs another user); extended attributes and times (neither
compared nor preserved: the rule says so); another program's empty folder of this user's with exactly the mode asked,
no flags and no access-control list renamed in at a folder's creation (it cannot be told from the folder made, and is
empty and as asked); a change made after a step's last look and before its own rename, unlink or rmdir (the declared
intervals); a change made and undone between two looks.

Bounded by default (a few minutes); PRAXIS_SWEEP_FULL=1 takes every name at every moment with every value. Standard
library only, macOS (access-control entries and flags are put with chmod +a and chflags)."""
import io, os, shutil, stat, subprocess, sys, unittest
from contextlib import redirect_stderr
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_install as T  # noqa: E402

install, compose = T.install, T.compose
FULL = os.environ.get("PRAXIS_SWEEP_FULL") == "1"
UNSAFE = ("ACCEPTED", "CLOBBERED", "SWITCHED", "UNNAMED")
FILE_VALUES, DIR_VALUES, SWAP_VALUES = ("bytes", "mode", "acl", "flag"), ("mode", "acl", "flag"), ("swap-mode", "swap-acl", "swap-flag")
NODUMP = getattr(stat, "UF_NODUMP", 1)
PARA = b"\nA paragraph of another program's.\n"


def asked_dir_mode():
    u = os.umask(0); os.umask(u); return 0o755 & ~u


def acl(path):
    return len(subprocess.run(["/bin/ls", "-led", str(path)], capture_output=True, text=True).stdout.splitlines()) > 1


def look(p):
    s = os.lstat(p)
    data = Path(p).read_bytes() if stat.S_ISREG(s.st_mode) else None
    return {"ino": (s.st_dev, s.st_ino), "fmt": stat.S_IFMT(s.st_mode), "mode": stat.S_IMODE(s.st_mode),
            "flags": getattr(s, "st_flags", 0), "acl": acl(p), "data": data}


class Probe:
    """The hooks: each moment of one command (in order), with what the record holds then; at the moment asked for, the
    value put on the name asked for."""

    def __init__(self, world, want=None):
        self.w, self.want, self.moments, self.put, self.rec = world, want, [], None, None
        self.replacing, self.reads, self.discarding, self.compared, self.dreads = [], {}, False, False, {}
        self.unlinked, self.removed, self.step_open = 0, 0, False

    def where(self, fd):
        d = os.fstat(fd)
        for rel, ident in self.rec.dirs.items():
            if ident == (d.st_dev, d.st_ino): return rel
        return None

    def moment(self, key, names, path_of=None):
        """A moment: listed, and when it is the one asked for, the value put."""
        self.moments.append((key, names))
        if self.want and self.put is None and key == self.want["at"] and self.want["rel"] in [n for n, _ in names]:
            rel = self.want["rel"]; kind = dict(names)[rel]
            p = path_of(rel) if path_of else (self.rec.path / rel if rel else self.rec.path)
            self.put = apply(p, self.want["value"], kind)

    def entries(self):
        return [("", "dir")] + [(r, "dir") for r in self.rec.dirs if r] + [(r, "file") for r in self.rec.files]

    # stop_at: a step boundary while the build folder exists
    def stop(self, s):
        if self.rec is not None and self.rec.path.name.startswith(".staging-") and os.path.isdir(self.rec.path) and not self.discarding:
            self.moment(("stage", s), self.entries())

    def replace(self, real):
        def replace(rec, p, data):
            self.replacing.append(rec._rel(p)); self.reads[rec._rel(p)] = 0
            try: return real(rec, p, data)
            finally: self.replacing.pop()
        return replace

    def read_at(self, real):
        def read_at(fd, name):
            if self.rec is not None and (self.replacing or (self.discarding and self.compared)):
                parent = self.where(fd); rel = f"{parent}/{name}" if parent else name
                if parent is not None and self.replacing and rel == self.replacing[-1]:
                    self.reads[rel] += 1
                    if self.reads[rel] in (1, 2):
                        self.moment(("replace-first" if self.reads[rel] == 1 else "replace-last", rel), [(rel, "file"), (parent, "dir")])
                elif parent is not None and self.discarding and rel in self.rec.files:
                    self.dreads[rel] = self.dreads.get(rel, 0) + 1
                    self.moment(("discard-read", rel, self.dreads[rel]), [(rel, "file")])
            return real(fd, name)
        return read_at

    def discard(self, real):
        def discard(rec):
            self.discarding, self.compared = True, False
            try: return real(rec)
            finally: self.discarding = False
        return discard

    def differences(self, real):
        def differences(rec):
            r = real(rec)
            if self.discarding: self.compared = True
            return r
        return differences

    # A folder's removal step in the clean-up: it begins at the first folder the clean-up opens once every file is
    # unlinked (or at the rmdir itself when it opens none), in the order the clean-up removes folders (deepest first,
    # the build folder last), and ends at its rmdir. The moment is the beginning of the step, before any look of it.
    def removal_step(self):
        if self.rec is not None and self.discarding and self.unlinked == len(self.rec.files) and not self.step_open:
            order = sorted((d for d in self.rec.dirs if d), key=lambda r: (-r.count("/"), r)) + [""]
            if self.removed < len(order):
                rel = order[self.removed]; self.step_open = True; self.moment(("rmdir", rel), [(rel, "dir")])

    def folder(self, real):
        def folder(rec, rel):
            self.removal_step(); return real(rec, rel)
        return folder

    def unlink(self, real):
        def unlink(path, *a, dir_fd=None, **k):
            r = real(path, *a, dir_fd=dir_fd, **k) if dir_fd is not None else real(path, *a, **k)
            if self.rec is not None and self.discarding: self.unlinked += 1
            return r
        return unlink

    def rmdir(self, real):
        def rmdir(path, *a, dir_fd=None, **k):
            self.removal_step()
            r = real(path, *a, dir_fd=dir_fd, **k) if dir_fd is not None else real(path, *a, **k)
            if self.rec is not None and self.discarding: self.step_open = False; self.removed += 1
            return r
        return rmdir

    def mkdir(self, real):
        def mkdir(path, *a, dir_fd=None, **k):
            r = real(path, *a, dir_fd=dir_fd, **k) if dir_fd is not None else real(path, *a, **k)
            if dir_fd is not None and self.rec is not None:
                parent = self.where(dir_fd)
                if parent is not None:
                    rel = f"{parent}/{path}" if parent else str(path)
                    self.moment(("mkdir", rel), [(rel, "new")], lambda r_: (path, dir_fd))
            elif dir_fd is None and os.path.basename(str(path)).startswith(".staging-") and Path(path).parent == self.w.root:
                self.moment(("mkdir", ""), [("", "new")], lambda r_: (str(path), None))
            return r
        return mkdir

    def rename_new(self, real):
        def rename_new(a, b):
            r = real(a, b)
            if os.path.basename(str(a)).startswith(".staging-") and self.rec is not None:
                self.moment(("placed",), self.entries(), lambda rel: Path(b) / rel if rel else Path(b))
            return r
        return rename_new


def apply(p, value, kind):
    """Put `value` at p (a file, a folder, or for a folder just made, (name, folder descriptor)); return where it is
    and what it looks like then."""
    if kind == "new":
        name, dfd = p; foreign = Path(os.environ["SWEEP_OUTSIDE"]) / f"foreign-{os.getpid()}-{len(os.listdir(os.environ['SWEEP_OUTSIDE']))}"
        os.mkdir(foreign); os.chmod(foreign, 0o777 if value == "swap-mode" else asked_dir_mode())
        if value == "swap-acl": subprocess.run(["/bin/chmod", "+a", "everyone allow add_file", str(foreign)], check=True)
        if value == "swap-flag": os.chflags(foreign, NODUMP)
        seen = look(foreign)
        if dfd is None: os.rmdir(name); os.rename(foreign, name)
        else: os.rmdir(name, dir_fd=dfd); os.rename(foreign, name, dst_dir_fd=dfd)
        return seen
    p = Path(p)
    if value == "bytes":
        with open(p, "ab") as h: h.write(PARA)
    elif value == "mode": os.chmod(p, 0o600 if kind == "file" else 0o777)
    elif value == "acl": subprocess.run(["/bin/chmod", "+a", "everyone allow write,append" if kind == "file" else "everyone allow add_file", str(p)], check=True)
    elif value == "flag": os.chflags(p, os.lstat(p).st_flags | NODUMP)
    return look(p)


def World(with_bundle=False):
    """The world one sweep runs in (a fixture made here, so that the test loader does not take it for a test)."""
    class World_(T.Fixture):
        """The fixture's source and home, with a loader and a skill whose private rules are installed as a copy (manifest
        mode), so that every kind of write the build makes is reached; with_bundle: also a bundle listed in bundles.yaml
        (a skill citing its reference); a first installation, then a new source commit."""

        def runTest(self): pass

        def __init__(self):
            super().__init__("runTest"); self.setUp()
            (self.src / "core/skills/gamma").mkdir(); (self.src / "core/skills/gamma/SKILL.md").write_text(T.SKILL.format(name="gamma"))
            T.git(self.src, "add", "-A"); T.git(self.src, "commit", "-qm", "gamma")
            (self.home / "skills/gamma").mkdir(); (self.home / "skills/gamma/rules.private.md").write_text("# Private\n\n## Notes\n\nGamma's own.\n")
            (self.home / "skills/gamma/placement.yaml").write_text("mode: manifest\n")
            if with_bundle:
                (self.src / "core/tools/check_bundle.py").write_bytes((T.TREE / "core/tools/check_bundle.py").read_bytes())
                T.git(self.src, "add", "-A"); T.git(self.src, "commit", "-qm", "the bundle checker")
                k = self.home / "bundles/kit"; (k / "skills/kit-step").mkdir(parents=True); (k / "references").mkdir()   # a home with a bundle
                (k / "bundle.md").write_text("---\nbundle:\n  name: kit\n  version: 0.1.0\n  description: A made-up bundle for the sweep.\nscope: private\n"
                                             "includes: []\nneeds:\n  tools: []\n---\n\nStart from kit-step.\n")
                (k / "skills/kit-step/SKILL.md").write_text(T.SKILL.format(name="kit-step").replace("scope: public", "scope: private")
                                                            .replace("1. Read `references/steps.md`.", "1. Read {ref:kit-notes}."))
                (k / "references/kit-notes.md").write_text("# Kit notes\n\nShared.\n")
                (self.home / "bundles.yaml").write_text('bundles:\n  kit:\n    version: "0.1.0"\n    scope: "private"\n    source: "folder:kit"\n'
                                                        '    commit: null\n    sha256: "-"\n    added: "2026-11-28"\n    by: "test"\n')
            (self.home / "context/loaders/lens").mkdir(parents=True)
            (self.home / "context/loaders/lens/LOADER.md").write_text("---\nname: lens\n---\n# Lens\n\nLoad the lens context.\n")
            self.commit_home("gamma and a loader"); rc, out = self.run_install(); assert rc == 0, (rc, out)
            T.git(self.src, "commit", "-q", "--allow-empty", "-m", "second")
            base = Path(self.tmp.name); self.saved = base / "saved"; self.kept = base / "kept"; self.kept.mkdir()
            self.outside = base / "outside"; self.outside.mkdir(); os.environ["SWEEP_OUTSIDE"] = str(self.outside)
            self.places = [self.root, self.home / ".claude", self.home / ".agents", self.home / "bin", self.user]
            for i, d in enumerate(self.places):
                if os.path.lexists(d): shutil.copytree(d, self.saved / str(i), symlinks=True)
            self.before = self.state()

        def state(self):
            r = self.root
            return (os.readlink(r / "current"), os.readlink(r / "previous") if os.path.lexists(r / "previous") else None,
                    sorted(os.listdir(r / "installs")), os.path.lexists(r / "switch.json"))

        def restore(self):
            for i, d in enumerate(self.places):
                if os.path.lexists(d): unflag(d); shutil.rmtree(d)
                if (self.saved / str(i)).exists(): shutil.copytree(self.saved / str(i), d, symlinks=True)

        def run(self, cmd, want=None):
            """One command with the hooks; (answer, printed, probe)."""
            pr = Probe(self, want)
            I, B = install, install.Built
            saved = {"stop_at": install.stop_at, "rename_new": install.plainfile.rename_new, "init": B.__dict__["__init__"],
                     "replace": B.__dict__["replace"], "read_at": B.__dict__["_read_at"], "discard": B.__dict__["discard"],
                     "differences": B.__dict__["differences"], "folder": B.__dict__["_folder"], "mkdir": os.mkdir, "rmdir": os.rmdir,
                     "unlink": os.unlink}
            real_stop = install.stop_at
            def stop(s):
                pr.stop(s)
                if cmd == "install-fail" and s == "validated": raise install.InstallError("an injected failure after validation")
                real_stop(s)
            def init(rec, path):
                pr.rec = rec; saved["init"](rec, path)
            I.stop_at = stop; I.plainfile.rename_new = pr.rename_new(saved["rename_new"]); B.__init__ = init
            B.replace = pr.replace(saved["replace"]); B._read_at = staticmethod(pr.read_at(saved["read_at"].__func__))
            B.discard = pr.discard(saved["discard"]); B.differences = pr.differences(saved["differences"])
            os.mkdir = pr.mkdir(saved["mkdir"]); os.rmdir = pr.rmdir(saved["rmdir"]); os.unlink = pr.unlink(saved["unlink"])
            B._folder = pr.folder(saved["folder"])
            try:
                with redirect_stderr(io.StringIO()): rc, out = self.run_install(check_only=(cmd == "check"))
            finally:
                I.stop_at = saved["stop_at"]; I.plainfile.rename_new = saved["rename_new"]; B.__init__ = saved["init"]
                B.replace = saved["replace"]; B._read_at = saved["read_at"]; B.discard = saved["discard"]; B.differences = saved["differences"]
                os.mkdir, os.rmdir, os.unlink = saved["mkdir"], saved["rmdir"], saved["unlink"]; B._folder = saved["folder"]
            return rc, out, pr

        def case(self, cmd, at, rel, value):
            rc, out, pr = self.run(cmd, {"at": at, "rel": rel, "value": value})
            r = {"cmd": cmd, "at": at, "rel": rel, "value": value, "said": str(rc)[:300] if rc else out.strip()[-200:]}
            if pr.put is None: r["class"] = "NOT-REACHED"
            else:
                found = find(Path(self.tmp.name), pr.put["ino"])
                if self.state() != self.before: r["class"] = "SWITCHED"
                elif rc == 0: r["class"] = "ACCEPTED"
                elif found is None or {k: v for k, v in look(found).items()} != pr.put: r["class"] = "CLOBBERED"
                elif not any(str(q) in str(rc) for q in [found, *found.parents] if q != Path(self.tmp.name) and self.root in q.parents):
                    r["class"] = "UNNAMED"
                else: r["class"] = "REFUSED"
                r["found"] = str(found)
            changed = self.state() != self.before
            for n in os.listdir(self.root):
                if n.startswith(".staging-"): shutil.move(str(self.root / n), str(self.kept / f"{len(os.listdir(self.kept))}-{n}"))
            if changed: self.restore()
            return r
    return World_()


def unflag(d):
    for dp, ds, fs in os.walk(d):
        for n in ds + fs:
            try: os.chflags(os.path.join(dp, n), 0, follow_symlinks=False)
            except OSError: pass


def find(base, ino):
    for dp, ds, fs in os.walk(base):
        for n in ds + fs:
            p = os.path.join(dp, n)
            try: s = os.lstat(p)
            except OSError: continue
            if (s.st_dev, s.st_ino) == ino: return Path(p)
    return None


def cases_of(moments, cmd):
    """Every (moment, name, value) of one command's moments; bounded unless FULL: at each step boundary the build
    folder, the last folder and the last file recorded then, one value each in turn; every in-step moment once per
    name with every value, inside the clean-up and inside mkdir the first, the last and one in the middle."""
    out, seen = [], set()
    groups = {}
    for key, names in moments:
        if key in seen: continue
        seen.add(key); groups.setdefault(key[0], []).append((key, names))
    for kind, ms in groups.items():
        if not FULL and kind in ("discard-read", "rmdir", "mkdir"):
            ms = [ms[0], ms[len(ms) // 2], ms[-1]] if len(ms) > 2 else ms
        for i, (key, names) in enumerate(ms):
            pick = names
            if not FULL and kind in ("stage", "placed"):
                dirs = [n for n in names if n[1] == "dir" and n[0]]; files = [n for n in names if n[1] == "file"]
                pick = [names[0]] + dirs[-1:] + files[-1:]
            for rel, k in pick:
                vals = SWAP_VALUES if k == "new" else FILE_VALUES if k == "file" else DIR_VALUES
                if not FULL and kind in ("stage", "placed"): vals = [vals[(i + len(rel)) % len(vals)]]
                out += [(cmd, key, rel, v) for v in vals]
    return out


def sweep(w, cmds=("install", "check", "install-fail")):
    res, listed = [], {}
    for cmd in cmds:
        rc, out, pr = w.run(cmd)                                      # the control: every moment, nothing put
        listed[cmd] = [m for m in pr.moments]
        if w.state() != w.before: w.restore()                         # the control install switched: back to the start
        want_kinds = ("discard-read", "rmdir") if cmd == "install-fail" else None
        for c in cases_of(pr.moments, cmd):
            if want_kinds and c[1][0] not in want_kinds: continue
            res.append(w.case(*c))
    return res, listed


def totals(res):
    lines = []
    for label, key in (("moment", lambda r: r["at"][0]), ("name", lambda r: "build folder" if r["rel"] == "" else ("folder" if "." not in Path(r["rel"]).name else "file")),
                       ("value", lambda r: r["value"]), ("command", lambda r: r["cmd"])):
        t = {}
        for r in res:
            x = t.setdefault(key(r), [0, 0, 0]); x[0] += 1; x[1] += r["class"] in UNSAFE; x[2] += r["class"] == "NOT-REACHED"
        lines.append(f"by {label}: " + ", ".join(f"{k} {n} runs/{u} unsafe" + (f"/{nr} not reached" if nr else "") for k, (n, u, nr) in t.items()))
    cls = {}
    for r in res: cls[r["class"]] = cls.get(r["class"], 0) + 1
    return lines + ["classes: " + ", ".join(f"{k} {v}" for k, v in sorted(cls.items()))]


@unittest.skipUnless(sys.platform == "darwin", "access-control entries and flags are put with macOS commands")
class TheBuildRule(unittest.TestCase):
    def test_every_look_that_keeps_replaces_places_or_removes_uses_the_one_predicate(self): self.rule(False)
    def test_the_same_with_a_bundle_listed(self): self.rule(True)

    def rule(self, with_bundle):
        w = World(with_bundle)
        try:
            res, listed = sweep(w)
            bad = [r for r in res if r["class"] in UNSAFE]
            kinds = sorted({m[0][0] for ms in listed.values() for m in ms})
            print(f"\n  build rule ({'full' if FULL else 'bounded'}{', a home with a bundle' if with_bundle else ''}): {len(res)} runs, {len(bad)} unsafe; moments seen: {', '.join(kinds)}", file=sys.stderr)
            for line in totals(res): print("  " + line, file=sys.stderr)
            for r in bad[:15]: print(f"  UNSAFE {r}", file=sys.stderr)
            if os.environ.get("PRAXIS_SWEEP_LOG"):
                import json
                with open(os.environ["PRAXIS_SWEEP_LOG"], "w") as f:
                    for r in res: f.write(json.dumps({**r, "at": list(r["at"])}) + "\n")
            self.assertEqual(bad, [])
        finally:
            unflag(w.tmp.name); w.tearDown()


if __name__ == "__main__":
    unittest.main()
