"""The pinned installation (adapters/install.py) and the effective skill (adapters/compose.py), on a made-up tree and
home in a temporary folder. Standard library only: python3 -m unittest test_install"""
import errno, io, json, os, shutil, stat, subprocess, sys, tempfile, unittest
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path

TREE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TREE / "adapters"))
import install, compose  # noqa: E402

SKILL = """---
name: {name}
description: Use when testing.
scope: public
---

## Purpose

Test.

## When not to use

Never.

## Inputs

- A message.

<!-- private: account-scope -->

## Procedure

1. Read `references/steps.md`.

## Output

Nothing.

## Done means

Done.

## Stop and ask

Always.
"""
RULES = """# Private overlay

Read together.

## Accounts

The work account is ours.

## Notes

```markdown
an unclosed fence

## Notes

Second notes.

## Left over

Kept at the end.
"""


def git(repo, *a):
    subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True,
                   env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"})


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); r = Path(self.tmp.name)
        self.src, self.home, self.user, self.root = r / "src", r / "home", r / "user", r / "inst"
        for p in ("core/skills/alpha/references", "core/skills/beta", "core/tools", "adapters"):
            (self.src / p).mkdir(parents=True)
        (self.src / "core/skills/alpha/SKILL.md").write_text(SKILL.format(name="alpha"))
        (self.src / "core/skills/alpha/references/steps.md").write_text("# Steps\n\nStep one.\n\n<!-- private: report-labels -->\n")
        (self.src / "core/skills/beta/SKILL.md").write_text(SKILL.format(name="beta").replace("<!-- private: account-scope -->\n", ""))
        for f in ("check.py", "praxis_home.py"):
            (self.src / "core/tools" / f).write_bytes((TREE / "core/tools" / f).read_bytes())
        for f in ("install.py", "compose.py", "skill_plan.py", "skill_discovery.py", "publish.py", "plainfile.py"):
            (self.src / "adapters" / f).write_bytes((TREE / "adapters" / f).read_bytes())
        git(self.src, "init", "-q", "-b", "main"); git(self.src, "add", "."); git(self.src, "commit", "-qm", "one")
        (self.home / "skills/alpha").mkdir(parents=True); (self.home / "skills/beta").mkdir()
        (self.home / "skills/alpha/rules.private.md").write_text(RULES)
        (self.home / "skills/alpha/placement.yaml").write_text(
            'mode: inline\nslots:\n  account-scope: ["Accounts"]\n  report-labels: ["Notes [1]", "Notes [2]"]\n')
        (self.home / "skills/beta/data").mkdir(); (self.home / "skills/beta/data/layout.json").write_text('{"a": 1}')
        git(self.home, "init", "-q", "-b", "main"); self.write_settings()

    def write_settings(self, extra=""):
        (self.home / "praxis.yaml").write_text(
            f"install:\n  root: {self.root}\n  source: {self.src}\n  required:\n    beta: [data/layout.json]\n{extra}")
        self.commit_home()

    def commit_home(self, message="home"):
        git(self.home, "add", "-A"); git(self.home, "commit", "-q", "--allow-empty", "-m", message)

    def tearDown(self):
        self.tmp.cleanup()

    def run_install(self, *a, **k):
        out = io.StringIO()
        with redirect_stdout(out):
            try: rc = install.install(self.home, self.user, *a, **{"by": "test", **k})
            except install.InstallError as e: rc = e
        return rc, out.getvalue()

    def current(self):
        return json.loads((self.root / "current/MANIFEST.json").read_text())


