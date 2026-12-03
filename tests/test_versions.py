"""Version numbers (RELEASING.md, core/tools/versions.py): the words every command uses, px --version and px status,
the installation's record, and the release check's rule. Made-up git repositories in a temporary folder.
Standard library only: python3 -m unittest test_versions"""
import io, json, os, re, shutil, subprocess, sys, tempfile, unittest
from contextlib import redirect_stdout
from pathlib import Path

TREE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TREE / "core/tools")); sys.path.insert(0, str(TREE / "adapters")); sys.path.insert(0, str(Path(__file__).resolve().parent))
import versions  # noqa: E402
CHECK = TREE / "core/tools/check_release.py"
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@example.com", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
CHANGES = "# Change list\n\n## Unreleased, to be {n}\n\n- A new ability.\n\n## 5.0.0, 28 November 2026\n\n- The first.\n"
FIRST = "# Change list\n\n## 5.0.0, 28 November 2026\n\n- The first.\n"
RELEASED = "# Change list\n\n## {n}, 5 December 2026\n\n- A new ability.\n\n## 5.0.0, 28 November 2026\n\n- The first.\n"


def git(repo, *a):
    return subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True, text=True, env=ENV).stdout.strip()


def commit(repo, msg="c"):
    git(repo, "add", "-A"); git(repo, "commit", "-q", "--allow-empty", "-m", msg); return git(repo, "rev-parse", "HEAD")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.r = Path(os.path.realpath(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def repo(self, name="code"):
        d = self.r / name; d.mkdir(); git(d, "init", "-q", "-b", "main"); return d


class Words(Base):
    """What a copy says it is, from its history: a release, after one, or with no tag in the copy."""
    def history(self):
        d = self.repo(); (d / "VERSION").write_text("5.0.0\n"); (d / "CHANGELOG.md").write_text(FIRST)
        commit(d); git(d, "tag", "-a", "v5.0.0", "-m", "5.0.0")
        return d

    def test_a_release_says_released_with_its_date(self):
        d = self.history(); r = versions.describe(d)
        self.assertTrue(r["release"]); self.assertEqual(r["words"], f"Praxis 5.0.0, released 28 November 2026; commit {git(d, 'rev-parse', 'HEAD')[:12]}")

    def test_unreleased_says_so_and_how_far_after_the_release(self):
        d = self.history(); (d / "VERSION").write_text("5.1.0\n"); (d / "CHANGELOG.md").write_text(CHANGES.format(n="5.1.0")); commit(d); head = commit(d)
        r = versions.describe(d)
        self.assertFalse(r["release"])
        self.assertEqual(r["words"], f"Praxis 5.1.0, not yet released; commit {head[:12]}, 2 commit(s) after release 5.0.0")
        (d / "VERSION").write_text("5.1.1\n")   # an uncommitted change is named
        self.assertTrue(versions.describe(d)["words"].endswith("; with uncommitted changes"))

    def test_public_tag_counts_and_a_release_not_raised_since_is_not_the_bare_number(self):
        d = self.repo(); (d / "VERSION").write_text("5.1.0\n"); (d / "CHANGELOG.md").write_text(RELEASED.format(n="5.1.0")); commit(d)
        git(d, "tag", "public/v5.1.0"); self.assertTrue(versions.describe(d)["release"])
        head = commit(d)
        self.assertEqual(versions.describe(d)["words"], f"Praxis 5.1.0 and 1 commit(s) after it, not a release; commit {head[:12]}")

    def test_no_release_tag_in_the_copy(self):
        d = self.repo(); (d / "VERSION").write_text("5.1.0\n"); (d / "CHANGELOG.md").write_text(CHANGES.format(n="5.1.0")); head = commit(d)
        self.assertEqual(versions.describe(d)["words"], f"Praxis 5.1.0, not yet released; commit {head[:12]}, after release 5.0.0 (its tag is not in this copy)")

    def test_a_tag_that_does_not_match_version_is_named(self):
        d = self.history(); (d / "VERSION").write_text("5.1.0\n"); commit(d); git(d, "tag", "v5.0.1")
        w = versions.describe(d)["words"]
        self.assertIn("5.1.0, not yet released", w); self.assertIn("tagged as release 5.0.1, which VERSION does not say", w)

    def test_no_history(self):
        (self.r / "VERSION").write_text("5.1.0\n")
        w = versions.describe(self.r)["words"]
        self.assertEqual(w, "Praxis 5.1.0, release state not known (no git history and no installation record); commit not known")

    def test_the_number_is_three_numbers_on_one_line(self):
        for bad in ("5.1\n", "v5.1.0\n", "5.1.0\n5.2.0\n", "5.1.0-rc1\n", ""):
            with self.assertRaises(versions.VersionError): versions.parse_number(bad)
        self.assertEqual(versions.parse_number("5.1.0"), "5.1.0"); self.assertEqual(versions.parse_number("5.1.0\n"), "5.1.0")

    def test_an_installation_says_what_its_manifest_recorded(self):
        inst = self.r / "installs/x"; (inst / "code").mkdir(parents=True); (inst / "code/VERSION").write_text("5.1.0\n")
        (inst / "MANIFEST.json").write_text(json.dumps({"id": "x", "core_commit": "a" * 40, "files": {}, "names": []}))
        r = versions.describe(inst / "code")
        self.assertIn("made before versions were recorded", r["words"]); self.assertIn("commit aaaaaaaaaaaa", r["words"])
        rec = {"number": "5.1.0", "commit": "b" * 40, "release": False, "after": "5.0.0", "commits_after": 3}
        (inst / "MANIFEST.json").write_text(json.dumps({"id": "x", "core_commit": "b" * 40, "files": {}, "names": [], "version": rec}))
        r = versions.describe(inst / "code")
        self.assertEqual((r["words"], r["where"]), ("Praxis 5.1.0, not yet released; commit bbbbbbbbbbbb, 3 commit(s) after release 5.0.0", "installation x, release state as recorded at installation"))


class Command(Base):
    """px --version and px status, run as a user runs them, from a copy of this tree's code in its own history."""
    def copy(self):
        d = self.repo()
        shutil.copytree(TREE / "adapters", d / "adapters", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(TREE / "core/tools", d / "core/tools", ignore=shutil.ignore_patterns("__pycache__"))
        (d / "VERSION").write_text("5.0.0\n"); (d / "CHANGELOG.md").write_text("# Change list\n\n## 5.0.0, 28 November 2026\n\n- The first.\n")
        commit(d); git(d, "tag", "-a", "v5.0.0", "-m", "5.0.0"); return d

    def px(self, d, *a):
        home = self.r / "home"; home.mkdir(exist_ok=True)
        r = subprocess.run([sys.executable, "-I", "-B", str(d / "adapters/praxis_cli.py"), *a], capture_output=True, text=True,
                           env={**ENV, "PRAXIS_HOME": str(home), "HOME": str(self.r)})
        return r.returncode, r.stdout + r.stderr

    def test_version_and_status_say_release_then_not_yet_released(self):
        d = self.copy(); c1 = git(d, "rev-parse", "HEAD")
        rc, out = self.px(d, "--version")
        self.assertEqual(rc, 0); self.assertEqual(out.strip(), f"Praxis 5.0.0, released 28 November 2026; commit {c1[:12]} (the checkout at {d})")
        (d / "VERSION").write_text("5.1.0\n"); (d / "CHANGELOG.md").write_text(CHANGES.format(n="5.1.0")); c2 = commit(d)
        words = f"Praxis 5.1.0, not yet released; commit {c2[:12]}, 1 commit(s) after release 5.0.0"
        self.assertEqual(self.px(d, "--version")[1].strip(), f"{words} (the checkout at {d})")
        rc, out = self.px(d, "status")
        self.assertEqual(rc, 0, out); self.assertEqual(out.splitlines()[0], f"version: {words} (the checkout at {d})")

    def test_this_tree_is_on_its_way_to_5_1_0(self):
        self.assertEqual(versions.read_number(TREE), "5.1.0")
        r = subprocess.run([sys.executable, "-I", "-B", str(TREE / "adapters/praxis_cli.py"), "--version"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0); self.assertIn("Praxis 5.1.0, ", r.stdout)
        rec = versions.describe(TREE)
        if rec.get("commit") and not rec.get("release"): self.assertIn("Praxis 5.1.0, not yet released; commit ", r.stdout)
        if not rec.get("commit"):   # an export: no git history and no installation record
            self.assertIn("Praxis 5.1.0, release state not known (no git history and no installation record); commit not known", r.stdout)


class Installation(Base):
    """An install records the version of the commit it installs, and px status says it."""
    def test_manifest_and_status(self):
        import test_install, install
        f = test_install.Fixture("setUp"); f.setUp()
        try:
            src = f.src; (src / "VERSION").write_text("5.0.0\n"); (src / "CHANGELOG.md").write_text("# Change list\n\n## 5.0.0, 28 November 2026\n\n- The first.\n")
            commit(src); git(src, "tag", "-a", "v5.0.0", "-m", "5.0.0")
            (src / "VERSION").write_text("5.1.0\n"); (src / "CHANGELOG.md").write_text(CHANGES.format(n="5.1.0")); head = commit(src)
            rc, out = f.run_install(); self.assertEqual(rc, 0, out)
            v = f.current()["version"]; words = f"Praxis 5.1.0, not yet released; commit {head[:12]}, 1 commit(s) after release 5.0.0"
            self.assertEqual((v["number"], v["commit"], v["release"], v["after"], v["words"]), ("5.1.0", head, False, "5.0.0", words))
            self.assertEqual(versions.describe(f.root / "current/code")["words"], words)   # px --version from the installation
            buf = io.StringIO()
            with redirect_stdout(buf): install.status(f.home, f.user)
            self.assertIn(f"  version, as recorded at installation: {words}\n", buf.getvalue())
            git(src, "tag", "-a", "v5.1.0", "-m", "5.1.0")   # the same commit, once tagged and installed again, is the release
            (src / "CHANGELOG.md").write_text(RELEASED.format(n="5.1.0")); head = commit(src); git(src, "tag", "-f", "-a", "v5.1.0", "-m", "5.1.0")
            import time; time.sleep(1.1)
            rc, out = f.run_install(); self.assertEqual(rc, 0, out)
            self.assertEqual(f.current()["version"]["words"], f"Praxis 5.1.0, released 5 December 2026; commit {head[:12]}")
        finally:
            f.tearDown()


class ReleaseRule(Base):
    """The strict release check refuses a number already published, a missing or empty section, a section headed
    Unreleased for another number and change notes not gathered; it never assumes which versions are published."""
    def setUp(self):
        super().setUp()
        self.tree = self.r / "export"; self.tree.mkdir(); (self.tree / "README.md").write_text("A tree.\n")
        (self.tree / "VERSION").write_text("5.1.0\n"); (self.tree / "CHANGELOG.md").write_text(RELEASED.format(n="5.1.0"))
        self.terms = self.r / "terms.txt"; self.terms.write_text("Jane Roe\n")
        self.pub = self.repo("public"); commit(self.pub); git(self.pub, "tag", "public/v5.0.0"); git(self.pub, "tag", "public/v4.0-checkpoint")
        self.core = self.repo("core"); commit(self.core); git(self.core, "tag", "v5.0.0")

    def strict(self, *extra, published=True):
        pubs = ["--published", str(self.pub), "--published", str(self.core)] if published else []
        r = subprocess.run([sys.executable, "-I", "-B", str(CHECK), str(self.tree), "--strict", "--terms", str(self.terms), "--json", *pubs, *extra],
                           capture_output=True, text=True)
        return r.returncode, json.loads(r.stdout)

    def test_a_release_passes(self):
        rc, out = self.strict()
        self.assertEqual((rc, out["failures"], out["published_versions"]), (0, [], ["5.0.0"]))

    def problems(self):
        rc, out = self.strict(); self.assertEqual(rc, 1); return " | ".join(out["version_problems"])

    def test_already_published(self):
        (self.tree / "VERSION").write_text("5.0.0\n"); self.assertIn("5.0.0 is already published", self.problems())
        (self.tree / "VERSION").write_text("5.1.0\n"); git(self.core, "tag", "v5.1.0")   # a tag on the general code alone is enough
        self.assertIn("5.1.0 is already published", self.problems())

    def test_no_section_still_unreleased_and_empty(self):
        (self.tree / "CHANGELOG.md").write_text("# Change list\n\n## 5.0.0, 28 November 2026\n\n- The first.\n")
        self.assertIn("no section for 5.1.0", self.problems())
        (self.tree / "CHANGELOG.md").write_text(CHANGES.format(n="5.1.0"))   # on its way: passes, with a note to date it
        rc, out = self.strict(); self.assertEqual((rc, out["failures"]), (0, []))
        self.assertIn("still headed 'Unreleased, to be 5.1.0'", out["version_notices"][0])
        (self.tree / "CHANGELOG.md").write_text("# Change list\n\n## Unreleased, to be 5.1.0\n\n## 5.0.0, 28 November 2026\n\n- The first.\n")
        self.assertIn("the section for 5.1.0 (line 3) is empty", self.problems())
        (self.tree / "CHANGELOG.md").write_text("# Change list\n\n## 5.1.0, 5 December 2026\n\n<!-- nothing -->\n\n## 5.0.0, 28 November 2026\n\n- The first.\n")
        self.assertIn("the section for 5.1.0 (line 3) is empty", self.problems())
        (self.tree / "CHANGELOG.md").unlink(); self.assertIn("no CHANGELOG.md", self.problems())

    def test_leftover_unreleased_section_and_notes(self):
        (self.tree / "CHANGELOG.md").write_text("## Unreleased, to be 5.1.1\n\n" + RELEASED.format(n="5.1.0"))
        self.assertIn("a section headed 'Unreleased, to be 5.1.1' beside the one for 5.1.0", self.problems())
        (self.tree / "CHANGELOG.md").write_text(RELEASED.format(n="5.1.0"))
        (self.tree / "changes").mkdir(); (self.tree / "changes/README.md").write_text("What this folder is.\n")
        self.assertEqual(self.strict()[0], 0)                                     # the folder's README is not a note
        (self.tree / "changes/some-branch.md").write_text("- Something new.\n")
        self.assertIn("1 change note(s) in changes/ not gathered", self.problems())

    def test_published_is_never_assumed(self):
        rc, out = self.strict(published=False)
        self.assertEqual(rc, 1); self.assertIn("no --published repository", out["version_problems"][0])
        rc, out = self.strict("--published", str(self.r / "nowhere"))
        self.assertEqual(rc, 1); self.assertIn("not a git repository", " ".join(out["version_problems"]))

    def test_no_version_file(self):
        (self.tree / "VERSION").unlink(); self.assertIn("no VERSION file", self.problems())

    def test_everyday_mode_lints_only_a_tree_with_version(self):
        def everyday():
            r = subprocess.run([sys.executable, "-I", "-B", str(CHECK), str(self.tree), "--terms", str(self.terms), "--json"], capture_output=True, text=True)
            return r.returncode, json.loads(r.stdout)["version_problems"]
        (self.tree / "CHANGELOG.md").write_text(CHANGES.format(n="5.1.0")); self.assertEqual(everyday(), (0, []))   # on its way: fine
        (self.tree / "VERSION").write_text("5.2\n"); self.assertEqual(everyday()[0], 1)
        (self.tree / "VERSION").write_text("5.2.0\n"); self.assertTrue(any("no section for 5.2.0" in x for x in everyday()[1]))
        (self.tree / "VERSION").write_text("5.1.0\n"); (self.tree / "changes").mkdir(); (self.tree / "changes/b.md").write_text("- one\n- two\n")
        self.assertIn("changes/b.md: a change note is one line; it has 2", everyday()[1][0])
        (self.tree / "changes/b.md").unlink(); (self.tree / "VERSION").unlink(); self.assertEqual(everyday(), (0, []))


class ThisTree(unittest.TestCase):
    """The change list of this tree: the release 5.0.0 dated, the next one to be 5.1.0 with the merged changes."""
    def test_change_list(self):
        self.assertEqual(versions.lint(TREE), [])
        secs = versions.sections((TREE / "CHANGELOG.md").read_text(encoding="utf-8"))
        self.assertEqual([(s["heading"], s["unreleased"]) for s in secs[1:2]], [("## 5.0.0, 28 November 2026", False)])
        prs = re.findall(r"pull\s+request (\d+)", " ".join(secs[0]["entries"]))
        if secs[0]["unreleased"]:   # on its way: the notes as merged
            self.assertEqual(secs[0]["heading"], "## Unreleased, to be 5.1.0")
            self.assertEqual(prs, ["11", "12", "14", "15", "16", "17", "13"])               # one line each, in merge order
        else:                       # dated by RELEASING step 1: the notes as gathered
            self.assertRegex(secs[0]["heading"], r"^## 5\.1\.0, \d{1,2} [A-Z][a-z]+ \d{4}$")
            self.assertEqual(prs, ["12", "11", "14", "14", "15", "16", "17", "13", "18", "20", "21", "22"])
        self.assertTrue(secs[1]["entries"])


if __name__ == "__main__":
    unittest.main()
