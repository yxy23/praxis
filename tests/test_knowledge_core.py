"""The notes folder is core: the plain-folder knowledge connector lives in core/tools/knowledge/, its setup sets the
`knowledge` handle and the knowledge.* tools over any folder of Markdown notes, strictly (adapters/plainfile.py), and
the notes app is asked only when the Obsidian extension maps `knowledge.app`. A made-up home in a temporary folder.
Standard library only: python3 -m unittest test_knowledge_core"""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

TREE = Path(__file__).resolve().parents[1]
CONNECTOR = TREE / "core/tools/knowledge/connector.py"
APP = "  knowledge.app:\n    effect: read\n    implementation: \"x\"\n    status: fixed-untested\n"


class KnowledgeCore(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); base = Path(self.tmp.name).resolve()
        self.notes, self.home = base / "Notes", base / "home"
        (self.notes / "concepts").mkdir(parents=True); self.home.mkdir()
        (self.notes / "concepts/Tide.md").write_text("# Tide\n\nSee [[Erosion]].\n")
        (self.notes / "concepts/Erosion.md").write_text("# Erosion\n\nThe coast moves.\n")
        self.settings = f"home: {self.home}\n# my own comment\nhandles:\n  state: {self.home}/state\nprincipal:\n  name: Robin\n"
        (self.home / "praxis.yaml").write_text(self.settings)
        self.tools = "tools:\n  mail.read:\n    effect: read\n    status: verified\n"
        (self.home / "tools.yaml").write_text(self.tools)
        self.log = base / "app.log"; fake = base / "fake-app"
        fake.write_text(f"#!/bin/sh\necho \"$*\" >> {self.log}\necho '=> {self.notes}'\n"); fake.chmod(0o755)
        self.env = {**os.environ, "PRAXIS_HOME": str(self.home), "PRAXIS_OBSIDIAN_CLI": str(fake), "PRAXIS_OBSIDIAN_ASSUME_RUNNING": "1"}

    def tearDown(self):
        self.tmp.cleanup()

    def run_c(self, *args):
        r = subprocess.run([sys.executable, "-I", "-B", str(CONNECTOR), *args], capture_output=True, text=True, env=self.env)
        return r.returncode, r.stdout + r.stderr

    def test_the_connector_is_core_and_the_extension_keeps_only_the_app_leg(self):
        self.assertTrue(CONNECTOR.is_file())
        old = (TREE / "extensions/obsidian/connector.py").read_text()   # the earlier path: only a hand-over to the core connector
        self.assertIn("core\", \"tools\", \"knowledge\", \"connector.py\"", old); self.assertNotIn("def setup", old)
        self.assertTrue((TREE / "extensions/obsidian/app.py").is_file())

    def test_setup_sets_the_notes_folder_over_any_folder_and_off_removes_only_that(self):
        rc, out = self.run_c("setup", "--folder", str(self.notes)); self.assertEqual(rc, 0, out)
        s, t = (self.home / "praxis.yaml").read_text(), (self.home / "tools.yaml").read_text()
        self.assertIn(f'  knowledge: "{self.notes}"', s); self.assertTrue(s.startswith(f"home: {self.home}\n# my own comment\nhandles:\n"))
        self.assertEqual(sorted(l.strip()[:-1] for l in t.splitlines() if l.startswith("  knowledge.")),
                         sorted(f"knowledge.{x}" for x in ("audit", "check-note", "find", "links", "related", "search", "semantic", "status", "suggest-links")))
        self.assertNotIn("knowledge.app", t); self.assertNotIn("no .obsidian folder", out)
        again = ((self.home / "praxis.yaml").read_bytes(), (self.home / "tools.yaml").read_bytes())
        self.assertEqual(self.run_c("setup", "--folder", str(self.notes))[0], 0)
        self.assertEqual(again, ((self.home / "praxis.yaml").read_bytes(), (self.home / "tools.yaml").read_bytes()))
        rc, out = self.run_c("links", "Tide", "--json"); self.assertEqual(rc, 0, out)
        self.assertEqual({x["path"] for x in json.loads(out)["outgoing"]}, {"concepts/Erosion.md"})
        rc, out = self.run_c("setup", "--off"); self.assertEqual(rc, 0, out)
        self.assertEqual(((self.home / "praxis.yaml").read_text(), (self.home / "tools.yaml").read_text()), (self.settings, self.tools))

    def test_setup_twice_or_on_and_off_gives_the_same_bytes_whatever_follows_the_tools(self):
        for after in ("", "\n# kept at the end\n", "\nother: 1\n", "\n\n"):
            with self.subTest(after=after):
                (self.home / "tools.yaml").write_text(self.tools + after)
                self.assertEqual(self.run_c("setup", "--folder", str(self.notes))[0], 0); once = (self.home / "tools.yaml").read_bytes()
                self.assertEqual(self.run_c("setup", "--folder", str(self.notes))[0], 0); self.assertEqual((self.home / "tools.yaml").read_bytes(), once)
                self.assertEqual(self.run_c("setup", "--off")[0], 0); self.assertEqual((self.home / "tools.yaml").read_text(), self.tools + after)

    def test_setup_refuses_what_it_cannot_read_whole_and_changes_nothing(self):
        (self.home / "tools.yaml").unlink(); (self.home / "elsewhere.yaml").write_text(self.tools)
        (self.home / "tools.yaml").symlink_to(self.home / "elsewhere.yaml")
        rc, out = self.run_c("setup", "--folder", str(self.notes))
        self.assertNotEqual(rc, 0, out); self.assertEqual((self.home / "praxis.yaml").read_text(), self.settings)
        self.assertEqual((self.home / "elsewhere.yaml").read_text(), self.tools); self.assertTrue((self.home / "tools.yaml").is_symlink())

    def test_the_app_is_asked_only_when_the_obsidian_extension_is_connected(self):
        self.assertEqual(self.run_c("setup", "--folder", str(self.notes))[0], 0)
        rc, out = self.run_c("semantic", "coast", "--json"); self.assertEqual(rc, 0, out)
        self.assertFalse(json.loads(out)["available"]); self.assertIn("px connect obsidian", json.loads(out)["why"])
        self.assertFalse(self.log.exists(), "the app was asked though the extension is not connected")
        rc, out = self.run_c("status", "--json"); self.assertEqual(rc, 0, out); self.assertFalse(self.log.exists())
        t = (self.home / "tools.yaml").read_text(); (self.home / "tools.yaml").write_text(t + APP)
        self.run_c("semantic", "coast", "--json"); self.assertTrue(self.log.exists(), "connected: the app is asked")


if __name__ == "__main__":
    unittest.main()
