"""A read-fault sweep, a stop-after-write sweep and one invariant, for a command that writes live files, run with the
instrument of test_sweeps (its INJECT: every Python process the command starts is instrumented the same way).

- faults: each read occurrence of the control run (lstat, stat, listdir, scandir, readlink, a file opened for reading,
  a program's answer), faulted alone: it fails (EIO; ENOENT for a look, which must not read as absent; exit 1 and
  nothing for a program) and, where an answer can be cut (a listing, a link, a file's bytes, a program's output), it
  answers nothing and half. A run that then ends 0 must leave the world as the control run does, and not after a
  failed call; a run that ends non-zero must leave the world as it was, or a state the next plain run of the same
  command completes as the control does; no run may write after the fault what the control did not write.
- stops: the command is killed right after each of its writes and renames (the temporaries' own writes are not
  stops); the same command run again must end as the control does.
- the invariant, checked after every run: invariant(world) returns [] (everything the command does not own is byte for
  byte as before).

Each sweep says what it covered, with counts printed from the runs. Standard library only."""
import hashlib, json, os, re, shutil, stat, subprocess, sys, tempfile, threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sweeps import INJECT as _INJECT  # noqa: E402

# The same instrument, with core/tools named as a place of the code under test too (the connections rule and the
# knowledge connector live there), so that a call made there is attributed to its line.
_CUT = 'CUT = (os.sep + "adapters" + os.sep, os.sep + "extensions" + os.sep)'
assert _CUT in _INJECT
INJECT = _INJECT.replace(_CUT, 'CUT = (os.sep + "adapters" + os.sep, os.sep + "extensions" + os.sep, os.sep + "core" + os.sep + "tools" + os.sep)')

LANES = int(os.environ.get("PRAXIS_SWEEP_LANES") or 2)
TREE = Path(__file__).resolve().parents[1]
# Reads whose answer is only shown (a line said, nothing decided): a failure there may end in success. Each such line
# carries the comment "# shown only"; keyed as the instrument names a call site.
INFO = {f"{f.relative_to(TREE / base).as_posix()}:{i}" for base in ("adapters", "extensions", "core/tools")
        for f in sorted((TREE / base).rglob("*.py")) if "tests" not in f.parts
        for i, l in enumerate(f.read_text().splitlines(), 1) if "# shown only" in l}
OWN = tuple({sys.base_prefix + os.sep, os.path.realpath(sys.base_prefix) + os.sep})
def wkey(op, path, w):
    """A write as compared with the control's: the world's path masked, and the parts that differ from run to run
    (an installation's id, a process id and its random suffix) masked as test_sweeps masks them."""
    t = path.replace(str(w), "W"); t = re.sub(r"\d{8}T\d{6}Z-[0-9a-f]{12}(?:-\d+)?", "ID", t)
    t = re.sub(r"-setup-\d+", "-setup-P", t); t = re.sub(r"/\d+-[0-9a-f]{8}\b", "/P-R", t); return op, re.sub(r"-\d+-[0-9a-f]{8}\b", "-P-R", t)


LEFT = re.compile(r"\.praxis-new-|\.praxis-staging|\.praxis-tmp")


def listing(root, ignore=()):
    out = {}
    for d, dirs, files in os.walk(root):
        for n in dirs + files:
            p = os.path.join(d, n); rel = os.path.relpath(p, root)
            if LEFT.search(rel) or "/.git/" in f"/{rel}/" and not rel.endswith(".git") or any(rel == x or rel.startswith(x + "/") for x in ignore): continue
            s = os.lstat(p)
            if stat.S_ISLNK(s.st_mode): out[rel] = ("l", os.readlink(p))
            elif stat.S_ISDIR(s.st_mode): out[rel] = ("d",)
            else: out[rel] = ("f", stat.S_IMODE(s.st_mode), hashlib.sha256(Path(p).read_bytes()).hexdigest())
        dirs[:] = [x for x in dirs if not os.path.islink(os.path.join(d, x)) and x != ".git"]
    return out


