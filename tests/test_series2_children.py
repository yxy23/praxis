"""Every child program's status is obeyed in the Orca extension and px setup, as in the plumbing (test_round2): a
failed answer stops before anything is written, committed or installed, and is said. Standard library only:
python3 -m unittest test_series2_children"""
import json, sys, tempfile, unittest
from pathlib import Path
from madeup import World

TERMINAL = "bots:\n  - role: coordinator\n    name: Alex\n    route: frontier\n"
FAKE = Path(__file__).resolve().parent / "fake_orca.py"


class Children(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.w = World(self.tmp.name); self.state = self.w.base / "orca.json"
        self.state.write_text(json.dumps({"version": "1.4.273", "ready": True, "capabilities": ["bots.v1"], "bots": [], "chats": {}, "automations": []}))
        self.w.python_standin("orca", FAKE.read_text(), {"FAKE_ORCA": str(self.state)})

    def tearDown(self):
        self.tmp.cleanup()

    def failing_bot_list(self):
        """orca answers status, and fails bot list with a diagnostic."""
        self.w.python_standin("orca", "import sys\nif sys.argv[1:3] == ['bot', 'list']:\n    print('fixture: bot list unavailable', file=sys.stderr); sys.exit(4)\n"
                              + FAKE.read_text(), {"FAKE_ORCA": str(self.state)})

    def test_a_failed_orca_reading_stops_plan_and_connect(self):
        self.w.installed_home(maps={"terminal.yaml": TERMINAL}); self.failing_bot_list(); before, inst = self.w.head(), self.w.current()[0]
        rc, out = self.w.px("connect", "orca", "--roles", "coordinator", "--plan"); self.assertNotEqual(rc, 0, out); self.assertIn("bot list unavailable", out)
        rc, out = self.w.px("connect", "orca", "--roles", "coordinator", "--by", "tester"); self.assertNotEqual(rc, 0, out); self.assertIn("bot list unavailable", out)
        self.assertEqual((self.w.head(), self.w.current()[0]), (before, inst)); self.assertFalse((self.w.home / "bots/orca.yaml").exists())
        rc, out = self.w.run(sys.executable, "-I", "-B", self.w.tree / "extensions/orca/connect.py", "apply", "--home", self.w.home, "--roles", "coordinator")
        self.assertNotEqual(rc, 0, out); self.assertFalse((self.w.home / "bots/orca.yaml").exists())

    def test_px_status_says_when_the_orca_count_cannot_be_told(self):
        self.w.installed_home(maps={"terminal.yaml": TERMINAL}); self.assertEqual(self.w.px("connect", "orca", "--roles", "coordinator", "--by", "tester")[0], 0)
        p = self.w.home / "state/orca/pending.md"; p.unlink(); p.mkdir()
        rc, out = self.w.px("status"); self.assertIn("orca: which clicks are pending cannot be told", out)

    def test_a_failed_git_answer_stops_setup(self):
        self.w.source()
        self.w.standin("git", 'case "$*" in *"diff --cached"*) echo "fixture: diff refused" >&2; exit 6 ;; esac\nexec /usr/bin/git "$@"\n')
        rc, out = self.w.px("setup", "--yes", "--name", "Robin", "--full-name", "Robin Example", "--pronouns", "they", "--machine", "desk", "--briefings", "~/Briefs")
        self.assertNotEqual(rc, 0, out); self.assertIn("diff refused", out); self.assertIsNone(self.w.current()[0])


if __name__ == "__main__":
    unittest.main()
