"""px setup (adapters/setup.py): Track 1's twelve acceptance cases and the bare walk (tests/BARE-TEST.md, step 0), each
in a made-up HOME with stand-in programs (tests/madeup.py) and an installable copy of this tree, which carries the
template home (core/template-home). Standard library only: python3 -m unittest test_setup"""
import json, os, re, shutil, sys, tempfile, unittest
from pathlib import Path
from madeup import World, hermes_standin, TREE

ANSWERS = ["--name", "Robin", "--full-name", "Robin Example", "--pronouns", "they", "--machine", "desk", "--briefings", "~/Briefs"]
TRACE = re.compile(r"(?i)\b(?:hermes|orca|obsidian)\b")
FIXTURE = Path(__file__).resolve().parents[1] / "core/template-home"


class Setup(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.w = World(self.tmp.name); src = self.w.source()
        hermes_standin(self.w); self.state = self.w.base / "orca.json"
        self.state.write_text(json.dumps({"version": "1.4.273", "ready": True, "capabilities": ["bots.v1"], "bots": [], "chats": {}, "automations": []}))
        self.w.python_standin("orca", (Path(__file__).resolve().parent / "fake_orca.py").read_text(), {"FAKE_ORCA": str(self.state)})
        self.w.standin("obsidian")
        self.notes = self.w.user / "Notes"; self.notes.mkdir(); (self.notes / "Tide.md").write_text("# Tide\n\nSee [[Erosion]].\n"); (self.notes / "Erosion.md").write_text("# Erosion\n")

    def tearDown(self):
        self.tmp.cleanup()

    def setup_px(self, *extra, input=None):
        return self.w.px("setup", *extra, input=input)

    def ok(self, r):
        self.assertEqual(r[0], 0, r[1]); return r[1]

    def commits(self): return int(self.w.git(self.w.home, "rev-list", "--count", "HEAD").stdout.strip() or 0)
    def installs(self): return sorted(os.listdir(self.w.user / ".local/share/praxis/install/installs"))

    def clean_status(self):
        out = self.ok(self.w.px("status"))
        for want in ("home: HEAD is the installed commit", "home procedure served from the installation: unchanged since the installed commit",
                     "home procedure still read live (", "every doorway as installed"):
            self.assertIn(want, out)
        self.assertNotIn("DIFFERS", out); self.assertNotRegex(out, r"still read live \([^)]*\): \d+ changed")
        return out

    def no_trace(self, before):
        """No file or link setup wrote names any of the three, by path or in its text; the installed code tree (which
        holds every extension's code), the workflow engine's own route names in engine.json and the manual px sync puts in
        {state}/manual (it describes every connection one may choose, as the installed code holds them) are not the home's."""
        after = self.w.listing(); bad = []
        for rel in World.written(before, after):
            if rel.startswith((".local/share/praxis/install", "praxis-source", "Praxis/state/manual/")) or rel == "Praxis/engine.json" or rel not in after: continue
            kind, val, _ = after[rel]; p = self.w.user / rel; own = lambda s: s.replace(str(self.w.base), "~")   # the made-up HOME's own path is not a trace
            if TRACE.search(rel) or (kind == "link" and TRACE.search(own(val))) or (kind == "file" and TRACE.search(own(p.read_text(errors="replace")))): bad.append(rel)
        self.assertEqual(bad, [])

    # 1
    def test_01_none_of_the_three(self):
        before = self.w.listing()
        out = self.ok(self.setup_px("--yes", *ANSWERS, "--notes", str(self.notes)))
        self.assertIn("Praxis is installed and complete. Nothing below is required.", out)
        self.assertTrue((self.w.user / ".local/bin/alex").is_symlink())
        self.assertFalse((self.w.home / "bots/hermes.yaml").exists()); self.assertFalse((self.w.home / "bots/orca.yaml").exists())
        self.assertTrue((self.w.home / "state/primary").is_file())
        self.assertEqual([c for c in self.w.calls() if c.split()[0] in ("hermes", "orca", "obsidian", "claude", "codex")], [])
        written = World.written(before, self.w.listing())
        self.assertEqual([p for p in written if p.split("/")[0] not in ("Praxis", ".claude", ".agents", ".codex", ".local")], [])
        self.no_trace(before); self.clean_status()
        rc, o = self.w.run(sys.executable, "-I", "-B", self.w.tree / "core/tools/knowledge/connector.py", "links", "Tide", "--json", PRAXIS_HOME=str(self.w.home))
        self.assertEqual(rc, 0, o); self.assertEqual([x["path"] for x in json.loads(o)["outgoing"]], ["Erosion.md"])
        self.assertIn("connections: hermes off | orca off | obsidian off", self.w.px("status")[1])

    # 2
    def test_02_obsidian_alone(self):
        self.ok(self.setup_px("--yes", *ANSWERS, "--notes", str(self.notes), "--obsidian"))
        t = (self.w.home / "tools.yaml").read_text(); self.assertIn("  knowledge.app:", t)
        knowledge = [l for l in (self.w.home / "praxis.yaml").read_text().splitlines() if l.startswith("  knowledge:")]
        self.assertEqual(len(knowledge), 1)
        self.ok(self.w.px("disconnect", "obsidian", "--by", "Robin"))
        self.assertEqual([l for l in (self.w.home / "praxis.yaml").read_text().splitlines() if l.startswith("  knowledge:")], knowledge)
        self.assertNotIn("knowledge.app", (self.w.home / "tools.yaml").read_text()); self.clean_status()

    # 3
    def test_03_hermes_alone_and_on_a_satellite(self):
        out = self.ok(self.setup_px("--yes", *ANSWERS, "--hermes", "coordinator"))
        self.assertTrue((self.w.home / "bots/hermes.yaml").is_file())
        calls = [c.split(" ", 1)[1] for c in self.w.calls("hermes")]
        for want in ("profile list", "profile create alex", "profile show alex"): self.assertTrue(any(c.startswith(want) for c in calls), (want, calls))
        self.assertIn("Hermes builder, dry run", out); self.clean_status()

    def test_03b_hermes_refused_on_a_satellite_and_the_core_still_succeeds(self):
        shutil.copytree(FIXTURE, self.w.home)   # a home brought from elsewhere: no state/primary
        out = self.ok(self.setup_px("--yes", *ANSWERS, "--hermes", "coordinator"))
        self.assertIn("only on the primary machine, and this is not it", out); self.assertFalse((self.w.home / "bots/hermes.yaml").exists())
        self.assertEqual(self.w.calls("hermes"), [])

    # 4
    def test_04_orca_alone(self):
        out = self.ok(self.setup_px("--yes", *ANSWERS, "--orca", "coordinator"))
        self.assertTrue((self.w.home / "bots/orca.yaml").is_file()); self.assertIn("Orca bots:", out)
        self.assertIn("- Create: Alex (coordinator)", (self.w.home / "state/orca/pending.md").read_text())
        self.assertIn("provider anthropic", (self.w.home / "bin/alex").read_text()); self.assertTrue((self.w.home / "bots/terminal.yaml").is_file())

    # 5
    def test_05_all_three_one_commit_one_install(self):
        self.ok(self.setup_px("--yes", *ANSWERS, "--notes", str(self.notes), "--obsidian", "--hermes", "coordinator", "--orca", "coordinator"))
        self.assertEqual(self.commits(), 2); self.assertEqual(len(self.installs()), 2)
        last = self.w.git(self.w.home, "show", "--name-only", "--format=%s", "HEAD").stdout.split()
        self.assertEqual(sorted(last[last.index("orca") + 1:] if "orca" in last else last), ["bots/hermes.yaml", "bots/orca.yaml", "tools.yaml"])
        self.assertIn("connections: hermes on (1 bot) | orca on (1 bot) | obsidian on", self.w.px("status")[1])

    # 6
    def test_06_added_later(self):
        self.ok(self.setup_px("--yes", *ANSWERS)); first = self.w.current()[0]; n = self.commits()
        self.ok(self.w.px("connect", "orca", "--roles", "coordinator", "--by", "Robin"))
        self.assertEqual(self.commits(), n + 1); self.assertEqual(len(self.installs()), 2)
        self.assertEqual(Path(os.readlink(self.w.user / ".local/share/praxis/install/previous")).name, first)   # previous: the case-1 installation

    # 7
    def test_07_added_while_another_home_change_waits(self):
        self.ok(self.setup_px("--yes", *ANSWERS)); e = self.w.home / "context/ENTRY.md"; e.write_text(e.read_text() + "\nMine.\n")
        self.w.git(self.w.home, "commit", "-qam", "mine"); n = self.commits()
        rc, out = self.w.px("connect", "obsidian", "--by", "Robin"); self.assertNotEqual(rc, 0); self.assertIn("context/ENTRY.md", out)
        self.assertEqual(self.commits(), n); self.assertNotIn("knowledge.app", (self.w.home / "tools.yaml").read_text())

    # 8
    def test_08_removed(self):
        self.ok(self.setup_px("--yes", *ANSWERS, "--hermes", "coordinator", "--orca", "coordinator")); k = len(self.w.calls("hermes"))
        self.ok(self.w.px("disconnect", "hermes", "--by", "Robin"))
        self.assertFalse((self.w.home / "bots/hermes.yaml").exists()); self.assertFalse([c for c in self.w.calls("hermes")[k:] if "delete" in c])
        (self.w.home / "bots/terminal.yaml").unlink(); self.w.git(self.w.home, "commit", "-qam", "no terminal map"); self.ok(self.w.px("install", "--by", "Robin"))
        self.ok(self.w.px("disconnect", "orca", "--by", "Robin"))
        self.assertIn("role: coordinator", (self.w.home / "bots/terminal.yaml").read_text()); self.assertTrue((self.w.home / "bin/alex").is_file())

    # 9
    def test_09_rerun_with_nothing_changed(self):
        self.ok(self.setup_px("--yes", *ANSWERS, "--notes", str(self.notes))); n, cur = self.commits(), self.w.current()
        out = self.ok(self.setup_px("--yes"))
        self.assertEqual((self.commits(), self.w.current()), (n, cur)); self.assertIn("nothing more to install", out)
        self.assertNotIn("committed:", out)

    # 10
    def test_10_scripted_missing_answer_and_plan(self):
        before = self.w.listing()
        rc, out = self.setup_px("--yes", "--name", "Robin"); self.assertEqual(rc, 2, out); self.assertIn("--full-name", out)
        self.assertEqual(self.w.listing(), before)
        rc, out = self.setup_px("--plan", *ANSWERS); self.assertEqual(rc, 0, out); self.assertEqual(self.w.listing(), before)

    # 11
    def test_11_existing_entry_files(self):
        c = self.w.user / ".claude/CLAUDE.md"; c.parent.mkdir(); c.write_text("My own rules.\n")
        self.ok(self.setup_px("--yes", *ANSWERS))
        t = c.read_text(); self.assertTrue(t.startswith("My own rules.\n")); self.assertEqual(t.count("praxis entry"), 1)

    def test_11b_a_linked_entry_file_is_written_through_only_with_replace_and_named_first(self):
        real = self.w.user / "dotfiles/CLAUDE.md"; real.parent.mkdir(); real.write_text("Linked.\n")
        c = self.w.user / ".claude/CLAUDE.md"; c.parent.mkdir(); c.symlink_to(real)
        out = self.ok(self.setup_px("--yes", *ANSWERS)); self.assertEqual(real.read_text(), "Linked.\n")
        self.assertIn("~/.claude/CLAUDE.md: a link", out.split("Phase 1")[0])
        tmp = tempfile.TemporaryDirectory(); w2 = World(tmp.name)   # the same with entry: replace, on a fresh machine
        src = w2.source()
        r2 = w2.user / "dotfiles/CLAUDE.md"; r2.parent.mkdir(); r2.write_text("Linked.\n"); (w2.user / ".claude").mkdir(); (w2.user / ".claude/CLAUDE.md").symlink_to(r2)
        out = w2.px("setup", "--yes", *ANSWERS, "--entry", "replace"); self.assertEqual(out[0], 0, out[1])
        self.assertIn("Robin's Praxis home", r2.read_text()); self.assertTrue((w2.user / ".claude/CLAUDE.md").is_symlink()); tmp.cleanup()

    # 12
    def test_12_a_50_home_upgraded(self):
        h = self.w.home; shutil.copytree(FIXTURE, h)
        (h / "bots/orca.yaml").write_text("extension: orca\nbots:\n  - role: coordinator\n    name: Alex\n    route: frontier\n    provider: anthropic\n    channels: [terminal]\n")
        (h / "bots/hermes.yaml").write_text("extension: hermes\nbots: []\n"); (h / "bots/terminal.yaml").unlink(); (h / "state/primary").write_text("primary\n")
        out = self.ok(self.setup_px("--yes", *ANSWERS))
        self.assertIn("connections: hermes off | orca off | obsidian off", self.w.px("status")[1])
        self.assertIn("provider anthropic", (h / "bin/alex").read_text()); self.assertEqual(self.w.calls("hermes"), [])

    def test_13_interactive_each_extension_defaults_to_no(self):
        """The questions in order: go ahead, the five core answers (briefs: Enter takes the default), the notes folder
        (Enter skips), linking px (Enter: yes), then Obsidian, Hermes and Orca (Enter: no)."""
        out = self.ok(self.setup_px(input="y\nRobin\nRobin Example\nthey\ndesk\n\n\n\n\n\n\n"))
        self.assertIn("name: Robin", (self.w.home / "praxis.yaml").read_text()); self.assertIn("~/Praxis-briefs", (self.w.home / "praxis.yaml").read_text())
        self.assertTrue((self.w.user / ".local/bin/px").is_symlink()); self.assertIn("no extension connected", out)
        self.assertIn("connections: hermes off | orca off | obsidian off", self.w.px("status")[1])
        rc, out = self.setup_px(input="n\n"); self.assertEqual(rc, 0, out); self.assertIn("nothing was written", out)

    # own bytes only: on every path where setup commits or installs, it takes only what it or the extension it just ran
    # wrote; any other uncommitted change stays uncommitted, byte for byte, and out of the installation
    PRIVATE = "\n  private_tool:\n    implementation: private-unapproved-command\n    effect: read\n    status: parked\n"

    def hand_edit(self, rel, extra):
        p = self.w.home / rel; p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text((p.read_text() if p.exists() else "") + extra); return p, p.read_bytes()

    def kept_uncommitted(self, p, data):
        """p still holds the hand's bytes, still uncommitted, in neither HEAD nor the current installation's home commit."""
        rel = p.relative_to(self.w.home).as_posix(); self.assertEqual(p.read_bytes(), data, rel)
        self.assertNotEqual(self.w.git(self.w.home, "status", "--porcelain", "--", rel).stdout.strip(), "", f"{rel} was committed")
        for c in (self.w.head(), self.w.current()[1]):
            if c: self.assertNotEqual(self.w.git(self.w.home, "show", f"{c}:{rel}").stdout.encode(), data, f"{rel} in {c[:12]}")

    def test_own_01_clean_rerun_with_an_extension_control(self):
        self.ok(self.setup_px("--yes", *ANSWERS, "--notes", str(self.notes))); n = self.commits()
        out = self.ok(self.setup_px("--yes", "--obsidian")); self.assertIn("committed: px setup: connect obsidian", out)
        self.assertEqual(self.commits(), n + 1); self.assertIn("knowledge.app", self.w.git(self.w.home, "show", "HEAD:tools.yaml").stdout)
        self.assertEqual(self.w.current()[1], self.w.head()); self.assertEqual(self.w.git(self.w.home, "status", "--porcelain").stdout, "")

    def test_own_02_rerun_with_an_extension_keeps_an_uncommitted_edit_of_its_file(self):
        self.ok(self.setup_px("--yes", *ANSWERS, "--notes", str(self.notes))); head, cur = self.w.head(), self.w.current()
        p, data = self.hand_edit("tools.yaml", self.PRIVATE)
        out = self.ok(self.setup_px("--yes", "--obsidian"))
        self.assertIn("tools.yaml", out); self.assertIn("not committed", out); self.assertIn("obsidian: not connected", out)
        self.assertEqual((self.w.head(), self.w.current()), (head, cur)); self.kept_uncommitted(p, data)

    def test_own_03_each_extension_keeps_an_unrelated_edit(self):
        self.ok(self.setup_px("--yes", *ANSWERS, "--notes", str(self.notes)))
        p, data = self.hand_edit("context/rules.md", "\nA rule of my own, not yet committed.\n")
        for flags, want in ((["--obsidian"], "tools.yaml"), (["--hermes", "coordinator"], "bots/hermes.yaml"), (["--orca", "coordinator"], "bots/orca.yaml")):
            n = self.commits(); out = self.ok(self.setup_px("--yes", *flags))
            self.assertEqual(self.commits(), n + 1, out)
            self.assertEqual(self.w.git(self.w.home, "show", "--name-only", "--format=", "HEAD").stdout.split(), [want])
            self.assertEqual(self.w.current()[1], self.w.head()); self.kept_uncommitted(p, data)

    def test_own_04_an_extension_file_made_by_hand_and_not_committed_is_left(self):
        self.ok(self.setup_px("--yes", *ANSWERS)); head, cur = self.w.head(), self.w.current()
        for flags, rel, text in ((["--orca", "coordinator"], "bots/orca.yaml", "extension: orca\nbots:\n"),
                                 (["--hermes", "coordinator"], "bots/hermes.yaml", "extension: hermes\nbots: []\n")):
            p, data = self.hand_edit(rel, text)
            out = self.ok(self.setup_px("--yes", *flags)); self.assertIn(rel, out); self.assertIn("not connected", out)
            self.assertEqual((self.w.head(), self.w.current()), (head, cur)); self.kept_uncommitted(p, data)

    def test_own_05_a_core_rerun_never_takes_a_hand_edit_of_praxis_yaml(self):
        self.ok(self.setup_px("--yes", *ANSWERS)); y = self.w.home / "praxis.yaml"
        y.write_text(y.read_text().replace("machine: desk", "machine: <the name of this computer>")); self.w.git(self.w.home, "commit", "-qam", "unfilled")
        self.ok(self.w.px("install", "--by", "Robin")); head, cur = self.w.head(), self.w.current()
        p, data = self.hand_edit("praxis.yaml", "# a line of my own\n")
        rc, out = self.setup_px("--yes", "--machine", "desk2"); self.assertNotEqual(rc, 0, out); self.assertIn("praxis.yaml", out)
        self.assertEqual((self.w.head(), self.w.current()), (head, cur)); self.kept_uncommitted(p, data)

    def test_own_06_a_notes_rerun_never_takes_a_hand_edit_of_tools_yaml(self):
        self.ok(self.setup_px("--yes", *ANSWERS)); head, cur = self.w.head(), self.w.current(); y = (self.w.home / "praxis.yaml").read_bytes()
        p, data = self.hand_edit("tools.yaml", self.PRIVATE)
        rc, out = self.setup_px("--yes", "--notes", str(self.notes)); self.assertNotEqual(rc, 0, out); self.assertIn("tools.yaml", out)
        self.assertEqual((self.w.head(), self.w.current()), (head, cur)); self.kept_uncommitted(p, data)
        self.assertEqual((self.w.home / "praxis.yaml").read_bytes(), y)

    def test_own_07_a_rerun_after_a_stop_before_the_first_commit_takes_only_setups_files(self):
        rc, out = self.setup_px("--yes", *ANSWERS, "--notes", str(self.notes / "Tide.md")); self.assertNotEqual(rc, 0, out)
        self.assertFalse((self.w.home / ".git").exists(), out)   # stopped before the first commit
        r = self.w.home / "context/rules.md"; mine = r.read_bytes(); p, data = self.hand_edit("context/rules.md", "\nMine, not setup's.\n")
        rc, out = self.setup_px("--yes", *ANSWERS); self.assertNotEqual(rc, 0, out); self.assertIn("context/rules.md", out)
        self.assertEqual(p.read_bytes(), data); self.assertNotEqual(self.w.git(self.w.home, "rev-parse", "--verify", "-q", "HEAD").returncode, 0)
        self.assertIsNone(self.w.current()[0])
        r.write_bytes(mine); out = self.ok(self.setup_px("--yes", *ANSWERS))   # the control: the same run with only setup's files
        self.assertEqual(self.w.git(self.w.home, "status", "--porcelain").stdout, ""); self.assertEqual(self.w.current()[1], self.w.head())

    def test_own_08_a_candidate_left_by_a_stopped_write_is_left_and_never_committed(self):
        """A stop inside a write leaves plainfile's candidate (.<name>.praxis-new-<pid>-<random>). One holding bytes setup
        recorded for that file is setup's own: left where it is, named, never committed. Any other is someone else's."""
        rc, out = self.setup_px("--yes", *ANSWERS, "--notes", str(self.notes / "Tide.md")); self.assertNotEqual(rc, 0, out)
        own = self.w.home / ".praxis.yaml.praxis-new-4242-0badc0de"; own.write_bytes((self.w.home / "praxis.yaml").read_bytes())
        other = self.w.home / "context/.rules.md.praxis-new-4343-feedbeef"; other.write_text("not setup's\n")
        rc, out = self.setup_px("--yes", *ANSWERS); self.assertNotEqual(rc, 0, out); self.assertIn("context/.rules.md.praxis-new-4343-feedbeef", out)
        self.assertNotEqual(self.w.git(self.w.home, "rev-parse", "--verify", "-q", "HEAD").returncode, 0)
        other.unlink(); data = own.read_bytes()
        out = self.ok(self.setup_px("--yes", *ANSWERS)); self.assertIn(".praxis.yaml.praxis-new-4242-0badc0de", out)
        self.assertEqual(own.read_bytes(), data)
        self.assertNotIn(own.name, self.w.git(self.w.home, "ls-files").stdout.split())
        self.assertEqual(self.w.current()[1], self.w.head())

    # the bare walk (tests/BARE-TEST.md): step 0, then steps 1 and 5
    def test_bare_walk(self):
        before = self.w.listing()
        self.ok(self.setup_px("--yes", *ANSWERS))
        self.ok(self.w.px("check"))
        written = World.written(before, self.w.listing())
        self.assertEqual([p for p in written if p.split("/")[0] not in ("Praxis", ".claude", ".agents", ".codex", ".local")], [])


if __name__ == "__main__":
    unittest.main()