class Sweep:
    """make(world_dir) builds the world (HOME is world_dir/user); argv(world_dir) is the command; env(world_dir) adds
    to its environment; invariant(world_dir) -> [problems]."""

    def __init__(self, name, make, argv, invariant, env=None, ignore=(), only=None, view=None):
        """ignore: paths under the world (relative) left out of every comparison: a cache the command rebuilds.
        only(event): the reads faulted and the writes stopped after (default: every one); the bound is said by the caller.
        view(world): what is compared with the control's end (default: the world's listing)."""
        self.name, self.make, self.argv, self.invariant, self.extra, self.ignore = name, make, argv, invariant, env or (lambda w: {}), tuple(ignore)
        self.only = only or (lambda e: True); self.view = view
        self.tmp = tempfile.TemporaryDirectory(); base = Path(self.tmp.name).resolve(); self.lanes = []
        for i in range(LANES):
            L = base / f"lane-{i}"; (L / "half").mkdir(parents=True); w = L / "w"; w.mkdir(); make(w)
            shutil.copytree(w, L / "start", symlinks=True)
            inj = L / "inject.py"; inj.write_text(INJECT); pyw = L / "pyw"
            pyw.write_text(f"#!/bin/sh\nexec {sys.executable} -I -B {inj} \"$@\"\n"); pyw.chmod(0o755)
            self.lanes.append(L)

    def close(self):
        self.tmp.cleanup()

    def restore(self, L):
        shutil.rmtree(L / "w"); shutil.copytree(L / "start", L / "w", symlinks=True)

    def run(self, L, at=0, mode="", stopw=0, every=False, inject=True):
        w = L / "w"; cnt, lg = L / "count", L / "events.jsonl"; cnt.write_text("0 0".ljust(40)); lg.write_text("")
        env = {"HOME": str(w / "user"), "USER": "tester", "PATH": f"{w / 'bin'}:/usr/bin:/bin", "LANG": "en_GB.UTF-8", "TMPDIR": str(L / "half"),
               "SW_COUNT": str(cnt), "SW_LOG": str(lg), "SW_AT": str(at), "SW_MODE": mode, "SW_STOPW": str(stopw), "SW_ALL": "1" if every else "",
               "SW_HALF": str(L / "half"), "SW_PY": sys.executable, "SW_PYW": str(L / "pyw"), "SW_WORLD": str(w), "SW_ASIDE": str(L / "aside"),
               **self.extra(w)}
        r = subprocess.run(([str(L / "pyw")] if inject else [sys.executable, "-I", "-B"]) + [str(x) for x in self.argv(w)],
                           capture_output=True, text=True, env=env, timeout=600, start_new_session=True)
        ev = [json.loads(l) for l in lg.read_text().splitlines()] if inject else []
        return r.returncode, r.stdout + r.stderr, ev

    def look(self, L):
        return self.view(L / "w") if self.view else listing(L / "w", self.ignore)

    def lanes_run(self, jobs, work):
        out, lock = [], threading.Lock()
        def lane(i):
            for job in jobs[i::LANES]:
                r = work(self.lanes[i], job)
                with lock: out.extend(r)
        ts = [threading.Thread(target=lane, args=(i,)) for i in range(LANES)]
        [t.start() for t in ts]; [t.join() for t in ts]
        return out

    def control(self):
        res = []
        for L in self.lanes:
            self.restore(L); rc, out, ev = self.run(L, every=True)
            res.append({"rc": rc, "out": out, "final": self.look(L), "ev": ev, "wkeys": {wkey(e["op"], e["path"], L / "w") for e in ev if e["ev"] == "w"}})
        assert all(r["rc"] == 0 for r in res), res[0]["out"]   # each lane's own control: its paths are its own
        return res

    def faults(self):
        ctrl = self.control(); reads = [e for e in ctrl[0]["ev"] if e["ev"] == "r"]; jobs = []
        L0 = self.lanes[0]
        for e in reads:
            if not self.only(e): continue
            path = e.get("path") or ""
            if e["site"] == "?" or path.startswith(OWN): continue   # the interpreter's own: starting the script, its own files
            there = path.startswith(str(L0 / "w")) and all(os.path.lexists(path.replace(str(L0 / "w"), str(L0 / x), 1)) for x in ("start", "w"))
            modes = (["fail", "empty", "half"] if e["op"] == "run" else ["EIO"] + (["ENOENT"] if there else []) if e["op"] in ("lstat", "stat")
                     else ["EIO", "empty", "half"])   # ENOENT only where the path is there, before and after: there it is a lie
            jobs += [(e["n"], m) for m in modes]
        def work(L, job):
            n, mode = job; c = ctrl[self.lanes.index(L)]; self.restore(L); before = listing(L / "w", self.ignore)
            rc, out, ev = self.run(L, at=n, mode=mode)
            fi = next((i for i, e in enumerate(ev) if e["ev"] == "fault"), None)
            if fi is None: return []
            what = f"{self.name} read {n} {mode} at {ev[fi]['site']} ({ev[fi].get('path', '')[-70:]})"; bad = [f"{what}: {x}" for x in self.invariant(L / "w")]
            extra = [e for e in ev[fi + 1:] if e["ev"] == "w" and wkey(e["op"], e["path"], L / "w") not in c["wkeys"] and not LEFT.search(e["path"])]
            if extra: bad.append(f"{what}: wrote after the fault what the control did not: {[e['path'][-60:] for e in extra][:3]}")
            if rc == 0:
                if self.look(L) != c["final"]: bad.append(f"{what}: ended 0 with a world unlike the control's")
                elif mode in ("EIO", "ENOENT", "fail") and ev[fi]["site"].split(" > ")[0] not in INFO: bad.append(f"{what}: ended 0 after a failed read")
            elif listing(L / "w", self.ignore) != before:
                rc2, out2, _ = self.run(L, inject=False)
                if rc2 != 0 or self.look(L) != c["final"]: bad.append(f"{what}: stopped ({rc}), and the next plain run did not end as the control ({rc2}): {out2[-200:]}")
                bad += [f"{what} then rerun: {x}" for x in self.invariant(L / "w")]
            return bad
        bad = self.lanes_run(jobs, work)
        return len(reads), len(jobs), bad

    def stops(self):
        ctrl = self.control()
        ms = [e["m"] for e in ctrl[0]["ev"] if e["ev"] == "w" and self.only(e) and (not LEFT.search(e["path"]) or e["op"] in ("rename", "replace", "rename-one-step"))]
        def work(L, m):
            c = ctrl[self.lanes.index(L)]; self.restore(L); rc, out, ev = self.run(L, stopw=m); what = f"{self.name} stopped after write {m}"
            if rc != -9: return [f"{what}: the stop did not happen ({rc})"]
            bad = [f"{what}: {x}" for x in self.invariant(L / "w")]
            rc2, out2, _ = self.run(L, inject=False)
            if rc2 != 0 or self.look(L) != c["final"]: bad.append(f"{what}: the same command again did not end as the control ({rc2}): {out2[-300:]}")
            return bad + [f"{what} then rerun: {x}" for x in self.invariant(L / "w")]
        return len(ms), self.lanes_run(ms, work)
