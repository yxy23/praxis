"""px setup stopped where the notes connector writes, then run again: three cases the setup sweep found, one for each
kind of place (the connector's answer, the first read setup makes after it, setup's record after it). Each is one
read faulted alone, through the real command in a made-up HOME with the sweep's instrument (tests/writer_sweep.py);
the run stops, and the next plain run of the same command must end as the control does. The place is found in the
control run's own events, by what happens there, not by a read's number. Standard library only:
python3 -m unittest test_setup_after_a_stop"""
import os, shutil, subprocess, unittest
from pathlib import Path
import writer_sweep
from writer_sweep import Sweep, listing, TREE

ARGS = ["setup", "--yes", "--name", "Robin", "--full-name", "Robin Example", "--pronouns", "they", "--machine", "desk", "--briefings", "~/Briefs"]


def make(w):
    """The setup sweep's world: a clone carrying the template home, a stand-in claude, a folder of notes."""
    u = w / "user"; u.mkdir(); src = u / "praxis-source"
    shutil.copytree(TREE, src, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"))
    g = {**os.environ, **genv(w)}
    for c in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-qm", "source"]): subprocess.run(["git", "-C", src, *c], check=True, capture_output=True, env=g)
    (w / "bin").mkdir(); c = w / "bin/claude"; c.write_text("#!/bin/sh\nexit 0\n"); c.chmod(0o755)
    (u / "Notes").mkdir(); (u / "Notes/Tide.md").write_text("# Tide\n")


def genv(w): return {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com", "GIT_CONFIG_NOSYSTEM": "1",
       "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "maintenance.auto", "GIT_CONFIG_VALUE_0": "false"}   # no repacking under a copy


def argv(w): return [w / "user/praxis-source/adapters/praxis_cli.py", *ARGS, "--notes", w / "user/Notes"]


def view(w):
    return (listing(w / "user", ignore=[".local/share/praxis", "praxis-source", "Praxis/state/last-sync.json", "Praxis/state/setup.json", "Praxis/state/manual"]),
            subprocess.run(["git", "-C", w / "user/Praxis", "log", "--format=%s"], capture_output=True, text=True).stdout)


def inv(w):
    return [] if listing(w / "user/praxis-source") == listing(w.parent / "start/user/praxis-source") and listing(w / "user/Notes") == listing(w.parent / "start/user/Notes") \
        else ["the clone or the notes folder changed"]


class AfterAStop(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        writer_sweep.LANES = 1   # one world: each case is one faulted run and one plain run after it
        cls.s = Sweep("px setup", make, argv, inv, env=genv, view=view)
        cls.c = cls.s.control()[0]; ev = cls.c["ev"]
        conn = [i for i, e in enumerate(ev) if "connector.py:" in e.get("site", "").split(" > ")[0]]
        assert conn, "the control run never ran the notes connector"
        cls.first, cls.last = conn[0], conn[-1]

    @classmethod
    def tearDownClass(cls):
        cls.s.close()

    def mine(self, e): return e["ev"] == "r" and e.get("site", "").startswith("setup.py:")

    def stopped_then_rerun(self, e, mode):
        L = self.s.lanes[0]; self.s.restore(L)
        rc, out, ev = self.s.run(L, at=e["n"], mode=mode)
        fault = [x for x in ev if x["ev"] == "fault"]
        self.assertEqual(len(fault), 1, out); self.assertNotEqual(rc, 0, f"{fault[0]['site']}: ended 0 after a failed read\n{out}")
        self.assertEqual(self.s.invariant(L / "w"), [])
        rc2, out2, _ = self.s.run(L, inject=False)
        self.assertEqual(rc2, 0, f"faulted at {fault[0]['site']} ({mode}); the next plain run:\n{out2[-600:]}")
        self.assertEqual(self.s.look(L), self.c["final"], f"faulted at {fault[0]['site']} ({mode}); the next plain run ended unlike the control")
        self.assertEqual(self.s.invariant(L / "w"), [])

    def test_1_the_connectors_answer_fails(self):
        """The connector's run, its answer lost (exit 1 and nothing): the sweep's setup.py:58 case."""
        e = [x for x in self.c["ev"][:self.first] if self.mine(x) and x["op"] == "run"][-1]
        self.stopped_then_rerun(e, "fail")

    def test_2_the_first_read_after_the_connector_fails(self):
        """The first read setup makes after the connector has run, failing (EIO): the sweep's setup.py:215 case."""
        e = next(x for x in self.c["ev"][self.last + 1:] if self.mine(x) and x["op"] != "run")
        self.stopped_then_rerun(e, "EIO")

    def test_3_setups_record_after_the_connector_fails(self):
        """The record setup writes after the connector has run, its new copy unreadable (EIO) inside the replace: the
        sweep's setup.py:225 case (and :221, the read of the record before it)."""
        e = next(x for x in self.c["ev"][self.last + 1:] if self.mine(x) and ".setup.json.praxis-new-" in x.get("path", ""))
        self.stopped_then_rerun(e, "EIO")


if __name__ == "__main__":
    unittest.main()