class Install(Fixture):
    def test_install_switch_compose_and_rollback(self):
        rc, _ = self.run_install(); self.assertEqual(rc, 0)
        first = self.current()["id"]
        self.assertEqual(install.verify(self.root / "current"), [])
        for d in (self.home / ".claude/skills", self.user / ".agents/skills"):
            self.assertEqual(os.readlink(d / "alpha"), str(self.root / "current/skills/alpha"))
        skill = (self.root / "current/skills/alpha/SKILL.md").read_text()
        steps = (self.root / "current/skills/alpha/references/steps.md").read_text()
        self.assertIn("The work account is ours.", skill.split("## Procedure")[0])             # placed at its slot
        self.assertIn("Second notes.", steps); self.assertIn("an unclosed fence", steps)
        self.assertIn("Kept at the end.", skill.split("## Stop and ask")[1])                   # the rest at the end
        self.assertIn(str(self.root / "installs" / first / "skills/alpha"), skill)              # names its own folder
        self.assertTrue(any("never closes" in w for w in self.current()["compositions"]["alpha"]["warnings"]))
        self.assertIn("skills/alpha/rules.private.md", self.current()["home_inputs"])
        # a second installation, then back
        (self.src / "core/skills/beta/references").mkdir(); (self.src / "core/skills/beta/references/new.md").write_text("new\n")
        git(self.src, "add", "."); git(self.src, "commit", "-qm", "two")
        import time; time.sleep(1.1)
        self.assertEqual(self.run_install()[0], 0); second = self.current()["id"]
        self.assertNotEqual(first, second); self.assertTrue((self.root / "current/skills/beta/references/new.md").is_file())
        out = io.StringIO()
        with redirect_stdout(out): self.assertEqual(install.rollback(self.home, self.user, by="test"), 0)
        self.assertEqual(self.current()["id"], first)
        self.assertEqual(Path(os.readlink(self.root / "previous")).name, second)

    def test_unsound_maps_change_nothing(self):
        self.assertEqual(self.run_install()[0], 0); before = os.readlink(self.root / "current")
        cases = {
            "skill_names: ['x']\n": "must be a mapping",
            "skill_names:\n  gamma: nothere\n": "no public skill nothere",
            "skill_names:\n  gamma: alpha\n  delta: alpha\n": "already this home's gamma",
            "skill_names:\n  beta: alpha\n": "already a skill",
        }
        for extra, why in cases.items():
            self.write_settings(extra); rc, _ = self.run_install()
            self.assertIsInstance(rc, install.InstallError, extra); self.assertIn(why, str(rc))
            self.assertEqual(os.readlink(self.root / "current"), before)
        self.assertEqual(list(self.root.glob(".staging-*")), [])

    def test_missing_required_file_and_bad_placement(self):
        (self.home / "skills/beta/data/layout.json").unlink(); self.commit_home()
        rc, _ = self.run_install(); self.assertIn("required private file missing", str(rc))
        self.assertFalse((self.root / "current").exists())
        (self.home / "skills/beta/data/layout.json").write_text('{"a": 1}')
        (self.home / "skills/alpha/placement.yaml").write_text('slots:\n  nowhere: ["Accounts"]\n'); self.commit_home()
        self.assertIn("is not marked", str(self.run_install()[0]))
        (self.home / "skills/alpha/placement.yaml").write_text('slots:\n  account-scope: ["Absent"]\n'); self.commit_home()
        self.assertIn("no section", str(self.run_install()[0]))

    def test_interrupted_install_leaves_current_whole(self):
        self.assertEqual(self.run_install()[0], 0); before = os.readlink(self.root / "current")
        git(self.src, "commit", "-q", "--allow-empty", "-m", "three")
        for stage in ("exported", "composed", "manifested", "journal", "placed"):
            r = subprocess.run([sys.executable, "-B", "-c",
                                "import sys; sys.path.insert(0, sys.argv[1]); import install; from pathlib import Path; "
                                "install.install(Path(sys.argv[2]), Path(sys.argv[3]), by='test')",
                                str(TREE / "adapters"), str(self.home), str(self.user)],
                               env={**os.environ, "PRAXIS_INSTALL_STOP_AT": stage}, capture_output=True, text=True)
            self.assertEqual(r.returncode, 9, r.stderr)
            self.assertEqual(os.readlink(self.root / "current"), before, stage)
            self.assertEqual(install.verify(self.root / "current"), [], stage)
        left = sorted(p.name for p in self.root.glob(".staging-*")); self.assertEqual(len(left), 4)   # exported, composed, manifested, journal
        n = len(os.listdir(self.root / "installs"))
        rc, out = self.run_install(); self.assertEqual(rc, 0, out)       # the next install finishes the placed one
        self.assertIn("was finished", out); self.assertEqual(len(os.listdir(self.root / "installs")), n)   # not built a second time
        self.assertNotEqual(os.readlink(self.root / "current"), before); self.assertEqual(os.readlink(self.root / "previous"), before)
        self.assertEqual(sorted(p.name for p in self.root.glob(".staging-*")), left)   # and keeps what the stopped runs left
        rc, out = self.run_install(); self.assertEqual(rc, 0, out); self.assertIn("nothing more to install", out)
        git(self.src, "commit", "-q", "--allow-empty", "-m", "four"); rc, out = self.run_install(); self.assertEqual(rc, 0, out)
        self.assertIn("kept, left by a stopped run", out); self.assertTrue(all(n in out for n in left), out)

    def test_manifest_mode(self):
        (self.home / "skills/alpha/placement.yaml").write_text("mode: manifest\n"); self.commit_home()
        self.assertEqual(self.run_install()[0], 0)
        inst = self.root / "current/skills/alpha"
        self.assertEqual((inst / "private/rules.private.md").read_text(), RULES)
        self.assertIn("Load, in this order", (inst / "SKILL.md").read_text())
        self.assertNotIn("Second notes.", (inst / "references/steps.md").read_text())

    def test_main_only_and_pull_request_record(self):
        git(self.src, "checkout", "-q", "-b", "feature"); (self.src / "core/skills/beta/x.md").write_text("x\n")
        git(self.src, "add", "."); git(self.src, "commit", "-qm", "feature work")
        rc, _ = self.run_install("feature"); self.assertIn("is not on main", str(rc))          # not merged: refused
        self.assertFalse((self.root / "current").exists())
        git(self.src, "checkout", "-q", "main"); git(self.src, "merge", "-q", "--no-ff", "feature", "-m", "Merge pull request #7 from someone/feature")
        rc, out = self.run_install(); self.assertEqual(rc, 0, out); self.assertIn("pull request #7", out)
        m = self.current(); self.assertEqual(m["pull_requests"]["brought_in_by"]["pull_request"], 7)
        self.assertEqual(m["installed_by"].split(" ")[0], "test")
        self.assertEqual(m["home_commit"], subprocess.run(["git", "-C", str(self.home), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip())
        rc, _ = self.run_install(by=""); self.assertIn("--by", str(rc))                           # who installs is required

    def test_home_edit_is_not_live_until_installed(self):
        self.assertEqual(self.run_install()[0], 0)
        rules = self.home / "skills/alpha/rules.private.md"
        rules.write_text(RULES.replace("The work account is ours.", "The work account is theirs."))
        self.assertEqual(self.run_install()[0], 0)                                               # uncommitted: not installed
        self.assertIn("is ours.", (self.root / "current/skills/alpha/SKILL.md").read_text())
        out = io.StringIO()
        with redirect_stdout(out): install.status(self.home, self.user)
        self.assertIn("not live until installed: skills/alpha/rules.private.md", out.getvalue())
        self.commit_home("rule change, recorded")
        self.assertEqual(self.run_install()[0], 0)
        self.assertIn("is theirs.", (self.root / "current/skills/alpha/SKILL.md").read_text())
        self.assertTrue((self.root / "current/homeproc/skills/beta/data/layout.json").is_file())      # data pinned too

    def test_an_edit_in_the_installation_is_found(self):
        self.assertEqual(self.run_install()[0], 0); inst = self.root / "current"
        (inst / "skills/alpha/SKILL.md").write_text("edited\n"); (inst / "code/extra.py").write_text("x\n")
        (inst / "homeproc/skills/beta/data/layout.json").unlink()
        door = self.home / ".agents/skills/alpha"; door.unlink(); door.symlink_to(self.src / "core/skills/alpha")
        out = io.StringIO()
        with redirect_stdout(out): install.status(self.home, self.user)
        s = out.getvalue(); self.assertIn("DIFFERS", s)
        for x in ("changed: skills/alpha/SKILL.md", "not in the manifest: code/extra.py", "missing: homeproc/skills/beta/data/layout.json", "doorway points elsewhere"):
            self.assertIn(x, s)
        rc, o = self.run_install(); self.assertEqual(rc, 0); self.assertIn("DIFFERS from its manifest", o)
        self.assertEqual(os.readlink(door), str(self.root / "current/skills/alpha"))                # the install puts it right
        rc, _ = self.run_install(); self.assertEqual(rc, 0)
        log = [json.loads(l) for l in (self.root / "log.jsonl").read_text().splitlines()]
        self.assertTrue(any(e["event"] == "difference" and e["found_by"] == "install" for e in log))

    def test_the_installed_engine_reads_the_installed_home(self):
        (self.src / "core/engine").mkdir(); (self.src / "core/engine/home.py").write_bytes((TREE / "core/engine/home.py").read_bytes())
        git(self.src, "add", "."); git(self.src, "commit", "-qm", "engine")
        (self.home / "skills/workflow-plan/data").mkdir(parents=True)
        (self.home / "skills/workflow-plan/data/settings.json").write_text('{"v": "committed"}'); self.commit_home()
        self.assertEqual(self.run_install()[0], 0)
        (self.home / "skills/workflow-plan/data/settings.json").write_text('{"v": "uncommitted"}')
        probe = ("import json, sys; sys.path.insert(0, sys.argv[1]); import home as H; "
                 "print(json.dumps([str(H.private_skills()), str(H.settings_file()), H.settings(), str(H.installation())]))")
        def ask(engine):
            r = subprocess.run([sys.executable, "-I", "-B", "-c", probe, str(engine)], capture_output=True, text=True,
                               env={**os.environ, "PRAXIS_HOME": str(self.home)})
            self.assertEqual(r.returncode, 0, r.stderr); return json.loads(r.stdout)
        inst = (self.root / os.readlink(self.root / "current")).resolve()
        skills, settings, value, where = ask(self.root / "current/code/core/engine")
        self.assertEqual((Path(skills), Path(where)), (inst / "homeproc/skills", inst))         # pinned with the engine
        self.assertEqual(value, {"v": "committed"})
        skills, settings, value, where = ask(self.src / "core/engine")                           # from a checkout: live
        self.assertEqual((Path(skills), value, where), (self.home / "skills", {"v": "uncommitted"}, "None"))

    def test_the_source_checkout_named_by_the_home_is_a_note_by_the_tree_a_refusal(self):
        (self.home / "skills/alpha/rules.private.md").write_text(RULES + f"\n## Paths\n\nRun `{self.src}/tools/x.py`.\n")
        self.commit_home(); rc, out = self.run_install(); self.assertEqual(rc, 0, out)
        self.assertIn("the home's own text for alpha names the source checkout", out)            # the home's words, installed as written
        # A helper of the tree, which the contract check does not read, so that the refusal is the installer's own
        # wherever the temporary folder is (a path under /Users/ in a SKILL.md is refused first by the contract check).
        (self.src / "core/skills/beta/tools").mkdir(); (self.src / "core/skills/beta/tools/y.sh").write_text(f"{self.src}/tools/y.py\n")
        git(self.src, "add", "."); git(self.src, "commit", "-qm", "names the checkout")
        rc, _ = self.run_install(); self.assertIn("skills/beta/tools/y.sh names the source checkout", str(rc))

    def test_machine_settings_are_live_and_a_change_is_named(self):
        (self.home / ".gitignore").write_text("engine.json\n"); (self.home / "engine.json").write_text('{"schema": "x"}')
        self.commit_home(); self.assertEqual(self.run_install()[0], 0)
        self.assertFalse((self.root / "current/homeproc/engine.json").exists())                 # never installed
        def status():
            out = io.StringIO()
            with redirect_stdout(out): install.status(self.home, self.user)
            return out.getvalue()
        self.assertIn("(engine.json): unchanged since the install", status())
        (self.home / "engine.json").write_text('{"schema": "y"}')
        self.assertIn("changed since the install: engine.json", status())


# Runs install.install and stops it, as a kill would (os._exit(9)), right after the N-th filesystem change made while
# it moves the doorways (inside reconcile: a link made, a rename, an exchange, an unlink, a folder made or removed).
# N = 0 runs it whole and writes the count to OUT.
STOP_IN_RECONCILE = r'''
import os, sys
from pathlib import Path
adapters, home, user, n, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
sys.path.insert(0, adapters); import install, publish
count, on = [0], [False]
def wrap(mod, name):
    f = getattr(mod, name)
    def w(*a, **k):
        r = f(*a, **k)
        if on[0]:
            count[0] += 1
            if count[0] == n: os._exit(9)
        return r
    setattr(mod, name, w)
for name in ("symlink", "replace", "rename", "unlink", "rmdir", "mkdir"): wrap(os, name)
wrap(publish, "exchange")
real = install.reconcile
def reconcile(*a, **k):
    on[0] = True
    try: return real(*a, **k)
    finally: on[0] = False
install.reconcile = reconcile
install.install(home, user, by="test")
if n == 0: open(out, "w").write(str(count[0]))
'''


class AHomeWithABundle(Fixture):
    """A home whose bundles.yaml lists a bundle: its skill is installed with the home's overlay composed in, its
    reference is a named place, and the manifest records the bundle; once the line is gone, the next installation has
    neither."""

    def test_a_listed_bundle_is_installed_and_an_unlisted_one_is_not(self):
        (self.src / "core/tools/check_bundle.py").write_bytes((TREE / "core/tools/check_bundle.py").read_bytes())
        git(self.src, "add", "-A"); git(self.src, "commit", "-qm", "the bundle checker")
        k = self.home / "bundles/kit"; (k / "skills/kit-step").mkdir(parents=True); (k / "references").mkdir()
        (k / "bundle.md").write_text("---\nbundle:\n  name: kit\n  version: 0.1.0\n  description: A made-up bundle.\nscope: private\n"
                                     "includes: []\nneeds:\n  tools: []\n---\n\nStart from kit-step.\n")
        (k / "skills/kit-step/SKILL.md").write_text(SKILL.format(name="kit-step").replace("scope: public", "scope: private")
                                                    .replace("1. Read `references/steps.md`.", "1. Read {ref:kit-notes}."))
        (k / "references/kit-notes.md").write_text("# Kit notes\n\nShared.\n")
        (self.home / "skills/kit-step").mkdir(); (self.home / "skills/kit-step/rules.private.md").write_text("# Private\n\n## Accounts\n\nThe kit's own account.\n")
        (self.home / "bundles.yaml").write_text('bundles:\n  kit:\n    version: "0.1.0"\n    scope: "private"\n    source: "folder:kit"\n')
        self.commit_home("a bundle")
        rc, out = self.run_install(); self.assertEqual(rc, 0, out)
        t = (self.root / "current/skills/kit-step/SKILL.md").read_text()
        self.assertIn("The kit's own account.", t); self.assertIn("kit-notes", t); self.assertEqual(sorted(self.current()["bundles"]), ["kit"])
        (self.home / "bundles.yaml").write_text("bundles: {}\n"); self.commit_home("the line gone")
        rc, out = self.run_install(); self.assertEqual(rc, 0, out)
        self.assertFalse((self.root / "current/skills/kit-step").exists()); self.assertEqual(self.current()["bundles"], {})


class ARollbackBeforeAnyInstall(Fixture):
    def test_it_refuses_and_creates_nothing(self):
        out = io.StringIO()
        with redirect_stdout(out), self.assertRaises(install.InstallError) as e: install.rollback(self.home, self.user, by="test")
        self.assertIn("no installation under", str(e.exception)); self.assertFalse(os.path.lexists(self.root))


class AHomeWithoutEveryPart(Fixture):
    def test_a_home_with_context_but_no_loaders_installs(self):
        """A new home from the template has context/ but no context/loaders/, no references/ and no tools/."""
        (self.home / "context").mkdir(); (self.home / "context/ENTRY.md").write_text("# Entry\n"); self.commit_home("context")
        rc, out = self.run_install(); self.assertEqual(rc, 0, out)
        self.assertFalse((self.root / "current/homeproc/context/loaders").exists())


class DoorwaysInOneStep(Fixture):
    """The first install moves the doorway folders from what the builders made (a link into the source, a generated
    folder) to links into the installation. Stopped after each change it makes there, every name the installation
    serves still holds a complete entry, old or new, in all four folders; the next install finishes the switch;
    entries Praxis did not make are kept."""
    NAMES = ("alpha", "beta")

    def doorways(self):
        gen = "---\nname: {n}\n---\n<!-- generated by praxis adapters/build_entry.py -->\n\nOld {n}.\n"
        for d in install.doorway_folders(self.home, self.user):
            d.mkdir(parents=True, exist_ok=True)
            (d / "alpha").mkdir(); (d / "alpha/SKILL.md").write_text(gen.format(n="alpha"))     # a generated folder
            (d / "beta").symlink_to(self.src / "core/skills/beta")                              # a link into the source
            (d / "stale").mkdir(); (d / "stale/SKILL.md").write_text(gen.format(n="stale"))     # no longer served
            (d / "mine").mkdir(); (d / "mine/SKILL.md").write_text("not Praxis's\n")          # another product's
            (d / "find-skills").mkdir(); (d / "find-skills/SKILL.md").write_text("kept\n")

    def run_stopped(self, n):
        out = Path(self.tmp.name) / "count.txt"
        r = subprocess.run([sys.executable, "-B", "-c", STOP_IN_RECONCILE, str(TREE / "adapters"), str(self.home),
                            str(self.user), str(n), str(out)], capture_output=True, text=True)
        return r, (int(out.read_text()) if n == 0 else None)

    def test_a_stop_inside_the_doorway_move_leaves_every_name_whole(self):
        import shutil
        self.doorways(); base = Path(self.tmp.name) / "base"
        shutil.copytree(self.root.parent, base, symlinks=True, ignore=shutil.ignore_patterns("base"))
        r, total = self.run_stopped(0)
        self.assertEqual(r.returncode, 0, r.stderr); self.assertGreater(total, 0)
        for n in range(1, total + 1):
            for x in (self.home, self.user, self.root, self.src):
                if os.path.lexists(x): shutil.rmtree(x)
            for x in ("home", "user", "src"): shutil.copytree(base / x, self.root.parent / x, symlinks=True)
            r, _ = self.run_stopped(n)
            self.assertEqual(r.returncode, 9, f"stop {n}: {r.stdout}{r.stderr}")
            for d in install.doorway_folders(self.home, self.user):
                for name in self.NAMES:
                    self.assertTrue((d / name / "SKILL.md").is_file(), f"stop {n}: {d / name} does not resolve")
                self.assertEqual((d / "mine/SKILL.md").read_text(), "not Praxis's\n", f"stop {n}")
                self.assertEqual((d / "find-skills/SKILL.md").read_text(), "kept\n", f"stop {n}")
            self.assertEqual(self.run_install()[0], 0, f"stop {n}: the next install")
            for d in install.doorway_folders(self.home, self.user):
                for name in self.NAMES:
                    self.assertEqual(os.readlink(d / name), str(self.root / "current/skills" / name), f"stop {n}")
                self.assertFalse(os.path.lexists(d / "stale"), f"stop {n}")
                self.assertEqual(sorted(x.name for x in d.iterdir()), ["alpha", "beta", "find-skills", "mine"], f"stop {n}")
                st = d.parent / ".praxis-staging" / d.name   # what a stopped run left there is kept, and no doorway reaches it
                for x in (st.iterdir() if st.is_dir() else []): self.assertRegex(x.name, r"^\d+-[0-9a-f]{8}$", f"stop {n}")
                for x in d.iterdir():
                    if x.is_symlink(): self.assertNotIn(".praxis-staging", os.readlink(x), f"stop {n}")
            self.assertEqual(install.verify(self.root / "current"), [], f"stop {n}")


class FailurePaths(Fixture):
    """Four failure paths of the installation, each written to fail on the code before its correction."""

    PRIVATE = """---
name: gamma
description: Use when testing a private skill.
scope: private
---

## Purpose

Uses `{ref:follow-up-rules}` (a reference of this home) and `{ref:steps-public}` (one of the public tree).

## When not to use

Never.

## Inputs

- A message.

## Procedure

1. Read both.

## Output

Nothing.

## Done means

Done.

## Stop and ask

Always.
"""

    def private_skill_with_both_refs(self, handles):
        (self.src / "core/references").mkdir(exist_ok=True)
        (self.src / "core/references/steps-public.md").write_text("# Public steps\n")
        git(self.src, "add", "."); git(self.src, "commit", "-q", "--allow-empty", "-m", "a public reference")
        (self.home / "references").mkdir(exist_ok=True)
        (self.home / "references/follow-up-rules.md").write_text("# Promise activation\n")
        (self.home / "skills/gamma").mkdir(exist_ok=True); (self.home / "skills/gamma/SKILL.md").write_text(self.PRIVATE)
        self.write_settings(handles)

    def ref_lines(self):
        t = (self.root / "current/skills/gamma/SKILL.md").read_text()
        return t, {n: Path(p) for n, p in __import__("re").findall(r"`\{ref:([a-z0-9-]+)\}` is `([^`]+)`", t)}

    def test_1_ref_map_keeps_the_home_overrides_and_the_public_default(self):
        for label, handles in (
            ("as on main", f"handles:\n  ref:\n    root: {self.src}/core/references\n"
                           f"    follow-up-rules: {self.home}/references/follow-up-rules.md\n"),
            ("as on the home branch", f"handles:\n  ref:\n    root: {self.root}/current/code/core/references\n"
                                      f"    follow-up-rules: {self.root}/current/homeproc/references/follow-up-rules.md\n")):
            with self.subTest(label):
                self.private_skill_with_both_refs(handles)
                rc, out = self.run_install(); self.assertEqual(rc, 0, out)
                final = (self.root / "installs" / self.current()["id"])
                text, refs = self.ref_lines()
                self.assertEqual(refs["follow-up-rules"], final / "homeproc/references/follow-up-rules.md")
                self.assertIn(f"`{{ref:<name>}}` is `{final}/code/core/references/<name>.md`", text)
                self.assertTrue((final / "code/core/references/steps-public.md").is_file())
                self.assertTrue(refs["follow-up-rules"].is_file())
                import time; time.sleep(1.1)

    def test_1_ref_destinations_are_checked(self):
        self.private_skill_with_both_refs(f"handles:\n  ref:\n    root: {self.src}/core/references\n"
                                          f"    follow-up-rules: {self.home}/references/follow-up-rules.md\n")
        (self.home / "references/follow-up-rules.md").unlink(); self.commit_home("the reference is gone")
        rc, _ = self.run_install(); self.assertIsInstance(rc, install.InstallError); self.assertIn("{ref:follow-up-rules}", str(rc))
        self.assertFalse((self.root / "current").exists())
        (self.home / "references/follow-up-rules.md").write_text("# back\n")
        (self.home / "skills/gamma/SKILL.md").write_text(self.PRIVATE.replace("{ref:steps-public}", "{ref:nowhere}")); self.commit_home()
        rc, _ = self.run_install(); self.assertIsInstance(rc, install.InstallError); self.assertIn("{ref:nowhere}", str(rc))
        self.write_settings(f"handles:\n  ref:\n    root: {self.src}/core/references\n    follow-up-rules: /elsewhere/follow-up-rules.md\n")
        (self.home / "skills/gamma/SKILL.md").write_text(self.PRIVATE); self.commit_home()
        rc, _ = self.run_install(); self.assertIsInstance(rc, install.InstallError); self.assertIn("outside this installation", str(rc))

    PROBE = ("import json, sys; sys.path.insert(0, sys.argv[1]); import home as H\n"
             "out = {'engine_json': str(H.config_file()), 'jobs': str(H.jobs())}\n"
             "for f in ('private_skills', 'settings_file'):\n"
             "    try: out[f] = str(getattr(H, f)())\n"
             "    except Exception as e: out[f] = 'REFUSED: ' + str(e)\n"
             "print(json.dumps(out))")

    def engine_answer(self, engine):
        r = subprocess.run([sys.executable, "-I", "-B", "-c", self.PROBE, str(engine)], capture_output=True, text=True,
                           env={**os.environ, "PRAXIS_HOME": str(self.home)})
        self.assertEqual(r.returncode, 0, r.stderr); return json.loads(r.stdout)

    def test_2_a_damaged_installation_is_refused_not_read_live(self):
        (self.src / "core/engine").mkdir(); (self.src / "core/engine/home.py").write_bytes((TREE / "core/engine/home.py").read_bytes())
        git(self.src, "add", "."); git(self.src, "commit", "-qm", "engine")
        (self.home / "skills/workflow-plan/data").mkdir(parents=True); (self.home / "skills/workflow-plan/data/settings.json").write_text("{}")
        self.commit_home(); self.assertEqual(self.run_install()[0], 0)
        inst = (self.root / os.readlink(self.root / "current")); engine = inst / "code/core/engine"
        whole = self.engine_answer(engine); self.assertEqual(Path(whole["private_skills"]), inst.resolve() / "homeproc/skills")
        def damaged(how, undo):
            how(); a = self.engine_answer(engine); undo()
            for f in ("private_skills", "settings_file"):
                self.assertTrue(a[f].startswith("REFUSED"), (f, a[f]))
                self.assertNotIn(str(self.home / "skills"), a[f])
            self.assertEqual(Path(a["engine_json"]), self.home / "engine.json")          # the stated exceptions: live
            self.assertEqual(Path(a["jobs"]), self.home / "state/jobs")
        m, hp = inst / "MANIFEST.json", inst / "homeproc"
        damaged(lambda: m.rename(inst / "M.aside"), lambda: (inst / "M.aside").rename(m))
        damaged(lambda: hp.rename(inst / "homeproc.aside"), lambda: (inst / "homeproc.aside").rename(hp))
        keep = m.read_bytes(); damaged(lambda: m.write_text("{not json"), lambda: m.write_bytes(keep))
        damaged(lambda: m.write_text(json.dumps({**json.loads(keep), "id": "another"})), lambda: m.write_bytes(keep))
        self.assertEqual(self.engine_answer(engine), whole)
        checkout = self.engine_answer(self.src / "core/engine")                                  # a checkout reads live
        self.assertEqual(Path(checkout["private_skills"]), self.home / "skills")

    def two_installations(self):
        self.assertEqual(self.run_install()[0], 0); first = os.readlink(self.root / "current")
        import time; time.sleep(1.1); git(self.src, "commit", "-q", "--allow-empty", "-m", "second")
        self.assertEqual(self.run_install()[0], 0); second = os.readlink(self.root / "current")
        return first, second

    def pair(self):
        return os.readlink(self.root / "current"), os.readlink(self.root / "previous")

    def test_3_rollback_interrupted_at_either_replacement_is_recovered(self):
        first, second = self.two_installations()
        for at in (1, 2):
            with self.subTest(replacement=at):
                self.assertEqual(self.pair(), (second, first))
                real, calls = install._link, []
                def failing(path, target, expect):
                    calls.append(path.name)
                    if len(calls) == at: raise KeyboardInterrupt("stopped")
                    return real(path, target, expect)
                install._link = failing
                try:
                    with redirect_stdout(io.StringIO()), self.assertRaises(KeyboardInterrupt): install.rollback(self.home, self.user, by="test")
                finally: install._link = real
                out = io.StringIO()
                with redirect_stdout(out): install.status(self.home, self.user)
                self.assertIn("interrupted", out.getvalue())
                with redirect_stdout(io.StringIO()): self.assertEqual(install.rollback(self.home, self.user, by="test"), 0)
                self.assertEqual(self.pair(), (first, second))                  # the rollback asked for, B kept to return to
                with redirect_stdout(io.StringIO()): self.assertEqual(install.rollback(self.home, self.user, by="test"), 0)
                self.assertEqual(self.pair(), (second, first))
        for stage in ("rollback-journal", "rollback-current"):                   # stopped dead, as a kill would
            with self.subTest(stage=stage):
                r = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import install; from pathlib import Path; "
                                    "install.rollback(Path(sys.argv[2]), Path(sys.argv[3]), by='test')", str(TREE / "adapters"), str(self.home), str(self.user)],
                                   env={**os.environ, "PRAXIS_INSTALL_STOP_AT": stage}, capture_output=True, text=True)
                self.assertEqual(r.returncode, 9, r.stdout + r.stderr)
                with redirect_stdout(io.StringIO()): self.assertEqual(install.rollback(self.home, self.user, by="test"), 0)
                self.assertEqual(self.pair(), (first, second))
                with redirect_stdout(io.StringIO()): install.rollback(self.home, self.user, by="test")
                self.assertEqual(self.pair(), (second, first))

    def test_3_install_interrupted_between_its_two_replacements_keeps_the_way_back(self):
        first, second = self.two_installations()
        import time; time.sleep(1.1); git(self.src, "commit", "-q", "--allow-empty", "-m", "third")
        r = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import install; from pathlib import Path; "
                            "install.install(Path(sys.argv[2]), Path(sys.argv[3]), by='test')", str(TREE / "adapters"), str(self.home), str(self.user)],
                           env={**os.environ, "PRAXIS_INSTALL_STOP_AT": "previous"}, capture_output=True, text=True)
        self.assertEqual(r.returncode, 9, r.stderr); self.assertEqual(os.readlink(self.root / "current"), second)
        with redirect_stdout(io.StringIO()): self.assertEqual(install.rollback(self.home, self.user, by="test"), 0)
        self.assertEqual(self.pair(), (first, second))                          # previous was restored, not lost

    def test_4_ownership_is_path_containment_not_a_prefix(self):
        r = Path(self.tmp.name)
        siblings = {"alpha": Path(f"{self.home}-other/skills/alpha"), "zeta": Path(f"{self.src}-backup/core/skills/zeta"),
                    "eta": Path(f"{self.root}-old/current/skills/eta")}
        for p in siblings.values(): p.mkdir(parents=True); (p / "SKILL.md").write_text("---\nname: x\n---\n")
        sources = [self.src, self.src.resolve()]
        for n, t in siblings.items():
            link = r / f"probe-{n}"; link.symlink_to(t)
            self.assertFalse(install._ours(link, self.root, self.home, sources), t)
        for t in (self.home / "skills/alpha", self.root / "current/skills/alpha", self.src / "core/skills/alpha"):
            link = r / "probe-ours"; link.unlink(missing_ok=True); link.symlink_to(t)
            self.assertTrue(install._ours(link, self.root, self.home, sources), t)
        doors = self.home / ".agents/skills"; doors.mkdir(parents=True)
        (doors / "alpha").symlink_to(siblings["alpha"])                         # holds a name the installation needs
        rc, _ = self.run_install(); self.assertIsInstance(rc, install.InstallError); self.assertIn("is not Praxis's", str(rc))
        (doors / "alpha").unlink()
        for n in ("zeta", "eta"): (doors / n).symlink_to(siblings[n])            # names the installation does not have
        self.assertEqual(self.run_install()[0], 0)
        for n in ("zeta", "eta"): self.assertEqual(Path(os.readlink(doors / n)), siblings[n])   # not pruned
        out = io.StringIO()
        with redirect_stdout(out): install.status(self.home, self.user)
        self.assertNotIn("does not have", out.getvalue())


