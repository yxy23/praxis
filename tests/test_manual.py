"""The manual (core/tools/manual.py): built from written chapters and from the tree; refused when it cannot be built
whole or, on an export, when the built files are not what the export builds; built into every installation, never a
reason to refuse one; placed by px sync and named by px status. Standard library only: python3 -m unittest test_manual"""
import html.parser, io, json, os, re, shutil, subprocess, sys, tempfile, unittest
from contextlib import redirect_stdout
from pathlib import Path

TREE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TREE / "core/tools")); sys.path.insert(0, str(TREE / "tests"))
import manual  # noqa: E402
from test_install import Fixture, SKILL, git  # noqa: E402
import install  # noqa: E402

CLI = '''"""praxis: a made-up px.

  praxis alpha                    does the first thing
"""
def main(a):
    return {"alpha": lambda: 0}.get(a[0])()
'''


def skill(name, desc="Use when testing the manual.", purpose="Test the manual."):
    return SKILL.replace("description: Use when testing.", f"description: {desc}").replace("Test.\n", purpose + "\n", 1).format(name=name)


def small_tree(root):
    """A made-up general code: px with one command, one skill, an outline of two chapters."""
    (root / "adapters").mkdir(parents=True); (root / "adapters/praxis_cli.py").write_text(CLI)
    (root / "core/skills/one").mkdir(parents=True); (root / "core/skills/one/SKILL.md").write_text(skill("one"))
    (root / "guide/manual/chapters").mkdir(parents=True)
    (root / "guide/manual/outline.txt").write_text("01-start: Start\n02-end: End\n")
    for f in ("01-start", "02-end"):
        (root / f"guide/manual/chapters/{f}.md").write_text(f"# {f}\n\nNot written yet.\n")
    return root


def release_check(tree, *extra):
    terms = Path(tree).parent / "terms.txt"; terms.write_text("Jane Roe\n")
    r = subprocess.run([sys.executable, "-I", "-B", str(TREE / "core/tools/check_release.py"), str(tree), "--terms", str(terms), "--json", *extra],
                       capture_output=True, text=True)
    return r.returncode, json.loads(r.stdout)


class Whole(html.parser.HTMLParser):
    """Every element closed in order (void elements aside)."""
    VOID = {"meta", "br", "hr", "img", "link", "input"}

    def __init__(self):
        super().__init__(); self.stack, self.bad, self.ids, self.refs = [], [], set(), []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a: self.ids.add(a["id"])
        for k in ("href", "src"):
            if k in a: self.refs.append(a[k])
        if tag not in self.VOID: self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack.pop() != tag: self.bad.append(tag)


