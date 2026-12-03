"""px sync passes through every notice a builder gives about a file it kept and left for the owner, so that an exit 0
never reads as "every entry was updated". Standard library only: python3 -m unittest test_sync_notices"""
import tempfile, unittest
from madeup import World

TERMINAL = "bots:\n  - role: coordinator\n    name: Alex\n    route: frontier\n"


class SyncNotices(unittest.TestCase):
    def test_a_kept_entry_and_a_kept_command_are_named_by_px_sync(self):
        tmp = tempfile.TemporaryDirectory(); w = World(tmp.name); w.make_home(maps={"terminal.yaml": TERMINAL})
        p = w.home / "praxis.yaml"; p.write_text(p.read_text() + "entry: replace\n"); self.assertEqual(w.px("sync")[0], 0)
        claude = w.user / ".claude/CLAUDE.md"; claude.write_text(claude.read_text() + "\n## My rule\nAsk first.\n")
        alex = w.home / "bin/alex"; alex.write_text(alex.read_text() + "# mine\n")
        p.write_text(p.read_text().replace("entry: replace", "entry: import"))
        rc, out = w.px("sync")
        self.assertEqual(rc, 0, out); self.assertIn(str(claude), out); self.assertIn(str(alex), out)
        self.assertIn("Ask first.", claude.read_text())
        tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
