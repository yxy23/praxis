"""The release check's version rules, round 2 (RELEASING.md, core/tools/versions.py): every check the everyday mode makes
also runs under --strict, which then adds the publication checks; and nothing under changes/ is ever silently left
ungathered. Each malformed case goes to both modes through the real command. Standard library only:
python3 -m unittest test_versions_rules"""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

TREE = Path(__file__).resolve().parents[1]
CHECK = TREE / "core/tools/check_release.py"
VERSIONS = TREE / "core/tools/versions.py"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_versions import RELEASED, CHANGES, git, commit  # noqa: E402

R = RELEASED.format(n="5.1.0")
U = CHANGES.format(n="5.1.0")
TOP = "# Change list\n\n"
# (name, the change list or None to keep the valid one, VERSION or None, {path under changes/: bytes or "dir"}, the check
# that must refuse it). Every check the everyday mode makes is here at least once.
CASES = [
    ("duplicate current section, both dated", R + "\n## 5.1.0, 6 December 2026\n\n- A second text.\n", None, {}, "duplicate-section"),
    ("duplicate current section, to be and dated", TOP + "## Unreleased, to be 5.1.0\n\n- One.\n\n" + R[len(TOP):], None, {}, "duplicate-section"),
    ("duplicate historical section", R + "\n## 5.0.0, 27 November 2026\n\n- Again.\n", None, {}, "duplicate-section"),
    ("malformed heading: two numbers", R.replace("## 5.0.0, 28 November 2026", "## 5.0, 28 November 2026"), None, {}, "heading-form"),
    ("malformed heading: no date", R.replace("## 5.0.0, 28 November 2026", "## 5.0.0"), None, {}, "heading-form"),
    ("malformed heading: Unreleased with no number", R.replace("# Change list\n\n", "# Change list\n\n## Unreleased\n\n- x\n\n"), None, {}, "heading-form"),
    ("malformed heading: a date that does not exist", R.replace("28 November 2026", "31 November 2026"), None, {}, "heading-form"),
    ("malformed heading: a third-level heading as a release", R.replace("## 5.0.0, 28", "### 5.0.0, 28"), None, {}, "heading-form"),
    ("sections out of order", TOP + "## 5.0.0, 28 November 2026\n\n- The first.\n\n## 5.1.0, 5 December 2026\n\n- A new ability.\n", None, {}, "order"),
    ("Unreleased not first", TOP + "## 5.0.0, 28 November 2026\n\n- The first.\n\n## Unreleased, to be 5.1.0\n\n- x\n", None, {}, "order"),
    ("Unreleased for another number", TOP + "## Unreleased, to be 5.2.0\n\n- x\n\n" + R[len(TOP):], None, {}, "unreleased-number"),
    ("no section for VERSION", TOP + "## 5.0.0, 28 November 2026\n\n- The first.\n", None, {}, "section-for-number"),
    ("no change list", "", None, {}, "section-for-number"),
    ("VERSION not three numbers", None, "5.1\n", {}, "version-file"),
    ("VERSION on two lines", None, "5.1.0\n5.2.0\n", {}, "version-file"),
    ("a note in a branch folder", None, None, {"feature": "dir", "feature/new-command.md": b"- A new command.\n"}, "note-form"),
    ("an empty folder under changes/", None, None, {"empty": "dir"}, "note-form"),
    ("a note of another file type", None, None, {"new-command.txt": b"- A new command.\n"}, "note-form"),
    ("an empty note", None, None, {"empty.md": b""}, "note-form"),
    ("a note of two lines", None, None, {"two.md": b"- one\n- two\n"}, "note-form"),
    ("a hidden entry", None, None, {".new-command.md": b"- hidden\n"}, "note-form"),
    ("a README in a branch folder", None, None, {"feature": "dir", "feature/README.md": b"x\n"}, "note-form"),
    ("a link", None, None, {"linked.md": "link"}, "note-form"),
]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.r = Path(os.path.realpath(self.tmp.name))
        self.tree = self.r / "export"; self.tree.mkdir(); (self.tree / "README.md").write_text("A tree.\n")
        (self.tree / "VERSION").write_text("5.1.0\n"); (self.tree / "CHANGELOG.md").write_text(R)
        (self.tree / "changes").mkdir(); (self.tree / "changes/README.md").write_text("What this folder is.\n")
        self.terms = self.r / "terms.txt"; self.terms.write_text("Jane Roe\n")
        self.pub = self.r / "public"; self.pub.mkdir(); git(self.pub, "init", "-q", "-b", "main"); commit(self.pub); git(self.pub, "tag", "public/v5.0.0")

    def tearDown(self):
        self.tmp.cleanup()

    def mode(self, strict):
        a = [sys.executable, "-I", "-B", str(CHECK), str(self.tree), "--terms", str(self.terms), "--json"]
        if strict: a += ["--strict", "--published", str(self.pub)]
        r = subprocess.run(a, capture_output=True, text=True)
        try: out = json.loads(r.stdout)
        except ValueError: self.fail(f"no JSON answer: {r.stdout[-500:]} {r.stderr[-500:]}")
        return r.returncode, out["version_problems"]

    def apply(self, changelog, version, entries):
        if changelog is not None:
            if changelog == "": (self.tree / "CHANGELOG.md").unlink()
            else: (self.tree / "CHANGELOG.md").write_text(changelog)
        if version is not None: (self.tree / "VERSION").write_text(version)
        for rel, body in entries.items():
            p = self.tree / "changes" / rel
            if body == "dir": p.mkdir()
            elif body == "link": os.symlink("README.md", p)
            else: p.write_bytes(body)


