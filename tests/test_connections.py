"""Which optional connections a home has on (core/tools/connections.py): one rule, read strictly. A made-up home in a
temporary folder. Standard library only: python3 -m unittest test_connections"""
import os, subprocess, sys, tempfile, unittest
from pathlib import Path

TREE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TREE / "core/tools")); sys.path.insert(0, str(TREE / "adapters"))
import connections, plainfile  # noqa: E402

ONE = "extension: hermes\nbots:\n  - role: coordinator\n    name: Alex\n    route: frontier\n"
TWO = ("# Doorways\nextension: orca\nbots:\n  - role: coordinator\n    name: Alex\n    route: frontier\n    provider: anthropic\n"
       "    channels: [terminal]\n\n  # a comment between entries\n  - role: editor\n    name: Sam\n    route: standard\nrooms:\n"
       "  - {name: Desk, members: [Alex, Sam], purpose: one sentence}\n")
EMPTY = "# Doorways to roles in Hermes. None yet.\nextension: hermes\nbots: []\n"
TOOLS_CORE = "tools:\n  knowledge.find:\n    effect: read\n    implementation: \"python3 x find\"\n    status: fixed-untested\n"
TOOLS_APP = TOOLS_CORE + "  knowledge.app:\n    effect: read\n    implementation: \"python3 y\"\n    status: fixed-untested\n"


class Connections(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.home = Path(self.tmp.name) / "Praxis"; (self.home / "bots").mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, rel, text):
        p = self.home / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text) if isinstance(text, str) else p.write_bytes(text)

    def test_nothing_is_off(self):
        self.assertEqual(connections.connections(self.home), {"hermes": 0, "orca": 0, "obsidian": False})
        self.assertEqual(connections.line(connections.connections(self.home)), "connections: hermes off | orca off | obsidian off")

    def test_an_empty_map_is_off(self):
        self.put("bots/hermes.yaml", EMPTY); self.put("bots/orca.yaml", "extension: orca\nbots:\n")
        self.assertEqual(connections.connections(self.home), {"hermes": 0, "orca": 0, "obsidian": False})

    def test_a_map_with_bots_is_on(self):
        self.put("bots/hermes.yaml", ONE); self.put("bots/orca.yaml", TWO)
        c = connections.connections(self.home)
        self.assertEqual(c, {"hermes": 1, "orca": 1, "obsidian": False})   # Alex there is a 5.0 terminal-only entry
        self.assertEqual(connections.line(c), "connections: hermes on (1 bot) | orca on (1 bot) | obsidian off")

    def test_a_50_terminal_only_entry_in_the_orca_map_is_not_a_bot(self):
        self.put("bots/orca.yaml", TWO.replace("channels: [terminal]", "channels: [terminal]"))   # Alex terminal only, Sam a bot
        self.assertEqual(connections.connections(self.home)["orca"], 1)
        self.put("bots/orca.yaml", TWO.replace("channels: [terminal]", "channels: [terminal, chat]")); self.assertEqual(connections.connections(self.home)["orca"], 2)
        self.put("bots/orca.yaml", "extension: orca\nbots:\n  - role: coordinator\n    name: Alex\n    channels: [terminal]\n")
        self.assertEqual(connections.connections(self.home)["orca"], 0)

    def test_obsidian_is_on_only_with_the_app_interface(self):
        self.put("tools.yaml", TOOLS_CORE); self.assertFalse(connections.connections(self.home)["obsidian"])   # the notes folder alone is core
        self.put("tools.yaml", TOOLS_APP); self.assertTrue(connections.connections(self.home)["obsidian"])

    def test_what_cannot_be_read_whole_or_parsed_is_unknown_never_off(self):
        bad = {"a folder": None, "a link": "link", "not UTF-8": b"bots:\n  - role: \xff\n", "an inline list": "bots: [Alex]\n",
               "a mapping": "bots: {}\n", "a stray line": "bots:\n  role: x\n", "an entry without a role": "bots:\n  - name: Alex\n",
               "a stray top line": "bots: []\nnot yaml\n"}
        for what, value in bad.items():
            for f in ("bots/hermes.yaml", "bots/orca.yaml"):
                with self.subTest(what=what, file=f):
                    p = self.home / f
                    if value is None: p.mkdir()
                    elif value == "link": (self.home / "elsewhere.yaml").write_text(ONE); p.symlink_to(self.home / "elsewhere.yaml")
                    else: self.put(f, value)
                    with self.assertRaises(plainfile.Unknown): connections.connections(self.home)
                    (p.rmdir() if p.is_dir() and not p.is_symlink() else p.unlink())
        self.put("tools.yaml", "tools: [x]\n")
        with self.assertRaises(plainfile.Unknown): connections.connections(self.home)

    def test_command_line(self):
        self.put("bots/orca.yaml", TWO)
        r = subprocess.run([sys.executable, "-I", "-B", str(TREE / "core/tools/connections.py"), "--home", str(self.home)], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, "connections: hermes off | orca on (1 bot) | obsidian off\n"))
        (self.home / "bots/hermes.yaml").mkdir()
        r = subprocess.run([sys.executable, "-I", "-B", str(TREE / "core/tools/connections.py"), "--home", str(self.home)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1); self.assertIn("cannot be told", r.stdout)


if __name__ == "__main__":
    unittest.main()
