"""The strict release check (core/tools/check_release.py --strict), the publication gate run on an export.
Standard library only: python3 -m unittest test_release_strict"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parents[1] / "core/tools/check_release.py"


def run(tree, *args):
    r = subprocess.run([sys.executable, "-I", "-B", str(CHECK), str(tree), *args], capture_output=True, text=True)
    return r.returncode, r.stdout


class StrictRelease(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); root = Path(self.tmp.name)
        self.tree = root / "export"; (self.tree / "core/skills/x").mkdir(parents=True)
        (self.tree / "core/skills/x/SKILL.md").write_text("A clean procedure.\n")
        (self.tree / "README.md").write_text("A tree.\n")
        self.terms = root / "terms.txt"; self.terms.write_text("Jane Roe\nJOURNALX\n[decide]\n=Rex\n")
        # The version rule (RELEASING.md): a number not yet published, with its dated section; tested in test_versions.
        (self.tree / "VERSION").write_text("1.0.0\n"); (self.tree / "CHANGELOG.md").write_text("## 1.0.0, 1 December 2026\n\n- First.\n")
        self.published = root / "published"; self.published.mkdir()
        subprocess.run(["git", "init", "-q", str(self.published)], check=True)

    def tearDown(self):
        self.tmp.cleanup()

    def strict(self):
        rc, out = run(self.tree, "--strict", "--terms", str(self.terms), "--json", "--published", str(self.published))
        return rc, json.loads(out)

    def test_clean_export_passes(self):
        rc, out = self.strict()
        self.assertEqual((rc, out["failures"]), (0, []))

    def test_missing_terms_file_fails(self):
        rc, out = run(self.tree, "--strict", "--terms", str(self.terms) + ".absent")
        self.assertEqual(rc, 1); self.assertIn("no private terms file", out)
        rc, _ = run(self.tree, "--terms", str(self.terms) + ".absent")   # the everyday mode still passes on patterns
        self.assertEqual(rc, 0)

    def test_empty_terms_file_fails(self):
        self.terms.write_text("# nothing\n")
        self.assertEqual(run(self.tree, "--strict", "--terms", str(self.terms))[0], 1)

    def test_decide_binary_link_records_and_names_fail(self):
        (self.tree / "core/skills/x/notes.md").write_text("Ask Rex.\n")
        (self.tree / "core/skills/x/blob.bin").write_bytes(b"\0\1\2")
        os.symlink("SKILL.md", self.tree / "core/skills/x/alias.md")
        (self.tree / "docs").mkdir(); (self.tree / "docs/brief.md").write_text("clean\n")
        (self.tree / "core/skills/x/Jane Roe notes.md").write_text("clean\n")
        (self.tree / ".github").mkdir(); (self.tree / ".github/ci.yml").write_text("owner: JOURNALX\n")
        rc, out = self.strict()
        kinds = sorted({f["kind"] for f in out["failures"]})
        self.assertEqual(rc, 1)
        self.assertEqual(kinds, ["a link", "file name: private term", "for the principal to decide, unresolved",
                                 "not read (binary or not UTF-8)", "private term", "working records in a release"])
        self.assertTrue(any(f["file"] == ".github/ci.yml" for f in out["failures"]))   # hidden folders are part of an export

    def test_exception_bound_to_hash(self):
        f = self.tree / "core/skills/x/journals.md"; f.write_text("Search JOURNALX.\n")
        digest = hashlib.sha256(f.read_bytes()).hexdigest()
        self.terms.write_text(f"JOURNALX\n[allow]\ncore/skills/x/journals.md: JOURNALX\n")
        rc, out = self.strict()
        self.assertEqual(rc, 1); self.assertTrue(out["exceptions_not_applied"])     # no hash: not applied
        self.terms.write_text(f"JOURNALX\n[allow]\ncore/skills/x/journals.md sha256={digest}: JOURNALX\n")
        self.assertEqual(self.strict()[0], 0)
        f.write_text("Search JOURNALX and more.\n")                                   # changed since review
        rc, out = self.strict()
        self.assertEqual(rc, 1); self.assertEqual(out["exceptions_not_applied"][0]["reviewed"], digest)

    def test_home_pattern_fails(self):
        """A pattern the home's terms file gives (here: Greek letters) fails like a term; no script is built in."""
        (self.tree / "core/skills/x/notes.md").write_text("Notes: \u03b1\u03b2\u03b3.\n")
        self.assertEqual(self.strict()[0], 0)
        self.terms.write_text("Jane Roe\n[pattern]\n[\\u0370-\\u03ff]+\n")
        rc, out = self.strict()
        self.assertEqual(rc, 1); self.assertEqual(out["failures"][0]["term"], "/[\\u0370-\\u03ff]+/")

    def test_reviewed_binary_by_hash(self):
        b = self.tree / "core/skills/x/template.bin"; b.write_bytes(b"\0reviewed")
        digest = hashlib.sha256(b.read_bytes()).hexdigest()
        self.terms.write_text(f"Jane Roe\n[allow]\ncore/skills/x/template.bin sha256={digest}: (binary)\n")
        self.assertEqual(self.strict()[0], 0)


if __name__ == "__main__":
    unittest.main()