class OneRunOneInstallation(Fixture):
    """A run that loaded a skill from installation A keeps using A for handles, helper imports and px routine after
    an install has switched `current` to B."""

    TOOL = ("import sys; from pathlib import Path\n"
            "sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '_lib'))\nimport praxis_home\n"
            "print('ROUTINES', Path(__file__).resolve()); print('LIB', Path(praxis_home.__file__).resolve())\n"
            "print('DATA', praxis_home.place('skill-data', **{'skill name': 'beta'}))\n")

    def setUp(self):
        super().setUp()
        (self.src / "core/engine").mkdir(); (self.src / "core/engine/home.py").write_bytes((TREE / "core/engine/home.py").read_bytes())
        (self.src / "adapters/praxis_cli.py").write_bytes((TREE / "adapters/praxis_cli.py").read_bytes())
        git(self.src, "add", "."); git(self.src, "commit", "-qm", "engine and cli")
        (self.home / "tools/routines").mkdir(parents=True); (self.home / "tools/_lib").mkdir()
        (self.home / "tools/routines/routines.py").write_text(self.TOOL)
        (self.home / "tools/_lib/praxis_home.py").write_bytes((TREE / "core/tools/praxis_home.py").read_bytes())
        self.write_settings(f"handles:\n  skill-data: {self.root}/current/homeproc/skills/<skill name>/data\n"
                            f"tools:\n  routines.status: \"python3 {self.root}/current/homeproc/tools/routines/routines.py status\"\n")

    def a_then_b(self):
        self.assertEqual(self.run_install()[0], 0); a = self.root / os.readlink(self.root / "current")
        loaded = (self.home / ".agents/skills/beta/SKILL.md").read_text()                 # the run loads its skill from A
        import time; time.sleep(1.1); git(self.src, "commit", "-q", "--allow-empty", "-m", "B")
        self.assertEqual(self.run_install()[0], 0); b = self.root / os.readlink(self.root / "current")
        self.assertNotEqual(a, b); return a, b, loaded

    def ask(self, code, *args, env=None):
        r = subprocess.run([sys.executable, "-B", "-c", code, *map(str, args)], capture_output=True, text=True,
                           env={**{k: v for k, v in os.environ.items() if k != "PRAXIS_INSTALLATION"}, "PRAXIS_HOME": str(self.home), **(env or {})})
        self.assertEqual(r.returncode, 0, r.stderr); return r.stdout

    def in_a(self, path, a):
        return Path(path.strip()).resolve().is_relative_to(a.resolve())

    def test_handles_imports_and_px_routine_stay_on_the_loaded_installation(self):
        a, b, loaded = self.a_then_b()
        self.assertIn(f"`{self.root}/current/`", loaded)                    # the header says how `current` reads in this run
        self.assertIn(f"`{a}`", loaded)
        # the tool the loaded text names, run from A after the switch: its imports and handles are A's
        out = self.ask("import runpy, sys; sys.argv = [sys.argv[1]]; runpy.run_path(sys.argv[0], run_name='__main__')",
                       a / "homeproc/tools/routines/routines.py")
        self.assertEqual(len(out.splitlines()), 3, out)
        for line in out.splitlines():
            self.assertTrue(self.in_a(line.split(" ", 1)[1], a), line)
        # the core's handle resolver of A, and a command it maps
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import praxis_home as p; "
                "print(p.place('skill-data', **{'skill name': 'beta'})); print(p.tool('routines.status').split()[1])")
        for line in self.ask(code, a / "code/core/tools").splitlines(): self.assertTrue(self.in_a(line, a), line)
        # a process started for this run with the run's installation named keeps it, wherever its resolver is
        for line in self.ask(code, self.src / "core/tools", env={"PRAXIS_INSTALLATION": str(a)}).splitlines():
            self.assertTrue(self.in_a(line, a), line)
        # without that, a resolver outside any installation takes `current` once, as it is now: B
        for line in self.ask(code, self.src / "core/tools").splitlines(): self.assertTrue(self.in_a(line, b), line)
        # px routine from A's command runs A's routines tool, not the live home's and not B's
        out = self.ask("import sys, runpy; sys.argv = [sys.argv[1], 'routine', 'status']; runpy.run_path(sys.argv[0], run_name='__main__')",
                       a / "code/adapters/praxis_cli.py")
        rows = dict(l.split(" ", 1) for l in out.splitlines() if " " in l)
        self.assertEqual(Path(rows["ROUTINES"]).resolve(), (a / "homeproc/tools/routines/routines.py").resolve(), out)
        self.assertTrue(self.in_a(rows["DATA"], a), out)


class ThroughTheLauncher(OneRunOneInstallation):
    """Through the ordinary launcher a continuation keeps the
    installation it inherits; an installed engine's worker brief binds each skill to its own installation's copy."""

    TOOL = ("import os, sys; from pathlib import Path\n"
            "print('ROUTINES', Path(__file__).resolve()); print('PIN', os.environ.get('PRAXIS_INSTALLATION')); print('ARGS', ' '.join(sys.argv[1:]))\n")
    test_handles_imports_and_px_routine_stay_on_the_loaded_installation = None   # the parent's case, run there
    JOB = "import os, sys; from pathlib import Path\nprint('ENGINE', Path(__file__).resolve()); print('PIN', os.environ.get('PRAXIS_INSTALLATION'))\n"

    def setUp(self):
        super().setUp()
        (self.src / "core/engine/routes.py").write_bytes((TREE / "core/engine/routes.py").read_bytes())
        (self.src / "core/engine/job.py").write_text(self.JOB)   # a stand-in engine entry: it says which one ran
        git(self.src, "add", "."); git(self.src, "commit", "-qm", "routes and a stand-in job.py")
        self.px = self.home / "bin/px"; self.px.parent.mkdir()
        self.px.write_text(f'#!/bin/sh\n# generated: the praxis command\nexec "{sys.executable}" -I -B "{self.root}/current/code/adapters/praxis_cli.py" "$@"\n')

    def launcher(self, *a, pin=None):
        env = {k: v for k, v in os.environ.items() if k != "PRAXIS_INSTALLATION"}
        env.update(PRAXIS_HOME=str(self.home), **({"PRAXIS_INSTALLATION": str(pin)} if pin is not None else {}))
        r = subprocess.run(["sh", str(self.px), *a], capture_output=True, text=True, env=env)
        rows = dict(l.split(" ", 1) for l in r.stdout.splitlines() if l[:1].isupper() and " " in l)
        return r.returncode, rows, r.stdout + r.stderr

    OPEN = ["routine", "open", "weekly-reading", "--connection", "hermes-cron:made-up-profile", "--program", "hermes", "--provider",
            "anthropic", "--model", "claude-alpha-1-0"]
    CLOSE = ["routine", "close", "weekly-reading", "occ-1", "--outcome", "succeeded", "--delivery", "what was written"]

    def test_2_px_routine_through_the_launcher_keeps_the_inherited_installation(self):
        a, b = self.a_then_b()[:2]
        for verb in (self.OPEN, self.CLOSE):                     # as a scheduled prompt call them
            with self.subTest(verb=verb[1]):
                rc, rows, out = self.launcher(*verb, pin=a)     # A loaded, B selected: the continuation keeps A
                self.assertEqual(rc, 0, out)
                self.assertEqual(Path(rows["ROUTINES"]), (a / "homeproc/tools/routines/routines.py").resolve(), out)
                self.assertEqual(rows["PIN"], str(a)); self.assertEqual(rows["ARGS"], " ".join(verb[1:]))
                rc, rows, out = self.launcher(*verb)               # a fresh top-level command takes current: B
                self.assertEqual(rc, 0, out)
                self.assertEqual(Path(rows["ROUTINES"]), (b / "homeproc/tools/routines/routines.py").resolve(), out)
                self.assertTrue(self.in_a(rows["PIN"], b), out)
        rc, rows, out = self.launcher("job", "status", pin=a)       # px job: the engine of the inherited installation
        self.assertEqual((rc, Path(rows["ENGINE"]), rows["PIN"]), (0, (a / "code/core/engine/job.py").resolve(), str(a)), out)
        rc, rows, out = self.launcher("job", "status")
        self.assertEqual(Path(rows["ENGINE"]), (b / "code/core/engine/job.py").resolve(), out)
        # an inherited value that is not a whole installation of this home is refused, never replaced by current
        other = Path(self.tmp.name) / "elsewhere/installs" / a.name; other.parent.mkdir(parents=True)
        import shutil; shutil.copytree(a, other, symlinks=True)
        m = a / "MANIFEST.json"; keep = m.read_bytes()
        cases = [("missing", Path(self.tmp.name) / "no-such-installation", None), ("not an installation", self.home, None),
                 ("another root's", other, None), ("relative", Path("installs") / a.name, None),
                 ("manifest gone", a, lambda: m.rename(a / "M.aside")), ("manifest of another", a, lambda: m.write_text(json.dumps({**json.loads(keep), "id": "x"})))]
        for label, pin, damage in cases:
            with self.subTest(inherited=label):
                if damage: damage()
                try:
                    for verb in (self.OPEN, ["job", "status"]):
                        rc, rows, out = self.launcher(*verb, pin=pin)
                        self.assertEqual(rc, 1, out); self.assertNotIn("ROUTINES", rows); self.assertNotIn("ENGINE", rows)
                        self.assertIn("PRAXIS_INSTALLATION", out)
                finally:
                    if (a / "M.aside").exists(): (a / "M.aside").rename(m)
                    m.write_bytes(keep)

    # an installed engine's brief -------------------------------------------------------------------------------------
    BRIEF = r'''
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1]); import routes as R
user, guard = Path(sys.argv[2]), Path(sys.argv[3]); route = sys.argv[4]; cache = Path(sys.argv[5])
R.GUARD = guard
done = lambda out="": subprocess.CompletedProcess([], 0, out, "")
if route == "hermes-opus":
    r, task = R.Hermes(), {"model": "claude-alpha-1-0", "account": R.H.account_of("hermes-opus")}
    R.Hermes.signin = lambda self: {"current": "double"}
    R.Hermes.serving = lambda self, s: (task["account"], "observed", "a double")
    R.Hermes.home = lambda self: cache
    R.Hermes.passthrough = lambda self: [R.CUSTODY]
    R.run = lambda argv, **k: done(f"pre_tool_call: {guard}\nfail_closed: true\n" if argv[-1] == "hooks" else f"- {user}/Praxis-doors\n")
elif route == "claude-fable":
    r, task = R.Claude(), {"model": "claude-beta-2-0", "account": "personal"}
    R.Claude.pin = lambda self: {"account": "personal", "config_dir": str(cache)}
    R.Claude.auth = lambda self, d: {"loggedIn": True, "email": "someone@example.com"}
    R.account_of_email = lambda e, o=None: "personal"
else:
    r, task = R.Orca(codex_home=str(cache)), {"model": "gpt-1.1-gamma", "account": R.H.account_of("orca-openai")}
task.update(skills=sys.argv[6].split(","), execution="t", node="n", purpose="p", seat="a seat", work="/w", output="/w/x.md",
            deliverable={"name": "x.md", "done": "d"})
R.H.models_of = lambda name, m=task["model"]: (m,)   # the model this made-up home's engine.json would name for the route
try:
    receipts, own = r.preflight(task)
    print(json.dumps({"own": {k: str(v) if v else None for k, v in own.items()}, "brief": R.brief(task, r.label, own)}))
except R.Refused as e:
    print(json.dumps({"refused": str(e)}))
'''

    def brief(self, inst, route, cache, skills="beta"):
        r = subprocess.run([sys.executable, "-B", "-c", self.BRIEF, str(inst / "code/core/engine"), str(self.user),
                            str(self.home / "tools/routines/routines.py"), route, str(cache), skills],
                           capture_output=True, text=True,
                           env={**{k: v for k, v in os.environ.items() if k != "PRAXIS_INSTALLATION"},
                                "PRAXIS_HOME": str(self.home), "HOME": str(self.user)})
        self.assertEqual(r.returncode, 0, r.stderr); return json.loads(r.stdout.splitlines()[-1])

    def test_3_the_brief_binds_each_skill_to_the_engines_installation(self):
        # Each route finds the program's own copy where it looks (Hermes: its profile's skills and its external
        # folder; Claude: its profile's and the user's; Codex: its home's and the user's); here the user's doorway.
        doors = ("hermes-opus", "claude-fable", "orca-openai")
        # The engine names its installation by its own resolved path (a temporary folder may sit behind a link)
        self.assertEqual(self.run_install()[0], 0); a = (self.root / os.readlink(self.root / "current")).resolve()
        (self.user / "Praxis-doors").symlink_to(self.home / ".agents/skills")   # Hermes's external folder: the home's doorways
        before = {}
        for route in doors:
            cache = Path(self.tmp.name) / f"cache-{route}"; cache.mkdir()
            before[route] = self.brief(a, route, cache)
        import time; time.sleep(1.1); git(self.src, "commit", "-q", "--allow-empty", "-m", "B")
        self.assertEqual(self.run_install()[0], 0); b = (self.root / os.readlink(self.root / "current")).resolve(); self.assertNotEqual(a, b)
        mine_a, mine_b = a / "skills/beta/SKILL.md", b / "skills/beta/SKILL.md"
        for route in doors:
            with self.subTest(route=route):
                cache = Path(self.tmp.name) / f"cache-{route}"
                said = before[route]                                    # before the switch: the doorway is A's own
                self.assertIn(f"read {mine_a} as a file", said["brief"]); self.assertIn("is the same text", said["brief"])
                after = self.brief(a, route, cache)                     # engine A, current at B
                door = Path(after["own"]["beta"]); self.assertEqual(door.resolve(), mine_b.resolve())
                self.assertIn(f"read {mine_a} as a file and work from it", after["brief"])
                self.assertIn(f"own copy at {door} is not this installation's", after["brief"])
                self.assertNotIn("load it the way", after["brief"]); self.assertNotIn(str(b), after["brief"].replace(str(mine_b.resolve()), ""))
                self.assertNotIn("its private rules are", after["brief"])
                # a cached copy (a file, not a link) where the program looks first: B's text is refused as authority,
                # A's own text is the same
                (cache / "skills/beta").mkdir(parents=True); cached = cache / "skills/beta/SKILL.md"
                cached.write_bytes(mine_b.read_bytes()); said = self.brief(a, route, cache)
                self.assertIn(f"read {mine_a} as a file", said["brief"]); self.assertIn(f"own copy at {cached} is not this installation's", said["brief"])
                cached.write_bytes(mine_a.read_bytes()); said = self.brief(a, route, cache)
                self.assertIn(f"own copy at {cached} is the same text", said["brief"])
                # a skill of this home that installation A does not have, reached through the doorway into B: refused
                (cache / "skills/beta").rename(cache / "skills/beta.aside")
                gone = Path(self.tmp.name) / "gone"; (a / "skills/beta").rename(gone)
                try:
                    said = self.brief(a, route, cache)
                    self.assertIn("is not in the installation this engine runs from", said.get("refused", ""), said)
                finally:
                    gone.rename(a / "skills/beta"); (cache / "skills/beta.aside").rename(cache / "skills/beta")
                # a program's own skill that is not Praxis's (not in the installation, outside its places): as before
                (cache / "skills/its-own").mkdir(); (cache / "skills/its-own/SKILL.md").write_text("---\nname: its-own\n---\n")
                said = self.brief(a, route, cache, "its-own")
                self.assertIn("its-own: ", said.get("brief", ""), said); self.assertIn("load it the way", said["brief"])


