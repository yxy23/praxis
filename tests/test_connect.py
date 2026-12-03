"""px connect and px disconnect (adapters/connect.py, extensions/<name>/connect.py) in a made-up HOME with an installed
home and stand-in programs (tests/madeup.py): each extension changes only its own files, connect and disconnect commit
only those, install and sync, and stop before writing anything while other home commits wait to be installed.
Standard library only: python3 -m unittest test_connect"""
import re, sys, tempfile, unittest
from pathlib import Path
from madeup import World, hermes_standin

TERMINAL = "bots:\n  - role: coordinator\n    name: Alex\n    route: frontier\n"


def home_view(w):
    """The home's own files (not .git, not state/): what a connection may change there."""
    return {k: v for k, v in w.listing(w.home).items() if not k.startswith(("state", ".git"))}


class Connect(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.w = World(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def notes(self):
        n = self.w.user / "Notes"; n.mkdir(); (n / "Tide.md").write_text("# Tide\n\nSee [[Erosion]].\n"); (n / "Erosion.md").write_text("# Erosion\n")
        return n

    def committed(self, since):
        """The files each home commit after `since` touched."""
        shas = self.w.git(self.w.home, "rev-list", "--reverse", f"{since}..HEAD").stdout.split()
        return [sorted(self.w.git(self.w.home, "show", "--name-only", "--format=", s).stdout.split()) for s in shas]

    def test_obsidian_changes_only_its_own_block_and_never_the_notes_folder(self):
        h = self.w.installed_home(maps={"terminal.yaml": TERMINAL}); notes = self.notes()
        rc, out = self.w.run(sys.executable, "-I", "-B", self.w.tree / "core/tools/knowledge/connector.py", "setup", "--folder", notes)
        self.assertEqual(rc, 0, out); self.w.git(h, "add", "-A"); self.w.git(h, "commit", "-qm", "notes"); self.assertEqual(self.w.px("install", "--by", "tester")[0], 0)
        first, start = self.w.current()[0], self.w.head(); before = home_view(self.w); settings = (h / "praxis.yaml").read_bytes()
        rc, out = self.w.px("connect", "obsidian", "--by", "tester"); self.assertEqual(rc, 0, out)
        self.assertEqual(World.written(before, home_view(self.w)), ["tools.yaml"])
        self.assertEqual(self.committed(start), [["tools.yaml"]])
        self.assertIn("knowledge.app:", (h / "tools.yaml").read_text()); self.assertEqual((h / "praxis.yaml").read_bytes(), settings)
        cur, hc = self.w.current(); self.assertNotEqual(cur, first); self.assertEqual(hc, self.w.head())
        self.assertIn("obsidian on", self.w.px("status")[1])
        rc, out = self.w.px("connect", "obsidian", "--by", "tester"); self.assertEqual(rc, 0, out)   # again: nothing to do
        self.assertEqual(len(self.committed(start)), 1); self.assertIn("nothing to change", out)
        rc, out = self.w.px("disconnect", "obsidian", "--by", "tester"); self.assertEqual(rc, 0, out)
        self.assertEqual(home_view(self.w), before); self.assertEqual((h / "praxis.yaml").read_bytes(), settings)
        self.assertEqual(self.committed(start), [["tools.yaml"], ["tools.yaml"]])
        self.assertIn("obsidian off", self.w.px("status")[1])

    def test_obsidian_off_is_the_50_alias_of_disconnect(self):
        self.w.installed_home(maps={"terminal.yaml": TERMINAL}); before = home_view(self.w)
        self.assertEqual(self.w.px("connect", "obsidian", "--by", "tester")[0], 0)
        rc, out = self.w.px("connect", "obsidian", "--off", "--by", "tester"); self.assertEqual(rc, 0, out)
        self.assertEqual(home_view(self.w), before)

    def test_hermes_alone_writes_the_map_and_sync_makes_the_profiles(self):
        hermes_standin(self.w); h = self.w.installed_home(maps={"terminal.yaml": TERMINAL}); start = self.w.head(); before = home_view(self.w)
        rc, out = self.w.px("connect", "hermes", "--roles", "coordinator", "--by", "tester"); self.assertEqual(rc, 0, out)
        self.assertEqual(World.written(before, home_view(self.w)), ["bots/hermes.yaml"])
        self.assertEqual(self.committed(start), [["bots/hermes.yaml"]])
        calls = [c.split(" ", 1)[1] for c in self.w.calls("hermes")]
        for want in ("profile list", "profile create alex", "profile show alex"):
            self.assertTrue(any(c.startswith(want) for c in calls), (want, calls))
        self.assertIn("hermes on (1 bot)", self.w.px("status")[1])
        n = len(self.w.calls("hermes"))
        rc, out = self.w.px("disconnect", "hermes", "--by", "tester"); self.assertEqual(rc, 0, out)
        self.assertFalse((h / "bots/hermes.yaml").exists()); self.assertEqual(self.committed(start), [["bots/hermes.yaml"], ["bots/hermes.yaml"]])
        self.assertFalse([c for c in self.w.calls("hermes")[n:] if "delete" in c]); self.assertIn("alex", out)   # the profile is named, kept
        self.assertTrue((self.w.base / "hermes/profiles/alex").is_dir())

    def test_hermes_is_refused_on_a_satellite_or_without_hermes(self):
        for primary, standin in ((False, True), (True, False)):
            with self.subTest(primary=primary, standin=standin):
                tmp = tempfile.TemporaryDirectory(); w = World(tmp.name)
                if standin: hermes_standin(w)
                w.installed_home(maps={"terminal.yaml": TERMINAL}, primary=primary); start, before = w.head(), home_view(w)
                rc, out = w.px("connect", "hermes", "--roles", "coordinator", "--by", "tester")
                self.assertNotEqual(rc, 0, out); self.assertEqual((w.head(), home_view(w)), (start, before))
                self.assertIn("primary machine" if not primary else "no hermes on PATH", out)
                tmp.cleanup()

    def test_connect_stops_while_another_home_change_waits_to_be_installed(self):
        h = self.w.installed_home(maps={"terminal.yaml": TERMINAL})
        (h / "context/ENTRY.md").write_text("# Entry\n\nChanged.\n"); self.w.git(h, "commit", "-qam", "a change of my own")
        start, before, cur = self.w.head(), home_view(self.w), self.w.current()
        rc, out = self.w.px("connect", "obsidian", "--by", "tester")
        self.assertNotEqual(rc, 0, out); self.assertIn("context/ENTRY.md", out)
        self.assertEqual((self.w.head(), home_view(self.w), self.w.current()), (start, before, cur))

    def test_a_map_written_by_hand_is_not_taken_over_or_removed(self):
        hermes_standin(self.w)
        hand = "extension: hermes\nbots:\n  - role: coordinator\n    name: Alex\n"
        h = self.w.installed_home(maps={"terminal.yaml": TERMINAL, "hermes.yaml": hand}); start, before = self.w.head(), home_view(self.w)
        for cmd in (("connect", "hermes", "--roles", "coordinator"), ("disconnect", "hermes")):
            rc, out = self.w.px(*cmd, "--by", "tester")
            self.assertNotEqual(rc, 0, (cmd, out)); self.assertIn("bots/hermes.yaml", out)
            self.assertEqual((self.w.head(), home_view(self.w)), (start, before))

    def test_unknown_extension_and_missing_by(self):
        self.w.installed_home(maps={"terminal.yaml": TERMINAL}); start, before = self.w.head(), home_view(self.w)
        self.assertEqual(self.w.px("connect", "slack", "--by", "tester")[0], 2)
        rc, out = self.w.px("connect", "obsidian"); self.assertNotEqual(rc, 0); self.assertIn("--by", out)
        self.assertEqual((self.w.head(), home_view(self.w)), (start, before))


if __name__ == "__main__":
    unittest.main()
