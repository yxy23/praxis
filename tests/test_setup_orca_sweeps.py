"""The read-fault sweep, the stop-after-write sweep and the invariant (tests/writer_sweep.py) for the writers of the
second series: the Orca generator (pages, its record, the owner's clicks), px connect orca and px disconnect orca, and
px setup. setup's sweep is bounded to the reads and writes made by adapters/setup.py itself: the commands it drives (px
sync, px install, px check, px status) are swept by test_sweeps and test_plumbing_sweeps, and git is not a Python
process the instrument reaches. Standard library only: python3 -m unittest test_setup_orca_sweeps."""
import hashlib, json, os, shutil, subprocess, sys, unittest
from pathlib import Path
from writer_sweep import Sweep, listing, TREE
from test_plumbing_sweeps import home, same_except

HERE = Path(__file__).resolve().parent
MAP = "extension: orca\nbots:\n  - role: coordinator\n    name: Alex\n    route: frontier\nrooms:\n  - {name: Desk, members: [Alex], purpose: the weekly plan}\n"
MODELS = "classes:\n  frontier: {provider: anthropic, program: claude, model: model-f}\n"
CAPS = ["bots.v1"]


def orca_world(w, adopted=True, mapped=True):
    h = home(w, primary=True, maps={"orca.yaml": MAP} if mapped else {"terminal.yaml": "bots:\n  - role: coordinator\n    name: Alex\n"})
    (h / "models.yaml").write_text(MODELS)
    state = w / "orca.json"
    state.write_text(json.dumps({"version": "1.4.273", "ready": True, "capabilities": CAPS, "automations": [],
                                 "bots": [{"id": "id-Alex", "name": "Alex", "agent": "claude"}, {"id": "id-Ned", "name": "Ned", "agent": "claude"}],
                                 "chats": {"Alex": [{"id": "c1", "lastSaid": "hi"}], "Ned": []}}))
    shutil.copyfile(HERE / "fake_orca.py", w / "fake_orca.py")
    o = w / "bin/orca"; o.write_text(f"#!/bin/sh\nexec {sys.executable} -I -B {w / 'fake_orca.py'} \"$@\"\n"); o.chmod(0o755)
    page = w / "user/.orca/bots/Alex/SOUL.md"; page.parent.mkdir(parents=True); page.write_text("Alex helps.\n")
    (page.parent / "bot.json").write_text(json.dumps({"id": "id-Alex", "name": "Alex", "agent": "claude"}))   # Orca's: the bot's id names its folder
    if adopted:
        rec = {"seen": {"version": "1.4.273", "capabilities": hashlib.sha256(json.dumps(sorted(CAPS)).encode()).hexdigest()},
               "adopted": {"Alex": hashlib.sha256(b"Alex helps.\n").hexdigest()}, "pages": {}, "confirmed": {}, "pending": []}
        (h / "state/orca").mkdir(parents=True); (h / "state/orca/record.json").write_text(json.dumps(rec))
    return h


def env(w): return {"FAKE_ORCA": str(w / "orca.json"), "HOME": str(w / "user")}


STANDIN = ["orca.json.calls"]   # the stand-in's own log of the calls made: not a file of the command's


def page_is(w, *starts):
    t = (w / "user/.orca/bots/Alex/SOUL.md").read_text()
    return [] if t.startswith(starts) else [f"Alex's page is a third value: {t[:60]!r}"]