class TheLauncherWritesNothingIntoTheInstallation(Fixture):
    """The launcher px install generates starts Python with -I -B: px status, px sync and px routine through it leave
    the installation exactly as its manifest lists it, while a changed file and an extra file are still reported."""

    TOOL = ("import sys; from pathlib import Path\n"
            "sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'code/core/tools'))\nimport praxis_home\n"
            "print('ROUTINES', praxis_home.__file__)\n")

    def setUp(self):
        super().setUp()
        for d in ("adapters", "core/tools"):                       # the whole cli, as an installation carries it
            for f in (TREE / d).glob("*.py"): (self.src / d / f.name).write_bytes(f.read_bytes())
        (self.src / "core/engine").mkdir(); (self.src / "core/engine/home.py").write_bytes((TREE / "core/engine/home.py").read_bytes())
        git(self.src, "add", "."); git(self.src, "commit", "-qm", "the cli")
        (self.home / "tools/routines").mkdir(parents=True); (self.home / "tools/routines/routines.py").write_text(self.TOOL)
        self.commit_home("a routines tool that imports an installed module")
        (self.user / "Praxis").parent.mkdir(parents=True, exist_ok=True); (self.user / "Praxis").symlink_to(self.home)
        self.bin = Path(self.tmp.name) / "bin"; self.bin.mkdir(); (self.bin / "python3").symlink_to(sys.executable)

    def px(self, *a, launcher=None):
        env = {"HOME": str(self.user), "PATH": f"{self.bin}:{os.defpath}", "PRAXIS_HOME": str(self.home),
               "PYTHONDONTWRITEBYTECODE": "", "LANG": "C.UTF-8"}
        env.pop("PYTHONDONTWRITEBYTECODE")                       # nothing from the test's own environment keeps Python quiet
        r = subprocess.run(["sh", str(launcher or self.home / "bin/px"), *a], capture_output=True, text=True, env=env, timeout=300)
        return r.returncode, r.stdout + r.stderr

    def caches(self):
        return sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*") if p.name == "__pycache__" or p.suffix == ".pyc")

    def test_status_sync_and_routine_through_the_launcher_leave_the_installation_as_listed(self):
        rc, out = self.run_install(); self.assertEqual(rc, 0, out)
        px = self.home / "bin/px"; text = px.read_text()
        self.assertIn("# generated: the praxis command", text); self.assertIn("exec python3 -I -B ", text, text)
        self.assertTrue(os.access(px, os.X_OK)); self.assertIn("launcher", out)
        inst = self.root / os.readlink(self.root / "current"); listed = set(self.current()["files"])
        for args in (["status"], ["sync"], ["routine", "status"]):
            rc, out = self.px(*args)
            if args == ["sync"]:   # the builders run (and import their modules); in this made-up home they find no roles
                self.assertIn("skill doorways: from installation", out, out)
            else: self.assertNotIn("Traceback", out, out)
            if args == ["routine", "status"]: self.assertIn("ROUTINES", out)
        self.assertEqual(self.caches(), []); self.assertEqual(set(install.files_of(inst)), listed)
        self.assertEqual(install.verify(inst), [])
        rc, out = self.px("status"); self.assertIn(f"all {len(listed)} files", out, out); self.assertIn("launcher " + str(px) + ": as generated", out)
        # a changed source file is still reported
        f = inst / "code/adapters/compose.py"; keep = f.read_bytes(); f.write_bytes(keep + b"# an edit\n")
        rc, out = self.px("status"); self.assertIn("DIFFERS", out); self.assertIn("changed: code/adapters/compose.py", out)
        f.write_bytes(keep)
        # and so is an unexpected extra file, a cache among them: nothing is ignored
        extra = inst / "code/core/tools/__pycache__/praxis_home.cpython-399.pyc"; extra.parent.mkdir(); extra.write_bytes(b"x")
        rc, out = self.px("status"); self.assertIn("DIFFERS", out)
        self.assertIn("not in the manifest: code/core/tools/__pycache__/praxis_home.cpython-399.pyc", out)

    def test_without_the_flags_the_same_commands_write_into_the_installation(self):
        """The control: a launcher that starts Python without -B fills the installation with caches, which status reports.
        It asks for the caches beside the code, as Python writes them by default (macOS's own Python 3.9 keeps them
        in a cache folder of the user's unless told otherwise)."""
        self.assertEqual(self.run_install()[0], 0)
        old = Path(self.tmp.name) / "old-px"
        old.write_text(f'#!/bin/sh\nexec python3 -X pycache_prefix= "{self.root}/current/code/adapters/praxis_cli.py" "$@"\n')
        self.px("status", launcher=old)
        self.assertNotEqual(self.caches(), [])
        rc, out = self.px("status"); self.assertIn("DIFFERS", out); self.assertIn("__pycache__", out)

    def test_a_launcher_not_generated_here_is_left_and_an_earlier_generated_one_replaced(self):
        px = self.home / "bin/px"; px.parent.mkdir(); px.write_text("#!/bin/sh\n# the principal's own\nexec true\n")
        rc, out = self.run_install(); self.assertEqual(rc, 0)
        self.assertEqual(px.read_text(), "#!/bin/sh\n# the principal's own\nexec true\n"); self.assertIn("left as it is", out)
        px.write_text('#!/bin/sh\n# generated: the praxis command\nexec python3 "/elsewhere/praxis_cli.py" "$@"\n')
        import time; time.sleep(1.1); git(self.src, "commit", "-q", "--allow-empty", "-m", "B")
        rc, out = self.run_install(); self.assertEqual(rc, 0)
        self.assertIn("-I -B", px.read_text()); self.assertIn("replaced the earlier generated text", out)
        self.assertEqual(sorted(os.listdir(px.parent)), ["px"])


EARLIER = '#!/bin/sh\n# generated: the praxis command\nexec python3 "/elsewhere/praxis_cli.py" "$@"\n'


class TheLauncherIsReplacedThroughItsOwnTemporary(Fixture):
    """The launcher goes in through a temporary created by this run alone, read back, renamed only over the text
    judged, with its mode kept; what a stopped run left beside it, or in the root, is kept and named, never used."""

    def setUp(self):
        super().setUp(); self.px = self.home / "bin/px"; self.px.parent.mkdir(); self.px.write_text(EARLIER)
        self.victim = Path(self.tmp.name) / "someone-else"; self.victim.write_text("someone else's file\n")

    def assertGenerated(self):
        self.assertIn("exec python3 -I -B", self.px.read_text()); self.assertFalse(self.px.is_symlink())

    def test_a_plain_file_keeps_its_mode(self):
        self.px.chmod(0o700); rc, out = self.run_install(); self.assertEqual(rc, 0, out)
        self.assertGenerated(); self.assertEqual(self.px.stat().st_mode & 0o777, 0o700); self.assertEqual(os.listdir(self.px.parent), ["px"])

    def test_a_link_left_at_the_old_temporary_name_is_not_followed(self):
        planted = self.px.parent / ".px.praxis-tmp"; planted.symlink_to(self.victim)
        rc, out = self.run_install(); self.assertEqual(rc, 0, out); self.assertGenerated()
        self.assertEqual(self.victim.read_text(), "someone else's file\n"); self.assertTrue(planted.is_symlink())
        self.assertIn("kept, left by a stopped run: .px.praxis-tmp", out)

    def test_a_fifo_or_a_link_is_left_as_it_is(self):
        self.px.unlink(); os.mkfifo(self.px)
        rc, out = self.run_install(); self.assertEqual(rc, 0, out); self.assertIn("is not a plain file; left as it is", out)
        self.assertTrue(stat.S_ISFIFO(os.lstat(self.px).st_mode))
        self.px.unlink(); self.px.symlink_to(self.victim)
        import time; time.sleep(1.1); git(self.src, "commit", "-q", "--allow-empty", "-m", "B")
        rc, out = self.run_install(); self.assertIn("is not a plain file; left as it is", out)
        self.assertEqual(self.victim.read_text(), "someone else's file\n")
        self.px.unlink(); time.sleep(1.1); git(self.src, "commit", "-q", "--allow-empty", "-m", "C")
        rc, out = self.run_install(); self.assertEqual(rc, 0, out); self.assertGenerated()   # the retry, once it is gone

    def test_a_later_edit_is_not_overwritten(self):
        real = install.stop_at
        def edit(stage):
            if stage == "launcher-written": self.px.write_text(EARLIER + "# a later edit\n")
        install.stop_at = edit
        try: rc, out = self.run_install()
        finally: install.stop_at = real
        self.assertIsInstance(rc, install.InstallError); self.assertIn("changed (its bytes, mode, owner or group) while its replacement was written", str(rc))
        self.assertEqual(self.px.read_text(), EARLIER + "# a later edit\n")
        left = [n for n in os.listdir(self.px.parent) if n != "px"]                           # the temporary kept, and named
        self.assertEqual(len(left), 1); self.assertTrue(left[0].startswith(".px.praxis-new-")); self.assertIn(left[0], str(rc))

    def test_a_stop_during_the_write_and_the_retry(self):
        r = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import install; from pathlib import Path; "
                            "install.install(Path(sys.argv[2]), Path(sys.argv[3]), by='test')", str(TREE / "adapters"), str(self.home), str(self.user)],
                           env={**os.environ, "PRAXIS_INSTALL_STOP_AT": "launcher-written"}, capture_output=True, text=True)
        self.assertEqual(r.returncode, 9, r.stdout + r.stderr); self.assertEqual(self.px.read_text(), EARLIER)
        left = [n for n in os.listdir(self.px.parent) if n != "px"]; self.assertEqual(len(left), 1)
        kept = (self.px.parent / left[0]).read_bytes()
        import time; time.sleep(1.1); git(self.src, "commit", "-q", "--allow-empty", "-m", "B")
        rc, out = self.run_install(); self.assertEqual(rc, 0, out); self.assertGenerated()
        self.assertEqual((self.px.parent / left[0]).read_bytes(), kept); self.assertIn(f"kept, left by a stopped run: {left[0]}", out)

    def test_the_root_temporaries_are_never_followed_or_removed(self):
        self.assertEqual(self.run_install()[0], 0)
        planted = {f".switch.json.tmp-{os.getpid()}": self.victim, f".current.tmp-{os.getpid()}": self.victim,
                   f".previous.tmp-{os.getpid()}": self.victim}
        for n, target in planted.items(): (self.root / n).symlink_to(target)
        (self.root / ".staging-old").mkdir(); (self.root / ".staging-old/a").write_text("a\n")
        import time; time.sleep(1.1); git(self.src, "commit", "-q", "--allow-empty", "-m", "B")
        rc, out = self.run_install(); self.assertEqual(rc, 0, out)
        self.assertEqual(self.victim.read_text(), "someone else's file\n")
        for n in planted: self.assertTrue((self.root / n).is_symlink(), n); self.assertIn(n, out)
        self.assertEqual((self.root / ".staging-old/a").read_text(), "a\n"); self.assertIn(".staging-old", out)
        self.assertFalse((self.root / "switch.json").exists())


