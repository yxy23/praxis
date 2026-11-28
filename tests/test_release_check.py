"""Tests for the release check (core/tools/check_release.py) and for how doorways name the principal
(adapters/principal.py). Standard library only: python3 -m unittest test_release_check"""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TREE = Path(__file__).resolve().parents[1]
CHECK = TREE / "core/tools/check_release.py"
sys.path.insert(0, str(TREE / "adapters"))
import principal  # noqa: E402


def run_check(tree, terms):
    r = subprocess.run([sys.executable, "-I", "-B", str(CHECK), str(tree), "--terms", str(terms), "--json"],
                       capture_output=True, text=True)
    return r.returncode, json.loads(r.stdout)


class ReleaseCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.tree = root / "tree"
        (self.tree / "core/skills/x/references").mkdir(parents=True)
        (self.tree / "docs").mkdir()
        (self.tree / "core/skills/x/SKILL.md").write_text(
            "Ask Jane Roe at Example University.\nThe coordinator, Rex, decides.\nmox(1, 2)\n")
        (self.tree / "core/skills/x/references/journals.md").write_text("Search JOURNALX and others.\n")
        # Assembled at run time so that this file itself passes the release check.
        at, dot = "@", "."
        (self.tree / "core/skills/x/references/contact.md").write_text(
            f"Write to someone{at}real-place{dot}org, or test@example.com; host {dot.join(['10', '1', '2', '3'])}; "
            f"call +44 {' '.join(['20', '7946', '0018'])}.\n"
            f"Path {'/'.join(['', 'Users', 'jroe'])}/notes and /Users/<you>/notes; release 1.2.3.4.5 on 2026-11-23 14:30.\n")
        (self.tree / "docs/brief.md").write_text("Jane Roe wrote this working record.\n")
        (self.tree / "README.md").write_text("A tree.\n")
        self.terms = root / "terms.txt"
        self.terms.write_text("# test terms\nJane Roe\nExample University\nJOURNALX\n\n[decide]\n=Rex\n=Mox\n\n"
                              "[allow]\ncore/skills/x/references/journals.md: JOURNALX\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_findings(self):
        rc, out = run_check(self.tree, self.terms)
        self.assertEqual(rc, 1)
        kinds = sorted((f["file"].split("/")[-1], f.get("term") or f["kind"]) for f in out["failures"])
        self.assertEqual(kinds, [("SKILL.md", "Example University"), ("SKILL.md", "Jane Roe"),
                                 ("contact.md", "IP address"), ("contact.md", "email address"),
                                 ("contact.md", "home path"), ("contact.md", "phone-like number")])
        self.assertEqual([f["text"] for f in out["for_the_principal_to_decide"]], ["Rex"])   # exact case: `max(` is not the term
        self.assertEqual([f["term"] for f in out["allowed_after_review"]], ["JOURNALX"])
        self.assertFalse(any(f["file"].startswith("docs/") for f in out["failures"]))      # working records are not scanned

    def test_clean_tree_passes(self):
        for p in (self.tree / "core/skills/x").rglob("*.md"):
            p.write_text("The principal decides.\n")
        rc, out = run_check(self.tree, self.terms)
        self.assertEqual((rc, out["failures"]), (0, []))


class PrincipalNaming(unittest.TestCase):
    TEMPLATE = "{{Name}}'s home. Ask {{name}}; {{their}} agreement; who {{they}} is; on {{their}} {{machine}} ({{machine_short}}). {{other}}"

    def test_generic_without_an_entry(self):
        with tempfile.TemporaryDirectory() as d:
            values = principal.principal(d)
        self.assertEqual(principal.render(self.TEMPLATE, values),
                         "The principal's home. Ask the principal; the principal's agreement; who the principal is; "
                         "on the principal's primary machine (primary machine). {{other}}")

    def test_named_by_the_home(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "praxis.yaml").write_text("home: ~/Praxis\nprincipal:\n  name: Alex\n  they: she\n  their: her\n"
                                              "  machine: workstation\n")
            values = principal.principal(d)
        self.assertEqual(values["full_name"], "Alex")
        self.assertEqual(principal.render(self.TEMPLATE, values),
                         "Alex's home. Ask Alex; her agreement; who she is; on her workstation (workstation). {{other}}")

    def test_earlier_key_names_still_read(self):
        """A home written before the keys were renamed (`he`, `his`) keeps its wording; the new names win."""
        with tempfile.TemporaryDirectory() as d:
            Path(d, "praxis.yaml").write_text("home: ~/Praxis\nprincipal:\n  name: Sam\n  he: they\n  his: their\n")
            old = principal.principal(d)
            Path(d, "praxis.yaml").write_text("home: ~/Praxis\nprincipal:\n  name: Sam\n  he: x\n  his: y\n  they: she\n  their: her\n")
            both = principal.principal(d)
        self.assertEqual((old["they"], old["their"]), ("they", "their"))
        self.assertEqual((both["they"], both["their"]), ("she", "her"))


if __name__ == "__main__":
    unittest.main()