class SeriesTwoSweeps(unittest.TestCase):
    maxDiff = None

    def sweep(self, s):
        try: reads, runs, bad = s.faults(); writes, bad2 = s.stops()
        finally: s.close()
        print(f"\n  {s.name}: {reads} reads, {runs} fault runs; {writes} stops; unsafe {len(bad) + len(bad2)}", end=" ", file=sys.stderr)
        self.assertEqual(bad + bad2, [])

    def test_orca_pages_and_clicks(self):
        inv = lambda w: same_except(w, STANDIN + ["user/.orca/bots/Alex/SOUL.md", "user/Praxis/state/orca"]) + page_is(w, "Alex helps.", "Alex is the `coordinator` role")
        self.sweep(Sweep("orca build --apply", orca_world, lambda w: [TREE / "extensions/orca/build.py", "--home", w / "user/Praxis", "--apply"], inv, env=env, ignore=STANDIN))

    def test_orca_connect(self):
        inv = lambda w: same_except(w, STANDIN + ["user/Praxis/bots/orca.yaml", "user/Praxis/state/orca", "user/Praxis/state/connections"])
        self.sweep(Sweep("orca connect apply", lambda w: orca_world(w, adopted=False, mapped=False),
                         lambda w: [TREE / "extensions/orca/connect.py", "apply", "--home", w / "user/Praxis", "--roles", "coordinator", "--adopt", "Alex"], inv, env=env, ignore=STANDIN))

    def test_orca_disconnect(self):
        def make(w):
            h = orca_world(w, adopted=False, mapped=False); e = {**os.environ, **env(w), "PATH": f"{w / 'bin'}:/usr/bin:/bin"}
            for a in (["extensions/orca/connect.py", "apply", "--home", h, "--roles", "coordinator", "--adopt", "Alex"], ["extensions/orca/build.py", "--home", h, "--apply"]):
                r = subprocess.run([sys.executable, "-I", "-B", TREE / a[0], *map(str, a[1:])], capture_output=True, text=True, env=e); assert r.returncode == 0, r.stdout + r.stderr
            (h / "bots/terminal.yaml").unlink(missing_ok=True)
        inv = lambda w: same_except(w, STANDIN + ["user/.orca/bots/Alex/SOUL.md", "user/Praxis/bots", "user/Praxis/state/orca", "user/Praxis/state/connections"]) + \
            page_is(w, "Alex is the `coordinator` role", "Alex is not connected to Praxis")
        self.sweep(Sweep("orca disconnect", make, lambda w: [TREE / "extensions/orca/connect.py", "off", "--home", w / "user/Praxis"], inv, env=env, ignore=STANDIN))

    def test_setup(self):
        def make(w):
            u = w / "user"; u.mkdir(); src = u / "praxis-source"
            shutil.copytree(TREE, src, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"))
            g = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
                 "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "maintenance.auto", "GIT_CONFIG_VALUE_0": "false"}   # no repacking under a copy
            for c in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-qm", "source"]): subprocess.run(["git", "-C", src, *c], check=True, capture_output=True, env=g)
            (w / "bin").mkdir(); c = w / "bin/claude"; c.write_text("#!/bin/sh\nexit 0\n"); c.chmod(0o755)
            (u / "Notes").mkdir(); (u / "Notes/Tide.md").write_text("# Tide\n")
        def genv(w): return {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com", "GIT_CONFIG_NOSYSTEM": "1",
       "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "maintenance.auto", "GIT_CONFIG_VALUE_0": "false"}   # no repacking under a copy
        view = lambda w: (listing(w / "user", ignore=[".local/share/praxis", "praxis-source", "Praxis/state/last-sync.json", "Praxis/state/setup.json", "Praxis/state/manual"]),
                          subprocess.run(["git", "-C", w / "user/Praxis", "log", "--format=%s"], capture_output=True, text=True).stdout)
        inv = lambda w: [] if listing(w / "user/praxis-source") == listing(w.parent / "start/user/praxis-source") and listing(w / "user/Notes") == listing(w.parent / "start/user/Notes") \
            else ["the clone or the notes folder changed"]
        only = lambda e: e.get("site", "").startswith("setup.py:")
        self.sweep(Sweep("px setup (its own reads and writes)", make,
                         lambda w: [w / "user/praxis-source/adapters/praxis_cli.py", "setup", "--yes", "--name", "Robin", "--full-name", "Robin Example", "--pronouns", "they",
                                    "--machine", "desk", "--briefings", "~/Briefs", "--notes", w / "user/Notes"], inv, env=genv, only=only, view=view))


if __name__ == "__main__":
    unittest.main()
