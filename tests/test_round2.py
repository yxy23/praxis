"""The three defects of the first review of the plumbing, each as a class, through the real commands in a made-up HOME
(tests/madeup.py). Standard library only: python3 -m unittest test_round2

1. Ownership is exact: a builder replaces or removes a file only when its whole bytes are its own (sealed, or a
   generation it can reproduce), never because a marker is in it. Entry files (import and replace), role files, role
   commands, home doorways and Hermes pages; an edited generated file and a user's file quoting the marker are kept.
2. The knowledge connector's old path (extensions/obsidian/connector.py) still answers, through the checkout and
   through an installation's code, and its setup writes the new path.
3. A child program's failure is obeyed: a failed Hermes dry run stops px connect hermes (plan and connect) before
   anything is written, committed or installed."""
import json, re, shutil, sys, tempfile, unittest
from pathlib import Path
from madeup import World, hermes_standin, TREE

sys.path.insert(0, str(TREE / "adapters"))
from principal import principal, render  # noqa: E402

HUMAN = "\n## My rule\nAlways ask before publishing my drafts.\n"
TERMINAL = "bots:\n  - role: coordinator\n    name: Alex\n    route: frontier\n"
OLD = Path(__file__).resolve().parent / "fixtures/entry-5.0"


class Ownership(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.w = World(self.tmp.name); self.w.make_home(maps={"terminal.yaml": TERMINAL})
        self.claude, self.codex = self.w.user / ".claude/CLAUDE.md", self.w.user / ".codex/AGENTS.md"

    def tearDown(self):
        self.tmp.cleanup()

    def mode(self, m):
        p = self.w.home / "praxis.yaml"; p.write_text(re.sub(r"(?m)^entry:.*\n", "", p.read_text()) + f"entry: {m}\n")

    def run_b(self, script, *a):
        rc, out = self.w.run(sys.executable, "-I", "-B", TREE / "adapters" / script, "--home", self.w.home, "--apply", *a)
        self.assertEqual(rc, 0, out); return out

    def test_import_keeps_human_text_added_to_a_generated_entry(self):
        self.mode("replace"); self.run_b("build_user_level.py")
        for f in (self.claude, self.codex): f.write_text(f.read_text() + HUMAN)
        self.mode("import"); out = self.run_b("build_user_level.py")
        for f in (self.claude, self.codex):
            self.assertIn(HUMAN, f.read_text(), f); self.assertIn(str(f), out)   # kept, and named

    def test_import_keeps_a_user_file_that_quotes_the_marker(self):
        quote = "My notes on Praxis: its files say <!-- generated from adapters/ENTRY.user.tmpl.md by adapters/build_user_level.py -->.\n"
        for f in (self.claude, self.codex): f.parent.mkdir(parents=True, exist_ok=True); f.write_text(quote)
        self.run_b("build_user_level.py")
        for f in (self.claude, self.codex): self.assertTrue(f.read_text().startswith(quote), f)

    def test_import_takes_over_an_unchanged_generated_entry_of_this_or_the_last_release(self):
        self.mode("replace"); self.run_b("build_user_level.py"); self.mode("import"); self.run_b("build_user_level.py")
        self.assertTrue(self.claude.read_text().startswith("@~/.claude/praxis-entry.md "))          # this release's, unchanged
        P = principal(self.w.home); old = render((OLD / "ENTRY.user.tmpl.md").read_text().rstrip("\n") + "\n" + (OLD / "SATELLITE.tmpl.md").read_text(), P)
        self.claude.write_text(old); self.codex.write_text(old)                                       # 5.0's, unchanged (a satellite)
        out = self.run_b("build_user_level.py")
        self.assertTrue(self.claude.read_text().startswith("@~/.claude/praxis-entry.md "), out); self.assertEqual(self.codex.read_text().count("praxis entry end"), 1)

    def test_import_ordinary_control(self):
        self.claude.parent.mkdir(parents=True); self.claude.write_text("Mine.\n"); self.run_b("build_user_level.py")
        self.assertTrue(self.claude.read_text().startswith("Mine.\n\n@~/.claude/praxis-entry.md "))

    def test_replace_archives_an_edited_generated_entry_before_replacing_it(self):
        self.mode("replace"); self.run_b("build_user_level.py"); self.claude.write_text(self.claude.read_text() + HUMAN)
        p = self.w.home / "praxis.yaml"; p.write_text(p.read_text().replace("name: Robin\n", "name: Sam\n")); self.run_b("build_user_level.py")
        self.assertIn("Sam's Praxis home", self.claude.read_text())
        self.assertTrue(any(HUMAN in a.read_text() for a in self.w.user.glob(".claude/praxis4-archive-*/CLAUDE.md*")), "the edited text is archived")

    def test_praxis_own_entry_file_edited_by_hand_is_kept(self):
        self.run_b("build_user_level.py"); own = self.w.user / ".claude/praxis-entry.md"; own.write_text(own.read_text() + HUMAN)
        p = self.w.home / "praxis.yaml"; p.write_text(p.read_text().replace("name: Robin\n", "name: Sam\n"))
        out = self.run_b("build_user_level.py"); self.assertIn(HUMAN, own.read_text()); self.assertIn(str(own), out)

    def test_role_files_commands_and_home_doorways_edited_by_hand_are_kept(self):
        self.run_b("build_user_level.py"); self.run_b("build_launchers.py"); self.run_b("build_entry.py")
        edited = [self.w.user / ".claude/agents/coordinator.md", self.w.home / "bin/alex", self.w.home / ".claude/agents/coordinator.md"]
        for f in edited: self.assertTrue(f.is_file(), f); f.write_text(f.read_text() + "\n# my own line\n")
        r = self.w.home / "roles/coordinator/ROLE.md"; r.write_text(r.read_text().replace("Keeps the work moving", "Moves the work on"))
        t = self.w.home / "bots/terminal.yaml"; t.write_text(t.read_text().replace("route: frontier", "route: standard\n    provider: openai"))
        out = self.run_b("build_user_level.py") + self.run_b("build_launchers.py") + self.run_b("build_entry.py")
        for f in edited: self.assertIn("# my own line", f.read_text(), f)

    def test_generated_files_unedited_are_still_kept_in_step(self):
        self.run_b("build_user_level.py"); self.run_b("build_launchers.py"); self.run_b("build_entry.py")
        r = self.w.home / "roles/coordinator/ROLE.md"; r.write_text(r.read_text().replace("Keeps the work moving", "Moves the work on"))
        t = self.w.home / "bots/terminal.yaml"; t.write_text(t.read_text().replace("route: frontier", "route: standard\n    provider: openai"))
        self.run_b("build_user_level.py"); self.run_b("build_launchers.py"); self.run_b("build_entry.py")
        self.assertIn("Moves the work on", (self.w.user / ".claude/agents/coordinator.md").read_text())
        self.assertIn("provider openai", (self.w.home / "bin/alex").read_text())
        self.assertIn("Moves the work on", (self.w.home / ".claude/agents/coordinator.md").read_text())

    def test_a_hermes_page_edited_by_hand_is_kept(self):
        hermes_standin(self.w); (self.w.home / "bots/hermes.yaml").write_text("extension: hermes\nbots:\n  - role: coordinator\n    name: Alex\n")
        build = lambda: self.w.run(sys.executable, "-I", "-B", TREE / "extensions/hermes/build.py", "--home", self.w.home, "--apply")
        self.assertEqual(build()[0], 0); soul = self.w.base / "hermes/profiles/alex/SOUL.md"; soul.write_text(soul.read_text() + HUMAN)
        p = self.w.home / "praxis.yaml"; p.write_text(p.read_text().replace("name: Robin\n", "name: Sam\n"))
        rc, out = build(); self.assertIn(HUMAN, soul.read_text(), out)


class OldConnectorPath(unittest.TestCase):
    def test_the_old_path_answers_through_the_checkout_and_through_an_installation(self):
        tmp = tempfile.TemporaryDirectory(); w = World(tmp.name); h = w.installed_home(maps={"terminal.yaml": TERMINAL})
        notes = w.user / "Notes"; notes.mkdir(); (notes / "Tide.md").write_text("# Tide\n\nSee [[Erosion]].\n"); (notes / "Erosion.md").write_text("# Erosion\n")
        old = w.tree / "extensions/obsidian/connector.py"
        rc, out = w.run(sys.executable, "-I", "-B", old, "setup", "--vault", notes, PRAXIS_HOME=str(h)); self.assertEqual(rc, 0, out)
        self.assertIn("core/tools/knowledge/connector.py", (h / "tools.yaml").read_text())          # the mapping written is the new path
        w.git(h, "add", "-A"); w.git(h, "commit", "-qm", "notes"); self.assertEqual(w.px("install", "--by", "tester")[0], 0)
        current = w.user / ".local/share/praxis/install/current/code/extensions/obsidian/connector.py"
        core = w.user / ".local/share/praxis/install/current/code/core/tools/knowledge/connector.py"
        answers = []
        for path in (old, current, core):
            rc, out = w.run(sys.executable, "-I", "-B", path, "find", "Tide", "--json", PRAXIS_HOME=str(h)); self.assertEqual(rc, 0, (path, out))
            answers.append(json.loads(out))
        self.assertEqual(answers[0], answers[2]); self.assertEqual(answers[1], answers[2])
        tmp.cleanup()


class FailedChild(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.w = World(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_failed_hermes_dry_run_stops_plan_and_connect_before_anything_is_written(self):
        self.w.installed_home(maps={"terminal.yaml": TERMINAL})
        self.w.standin("hermes", 'echo "fixture: profile list unavailable" >&2\nexit 7\n')
        before, inst = self.w.head(), self.w.current()[0]
        rc, out = self.w.px("connect", "hermes", "--roles", "coordinator", "--plan")
        self.assertNotEqual(rc, 0, out); self.assertIn("profile list unavailable", out)
        rc, out = self.w.px("connect", "hermes", "--roles", "coordinator", "--by", "tester")
        self.assertNotEqual(rc, 0, out); self.assertIn("profile list unavailable", out)
        self.assertEqual((self.w.head(), self.w.current()[0]), (before, inst)); self.assertFalse((self.w.home / "bots/hermes.yaml").exists())
        rc, out = self.w.run(sys.executable, "-I", "-B", self.w.tree / "extensions/hermes/connect.py", "apply", "--home", self.w.home, "--roles", "coordinator")
        self.assertNotEqual(rc, 0, out); self.assertFalse((self.w.home / "bots/hermes.yaml").exists())

    def test_control_a_working_hermes_connects(self):
        hermes_standin(self.w); self.w.installed_home(maps={"terminal.yaml": TERMINAL}); before = self.w.head()
        rc, out = self.w.px("connect", "hermes", "--roles", "coordinator", "--plan"); self.assertEqual(rc, 0, out)
        rc, out = self.w.px("connect", "hermes", "--roles", "coordinator", "--by", "tester"); self.assertEqual(rc, 0, out)
        self.assertNotEqual(self.w.head(), before); self.assertTrue((self.w.home / "bots/hermes.yaml").is_file())

    def test_a_failed_git_step_stops_connect_and_says_so(self):
        self.w.installed_home(maps={"terminal.yaml": TERMINAL}); before, inst = self.w.head(), self.w.current()[0]
        self.w.standin("git", 'case "$*" in *commit*) echo "fixture: commit refused" >&2; exit 5 ;; esac\nexec /usr/bin/git "$@"\n')
        rc, out = self.w.px("connect", "obsidian", "--by", "tester")
        self.assertNotEqual(rc, 0, out); self.assertIn("commit refused", out); self.assertEqual(self.w.current()[0], inst)


if __name__ == "__main__":
    unittest.main()