class GitAnswersAreRead(Fixture):
    """What git answers is taken only when it is a whole, clean answer: a warning or an error is not a commit or a no."""

    def test_an_ambiguous_name_is_not_a_commit(self):
        git(self.src, "tag", "main"); git(self.src, "commit", "-q", "--allow-empty", "-m", "two")   # tag and branch now differ
        rc, out = self.run_install(); self.assertIsInstance(rc, install.InstallError)
        self.assertIn("does not name one commit", str(rc)); self.assertIn("ambiguous", str(rc)); self.assertFalse((self.root / "current").exists())

    def test_an_unknown_commit_is_not_off_the_branch(self):
        with self.assertRaises(install.InstallError) as e: install.is_ancestor(self.src, "0" * 40, "main")
        self.assertIn("is not known", str(e.exception))
        head = subprocess.run(["git", "-C", str(self.src), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        self.assertTrue(install.is_ancestor(self.src, head, "main")); self.assertEqual(install.rev(self.src, "main"), head)


class StatusSaysWhereTheCloneAndTheHomeAre(Fixture):
    """px status says whether the clone or the home has moved past the installation, in the words the guide tells a
    reader to look for: at the installed commit, or N commit(s) past the installed one. When git cannot answer, or
    answers something other than one commit, it says "not readable" of that one, and never "at" or "past"."""

    def status(self):
        out = io.StringIO()
        with redirect_stdout(out): install.status(self.home, self.user)
        s = out.getvalue()
        return s, [l for l in s.splitlines() if l.startswith("  code tree ")], [l for l in s.splitlines() if l.startswith("  home: ")]

    def head(self, repo):
        return subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()

    def test_right_after_an_install_both_are_at_it(self):
        self.assertEqual(self.run_install()[0], 0)
        s, tree, home = self.status()
        self.assertEqual(tree, [f"  code tree {self.src}: main is at the installed commit"], s)
        self.assertEqual(home, ["  home: HEAD is the installed commit"], s)

    def test_the_clone_moved_past_it(self):
        self.assertEqual(self.run_install()[0], 0)
        for n in (1, 2):
            git(self.src, "commit", "-q", "--allow-empty", "-m", f"later {n}")
            s, tree, home = self.status()
            self.assertEqual(tree, [f"  code tree {self.src}: main {self.head(self.src)[:12]} is {n} commit(s) past the installed one"], s)
            self.assertEqual(home, ["  home: HEAD is the installed commit"], s)

    def test_the_home_moved_past_it(self):
        self.assertEqual(self.run_install()[0], 0)
        for n in (1, 2):
            self.commit_home(f"later {n}")
            s, tree, home = self.status()
            self.assertEqual(home, [f"  home: HEAD {self.head(self.home)[:12]} is {n} commit(s) past the installed one"], s)
            self.assertEqual(tree, [f"  code tree {self.src}: main is at the installed commit"], s)
        hc = self.current()["home_commit"]; git(self.home, "checkout", "-q", "--orphan", "elsewhere"); self.commit_home("unrelated")
        s, tree, home = self.status()
        self.assertEqual(home, [f"  home: HEAD {self.head(self.home)[:12]} does not contain the installed commit {hc[:12]}"], s)

    def test_git_cannot_answer(self):
        """A repository git cannot open, and one whose branch names a tree instead of a commit: that one is not
        readable, said of it by name; the other is read as before."""
        self.assertEqual(self.run_install()[0], 0)
        at = {"tree": f"  code tree {self.src}: main is at the installed commit", "home": "  home: HEAD is the installed commit"}
        for repo, which in ((self.src, "tree"), (self.home, "home")):
            for broken in ("unopenable", "a tree"):
                with self.subTest(which=which, broken=broken):
                    keep = {p: p.read_bytes() for p in (repo / ".git/HEAD", repo / ".git/refs/heads/main")}
                    t = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD^{tree}"], capture_output=True, text=True).stdout
                    try:
                        if broken == "unopenable": (repo / ".git/HEAD").write_text("not a reference\n")
                        else: (repo / ".git/refs/heads/main").write_text(t)
                        s, tree, home = self.status()
                    finally:
                        for p, b in keep.items(): p.write_bytes(b)
                    got, other = (tree, home) if which == "tree" else (home, tree)
                    self.assertEqual(len(got), 1, s)
                    self.assertTrue(got[0].startswith(f"  code tree {self.src}: not readable (main " if which == "tree"
                                                      else "  home: not readable (HEAD "), s)
                    self.assertEqual(other, [at["home" if which == "tree" else "tree"]], s)
                    self.assertNotIn("past the installed", s); self.assertNotIn("is not the installed", s)
        s, tree, home = self.status(); self.assertEqual((tree, home), ([at["tree"]], [at["home"]]), s)


class TheLauncherIsPartOfTheSwitch(Fixture):
    """The launcher is written and read back inside the install's switch journal: a stop or a failure there leaves the
    switch recorded and reported as switched and not finished; the next plain install finishes it (and installs nothing
    more for the same commits), the next rollback finishes it and returns, and `previous` is never lost."""

    STAGES = ("launcher", "launcher-written", "launcher-replaced", "launcher-read")

    def setUp(self):
        super().setUp(); self.assertEqual(self.run_install()[0], 0); self.px = self.home / "bin/px"

    def pair(self):
        return os.readlink(self.root / "current"), os.readlink(self.root / "previous") if (self.root / "previous").is_symlink() else None

    def installs(self):
        return len(os.listdir(self.root / "installs"))

    def cli(self, *argv):
        keep = {k: os.environ.get(k) for k in ("HOME", "PRAXIS_HOME")}
        os.environ.update(HOME=str(self.user), PRAXIS_HOME=str(self.home)); out = io.StringIO()
        try:
            with redirect_stdout(out): rc = install.cli(list(argv), self.home, {"status": lambda: 0, "sync": lambda: 0})
        finally:
            for k, v in keep.items():
                if v is None: os.environ.pop(k, None)
                else: os.environ[k] = v
        return rc, out.getvalue()

    def stopped(self, how, at):
        """An install of a new commit, stopped (`kill`) or failing (`fail`, `look`) at `at`: returns (A, B)."""
        a = os.readlink(self.root / "current"); n = self.installs(); self.px.write_text(EARLIER)   # a launcher to replace
        git(self.src, "commit", "-q", "--allow-empty", "-m", f"{how} {at}")
        if how == "kill":
            r = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import install; from pathlib import Path; "
                                "install.install(Path(sys.argv[2]), Path(sys.argv[3]), by='test')", str(TREE / "adapters"), str(self.home), str(self.user)],
                               env={**os.environ, "PRAXIS_INSTALL_STOP_AT": at}, capture_output=True, text=True)
            self.assertEqual(r.returncode, 9, r.stdout + r.stderr)
        else:
            real = install.stop_at
            def fail(stage):
                if stage == at: raise OSError(errno.EIO, "an injected failure", stage)
            if how == "fail": install.stop_at = fail
            try:
                if how == "look":
                    with look_fails(self.px): rc, out = self.cli("install", "--by", "test")
                else: rc, out = self.cli("install", "--by", "test")
            finally: install.stop_at = real
            self.assertEqual(rc, 1, out); self.assertNotIn("nothing was switched", out)
            self.assertIn("px install: switched to ", out); self.assertIn("the switch is not finished", out)
        b = os.readlink(self.root / "current")
        self.assertNotEqual(a, b); self.assertEqual(self.pair(), (b, a)); self.assertEqual(self.installs(), n + 1)
        self.assertTrue((self.root / "switch.json").is_file())
        rc, out = self.cli("status"); self.assertIn("interrupted: a install was stopped", out)
        return a, b

    def assertDone(self):
        self.assertFalse((self.root / "switch.json").exists())
        self.assertEqual(self.px.read_text(), install.LAUNCHER.format(root=self.root))

    def test_a_stop_or_a_failure_then_a_plain_install_then_rollback(self):
        for how, at in [("kill", s) for s in self.STAGES] + [("fail", s) for s in self.STAGES] + [("look", "launcher")]:
            with self.subTest(how=how, at=at):
                a, b = self.stopped(how, at); n = self.installs()
                rc, out = self.cli("install", "--by", "test"); self.assertEqual(rc, 0, out)
                self.assertIn("nothing more to install", out); self.assertEqual(self.installs(), n)   # no second installation
                self.assertEqual(self.pair(), (b, a)); self.assertDone()                             # previous kept
                rc, out = self.cli("rollback", "--by", "test"); self.assertEqual(rc, 0, out)
                self.assertEqual(self.pair(), (a, b)); self.assertDone()

    def test_a_stop_or_a_failure_then_rollback(self):
        for how, at in [("kill", s) for s in self.STAGES] + [("fail", s) for s in self.STAGES] + [("look", "launcher")]:
            with self.subTest(how=how, at=at):
                a, b = self.stopped(how, at)
                rc, out = self.cli("rollback", "--by", "test"); self.assertEqual(rc, 0, out)
                self.assertIn("an interrupted install was finished", out)
                self.assertEqual(self.pair(), (a, b)); self.assertDone()                             # back to A, B to return to

    def test_a_failure_that_lasts_keeps_the_switch_recorded(self):
        a, b = self.stopped("look", "launcher")
        with look_fails(self.px):
            for argv in (["install", "--by", "test"], ["rollback", "--by", "test"]):
                rc, out = self.cli(*argv); self.assertEqual(rc, 1, out); self.assertNotIn("nothing was switched", out)
                self.assertIn("is not done", out); self.assertEqual(self.pair(), (b, a)); self.assertTrue((self.root / "switch.json").is_file())
        rc, out = self.cli("install", "--by", "test"); self.assertEqual(rc, 0, out); self.assertEqual(self.pair(), (b, a)); self.assertDone()

    def test_another_commit_after_a_finished_recovery_installs_on_top(self):
        a, b = self.stopped("fail", "launcher-replaced")
        git(self.src, "commit", "-q", "--allow-empty", "-m", "C")
        rc, out = self.cli("install", "--by", "test"); self.assertEqual(rc, 0, out)
        self.assertIn("an interrupted install was finished", out); self.assertEqual(self.pair()[1], b); self.assertDone()


@contextmanager
def look_fails(path, code=errno.EIO):
    """Every lstat of exactly `path` fails with `code`, as a disk or a permission would."""
    real, path = os.lstat, os.fspath(path)
    def lstat(p, *a, **k):
        if os.fspath(p) == path: raise OSError(code, os.strerror(code), path)
        return real(p, *a, **k)
    os.lstat = lstat
    try: yield
    finally: os.lstat = real


class AFailedLookStops(Fixture):
    """A look that fails (EIO, EACCES) is not "nothing there": it stops before anything is replaced."""

    def state(self):
        return (sorted(os.listdir(self.root / "installs")), os.readlink(self.root / "current"),
                os.readlink(self.root / "previous") if (self.root / "previous").is_symlink() else None)

    def test_the_launcher(self):
        self.assertEqual(self.run_install()[0], 0); px = self.home / "bin/px"
        earlier = '#!/bin/sh\n# generated: the praxis command\nexec python3 "/elsewhere/praxis_cli.py" "$@"\n'; px.write_text(earlier)
        for code in (errno.EIO, errno.EACCES):
            with self.subTest(code=errno.errorcode[code]), look_fails(px, code):
                with self.assertRaises(install.InstallError) as e: install.launcher(self.home, self.root)
                self.assertIn("cannot be read", str(e.exception)); self.assertIn("left as it is", str(e.exception))
                self.assertIn("cannot be read", install.launcher(self.home, self.root, write=False))
            self.assertEqual(px.read_text(), earlier); self.assertEqual(sorted(os.listdir(px.parent)), ["px"])
        self.assertEqual(install.launcher(self.home, self.root), "replaced the earlier generated text")   # once it can be read

    def test_current_previous_and_the_journal(self):
        self.assertEqual(self.run_install()[0], 0)
        import time; time.sleep(1.1); git(self.src, "commit", "-q", "--allow-empty", "-m", "second")
        self.assertEqual(self.run_install()[0], 0); before = self.state()
        time.sleep(1.1); git(self.src, "commit", "-q", "--allow-empty", "-m", "third")
        for name in ("current", "previous", "switch.json"):
            with self.subTest(name=name), look_fails(self.root / name):
                rc, _ = self.run_install(); self.assertIsInstance(rc, install.InstallError)
                self.assertIn("cannot be looked at", str(rc)) if name != "switch.json" else self.assertIn("cannot be read", str(rc))
                with self.assertRaises(install.InstallError): install.rollback(self.home, self.user, by="test")
            self.assertEqual(self.state(), before); self.assertEqual(list(self.root.glob(".staging-*")), [])
        with look_fails(self.root / "current"), self.assertRaises(install.InstallError): install._names(self.root)   # not "no names"

    def test_the_machine_settings_recorded(self):
        (self.home / "engine.json").write_text("{}\n"); self.assertEqual(self.run_install()[0], 0); before = self.state()
        git(self.src, "commit", "-q", "--allow-empty", "-m", "second")
        with look_fails(self.home / "engine.json"):
            rc, _ = self.run_install(); self.assertIsInstance(rc, install.InstallError); self.assertIn("cannot be looked at", str(rc))
        self.assertEqual(self.state(), before); self.assertEqual(list(self.root.glob(".staging-*")), [])

    def test_a_doorway_entry(self):
        self.assertEqual(self.run_install()[0], 0); before = self.state()
        import time; time.sleep(1.1); git(self.src, "commit", "-q", "--allow-empty", "-m", "second")
        entry = self.home / ".claude/skills/alpha"; was = os.readlink(entry)
        with look_fails(entry):
            rc, _ = self.run_install(); self.assertIsInstance(rc, install.InstallError); self.assertIn("cannot be looked at", str(rc))
            with self.assertRaises(install.InstallError):
                install.reconcile(self.home, self.user, self.root, ["alpha", "beta"], [self.src], prune=True)
        self.assertEqual(self.state(), before); self.assertEqual(os.readlink(entry), was)


# A run of install or rollback killed (os._exit, no cleanup) right after it removes the switch journal: the moment
# after which nothing but the links and what the run left durably says the switch was done.
KILLED_AFTER_JOURNAL_GOES = r"""
import os, sys
from pathlib import Path
adapters, cmd, home, user = sys.argv[1], sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4])
sys.path.insert(0, adapters); import install
real = os.unlink
def unlink(p, *a, **k):
    real(p, *a, **k)
    if os.fspath(p).endswith("/switch.json"): os._exit(9)
os.unlink = unlink
(install.install if cmd == "install" else install.rollback)(home, user, by="test")
"""


@contextmanager
def unreadable(path, code=errno.EIO, match=None, when=lambda: True):
    """Every lstat, stat and open of exactly `path` (or of a path `match` accepts) fails with `code`, while `when()`."""
    path = os.fspath(path) if path is not None else None; real = (os.lstat, os.stat, io.open, os.open); match = match or (lambda p: p == path)
    def fail(f):
        def g(p, *a, **k):
            if isinstance(p, (str, bytes, os.PathLike)) and match(os.fspath(p)) and when(): raise OSError(code, os.strerror(code), os.fspath(p))
            return f(p, *a, **k)
        return g
    os.lstat, os.stat, os.open = fail(real[0]), fail(real[1]), fail(real[3])
    import builtins; real_b = builtins.open; builtins.open = io.open = fail(real[2])
    try: yield
    finally: os.lstat, os.stat, io.open, os.open = real; builtins.open = real_b