class Check(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.tree = small_tree(Path(self.tmp.name) / "tree")

    def tearDown(self):
        self.tmp.cleanup()

    def build_into_tree(self):
        for f, data in manual.build(manual.Disk(self.tree)).items(): (self.tree / "guide/manual" / f).write_bytes(data)

    def test_new_skill_and_stale_manual_refused_rebuild_fixes(self):
        self.build_into_tree()                                              # as the release procedure builds the export
        self.assertEqual(manual.check(manual.Disk(self.tree), compare=True), [])
        (self.tree / "core/skills/two").mkdir(); (self.tree / "core/skills/two/SKILL.md").write_text(skill("two"))
        probs = manual.check(manual.Disk(self.tree), compare=True)
        self.assertTrue(any("MANUAL.md differs" in p for p in probs), probs)
        rc, out = release_check(self.tree, "--strict")
        self.assertEqual(rc, 1); self.assertTrue(any(f["kind"] == "manual" and "differs" in f["text"] for f in out["failures"]), out["failures"])
        self.build_into_tree()                                              # the rebuild fixes it
        self.assertEqual(manual.check(manual.Disk(self.tree), compare=True), [])
        self.assertIn('<a id="skill-two"></a>', (self.tree / "guide/manual/MANUAL.md").read_text())
        rc, out = release_check(self.tree, "--strict"); self.assertEqual([f for f in out["failures"] if f["kind"] == "manual"], [])

    def test_export_without_built_files_refused(self):
        rc, out = release_check(self.tree, "--strict")
        self.assertTrue(any("is not built" in f["text"] for f in out["failures"]), out["failures"])
        rc, out = release_check(self.tree)                                  # the everyday check: only that it builds whole
        self.assertEqual(out["manual_problems"], [])

    def test_skill_without_entry_text_refused(self):
        (self.tree / "core/skills/two").mkdir()
        (self.tree / "core/skills/two/SKILL.md").write_text(skill("two", desc="", purpose="").replace("## Purpose\n\n\n", "## Purpose\n\n"))
        probs = manual.check(manual.Disk(self.tree))
        self.assertTrue(any("skill two has no description" in p for p in probs), probs)

    def test_strict_export_of_the_general_code_without_outline_refused(self):
        (self.tree / "guide/manual/outline.txt").unlink()
        rc, out = release_check(self.tree); self.assertNotIn("manual_problems", out)        # everyday: no outline, no manual check
        rc, out = release_check(self.tree, "--strict")
        self.assertTrue(any(f["kind"] == "manual" and "no outline" in f["text"] for f in out["failures"]), out["failures"])

    def test_missing_chapter_refused(self):
        (self.tree / "guide/manual/chapters/02-end.md").unlink()
        self.assertEqual(manual.check(manual.Disk(self.tree)), ["a chapter the outline names is missing or empty: guide/manual/chapters/02-end.md"])
        rc, out = release_check(self.tree); self.assertEqual(rc, 1)

    def test_link_that_lands_nowhere_refused(self):
        (self.tree / "guide/manual/chapters/01-start.md").write_text("# Start\n\nSee [the skills](#ref-skills) and [one](#skill-one), and [this](#nowhere).\n")
        self.assertEqual(manual.check(manual.Disk(self.tree)), ["a link to #nowhere lands nowhere in the manual"])

    def test_command_without_help_refused(self):
        (self.tree / "adapters/praxis_cli.py").write_text(CLI.replace('{"alpha": lambda: 0}', '{"alpha": lambda: 0, "beta": lambda: 1}'))
        self.assertEqual(manual.check(manual.Disk(self.tree)), ["command beta: px answers it and no command's help has a line `px beta ...` for it"])

    def test_same_files_same_bytes(self):
        a = manual.build(manual.Disk(self.tree)); b = manual.build(manual.Disk(self.tree)); self.assertEqual(a, b)

    def test_chapter_naming_a_command_px_does_not_answer_refused(self):
        (self.tree / "guide/manual/chapters/01-start.md").write_text(
            "# Start\n\nRun `px alpha` and then `px gamma --now`; the px launcher is prose.\n\n```\npx delta\n$ px alpha\n```\n")
        self.assertEqual(manual.check(manual.Disk(self.tree)), [
            "chapter 01-start names `px delta`: px has no command delta at this head",
            "chapter 01-start names `px gamma`: px has no command gamma at this head"])

    def test_chapter_naming_a_verb_the_command_does_not_have_refused(self):
        (self.tree / "adapters/praxis_cli.py").write_text(CLI.replace("praxis alpha                    does", "praxis alpha one|two            does"))
        (self.tree / "guide/manual/chapters/01-start.md").write_text("# Start\n\n`px alpha one`, `px alpha two FILE`, `px alpha three`, `px alpha --help`.\n")
        self.assertEqual(manual.check(manual.Disk(self.tree)), [
            "chapter 01-start names `px alpha three`: no help line of px alpha names the verb three at this head"])

    def test_a_home_name_keeps_the_public_anchor(self):
        """A skill the home calls by its own name (skill_names) keeps its public anchor, so a chapter's link to it lands."""
        door = skill("my-notes").replace("---\n\n", "---\n\nIn this home the public `one` skill is called `my-notes`, and so on.\n\n", 1)
        home = manual.Mapped({"manual/chapters/02-end.md": b"# End\n\nSee [one](#skill-one) and [mine](#skill-my-notes).\n"})
        built = manual.build(manual.Disk(self.tree), home, manual.Mapped({"my-notes/SKILL.md": door.encode()}))
        self.assertEqual(manual.dangling(built["manual.html"]), [])
        self.assertIn("the public skill `one`", built["MANUAL.md"].decode())
        plain = manual.build(manual.Disk(self.tree), home, manual.Mapped({"my-notes/SKILL.md": skill("my-notes").encode()}))
        self.assertEqual(manual.dangling(plain["manual.html"]), ["skill-one"])
        named = manual.Mapped({**home.files, "praxis.yaml": b"skill_names:\n  my-notes: one\n"})   # the name in praxis.yaml alone
        self.assertEqual(manual.dangling(manual.build(manual.Disk(self.tree), named, manual.Mapped({"my-notes/SKILL.md": skill("my-notes").encode()}))["manual.html"]), [])


    # ---- rule 1: what the manual cannot read is a failure with its reason, never an absence
    def refused_with(self, tree, *words):
        """build raises, check says it, px manual build ends 1 with it: each naming the words."""
        with self.assertRaises(manual.ManualError) as e: manual.build(manual.Disk(tree))
        for w in words: self.assertIn(w, str(e.exception))
        probs = manual.check(manual.Disk(tree)); self.assertTrue(any(all(w in p for w in words) for p in probs), probs)
        out = io.StringIO()
        with redirect_stdout(out): rc = manual.main(["build", "--tree", str(tree), "--out", str(Path(self.tmp.name) / "out")])
        self.assertEqual(rc, 1); self.assertIn("not built", out.getvalue()); self.assertFalse((Path(self.tmp.name) / "out/MANUAL.md").exists())

    @unittest.skipIf(os.geteuid() == 0, "root lists any folder")
    def test_a_folder_that_cannot_be_listed_fails_with_its_reason(self):
        two = self.tree / "core/skills/two"; two.mkdir(); (two / "SKILL.md").write_text(skill("two")); two.chmod(0)
        try: self.refused_with(self.tree, "core/skills/two", "cannot be listed")
        finally: two.chmod(0o755)

    @unittest.skipIf(os.geteuid() == 0, "root looks at anything")
    def test_a_file_that_cannot_be_looked_at_fails_with_its_reason(self):
        one = self.tree / "core/skills/one"; one.chmod(0o644)              # listed, but nothing in it can be looked at
        try: self.refused_with(self.tree, "core/skills/one/SKILL.md", "cannot be looked at")
        finally: one.chmod(0o755)

    def test_a_root_that_is_not_a_folder_fails(self):
        f = Path(self.tmp.name) / "a-file"; f.write_text("not a tree\n")
        self.refused_with(f, "is not a folder")

    def test_a_link_fails_and_is_named(self):
        other = Path(self.tmp.name) / "elsewhere/two"; other.mkdir(parents=True); (other / "SKILL.md").write_text(skill("two"))
        (self.tree / "core/skills/two").symlink_to(other)
        self.refused_with(self.tree, "core/skills/two", "is a link")
        (self.tree / "core/skills/two").unlink()
        ch = self.tree / "guide/manual/chapters/02-end.md"; moved = Path(self.tmp.name) / "02-end.md"; ch.rename(moved); ch.symlink_to(moved)
        self.refused_with(self.tree, "guide/manual/chapters/02-end.md", "is a link")

    def test_a_file_that_is_not_plain_fails(self):
        ch = self.tree / "guide/manual/chapters/02-end.md"; ch.unlink(); os.mkfifo(ch)
        self.refused_with(self.tree, "guide/manual/chapters/02-end.md", "not a plain file")

    def test_text_that_does_not_decode_fails(self):
        (self.tree / "core/skills/one/SKILL.md").write_bytes(skill("one").encode() + b"\xff\xfe\n")
        self.refused_with(self.tree, "core/skills/one/SKILL.md", "not UTF-8")

    @unittest.skipIf(os.geteuid() == 0, "root looks at anything")
    def test_the_release_check_does_not_skip_a_manual_it_cannot_look_at(self):
        g = self.tree / "guide/manual"; g.chmod(0)
        try: rc, out = release_check(self.tree)
        finally: g.chmod(0o755)
        self.assertTrue(any(f["kind"] == "manual" and "guide/manual/outline.txt" in f["text"] and "cannot be looked at" in f["text"]
                            for f in out["failures"]), out["failures"])

    def checker_without_the_manual_tool(self, with_outline):
        """A made-up tree whose own core/tools hold the release check and its helpers but not manual.py, checked by
        its own checker (as px check runs it on a tree that has no manual)."""
        t = Path(self.tmp.name) / ("bare-o" if with_outline else "bare"); (t / "core/tools").mkdir(parents=True); (t / "adapters").mkdir()
        for rel in ("core/tools/check_release.py", "core/tools/versions.py", "core/tools/praxis_home.py", "adapters/plainfile.py"):
            (t / rel).write_bytes((TREE / rel).read_bytes())
        if with_outline: (t / "guide/manual").mkdir(parents=True); (t / "guide/manual/outline.txt").write_text("01-start: Start\n")
        terms = t.parent / "terms.txt"; terms.write_text("Jane Roe\n")
        r = subprocess.run([sys.executable, "-I", "-B", str(t / "core/tools/check_release.py"), str(t), "--terms", str(terms), "--json"], capture_output=True, text=True)
        self.assertNotIn("Traceback", r.stderr, r.stderr[-500:])
        return json.loads(r.stdout)

    def test_a_tree_without_a_manual_is_checked_without_the_manual_tool(self):
        out = self.checker_without_the_manual_tool(False)
        self.assertEqual([f for f in out["failures"] if f["kind"] == "manual"], [])

    def test_a_tree_with_a_manual_and_no_manual_tool_fails_with_its_reason(self):
        out = self.checker_without_the_manual_tool(True)
        self.assertTrue(any(f["kind"] == "manual" and "core/tools/manual.py" in f["text"] for f in out["failures"]), out["failures"])

    # ---- rule 2: the build writes through the tree's writer
    def test_build_never_writes_through_a_link(self):
        out = Path(self.tmp.name) / "out"; out.mkdir(); victim = Path(self.tmp.name) / "victim.md"; victim.write_text("mine\n")
        (out / "MANUAL.md").symlink_to(victim)
        o = io.StringIO()
        with redirect_stdout(o): rc = manual.main(["build", "--tree", str(self.tree), "--out", str(out)])
        self.assertEqual(rc, 1, o.getvalue()); self.assertIn("MANUAL.md is a link", o.getvalue())
        self.assertEqual(victim.read_text(), "mine\n"); self.assertTrue((out / "MANUAL.md").is_symlink())
        self.assertFalse((out / "manual.html").exists())                    # the pair is judged before the first write

    def test_build_replaces_its_own_files_whole_and_leaves_no_temporary(self):
        out = Path(self.tmp.name) / "out"; out.mkdir(); (out / "MANUAL.md").write_text("an older build\n"); (out / "MANUAL.md").chmod(0o640)
        o = io.StringIO()
        with redirect_stdout(o): rc = manual.main(["build", "--tree", str(self.tree), "--out", str(out)])
        self.assertEqual(rc, 0, o.getvalue()); built = manual.build(manual.Disk(self.tree))
        for f, data in built.items(): self.assertEqual((out / f).read_bytes(), data)
        self.assertEqual((out / "MANUAL.md").stat().st_mode & 0o777, 0o640)  # the replaced file's mode kept, as plainfile.replace keeps it
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["MANUAL.md", "manual.html"])

