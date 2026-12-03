"""The core plumbing under px sync and px status, in a made-up HOME with stand-in programs (tests/madeup.py): the
home's place honoured by every command, builders that make their own folders, terminal commands from
bots/terminal.yaml with bots/orca.yaml as the 5.0 fallback, and the Hermes step run only when Hermes is connected.
Standard library only: python3 -m unittest test_plumbing"""
import subprocess, sys, tempfile, unittest
from pathlib import Path
from madeup import World, hermes_standin, TREE

TERMINAL = "bots:\n  - role: coordinator\n    name: Alex\n    route: frontier\n"
ORCA_50 = "extension: orca\nbots:\n  - role: coordinator\n    name: Alex\n    route: frontier\n    provider: anthropic\n    channels: [terminal]\n"
HERMES_EMPTY = "extension: hermes\nbots: []\n"
HERMES_ONE = "extension: hermes\nbots:\n  - role: coordinator\n    name: Alex\n    route: frontier\n"


class Plumbing(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.w = World(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_sync_on_a_bare_machine_makes_its_own_folders(self):
        """No ~/.claude, ~/.agents, ~/.codex or ~/.local/bin beforehand: sync makes what it writes into."""
        self.w.make_home(maps={"terminal.yaml": TERMINAL})
        rc, out = self.w.px("sync")
        self.assertEqual(rc, 0, out); self.assertNotIn("Traceback", out)
        u = self.w.user
        for p in (".claude/agents/coordinator.md", ".claude/CLAUDE.md", ".codex/AGENTS.md", "Praxis/bin/alex"):
            self.assertTrue((u / p).is_file(), p)
        self.assertTrue((u / ".local/bin/alex").is_symlink())
        self.assertEqual(self.w.px("sync")[0], 0)                                               # and again, unchanged

    def test_the_home_named_by_praxis_home_is_used_by_every_command(self):
        other = self.w.user / "Elsewhere/Home"; self.w.make_home(home=other, maps={"terminal.yaml": TERMINAL})
        before = self.w.listing()
        for cmd in (("check",), ("sync",), ("status",)):
            rc, out = self.w.px(*cmd, PRAXIS_HOME=str(other)); self.assertEqual(rc, 0, (cmd, out))
            self.assertNotIn(str(self.w.user / "Praxis"), out, cmd)
        self.assertFalse((self.w.user / "Praxis").exists())                                     # nothing made at the default place
        self.assertIn(f'cd "$HOME/Elsewhere/Home"', (other / "bin/alex").read_text())
        entry = (self.w.user / ".claude/CLAUDE.md").read_text() + (self.w.user / ".codex/AGENTS.md").read_text()
        self.assertIn("~/Elsewhere/Home/context/ENTRY.md", entry); self.assertNotIn("~/Praxis", entry)
        self.assertIn(str(other), (self.w.user / ".claude/agents/coordinator.md").read_text())
        written = World.written(before, self.w.listing())
        self.assertTrue(all(p.split("/")[0] in ("Elsewhere", ".claude", ".agents", ".codex", ".local") for p in written), written)

    def test_terminal_commands_come_from_terminal_yaml_then_orca_yaml(self):
        for maps, want in (({"terminal.yaml": TERMINAL}, ["alex"]), ({"orca.yaml": ORCA_50}, ["alex"]),
                           ({"terminal.yaml": TERMINAL, "orca.yaml": ORCA_50.replace("frontier", "standard")}, ["alex"]), ({}, [])):
            with self.subTest(maps=sorted(maps)):
                tmp = tempfile.TemporaryDirectory(); w = World(tmp.name); w.make_home(maps=maps)
                rc, out = w.px("sync"); self.assertEqual(rc, 0, out)
                self.assertEqual(sorted(p.name for p in (w.home / "bin").iterdir()) if (w.home / "bin").exists() else [], want)
                if "terminal.yaml" in maps: self.assertIn("role coordinator (Alex), provider anthropic", (w.home / "bin/alex").read_text())
                tmp.cleanup()

    def test_a_hermes_role_without_its_wrapper_gets_the_plain_command(self):
        self.w.make_home(maps={"terminal.yaml": TERMINAL, "hermes.yaml": HERMES_ONE})
        rc, out = self.w.px("sync"); self.assertEqual(rc, 0, out)
        self.assertIn("provider anthropic", (self.w.home / "bin/alex").read_text())
        self.assertTrue((self.w.user / ".local/bin/alex").is_symlink())

    def test_hermes_runs_only_when_connected_on_the_primary_machine(self):
        hermes_standin(self.w)
        for maps, primary, called in (({"terminal.yaml": TERMINAL}, True, False), ({"hermes.yaml": HERMES_EMPTY}, True, False),
                                       ({"hermes.yaml": HERMES_ONE}, False, False), ({"hermes.yaml": HERMES_ONE}, True, True)):
            with self.subTest(maps=sorted(maps), primary=primary):
                tmp = tempfile.TemporaryDirectory(); w = World(tmp.name); hermes_standin(w); w.make_home(maps=maps, primary=primary)
                rc, out = w.px("sync"); self.assertEqual(rc, 0, out)
                self.assertEqual(bool(w.calls("hermes")), called, out)
                if called: self.assertIn("Hermes agents: ok", out)
                elif primary: self.assertIn("Hermes agents: not connected", out)
                else: self.assertIn("Hermes agents: skipped (this is not the primary machine)", out)
                tmp.cleanup()

    def test_the_hermes_builder_treats_a_missing_or_empty_map_as_off(self):
        hermes_standin(self.w)
        for maps in ({}, {"hermes.yaml": HERMES_EMPTY}):
            with self.subTest(maps=sorted(maps)):
                tmp = tempfile.TemporaryDirectory(); w = World(tmp.name); hermes_standin(w); w.make_home(maps=maps)
                rc, out = w.run(sys.executable, "-I", "-B", TREE / "extensions/hermes/build.py", "--home", w.home, "--apply")
                self.assertEqual(rc, 0, out); self.assertIn("not connected", out); self.assertEqual(w.calls("hermes"), [])
                tmp.cleanup()

    def test_status_says_which_connections_are_on(self):
        self.w.make_home(maps={"orca.yaml": ORCA_50, "hermes.yaml": HERMES_EMPTY})
        rc, out = self.w.px("status"); self.assertEqual(rc, 0, out)
        self.assertIn("connections: hermes off | orca off | obsidian off", out)   # a 5.0 terminal-only entry is no Orca bot


if __name__ == "__main__":
    unittest.main()