class TheSameRequestIsRecognised(Fixture):
    """A completed switch is recognised when it is asked for again, whatever the stop that lost its answer: right
    after its journal goes, in a recovery or in a normal completion, or with the current manifest unreadable at the
    retry. The retry of an install makes no second installation of the same two commits and keeps `previous`; a
    rollback asked again after it completed does not take `previous` back; `rollback` returns to the installation that
    was `previous`."""

    def setUp(self):
        super().setUp(); self.assertEqual(self.run_install()[0], 0); self.a = os.readlink(self.root / "current")

    def pair(self):
        return os.readlink(self.root / "current"), os.readlink(self.root / "previous") if (self.root / "previous").is_symlink() else None

    def installs(self):
        return sorted(os.listdir(self.root / "installs"))

    def killed(self, cmd, at=None):
        env = {**os.environ, **({"PRAXIS_INSTALL_STOP_AT": at} if at else {})}
        code = KILLED_AFTER_JOURNAL_GOES if not at else KILLED_AFTER_JOURNAL_GOES.replace('os._exit(9)\nos.unlink', 'pass\nos.unlink')
        r = subprocess.run([sys.executable, "-B", "-c", code, str(TREE / "adapters"), cmd, str(self.home), str(self.user)],
                           env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 9, r.stdout + r.stderr)

    def b_stopped_at_the_launcher(self):
        git(self.src, "commit", "-q", "--allow-empty", "-m", "B"); self.killed("install", at="launcher")
        b = os.readlink(self.root / "current"); self.assertEqual(self.pair(), (b, self.a)); self.assertTrue((self.root / "switch.json").is_file())
        return b

    def test_recovery_stopped_right_after_its_journal_goes(self):
        b = self.b_stopped_at_the_launcher(); n = self.installs()
        self.killed("install")                                                # the recovery, killed right after the journal goes
        self.assertFalse((self.root / "switch.json").exists()); self.assertEqual(self.pair(), (b, self.a))
        rc, out = self.run_install(); self.assertEqual(rc, 0, out); self.assertIn("nothing more to install", out)
        self.assertEqual(self.installs(), n); self.assertEqual(self.pair(), (b, self.a))    # no second B; previous still A
        with redirect_stdout(io.StringIO()): self.assertEqual(install.rollback(self.home, self.user, by="test"), 0)
        self.assertEqual(self.pair(), (self.a, b))

    def test_normal_completion_stopped_right_after_its_journal_goes(self):
        git(self.src, "commit", "-q", "--allow-empty", "-m", "B"); self.killed("install")
        b = os.readlink(self.root / "current"); n = self.installs(); self.assertEqual(self.pair(), (b, self.a))
        rc, out = self.run_install(); self.assertEqual(rc, 0, out); self.assertIn("nothing more to install", out)
        self.assertEqual(self.installs(), n); self.assertEqual(self.pair(), (b, self.a))
        with redirect_stdout(io.StringIO()): self.assertEqual(install.rollback(self.home, self.user, by="test"), 0)
        self.assertEqual(self.pair(), (self.a, b))

    def test_an_unreadable_manifest_after_recovery_installs_nothing(self):
        b = self.b_stopped_at_the_launcher(); n = self.installs(); journal = os.fspath(self.root / "switch.json"); real = os.lstat
        def gone():
            try: real(journal); return False
            except FileNotFoundError: return True
        # the recovery completes; the manifest read after it, deciding whether the request is done, fails
        with unreadable(None, match=lambda p: p.startswith(os.fspath(self.root)) and p.endswith("/MANIFEST.json"), when=gone):
            rc, out = self.run_install(); self.assertIsInstance(rc, install.InstallError, out)
        self.assertFalse((self.root / "switch.json").exists())
        self.assertEqual(self.installs(), n); self.assertEqual(self.pair(), (b, self.a))
        rc, out = self.run_install(); self.assertEqual(rc, 0, out); self.assertEqual(self.installs(), n); self.assertEqual(self.pair(), (b, self.a))
        with redirect_stdout(io.StringIO()): self.assertEqual(install.rollback(self.home, self.user, by="test"), 0)
        self.assertEqual(self.pair(), (self.a, b))

    def test_an_install_stopped_once_placed_is_finished_by_the_same_request(self):
        git(self.src, "commit", "-q", "--allow-empty", "-m", "B"); n = len(self.installs())
        self.killed("install", at="placed"); self.assertEqual(self.pair(), (self.a, None)); self.assertEqual(len(self.installs()), n + 1)
        rc, out = self.run_install(); self.assertEqual(rc, 0, out); self.assertIn("nothing more to install", out)
        self.assertEqual(len(self.installs()), n + 1)                        # the placed one, not a second
        b = os.readlink(self.root / "current"); self.assertNotEqual(b, self.a); self.assertEqual(self.pair(), (b, self.a))

    def test_an_install_stopped_once_placed_then_a_rollback_undoes_it_and_keeps_the_installation_aside(self):
        git(self.src, "commit", "-q", "--allow-empty", "-m", "B"); n = len(self.installs())
        self.killed("install", at="placed"); self.assertEqual(len(self.installs()), n + 1)
        out = io.StringIO()
        with redirect_stdout(out), self.assertRaises(install.InstallError) as e: install.rollback(self.home, self.user, by="test")
        self.assertIn("no previous installation", str(e.exception)); self.assertIn("was undone", out.getvalue())
        self.assertEqual(len(self.installs()), n); self.assertEqual(self.pair(), (self.a, None))     # never current, moved out of installs/
        aside = [x for x in os.listdir(self.root) if x.endswith(".undone")]; self.assertEqual(len(aside), 1); self.assertIn(aside[0], out.getvalue())
        self.assertEqual(json.loads((self.root / "last-switch.json").read_text())["outcome"], "undone")
        rc, o = self.run_install(); self.assertEqual(rc, 0, o); self.assertEqual(len(self.installs()), n + 1)   # the install asked again builds it once

    def test_a_rollback_stopped_right_after_its_journal_goes_is_complete_and_recorded(self):
        """Its answer lost, the rollback is still done and recorded; `px rollback` asked again is a new request (the
        documented one step back, to the installation left), never a half-done one."""
        git(self.src, "commit", "-q", "--allow-empty", "-m", "B"); self.assertEqual(self.run_install()[0], 0); b = os.readlink(self.root / "current")
        self.killed("rollback"); self.assertEqual(self.pair(), (self.a, b)); self.assertFalse((self.root / "switch.json").exists())
        last = json.loads((self.root / "last-switch.json").read_text())
        self.assertEqual((last["op"], last["outcome"], last["to"]), ("rollback", "done", {"current": self.a, "previous": b}))
        out = io.StringIO()
        with redirect_stdout(out): install.status(self.home, self.user)
        self.assertIn("last switch: rollback done", out.getvalue())
        with redirect_stdout(io.StringIO()): self.assertEqual(install.rollback(self.home, self.user, by="test"), 0)
        self.assertEqual(self.pair(), (b, self.a)); self.assertEqual(install.verify(self.root / b), [])

class TheInventoryAndTheDoorwaysRefuseUnknown(Fixture):
    """The inventory refuses when an entry cannot be read; reconcile never reaches a publisher that reuses an entry it
    could not look at; an unreadable `current` never sends the doorway builders to their legacy writers."""

    def test_verify_with_an_extra_file_that_cannot_be_looked_at(self):
        self.assertEqual(self.run_install()[0], 0); inst = self.root / os.readlink(self.root / "current")
        stray = inst / "code/stray.pyc"; stray.write_bytes(b"x")
        self.assertEqual(install.verify(inst), ["not in the manifest: code/stray.pyc"])          # the control
        for code in (errno.EIO, errno.EACCES):
            with self.subTest(code=errno.errorcode[code]), unreadable(stray, code):
                with self.assertRaises(install.InstallError): install.verify(inst)            # never "nothing differs"
                with self.assertRaises(install.InstallError): install.files_of(inst)

    def test_no_manifest_from_an_incomplete_walk(self):
        self.assertEqual(self.run_install()[0], 0); before = sorted(os.listdir(self.root / "installs")); cur = os.readlink(self.root / "current")
        git(self.src, "commit", "-q", "--allow-empty", "-m", "second")
        real_l, real_s = os.lstat, os.stat
        def fail(f):
            def g(p, *a, **k):
                if os.fspath(p).endswith("/code/core/tools/praxis_home.py") and ".staging-" in os.fspath(p): raise OSError(errno.EIO, "Input/output error", os.fspath(p))
                return f(p, *a, **k)
            return g
        os.lstat, os.stat = fail(real_l), fail(real_s)
        try: rc, out = self.run_install()
        finally: os.lstat, os.stat = real_l, real_s
        self.assertIsInstance(rc, install.InstallError, out); self.assertEqual(sorted(os.listdir(self.root / "installs")), before)
        self.assertEqual(os.readlink(self.root / "current"), cur)

    def test_reconcile_never_reuses_a_staging_entry_it_could_not_look_at(self):
        self.assertEqual(self.run_install()[0], 0)
        victim = Path(self.tmp.name) / "victim"; victim.mkdir(); (victim / "alpha").write_text("someone else's file\n")
        d = self.home / ".claude/skills"; (d / "alpha").unlink()                 # a doorway to be made again
        staging = self.home / ".claude/.praxis-staging/skills"; staging.parent.mkdir(exist_ok=True); staging.symlink_to(victim)
        for case in ("as it is", "its look failing"):
            with self.subTest(case=case):
                ctx = unreadable(staging) if case != "as it is" else contextmanager(lambda: (yield))()
                with ctx, self.assertRaises(install.InstallError):
                    install.reconcile(self.home, self.user, self.root, ["alpha", "beta"], [self.src], prune=True)
                self.assertEqual((victim / "alpha").read_text(), "someone else's file\n")    # nothing deleted beneath it
                self.assertTrue(staging.is_symlink()); self.assertFalse(os.path.lexists(d / "alpha"))

    def test_an_unreadable_current_is_not_a_home_without_an_installation(self):
        self.assertEqual(self.run_install()[0], 0); import skill_plan
        self.assertEqual(skill_plan.installed(self.home), self.root / "current")
        for code in (errno.EIO, errno.EACCES):
            with self.subTest(code=errno.errorcode[code]), unreadable(self.root / "current", code):
                with self.assertRaises(Exception) as e: skill_plan.installed(self.home)
                self.assertNotIsInstance(e.exception, AssertionError)
        links = {p.name: os.readlink(p) for p in (self.home / ".claude/skills").iterdir()}
        (self.src / "adapters/ENTRY.tmpl.md").write_text("<!-- generated from adapters/ENTRY.tmpl.md -->\nEntry.\n")
        (self.src / "adapters/SATELLITE.tmpl.md").write_text("A satellite.\n")
        runner = ("import errno, os, runpy, sys\nreal = os.lstat; gone = sys.argv[1]\n"
                  "def lstat(p, *a, **k):\n    if os.fspath(p) == gone: raise OSError(errno.EIO, 'Input/output error', os.fspath(p))\n    return real(p, *a, **k)\n"
                  "os.lstat = lstat; sys.argv = sys.argv[2:]; runpy.run_path(sys.argv[0], run_name='__main__')\n")
        r = subprocess.run([sys.executable, "-I", "-B", "-c", runner, str(self.root / "current"), str(TREE / "adapters/build_entry.py"),
                            "--home", str(self.home), "--tree", str(self.src), "--apply"], capture_output=True, text=True,
                           env={"HOME": str(self.user), "PATH": os.defpath})
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual({p.name: os.readlink(p) for p in (self.home / ".claude/skills").iterdir()}, links)   # the legacy writers never ran


class ARecoveryLooksAtBothLinksFirst(Fixture):
    """Before a recovery changes anything, `current` and `previous` must hold a pair that the journal's own switch, or
    its own interrupted recovery, can leave: the pair it starts from, the pair after its first link change, the pair
    it makes. Any other value of either link (a later switch's, a person's) is refused, and both links and the journal
    are left as they are. Three installations A, B and C, made by the installer."""

    def setUp(self):
        super().setUp(); self.ids = []
        for n in ("A", "B", "C"):
            if n != "A": import time; time.sleep(1.1); git(self.src, "commit", "-q", "--allow-empty", "-m", n)
            self.assertEqual(self.run_install()[0], 0); self.ids.append(os.readlink(self.root / "current"))
            self.assertEqual(install.verify(self.root / self.ids[-1]), [])
        self.A, self.B, self.C = self.ids
        self.keep = Path(self.tmp.name) / "root-kept"; shutil.copytree(self.root, self.keep, symlinks=True)

    def world(self, journal, pair):
        """The root as kept, with `pair` as (current, previous) and `journal` as switch.json; returns its bytes."""
        shutil.rmtree(self.root); shutil.copytree(self.keep, self.root, symlinks=True)
        for k, v in zip(("current", "previous"), pair):
            if os.path.lexists(self.root / k): os.unlink(self.root / k)
            if v: os.symlink(v, self.root / k)
        op, f, t = journal
        raw = json.dumps({"op": op, "from": {"current": f[0], "previous": f[1]}, "to": {"current": t[0], "previous": t[1]},
                          "time": "2000-01-01T00:00:00+00:00"}).encode()
        (self.root / "switch.json").write_bytes(raw); return raw

    def pair(self):
        return tuple(os.readlink(self.root / k) if os.path.islink(self.root / k) else None for k in ("current", "previous"))

    def recover(self):
        out = io.StringIO()
        with redirect_stdout(out):
            try: return install.recover(self.home, self.user, self.root, [self.src, self.src.resolve()], "test"), out.getvalue()
            except install.InstallError as e: return e, out.getvalue()

    def journals(self):
        A, B, C = self.A, self.B, self.C
        return {"rollback C/B to B/C": ("rollback", (C, B), (B, C)), "install from B/A to C/B": ("install", (B, A), (C, B)),
                "first install to A": ("install", (None, None), (A, None))}

    def test_a_later_current_or_a_later_previous_is_refused_and_left(self):
        A, B, C = self.A, self.B, self.C
        cases = [("rollback C/B to B/C", (A, C)),        # a later pair: current and previous both of another switch
                 ("rollback C/B to B/C", (A, B)),        # a later current
                 ("rollback C/B to B/C", (C, A)),        # a later previous
                 ("install from B/A to C/B", (A, B)),    # a later current
                 ("install from B/A to C/B", (B, C)),    # a later previous
                 ("first install to A", (B, C)),         # a current and a previous where the switch started with none
                 ("first install to A", (A, B))]         # a previous where it makes none
        for name, pair in cases:
            with self.subTest(journal=name, pair=pair):
                raw = self.world(self.journals()[name], pair)
                got, out = self.recover()
                self.assertIsInstance(got, install.InstallError, out)
                self.assertIn("neither starts from, passes through nor makes", str(got))
                self.assertEqual(self.pair(), pair)
                self.assertEqual((self.root / "switch.json").read_bytes(), raw)
                self.assertEqual((self.root / "last-switch.json").read_bytes(), (self.keep / "last-switch.json").read_bytes())
        raw = self.world(self.journals()["rollback C/B to B/C"], (A, C))       # through the command: nothing was switched
        keep = {k: os.environ.get(k) for k in ("HOME", "PRAXIS_HOME")}; os.environ.update(HOME=str(self.user), PRAXIS_HOME=str(self.home)); out = io.StringIO()
        try:
            with redirect_stdout(out): rc = install.cli(["rollback", "--by", "test"], self.home, {"status": lambda: 0, "sync": lambda: 0})
        finally:
            for k, v in keep.items():
                if v is None: os.environ.pop(k, None)
                else: os.environ[k] = v
        self.assertEqual(rc, 1, out.getvalue()); self.assertIn("nothing was switched", out.getvalue())
        self.assertEqual(self.pair(), (A, C)); self.assertEqual((self.root / "switch.json").read_bytes(), raw)

    def test_each_state_the_switch_or_its_recovery_leaves_is_recovered(self):
        A, B, C = self.A, self.B, self.C
        cases = [("rollback C/B to B/C", (C, B), ("undone", (C, B))),       # before its first link change
                 ("rollback C/B to B/C", (B, B), ("finished", (B, C))),     # current moved, previous not yet
                 ("rollback C/B to B/C", (B, C), ("finished", (B, C))),     # both moved, the journal not yet gone
                 ("install from B/A to C/B", (B, A), ("undone", (B, A))),
                 ("install from B/A to C/B", (B, B), ("undone", (B, A))),   # previous moved, current not yet
                 ("install from B/A to C/B", (C, B), ("finished", (C, B))),
                 ("first install to A", (None, None), ("undone", (None, None))),
                 ("first install to A", (A, None), ("finished", (A, None)))]
        for name, pair, (outcome, after) in cases:
            with self.subTest(journal=name, pair=pair):
                self.world(self.journals()[name], pair)
                got, out = self.recover()
                self.assertEqual(got, (outcome, self.journals()[name][0]), out)
                self.assertEqual(self.pair(), after); self.assertFalse((self.root / "switch.json").exists())


LOCK_CHILD = r"""
import os, sys, time
sys.path.insert(0, sys.argv[1]); import install
from pathlib import Path
root, swap = Path(sys.argv[2]), sys.argv[3]; lock = root / "install.lock"
if swap != "none":   # the entry looked at is swapped for another at the first open of the name
    real, done = os.open, []
    def opener(p, *a, **k):
        if os.fspath(p) == str(lock) and not done:
            done.append(1); os.rename(lock, root / "looked-at")
            if swap == "fifo": os.mkfifo(lock)
            elif swap == "link": os.symlink(root / "elsewhere", lock)
            elif swap == "file": os.close(real(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644))
        return real(p, *a, **k)
    os.open = opener
t = time.monotonic()
try:
    with install._OneAtATime(root): said = "taken"
except install.InstallError as e: said = "refused: " + str(e)
print("%.3f" % (time.monotonic() - t)); print(said)
"""