class RealTree(unittest.TestCase):
    """The general code's own manual: it builds whole, it holds no private skill and nothing from a home."""
    def test_reference_fields_leave_out_comments_and_keep_literal_hashes(self):
        for source, expected in (
            ('follows principal  # old schedule', 'follows principal'),
            ('"A # literal" # comment', 'A # literal'),
            ("'A # literal' # comment", 'A # literal'),
            ("owner's notes # comment", "owner's notes"),
            ('https://example.test/#part # comment', 'https://example.test/#part'),
        ):
            with self.subTest(source=source):
                self.assertEqual(manual.field('follows: ' + source, 'follows'), expected)

    def test_builds_whole(self):
        self.assertEqual(manual.check(manual.Disk(TREE), compare=False), [])

    def test_public_build_has_nothing_from_a_home(self):
        with tempfile.TemporaryDirectory() as t:
            home = Path(t) / "home"; (home / "skills/zz-private-skill").mkdir(parents=True)
            (home / "skills/zz-private-skill/SKILL.md").write_text(skill("zz-private-skill", desc="Use for Jane Roe's own matters."))
            (home / "roles").mkdir(); (home / "roles/registry.yaml").write_text("roles:\n  - id: zz-role\n    name: Zelda Zed\n")
            (home / "praxis.yaml").write_text("handles:\n  state: " + str(home / "state") + "\n")
            old = os.environ.get("PRAXIS_HOME"); os.environ["PRAXIS_HOME"] = str(home)
            try: md = manual.build(manual.Disk(TREE))["MANUAL.md"].decode()
            finally:
                if old is None: os.environ.pop("PRAXIS_HOME")
                else: os.environ["PRAXIS_HOME"] = old
        for word in ("zz-private-skill", "Jane Roe", "Zelda", "zz-role", t):
            self.assertNotIn(word, md)
        names = set(manual.public_skills(manual.Disk(TREE)))
        listed = set(re.findall(r'<a id="skill-([\w-]+)"></a>', md))
        self.assertEqual(listed, names)                                     # the public skills, and only those
        self.assertTrue(all(manual.public_skills(manual.Disk(TREE))[n]["where"].startswith(("core/", "extensions/")) for n in names))

    def test_html_whole(self):
        built = manual.build(manual.Disk(TREE)); page = built["manual.html"].decode()
        self.assertTrue(page.startswith("<!doctype html>\n")); self.assertTrue(page.rstrip().endswith("</html>"))
        p = Whole(); p.feed(page); p.close()
        self.assertEqual(p.bad, []); self.assertEqual(p.stack, [])
        self.assertIn('name="viewport"', page)
        self.assertEqual([r for r in p.refs if not r.startswith("#")], [])  # self-contained: nothing fetched, every link inside
        self.assertEqual([r[1:] for r in p.refs if r[1:] not in p.ids], [])  # and every link lands
        for n in manual.public_skills(manual.Disk(TREE)): self.assertIn(f"skill-{n}", p.ids)
        self.assertIn("contents", p.ids)