class BothModes(Base):
    """Each malformed case is refused by the everyday mode and by --strict, by the same check, named."""
    def test_the_valid_controls_pass(self):
        self.assertEqual(self.mode(False), (0, [])); self.assertEqual(self.mode(True), (0, []))
        (self.tree / "CHANGELOG.md").write_text(U)                  # on its way: both modes pass
        self.assertEqual(self.mode(False), (0, [])); self.assertEqual(self.mode(True)[0], 0)

    def test_each_malformed_case_fails_in_both_modes(self):
        for name, changelog, version, entries, check in CASES:
            with self.subTest(name):
                self.tearDown(); self.setUp(); self.apply(changelog, version, entries)
                for strict in (False, True):
                    rc, probs = self.mode(strict)
                    self.assertEqual(rc, 1, f"{'strict' if strict else 'everyday'}: {name}: {probs}")
                    self.assertTrue(any(p.startswith(f"[{check}]") for p in probs), f"{'strict' if strict else 'everyday'}: {name}: {probs}")

    def test_strict_only_checks(self):
        cases = [("an ungathered note", None, None, {"new-command.md": b"- A new command.\n"}, "notes-gathered"),
                 ("an empty section for VERSION", TOP + "## 5.1.0, 5 December 2026\n\n## 5.0.0, 28 November 2026\n\n- The first.\n", None, {}, "section-not-empty")]
        for name, changelog, version, entries, check in cases:
            with self.subTest(name):
                self.tearDown(); self.setUp(); self.apply(changelog, version, entries)
                self.assertEqual(self.mode(False), (0, []), name)
                rc, probs = self.mode(True)
                self.assertEqual(rc, 1); self.assertTrue(any(p.startswith(f"[{check}]") for p in probs), probs)
        self.tearDown(); self.setUp(); git(self.pub, "tag", "public/v5.1.0")
        rc, probs = self.mode(True); self.assertEqual(rc, 1); self.assertTrue(any(p.startswith("[not-published]") for p in probs), probs)

    def test_the_reviewers_cases(self):
        """The nested note fails by its name; its flat control fails as ungathered; two dated 5.1.0 sections fail."""
        self.apply(None, None, {"feature": "dir", "feature/new-command.md": b"A new command, not gathered yet.\n"})
        rc, probs = self.mode(True); self.assertEqual(rc, 1); self.assertTrue(any("feature/new-command.md" in p for p in probs), probs)
        self.tearDown(); self.setUp(); self.apply(None, None, {"new-command.md": b"A new command, not gathered yet.\n"})
        rc, probs = self.mode(True); self.assertEqual(rc, 1); self.assertTrue(any("new-command.md" in p and "not gathered" in p for p in probs), probs)
        self.tearDown(); self.setUp(); self.apply(R + "\n## 5.1.0, 6 December 2026\n\n- Conflicting second release entry.\n", None, {})
        rc, probs = self.mode(True); self.assertEqual(rc, 1); self.assertTrue(any(p.startswith("[duplicate-section]") for p in probs), probs)


class ChecksList(unittest.TestCase):
    """The scripted list of every version check and the modes it runs in: every everyday check runs under strict too,
    and every check is exercised by a case above."""
    def test_list(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(VERSIONS), "--checks", "--json"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr); checks = json.loads(r.stdout)
        ids = [c["id"] for c in checks]; self.assertEqual(len(ids), len(set(ids)))
        for c in checks:
            self.assertIn("strict", c["modes"], c)                                # strict includes, never replaces
        covered = {c[-1] for c in CASES} | {"notes-gathered", "section-not-empty", "not-published"}
        self.assertEqual(set(ids), covered)
        everyday = {c["id"] for c in checks if "everyday" in c["modes"]}
        self.assertEqual(everyday, {c[-1] for c in CASES})


if __name__ == "__main__":
    unittest.main()