class TheInstallLockIsAnOrdinaryFile(Fixture):
    """The install lock: an entry at its name that is not an ordinary file with one link is refused before any open,
    within a second and left as it is; the open neither blocks nor follows; the descriptor and the name must be the
    file looked at before the lock is taken. A normal lock is taken, a held one refused, and the lock file is never
    replaced."""

    def setUp(self):
        super().setUp(); self.root.mkdir(); self.lock = self.root / "install.lock"

    def take(self, swap="none"):
        r = subprocess.run([sys.executable, "-B", "-c", LOCK_CHILD, str(TREE / "adapters"), str(self.root), swap],
                           capture_output=True, text=True, timeout=10)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        seconds, said = r.stdout.splitlines()[:2]
        self.assertLess(float(seconds), 1.0, said)
        return said

    def test_a_fifo_is_refused_within_a_second_and_left(self):
        os.mkfifo(self.lock)
        try: said = self.take()
        except subprocess.TimeoutExpired: self.fail("the lock blocked on a FIFO")
        self.assertTrue(said.startswith("refused:"), said); self.assertTrue(stat.S_ISFIFO(os.lstat(self.lock).st_mode))

    def test_a_link_and_a_hard_link_are_refused_and_left(self):
        other = self.root / "elsewhere"; other.write_text("another file\n")
        os.symlink(other, self.lock)
        said = self.take(); self.assertTrue(said.startswith("refused:"), said)
        self.assertEqual(os.readlink(self.lock), str(other)); os.unlink(self.lock)
        os.link(other, self.lock)
        said = self.take(); self.assertTrue(said.startswith("refused:"), said)
        self.assertEqual(os.lstat(self.lock).st_ino, other.stat().st_ino); self.assertEqual(other.read_text(), "another file\n")

    def test_a_swap_after_the_first_look_is_refused(self):
        for swap in ("fifo", "link", "file"):
            with self.subTest(swap=swap):
                for p in (self.lock, self.root / "looked-at"):
                    if os.path.lexists(p): os.unlink(p)
                self.lock.write_text("")
                try: said = self.take(swap)
                except subprocess.TimeoutExpired: self.fail(f"the lock blocked after a swap to a {swap}")
                self.assertTrue(said.startswith("refused:"), said)
                self.assertTrue(os.path.lexists(self.lock)); self.assertTrue((self.root / "looked-at").is_file())

    def test_a_normal_lock_is_taken_and_a_held_one_refused(self):
        self.assertEqual(self.take(), "taken"); self.assertTrue(stat.S_ISREG(os.lstat(self.lock).st_mode))
        ino = os.lstat(self.lock).st_ino
        self.assertEqual(self.take(), "taken"); self.assertEqual(os.lstat(self.lock).st_ino, ino)
        import fcntl
        with open(self.lock, "a") as held:
            fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
            said = self.take(); self.assertIn("another install or rollback is running", said)
        self.assertEqual(os.lstat(self.lock).st_ino, ino)                       # the held lock's file was not replaced


FOREIGN = b"ordinary text of someone else's, not this build's\n"


class TheBuildFolderIsKeptUnlessItIsThisRunsOwn(Fixture):
    """After a first installation and a new source commit, ordinary foreign text is put in the build folder at the
    stop_at("manifested") hook, and install or install --check goes on: it refuses before any switch, names the build
    folder it keeps, and the foreign bytes are there afterwards byte for byte; current and previous are as they were.
    The same commands without the foreign text succeed."""

    def setUp(self):
        super().setUp(); self.assertEqual(self.run_install()[0], 0)
        git(self.src, "commit", "-q", "--allow-empty", "-m", "second"); self.before = self.state()

    def state(self):
        return (os.readlink(self.root / "current"), os.readlink(self.root / "previous") if os.path.lexists(self.root / "previous") else None,
                sorted(os.listdir(self.root / "installs")), os.path.lexists(self.root / "switch.json"))

    def put_at(self, hook, put, check):
        """`put(build folder)` at the stop_at(hook) point, then the command goes on; it must refuse, name the folder it
        keeps and switch nothing. Returns the folder."""
        real, seen = install.stop_at, []
        def at(stage):
            if stage == hook: (b,) = self.root.glob(".staging-*"); put(b); seen.append(b)
        install.stop_at = at
        try: rc, out = self.run_install(check_only=check)
        finally: install.stop_at = real
        (b,) = seen
        self.assertIsInstance(rc, install.InstallError, out)                    # a refusal
        self.assertIn(str(b), str(rc)); self.assertIn("kept", str(rc))          # that names the folder it keeps
        self.assertEqual(self.state(), self.before); self.assertNotIn("installed ", out)   # nothing switched
        return b

    def foreign_at(self, rel, check):
        b = self.put_at("manifested", lambda b: (b / rel).write_bytes(FOREIGN), check)
        self.assertEqual((b / rel).read_bytes(), FOREIGN)                       # the foreign bytes, byte for byte

    def test_foreign_text_at_the_manifest_through_install(self): self.foreign_at("MANIFEST.json", False)
    def test_foreign_text_at_the_manifest_through_check(self): self.foreign_at("MANIFEST.json", True)
    def test_foreign_text_at_a_listed_file_through_install(self): self.foreign_at("skills/alpha/SKILL.md", False)
    def test_foreign_text_at_a_listed_file_through_check(self): self.foreign_at("skills/alpha/SKILL.md", True)

    def test_the_same_check_and_install_without_it(self):
        rc, out = self.run_install(check_only=True); self.assertEqual(rc, 0, out); self.assertIn("nothing switched", out)
        self.assertEqual(self.state(), self.before); self.assertEqual(list(self.root.glob(".staging-*")), [])   # its own folder removed
        rc, out = self.run_install(); self.assertEqual(rc, 0, out); now = self.state()
        self.assertNotEqual(now[0], self.before[0]); self.assertEqual(now[1], self.before[0]); self.assertEqual(list(self.root.glob(".staging-*")), [])

    def test_a_refusal_after_the_build_removes_only_a_folder_all_its_own(self):
        (self.home / ".claude/skills/beta").unlink(); (self.home / ".claude/skills/beta").mkdir()   # a doorway conflict
        rc, out = self.run_install(); self.assertIsInstance(rc, install.InstallError, out); self.assertIn("doorways", str(rc))
        self.assertEqual(list(self.root.glob(".staging-*")), []); self.assertEqual(self.state(), self.before)

    def test_what_the_build_finds_in_its_folder_before_its_manifest_is_kept(self):
        victim = Path(self.tmp.name) / "victim"; victim.write_bytes(FOREIGN)
        for check in (False, True):
            with self.subTest(check=check, case="a link among the built files"):
                b = self.put_at("composed", lambda b: (b / "skills/alpha/foreign").symlink_to(victim), check)
                self.assertEqual(os.readlink(b / "skills/alpha/foreign"), str(victim)); self.assertEqual(victim.read_bytes(), FOREIGN)
                shutil.move(str(b), str(Path(self.tmp.name) / f"kept-link-{check}"))
            with self.subTest(check=check, case="a name the build creates, taken"):
                b = self.put_at("exported", lambda b: ((b / "skills").mkdir(), (b / "skills/foreign.md").write_bytes(FOREIGN)), check)
                self.assertEqual((b / "skills/foreign.md").read_bytes(), FOREIGN)
                shutil.move(str(b), str(Path(self.tmp.name) / f"kept-name-{check}"))


PARAGRAPH = b"\nA valid ordinary paragraph of someone else's, appended to the built text.\n"
PLAIN = b"Ordinary text of someone else's, without frontmatter.\n"
VALID = b"---\nname: alpha\ndescription: Use when testing.\n---\n\nA valid text of someone else's.\n"


class TheBuildRecordIsMadeByItsOwnWrites(Fixture):
    """The build records each file as it writes it (its bytes from the write itself), and each write into its folder
    is a new entry created exclusively or a replacement over the bytes recorded for that name. After a first
    installation and a new source commit, foreign content is put in the build folder at a moment of the build (a
    stop_at hook, or right after compose._copy_tree has copied a skill), and install or install --check goes on: the
    foreign content must be there afterwards byte for byte (and the file a link leads to, outside the folder), the
    answer a refusal that names the folder kept, current and previous unchanged, and no success reported."""

    def setUp(self):
        super().setUp()
        (self.home / "context/loaders/lens").mkdir(parents=True)   # a loader: a stub, its folder and its files
        (self.home / "context/loaders/lens/LOADER.md").write_text("---\nname: lens\n---\n# Lens\n\nLoad the lens context.\n")
        self.commit_home("a loader"); self.assertEqual(self.run_install()[0], 0)
        git(self.src, "commit", "-q", "--allow-empty", "-m", "second"); self.before = self.state()
        self.outside = Path(self.tmp.name) / "outside"; self.outside.mkdir(); self.n = 0

    def state(self):
        return (os.readlink(self.root / "current"), os.readlink(self.root / "previous") if os.path.lexists(self.root / "previous") else None,
                sorted(os.listdir(self.root / "installs")), os.path.lexists(self.root / "switch.json"))

    def run_at(self, hook, put, check, copied=None):
        """`put(build folder)` at stop_at(hook), or with `copied` right after compose._copy_tree has copied that skill;
        then the command goes on. Returns (the folder, the answer, what it printed)."""
        real_stop, real_copy, seen = install.stop_at, compose._copy_tree, []
        def at(stage):
            if stage == hook: (b,) = self.root.glob(".staging-*"); seen.append(b); put(b)
        def copy(src, dst, *a, **k):
            r = real_copy(src, dst, *a, **k)
            if dst.name == copied: b = dst.parent.parent; seen.append(b); put(b)
            return r
        if copied: compose._copy_tree = copy
        else: install.stop_at = at
        try: rc, out = self.run_install(check_only=check)
        finally: install.stop_at, compose._copy_tree = real_stop, real_copy
        self.assertEqual(len(seen), 1, f"the moment was not reached: {rc} {out}")
        return seen[0], rc, out

    def refused(self, b, rc, out):
        """A refusal that names the folder kept; the folder there; nothing switched; no success said. The folder is
        then moved aside by the test, so that the next case starts as this one did."""
        self.assertIsInstance(rc, install.InstallError, out)
        self.assertIn(str(b), str(rc)); self.assertIn("kept", str(rc)); self.assertTrue(b.is_dir())
        self.assertEqual(self.state(), self.before); self.assertNotIn("installed ", out); self.assertNotIn("build and validate", out)
        self.n += 1; shutil.move(str(b), str(Path(self.tmp.name) / f"kept-{self.n}"))

    # Three cases found through the installer, each through px install and px install --check.
    def appended(self, check):
        f, want = "skills/alpha/SKILL.md", []
        def put(b):
            with open(b / f, "ab") as h: h.write(PARAGRAPH)
            want.append((b / f).read_bytes())
        b, rc, out = self.run_at("composed", put, check)
        self.assertFalse((b / f).is_symlink()); self.assertEqual((b / f).read_bytes(), want[0])
        self.refused(b, rc, out)

    def without_frontmatter(self, check):
        f = "skills/alpha/SKILL.md"
        b, rc, out = self.run_at("composed", lambda b: (b / f).write_bytes(PLAIN), check)
        self.assertFalse((b / f).is_symlink()); self.assertEqual((b / f).read_bytes(), PLAIN)
        self.refused(b, rc, out)

    def link_after_the_copy(self, check):
        target, f, want = self.outside / f"beta-SKILL-{check}.md", "skills/beta/SKILL.md", []
        def put(b):
            target.write_bytes((b / f).read_bytes()); want.append(target.read_bytes()); (b / f).unlink(); (b / f).symlink_to(target)
        b, rc, out = self.run_at(None, put, check, copied="beta")
        self.assertEqual(os.readlink(b / f), str(target)); self.assertEqual(target.read_bytes(), want[0])   # the outside file too
        self.refused(b, rc, out)

    def test_a_valid_paragraph_appended_through_install(self): self.appended(False)
    def test_a_valid_paragraph_appended_through_check(self): self.appended(True)
    def test_text_without_frontmatter_through_install(self): self.without_frontmatter(False)
    def test_text_without_frontmatter_through_check(self): self.without_frontmatter(True)
    def test_a_link_out_of_the_folder_after_the_copy_through_install(self): self.link_after_the_copy(False)
    def test_a_link_out_of_the_folder_after_the_copy_through_check(self): self.link_after_the_copy(True)

    def test_the_same_check_and_install_without_it(self):
        rc, out = self.run_install(check_only=True); self.assertEqual(rc, 0, out); self.assertIn("nothing switched", out)
        self.assertEqual(self.state(), self.before); self.assertEqual(list(self.root.glob(".staging-*")), [])
        rc, out = self.run_install(); self.assertEqual(rc, 0, out); self.assertNotEqual(self.state()[0], self.before[0])
        self.assertEqual(list(self.root.glob(".staging-*")), []); self.assertEqual(install.verify(self.root / "current"), [])
        self.assertTrue((self.root / "current/skills/lens/LOADER.md").is_file())

    # One control per writer site: at the moment right before it, an ordinary foreign file, a link and a hard link to
    # a file outside the folder, and a FIFO at the name it writes next (for a replacement, in place of the file).
    SITES = (("export into code/ (its first entry)", "staged", "code"),
             ("export into homeproc/", "exported-code", "homeproc"),
             ("the skills/ folder", "exported", "skills"),
             ("compose: a skill's folder, then its files copied", "skills", "skills/alpha"),
             ("compose: the private rules at their slots (a replacement)", "copied:alpha", "skills/alpha/references/steps.md"),
             ("compose: the manifest-mode copy of the private rules", "copied:alpha", "skills/alpha/private"),
             ("compose: SKILL.md (a replacement)", "slots:beta", "skills/beta/SKILL.md"),
             ("a stub's folder and its loader's files", "skill:beta", "skills/lens"),
             ("a stub's SKILL.md", "stub:lens", "skills/lens/SKILL.md"),
             ("MANIFEST.json created", "composed", "MANIFEST.json"),
             ("MANIFEST.json completed (a replacement)", "manifested", "MANIFEST.json"))

    def test_each_writer_site_refuses_what_is_at_the_name_it_writes(self):
        for label, hook, rel in self.SITES:
            if "manifest-mode" in label:
                (self.home / "skills/alpha/placement.yaml").write_text("mode: manifest\n"); self.commit_home("manifest mode")
            for kind in ("file", "link", "hardlink", "fifo"):
                for check in (False, True):
                    with self.subTest(site=label, kind=kind, check=check):
                        outside, got = self.outside / f"{self.n}-{kind}", {}
                        def put(b):
                            p = b / rel; had = p.read_bytes() if p.is_file() else None
                            outside.write_bytes(had if had is not None else VALID); got["outside"] = outside.read_bytes()
                            if os.path.lexists(p): p.unlink()
                            if kind == "file": p.write_bytes(FOREIGN)
                            elif kind == "link": p.symlink_to(outside)
                            elif kind == "hardlink": os.link(outside, p)
                            else: os.mkfifo(p)
                            got["lstat"] = os.lstat(p)
                        b, rc, out = self.run_at(hook, put, check)
                        p, s = b / rel, os.lstat(b / rel)
                        self.assertEqual((s.st_ino, stat.S_IFMT(s.st_mode)), (got["lstat"].st_ino, stat.S_IFMT(got["lstat"].st_mode)))
                        if kind == "file": self.assertEqual(p.read_bytes(), FOREIGN)
                        if kind == "link": self.assertEqual(os.readlink(p), str(outside))
                        self.assertEqual(outside.read_bytes(), got["outside"])            # nothing written through it
                        self.refused(b, rc, out)
            if "manifest-mode" in label:
                (self.home / "skills/alpha/placement.yaml").write_text('mode: inline\nslots:\n  account-scope: ["Accounts"]\n  report-labels: ["Notes [1]", "Notes [2]"]\n')
                self.commit_home("inline again")

    def test_an_exception_or_an_interrupt_during_the_build_keeps_foreign_bytes_and_says_so(self):
        real = install.stop_at
        for stop in (RuntimeError, KeyboardInterrupt):
            for check in (False, True):
                with self.subTest(stop=stop.__name__, check=check):
                    def put(b): (b / "skills/alpha/foreign.md").write_bytes(FOREIGN); raise stop("stopped during the build")
                    err, seen = io.StringIO(), []
                    def at(stage):
                        if stage == "composed": (b,) = self.root.glob(".staging-*"); seen.append(b); put(b)
                    install.stop_at = at
                    try:
                        with redirect_stderr(err):
                            try: rc, out = self.run_install(check_only=check)
                            except KeyboardInterrupt: rc, out = "interrupted", ""
                    finally: install.stop_at = real
                    (b,) = seen; self.assertEqual((b / "skills/alpha/foreign.md").read_bytes(), FOREIGN)
                    said = str(rc) if stop is RuntimeError else err.getvalue()
                    if stop is KeyboardInterrupt: self.assertEqual(rc, "interrupted")
                    else: self.assertIsInstance(rc, install.Kept); self.assertIn("stopped during the build", said)
                    self.assertIn(str(b), said); self.assertIn("kept", said); self.assertEqual(self.state(), self.before)
                    self.n += 1; shutil.move(str(b), str(Path(self.tmp.name) / f"kept-{self.n}"))
        with self.subTest("without foreign bytes, the run's own folder is removed"):
            def boom(stage):
                if stage == "composed": raise RuntimeError("stopped during the build")
            install.stop_at = boom
            try: self.assertRaises(RuntimeError, self.run_install)
            finally: install.stop_at = real
            self.assertEqual(list(self.root.glob(".staging-*")), []); self.assertEqual(self.state(), self.before)