class Installed(Fixture):
    """The private manual: built at every install, never a reason to refuse one, placed by px sync, named by status."""
    def give_the_commit_a_manual(self):
        for rel in ("core/tools/manual.py",):
            (self.src / rel).write_bytes((TREE / rel).read_bytes())
        small = small_tree(Path(self.tmp.name) / "small")
        shutil.copytree(small / "guide", self.src / "guide"); (self.src / "VERSION").write_text("5.9.0\n")
        git(self.src, "add", "."); git(self.src, "commit", "-qm", "manual")

    def give_the_home_its_own(self):
        (self.home / "skills/gamma").mkdir(); (self.home / "skills/gamma/SKILL.md").write_text(skill("gamma").replace("scope: public", "scope: private"))
        (self.home / "roles/coordinator").mkdir(parents=True)
        (self.home / "roles/registry.yaml").write_text("roles:\n  - id: coordinator\n    name: Coordinator\n    kind: institutional\n    skills: [alpha, gamma]\n    loaders: []\n")
        (self.home / "roles/coordinator/ROLE.md").write_text("---\nid: coordinator\n---\n## Responsibility\n\nKeeps the day.\n")
        (self.home / "routines").mkdir()
        (self.home / "routines/weekly.yaml").write_text("name: weekly\nrole: coordinator\nskill: gamma\ncadence: \"Mon 08:30\"\ntimezone: Europe/London\n")
        (self.home / "manual/chapters").mkdir(parents=True); (self.home / "manual/chapters/02-end.md").write_text("# End\n\nThe home's own end.\n")
        self.write_settings(f"handles:\n  out:\n    manual: {Path(self.tmp.name) / 'pages'}\n")

    def test_install_goes_on_when_the_manual_cannot_be_built(self):
        rc, out = self.run_install(); self.assertEqual(rc, 0, out)         # the commit has no outline: the manual cannot be built
        self.assertIn("note: the manual was not built: ManualError: no outline", out)
        self.assertFalse((self.root / "current/manual").exists())
        self.assertIn("manual: not built with installation", install.manual_state(self.home, self.root))
        line = install.place_manual(self.home, self.root)                   # px sync: the same words, from the manifest it read
        self.assertIn("manual: not built with installation", line); self.assertTrue(line.endswith("; nothing placed"), line)

    def test_private_manual_has_every_installed_skill_and_the_home(self):
        self.give_the_commit_a_manual(); self.give_the_home_its_own()
        rc, out = self.run_install(); self.assertEqual(rc, 0, out); self.assertNotIn("manual was not built", out)
        m = self.current(); md = (self.root / "current/manual/MANUAL.md").read_text()
        self.assertIn("manual/MANUAL.md", m["files"]); self.assertEqual(install.verify(self.root / "current"), [])
        self.assertEqual(set(re.findall(r'<a id="skill-([\w-]+)"></a>', md)), set(m["names"]))
        self.assertEqual(set(m["names"]), {"alpha", "beta", "gamma"})
        for want in ("The home's own end.", '<a id="role-coordinator"></a>', "Keeps the day.", '<a id="routine-weekly"></a>',
                     "cadence Mon 08:30", "roles that may use it: Coordinator", "Version 5.9.0.", f"Built from core `{m['core_commit'][:12]}` and home `{m['home_commit'][:12]}`."):
            self.assertIn(want, md)
        self.assertNotIn("Not written yet.\n\n<a id=\"reference\">", md)   # chapter 2 is the home's, chapter 1 the public one
        self.assertIn("## 1. Start", md)
        # px sync places it; px status says whether the page there is this installation's
        self.assertIn("not placed yet", install.manual_state(self.home, self.root))
        self.assertIn("(version, as recorded at installation: Praxis 5.9.0, not yet released; commit ", install.manual_state(self.home, self.root))
        line = install.place_manual(self.home, self.root); self.assertIn("manual.html placed", line)
        page = Path(self.tmp.name) / "pages/manual.html"
        self.assertEqual(page.read_bytes(), (self.root / "current/manual/manual.html").read_bytes())
        self.assertIn("is that one", install.manual_state(self.home, self.root))
        self.assertIn("already in place", install.place_manual(self.home, self.root))
        page.write_text("someone's own page\n")                             # no installation's page: kept, said
        self.assertIn("manual.html kept", install.place_manual(self.home, self.root))
        self.assertEqual(page.read_text(), "someone's own page\n")

    def test_a_private_link_that_lands_nowhere_is_said(self):
        self.give_the_commit_a_manual(); self.give_the_home_its_own()
        (self.home / "manual/chapters/02-end.md").write_text("# End\n\nSee [it](#skill-nowhere).\n")
        git(self.home, "add", "."); git(self.home, "commit", "-qm", "a home chapter with a dangling link")
        rc, out = self.run_install(); self.assertEqual(rc, 0, out)
        self.assertIn("note: the manual was built, but a link in it lands nowhere: #skill-nowhere", out)
        self.assertTrue((self.root / "current/manual/manual.html").is_file())

    def test_a_fault_writing_the_manual_stops_the_install_before_the_switch(self):
        """Only a build that fails is passed over; a write that fails is the installer's, and stops it unswitched."""
        self.give_the_commit_a_manual(); self.give_the_home_its_own()
        real = install.Built.new
        def new(rec, path, data, *a, **k):
            if Path(path).name == "MANUAL.md": raise OSError(5, "Input/output error", str(path))
            return real(rec, path, data, *a, **k)
        install.Built.new = new
        try:
            with self.assertRaises(OSError): self.run_install()
        finally: install.Built.new = real
        self.assertFalse((self.root / "current").exists())

    # ---- rule 3: the pair placed whole, and a page the manual's only by record
    def installed_and_placed(self):
        self.give_the_commit_a_manual(); self.give_the_home_its_own()
        rc, out = self.run_install(); self.assertEqual(rc, 0, out)
        self.assertIn("placed", install.place_manual(self.home, self.root))
        return Path(self.tmp.name) / "pages"

    def test_an_edited_page_is_kept_and_said_in_true_words(self):
        pages = self.installed_and_placed(); page = pages / "manual.html"
        edited = page.read_bytes().replace(b"Keeps the day.", b"Keeps the day, and my own note.")   # the mark is still at its top
        page.write_bytes(edited)
        st = install.manual_state(self.home, self.root)
        self.assertIn("manual.html is no installation's page (edited, or not the manual): px sync keeps it; move it aside, then run px sync", st)
        line = install.place_manual(self.home, self.root)
        self.assertIn("manual.html kept: its bytes are no installation's page (edited, or not the manual); move it aside, then run px sync", line)
        self.assertEqual(page.read_bytes(), edited)
        o = io.StringIO()
        with redirect_stdout(o): install.manual_cli(["where"], self.home)
        self.assertIn("px sync keeps it", o.getvalue())

    def test_the_pair_is_read_and_checked_before_the_first_write(self):
        self.give_the_commit_a_manual(); self.give_the_home_its_own()
        rc, out = self.run_install(); self.assertEqual(rc, 0, out)
        src = self.root / "current/manual/manual.html"; src.chmod(0)
        try: line = install.place_manual(self.home, self.root)
        finally: src.chmod(0o644)
        self.assertIn("nothing placed", line); self.assertIn("manual.html", line)
        self.assertFalse((Path(self.tmp.name) / "pages/MANUAL.md").exists())
        src.write_bytes(src.read_bytes() + b"<!-- not what was installed -->")   # a source unlike its installation's record
        line = install.place_manual(self.home, self.root)
        self.assertIn("manual.html is not what installation", line); self.assertIn("nothing placed", line)
        self.assertFalse((Path(self.tmp.name) / "pages/MANUAL.md").exists())

    def test_a_stop_between_the_two_writes_is_found_and_completed(self):
        pages = self.installed_and_placed(); first = {f: (pages / f).read_bytes() for f in manual.BUILT}
        (self.home / "manual/chapters/02-end.md").write_text("# End\n\nThe home's own end, revised.\n"); self.commit_home("revised")
        rc, out = self.run_install(); self.assertEqual(rc, 0, out)
        new = {f: (self.root / "current/manual" / f).read_bytes() for f in manual.BUILT}; self.assertNotEqual(new, first)
        (pages / "MANUAL.md").write_bytes(new["MANUAL.md"])                  # as a run stopped after its first rename leaves it
        st = install.manual_state(self.home, self.root)
        self.assertIn("MANUAL.md is that one; manual.html is an earlier installation's: run px sync", st)
        line = install.place_manual(self.home, self.root); self.assertIn("manual.html placed", line); self.assertNotIn("MANUAL.md placed", line)
        self.assertIn("is that one", install.manual_state(self.home, self.root))
        for f in manual.BUILT: self.assertEqual((pages / f).read_bytes(), new[f])

    def test_a_version_file_that_does_not_decode_is_said_never_replaced(self):
        self.give_the_commit_a_manual(); self.give_the_home_its_own()
        rc, out = self.run_install(); self.assertEqual(rc, 0, out)
        inst = (self.root / "current").resolve(); m = self.current(); m.pop("version", None)   # as a manifest from before version_of
        v = inst / "code/VERSION"; v.parent.chmod(0o755); v.chmod(0o644); v.write_bytes(b"5.9.\xff\n")
        st = install.manual_state(self.home, self.root, inst, m)
        self.assertIn("manual: which one is in place cannot be told", st); self.assertIn("code/VERSION is not UTF-8 text", st)
        self.assertNotIn("\ufffd", st)

    def test_where_says_a_settings_file_it_cannot_read_never_none(self):
        s = self.home / "praxis.yaml"; s.chmod(0); o = io.StringIO()
        try:
            with redirect_stdout(o): rc = install.manual_cli(["where"], self.home)
        finally: s.chmod(0o644)
        self.assertEqual(rc, 1, o.getvalue()); self.assertIn("this home's manual: where it is cannot be told", o.getvalue())
        self.assertNotIn("manual: none", o.getvalue())
        s.write_text("handles: {}\n"); o = io.StringIO()                  # truly no install root: none, said, and not a fault
        with redirect_stdout(o): rc = install.manual_cli(["where"], self.home)
        self.assertEqual(rc, 0, o.getvalue()); self.assertIn("this home's manual: none (praxis.yaml has no install: root:", o.getvalue())

    def test_the_home_default_place(self):
        self.assertEqual(manual.place(self.home), self.home / "state/manual")
        (self.home / "praxis.yaml").write_text("handles:\n  state: ~/somewhere/state\n")
        self.assertEqual(manual.place(self.home), Path.home() / "somewhere/state/manual")


if __name__ == "__main__":
    unittest.main()