def acl_on(path, entry):
    """An extended access-control entry added to path (macOS chmod +a): its bytes and permission bits unchanged."""
    subprocess.run(["/bin/chmod", "+a", entry, str(path)], check=True, capture_output=True)


def has_acl(path):
    r = subprocess.run(["/bin/ls", "-led", str(path)], check=True, capture_output=True, text=True).stdout.splitlines()
    return len(r) > 1


FOREIGN_PARA = "A paragraph of another program's, read by the skill map and put back."


class TheBuildKeepsOnlyWhatIsItsOwn(Fixture):
    """The review of the build record (five findings and two further cases), each through px install and px install
    --check after a first installation and a new source commit. What another program does is simulated in-process at
    the named point. Each case: what was put is there afterwards as put, the answer is a refusal naming the folder it
    keeps (or, where the build never takes the foreign content, a success whose installation holds only the commits'
    bytes), and current and previous are as they were."""

    def setUp(self):
        super().setUp()
        (self.home / "context/loaders/lens").mkdir(parents=True)
        (self.home / "context/loaders/lens/LOADER.md").write_text("---\nname: lens\n---\n# Lens\n\nLoad the lens context.\n")
        self.commit_home("a loader"); self.assertEqual(self.run_install()[0], 0)
        git(self.src, "commit", "-q", "--allow-empty", "-m", "second"); self.before = self.state(); self.n = 0
        self.outside = Path(self.tmp.name) / "outside"; self.outside.mkdir()
        real = install.Built.__init__; self.recs = []
        def init(rec, path): real(rec, path); self.recs.append(rec)
        install.Built.__init__ = init; self.addCleanup(setattr, install.Built, "__init__", real)

    def state(self):
        return (os.readlink(self.root / "current"), os.readlink(self.root / "previous") if os.path.lexists(self.root / "previous") else None,
                sorted(os.listdir(self.root / "installs")), os.path.lexists(self.root / "switch.json"))

    def stage(self):
        bs = list(self.root.glob(".staging-*")); self.assertEqual(len(bs), 1, f"one build folder, there: {bs}"); return bs[0]

    def patched(self, obj, name, value):
        """obj.name set to value for this test; what was there (a class's own entry as it is, a static method kept one)
        put back after it."""
        raw = obj.__dict__[name] if isinstance(obj, type) and name in obj.__dict__ else getattr(obj, name)
        setattr(obj, name, value); self.addCleanup(setattr, obj, name, raw)

    def go(self, check, stop=None):
        """The command, with `stop(stage)` called at each stop_at; (answer, printed)."""
        if stop is not None:
            real = install.stop_at
            def at(s): stop(s); real(s)
            install.stop_at = at
        try:
            err = io.StringIO()
            with redirect_stderr(err): rc, out = self.run_install(check_only=check)
        finally:
            if stop is not None: install.stop_at = real
        return rc, out

    def refused(self, rc, out, where=None):
        """A refusal naming the folder it keeps; nothing switched; no success said. Returns the folder kept."""
        self.assertIsInstance(rc, install.InstallError, out)
        b = where or self.stage(); self.assertIn(str(b), str(rc)); self.assertIn("kept", str(rc))
        self.assertEqual(self.state(), self.before); self.assertNotIn("installed ", out); self.assertNotIn("build and validate", out)
        return b

    # 1. What the skill map reads is the record, not the folder.
    def plan_edited(self, variant, check):
        real = install.sp.plan
        def plan(hsrc, code, *a, **k):
            if variant == "loader": f, old, new = hsrc / "context/loaders/lens/LOADER.md", b"Load the lens context.", FOREIGN_PARA.encode()
            else: f, old, new = code / "core/skills/alpha/SKILL.md", b"name: alpha\n", b"name: alpha\naliases: [evil]\n"
            orig = f.read_bytes()
            with open(f, "r+b") as h: h.write(orig.replace(old, new, 1)); h.truncate()
            try: return real(hsrc, code, *a, **k)
            finally:
                with open(f, "r+b") as h: h.write(orig); h.truncate()
        self.patched(install.sp, "plan", plan)
        rc, out = self.go(check)
        rec = self.recs[-1]
        self.assertFalse(any(FOREIGN_PARA.encode() in d for d, _ in rec.files.values()), "the foreign paragraph was written as the build's own")
        self.assertFalse(any(r.split("/")[:2] == ["skills", "evil"] for r in rec.files), "a foreign skill name was built")
        self.assertEqual(rc, 0, out)
        if not check:
            self.assertNotIn(FOREIGN_PARA, (self.root / "current/skills/lens/SKILL.md").read_text())
            self.assertEqual(self.current()["names"], ["alpha", "beta", "lens"])
            self.assertFalse(os.path.lexists(self.home / ".claude/skills/evil")); self.assertEqual(install.verify(self.root / "current"), [])

    def test_1a_a_loader_paragraph_read_by_the_skill_map_through_install(self): self.plan_edited("loader", False)
    def test_1a_a_loader_paragraph_read_by_the_skill_map_through_check(self): self.plan_edited("loader", True)
    def test_1b_an_alias_read_by_the_skill_map_through_install(self): self.plan_edited("alias", False)
    def test_1b_an_alias_read_by_the_skill_map_through_check(self): self.plan_edited("alias", True)

    # 2. A folder's mode, an access-control list, and a new folder's identity.
    def folder_mode(self, check):
        rc, out = self.go(check, lambda s: s == "composed" and os.chmod(self.stage() / "skills/alpha", 0o777))
        b = self.refused(rc, out); self.assertEqual(stat.S_IMODE(os.lstat(b / "skills/alpha").st_mode), 0o777)

    def test_2a_a_folder_chmod_between_steps_through_install(self): self.folder_mode(False)
    def test_2a_a_folder_chmod_between_steps_through_check(self): self.folder_mode(True)

    def swapped_in_mkdir(self, check):
        foreign = self.outside / "another-programs-folder"; os.mkdir(foreign); os.chmod(foreign, 0o777); ino = os.lstat(foreign).st_ino
        armed, done = [], []
        real = os.mkdir
        def mkdir(path, *a, dir_fd=None, **k):
            r = real(path, *a, dir_fd=dir_fd, **k) if dir_fd is not None else real(path, *a, **k)
            if dir_fd is not None and path == "alpha" and armed and not done:
                os.rmdir(path, dir_fd=dir_fd); os.rename(foreign, path, dst_dir_fd=dir_fd); done.append(1)
            return r
        self.patched(os, "mkdir", mkdir)
        rc, out = self.go(check, lambda s: s == "skills" and armed.append(1))
        self.assertTrue(done)
        b = self.refused(rc, out)
        self.assertEqual(os.lstat(b / "skills/alpha").st_ino, ino)                 # the other program's folder, there as put
        self.assertEqual(stat.S_IMODE(os.lstat(b / "skills/alpha").st_mode), 0o777)

    def test_2b_another_folder_renamed_in_as_a_new_folder_through_install(self): self.swapped_in_mkdir(False)
    def test_2b_another_folder_renamed_in_as_a_new_folder_through_check(self): self.swapped_in_mkdir(True)

    def an_acl(self, check):
        rc, out = self.go(check, lambda s: s == "composed" and acl_on(self.stage() / "skills/alpha/SKILL.md", "everyone allow write,append"))
        b = self.refused(rc, out); self.assertTrue(has_acl(b / "skills/alpha/SKILL.md"))

    def test_2c_an_access_control_entry_between_steps_through_install(self): self.an_acl(False)
    def test_2c_an_access_control_entry_between_steps_through_check(self): self.an_acl(True)

    # 3. What was placed is the folder this run made, as it wrote it, before current moves.
    def test_3_a_copy_put_at_the_build_folders_name_before_the_placing(self):
        real = install.plainfile.rename_new; note = {}
        def rename_new(a, b):
            if os.path.basename(str(a)).startswith(".staging-") and not note:
                a = str(a); moved = a + "-moved-by-other"; os.rename(a, moved); shutil.copytree(moved, a, symlinks=True)
                with open(os.path.join(a, "skills/alpha/SKILL.md"), "ab") as h: h.write(PARAGRAPH)
                Path(a, "skills/alpha/added-by-other.md").write_bytes(FOREIGN); note["moved"] = moved
            return real(a, b)
        self.patched(install.plainfile, "rename_new", rename_new)
        rc, out = self.go(False)
        self.assertIsInstance(rc, install.InstallError, out); self.assertEqual(self.state(), self.before)
        self.assertIn("kept", str(rc)); self.assertNotIn("installed ", out)
        (copy,) = [p for p in Path(self.root).rglob("added-by-other.md")]                 # the copy, there as put, named
        self.assertIn(str(copy.parent.parent.parent), str(rc)); self.assertTrue((Path(note["moved"]) / "MANIFEST.json").is_file())
        self.assertFalse(os.path.lexists(self.root / "switch.json"))

    # 4. Built.replace's last look compares what its first look compares.
    def replace_last_look(self, check, change):
        inside, reads, seen = [], [], []
        real_replace, real_read = install.Built.replace, install.Built._read_at
        def replace(rec, p, data):
            inside.append(p.name)
            try: return real_replace(rec, p, data)
            finally: inside.pop()
        def read_at(fd, name):
            if inside and inside[-1] == "MANIFEST.json" and name == "MANIFEST.json":
                reads.append(1)
                if len(reads) == 2: f = self.stage() / "MANIFEST.json"; change(f); seen.append(f)
            return real_read(fd, name)
        self.patched(install.Built, "replace", replace); self.patched(install.Built, "_read_at", staticmethod(read_at))
        rc, out = self.go(check)
        self.assertTrue(seen, "the last look was not reached")
        return self.refused(rc, out)

    def test_4b_a_mode_change_before_the_last_look_through_install(self):
        b = self.replace_last_look(False, lambda f: os.chmod(f, 0o600)); self.assertEqual(stat.S_IMODE(os.lstat(b / "MANIFEST.json").st_mode), 0o600)
    def test_4b_a_mode_change_before_the_last_look_through_check(self):
        b = self.replace_last_look(True, lambda f: os.chmod(f, 0o600)); self.assertEqual(stat.S_IMODE(os.lstat(b / "MANIFEST.json").st_mode), 0o600)
    def test_4c_other_bytes_before_the_last_look_control(self):
        b = self.replace_last_look(False, lambda f: f.write_bytes(FOREIGN)); self.assertEqual((b / "MANIFEST.json").read_bytes(), FOREIGN)

    # 5 and the reviewer's second case: the clean-up removes nothing it has not confirmed, by the same predicate.
    def in_discard(self, check, at_read, change, fail=False):
        """`change(path)` on skills/alpha/SKILL.md (or with at_read None, nothing) right before the at_read-th read of
        that file inside the clean-up, after its comparison found nothing; with fail, install fails at validated."""
        st = {"in": False, "compared": False, "reads": 0}; hit = []
        real_disc, real_diff, real_read = install.Built.discard, install.Built.differences, install.Built._read_at
        def discard(rec):
            st["in"] = True
            try: return real_disc(rec)
            finally: st["in"] = False
        def differences(rec):
            r = real_diff(rec)
            if st["in"]: st["compared"] = True
            return r
        def read_at(fd, name):
            if st["in"] and st["compared"] and name == "SKILL.md" and at_read:
                d = os.fstat(fd); rec = self.recs[-1]
                if (d.st_dev, d.st_ino) == rec.dirs.get("skills/alpha"):
                    st["reads"] += 1
                    if st["reads"] == at_read: f = rec.path / "skills/alpha/SKILL.md"; change(f); hit.append(f)
            return real_read(fd, name)
        self.patched(install.Built, "discard", discard); self.patched(install.Built, "differences", differences)
        self.patched(install.Built, "_read_at", staticmethod(read_at))
        def stop(s):
            if s == "validated":
                self.files_then = sorted(str(p.relative_to(self.stage())) for p in self.stage().rglob("*") if p.is_file())
                if fail: raise install.InstallError("an injected failure after validation")
        rc, out = self.go(check, stop)
        return rc, out, hit

    def test_5_a_failed_read_in_the_clean_up_removes_nothing_and_says_so(self):
        rec_reads = []
        real_read = install.Built._read_at
        st = {}
        def read_at(fd, name):
            if st.get("on") and name == "SKILL.md":
                d = os.fstat(fd)
                if (d.st_dev, d.st_ino) == self.recs[-1].dirs.get("skills/beta"): rec_reads.append(1); return _other(real_read, fd, name)
            return real_read(fd, name)
        self.patched(install.Built, "_read_at", staticmethod(read_at))
        def stop(s):
            if s == "validated": st["on"] = True; self.files_then = sorted(str(p.relative_to(self.stage())) for p in self.stage().rglob("*") if p.is_file())
        rc, out = self.go(True, stop)
        self.assertTrue(rec_reads)
        b = self.refused(rc, out)
        self.assertEqual(sorted(str(p.relative_to(b)) for p in b.rglob("*") if p.is_file()), self.files_then)   # nothing removed
        self.assertIn("nothing was removed", str(rc))

    def test_5_the_reviewers_case_a_mode_change_before_the_clean_ups_read_through_check(self):
        rc, out, hit = self.in_discard(True, 1, lambda f: os.chmod(f, 0o600))
        self.assertTrue(hit); b = self.refused(rc, out); self.assertEqual(stat.S_IMODE(os.lstat(b / "skills/alpha/SKILL.md").st_mode), 0o600)

    def test_5_the_reviewers_case_a_mode_change_before_the_clean_ups_read_through_install(self):
        rc, out, hit = self.in_discard(False, 1, lambda f: os.chmod(f, 0o600), fail=True)
        self.assertTrue(hit); self.assertIn("an injected failure", str(rc))
        b = self.refused(rc, out); self.assertEqual(stat.S_IMODE(os.lstat(b / "skills/alpha/SKILL.md").st_mode), 0o600)

    def test_5_controls_clean_check_clean_failure_and_a_mode_change_before_the_comparison(self):
        rc, out, _ = self.in_discard(True, None, None); self.assertEqual(rc, 0, out); self.assertEqual(list(self.root.glob(".staging-*")), [])
        rc, out, _ = self.in_discard(False, None, None, fail=True)
        self.assertIsInstance(rc, install.InstallError); self.assertNotIsInstance(rc, install.Kept); self.assertEqual(list(self.root.glob(".staging-*")), [])
        self.assertEqual(self.state(), self.before)
        rc, out = self.go(True, lambda s: s == "validated" and os.chmod(self.stage() / "skills/alpha/SKILL.md", 0o600))
        b = self.refused(rc, out); self.assertEqual(stat.S_IMODE(os.lstat(b / "skills/alpha/SKILL.md").st_mode), 0o600)
        self.assertEqual(len([p for p in b.rglob("*") if p.is_file()]), len(self.recs[-1].files))   # every file kept


def _other(real_read, fd, name):
    """What Built._read_at answers for something it does not open, in the form of the code under test."""
    r = real_read(fd, name)
    return ("other",) + (None,) * (len(r) - 1)


if __name__ == "__main__":
    unittest.main()
