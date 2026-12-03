"""The Orca extension (extensions/orca/) against a stand-in `orca` (tests/fake_orca.py), in a made-up HOME with an
installed home (tests/madeup.py): Track 2's acceptance cases. It writes only pages of bots on this computer that are
Praxis's (written by it, or adopted by the owner), reads each back, and lists every other change as an owner's click;
it makes no call but status, bot list, bot chats and automations list. Standard library only:
python3 -m unittest test_orca_extension"""
import json, sys, tempfile, unittest
from pathlib import Path
from madeup import World

TERMINAL = "bots:\n  - role: coordinator\n    name: Alex\n    route: frontier\n  - role: editor\n    name: Bea\n    route: standard\n"
MODELS = "classes:\n  frontier: {provider: anthropic, program: claude, model: model-f}\n  standard: {provider: openai, program: codex, model: model-s}\n"
ALLOWED = (["status"], ["bot", "list"], ["bot", "chats"], ["automations", "list"], ["--help"])


class Orca(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.w = World(self.tmp.name)
        self.state = self.w.base / "orca.json"
        self.put({"version": "1.4.273", "ready": True, "capabilities": ["bots.v1"], "bots": [], "chats": {}, "automations": []})
        self.w.python_standin("orca", (Path(__file__).resolve().parent / "fake_orca.py").read_text(), {"FAKE_ORCA": str(self.state)})

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, s): self.state.write_text(json.dumps(s))
    def get(self): return json.loads(self.state.read_text())

    def bot(self, name, agent="claude", server=None, turned=True, purpose=None, folder=None, local=None):
        """Orca made this bot (the owner pressed Create bot): its folder (named `folder`, by default its display name; Orca
        names a bot's folder by its own choice and writes the bot's id in its bot.json) and first page here unless it lives
        elsewhere (`local`: a folder here anyway)."""
        s = self.get(); s["bots"].append({"id": f"id-{name}", "name": name, "agent": agent, **({"server": server} if server else {})})
        s["chats"][name] = [{"id": f"chat-{name}", "title": "Home", "lastSaid": "ready" if turned else ""}]; self.put(s)
        if not server or local: self.folder(folder or name, f"id-{name}", name, agent, purpose)

    def folder(self, dirname, bid, name="x", agent="claude", purpose=None):
        d = self.w.user / ".orca/bots" / dirname; d.mkdir(parents=True)
        (d / "bot.json").write_text(json.dumps({"id": bid, "name": name, "agent": agent}))
        (d / "SOUL.md").write_text((purpose or f"{name} helps.") + "\n"); return d

    def home(self, roles="coordinator,editor"):
        h = self.w.installed_home(maps={"terminal.yaml": TERMINAL})
        (h / "roles/editor").mkdir(); (h / "roles/editor/ROLE.md").write_text("---\nid: editor\nname: Bea\n---\n# Bea\n\n## Responsibility\n\nEdits the drafts. Then more.\n")
        (h / "roles/registry.yaml").write_text("roles:\n  - id: coordinator\n    name: Alex\n  - id: editor\n    name: Bea\n    formerly: [Ned]\n")
        (h / "models.yaml").write_text(MODELS); self.w.git(h, "add", "-A"); self.w.git(h, "commit", "-qm", "roles"); self.ok(self.w.px("install", "--by", "tester"))
        return h

    def ok(self, r):
        self.assertEqual(r[0], 0, r[1]); return r[1]

    def soul(self, name): return (self.w.user / ".orca/bots" / name / "SOUL.md").read_text()
    def pending(self): return (self.w.home / "state/orca/pending.md").read_text()

    def calls_only_read(self):
        calls = [json.loads(l) for l in Path(str(self.state) + ".calls").read_text().splitlines()]
        bad = [c for c in calls if not any([x for x in c if x != "--json"][:len(p)] == p for p in ALLOWED)]
        self.assertEqual(bad, [], "a call that is not a read-only listing")

    def connect(self, *a):
        return self.w.px("connect", "orca", *a, "--by", "tester")

    def test_1_orca_alone_pages_and_clicks_then_nothing_more(self):
        self.home(); self.bot("Alex"); self.bot("Bea", agent="codex")
        out = self.ok(self.connect("--roles", "coordinator,editor", "--adopt", "all"))   # commit, install, then sync writes the pages
        self.assertTrue((self.w.home / "bots/orca.yaml").is_file())
        self.assertIn("pages written 2", out); s = self.soul("Alex")
        self.assertTrue(s.startswith("Alex is the `coordinator` role of Praxis. Keeps the work moving for the principal.\n\n## How I work"), s)
        self.assertTrue(s.rstrip().endswith("change the role, not this file -->")); self.assertIn("model-f", s)
        self.assertIn(f"{self.w.home}/roles/coordinator/ROLE.md", s)
        p = self.pending(); self.assertEqual(p.count("- Model: confirm"), 2); self.assertNotIn("Create:", p)
        out = self.ok(self.w.px("sync")); self.assertIn("pages written 0, unchanged 2", out)       # again: nothing more
        self.assertIn("alex", [x.name for x in (self.w.home / "bin").iterdir()])                   # terminal commands as before
        self.calls_only_read()

    def test_2_added_later(self):
        self.home(); out = self.ok(self.w.px("sync")); self.assertIn("Orca bots: not connected", out)
        self.ok(self.connect("--roles", "coordinator"))
        p = self.pending(); self.assertIn('- Create: Alex (coordinator). From a Claude bot\'s chat run: orca bot create --offer --name "Alex" --purpose "Alex is the `coordinator` role', p)
        self.bot("Alex", turned=False, purpose="Alex helps with the work.")                       # he pressed Create bot
        self.ok(self.w.px("sync")); self.assertIn("- Adopt: Alex's page was not written by Praxis", self.pending()); self.assertEqual(self.soul("Alex"), "Alex helps with the work.\n")
        self.ok(self.connect("--adopt", "Alex")); out = self.ok(self.w.px("sync")); self.assertIn("waiting for its first turn", out)
        s = self.get(); s["chats"]["Alex"][0]["lastSaid"] = "hello"; self.put(s)
        out = self.ok(self.w.px("sync")); self.assertIn("pages written 1", out); self.assertTrue(self.soul("Alex").startswith("Alex is the `coordinator` role"))
        self.calls_only_read()

    def test_3_removed(self):
        self.home(); self.bot("Alex"); self.ok(self.connect("--roles", "coordinator", "--adopt", "all")); self.ok(self.w.px("sync"))
        out = self.ok(self.w.px("disconnect", "orca", "--by", "tester"))
        self.assertTrue(self.soul("Alex").startswith("Alex is not connected to Praxis any more")); self.assertIn("Alex", out)
        self.assertFalse((self.w.home / "bots/orca.yaml").exists()); self.assertEqual([b["name"] for b in self.get()["bots"]], ["Alex"])
        self.assertTrue((self.w.home / "bin/alex").is_file()); self.assertIn("Orca bots: not connected", self.ok(self.w.px("sync")))
        self.calls_only_read()

    def test_4_and_5_a_bot_added_and_one_removed(self):
        self.home(); self.bot("Alex"); self.bot("Ned"); self.ok(self.connect("--roles", "coordinator", "--adopt", "all"))
        s = self.get(); s["automations"] = [{"id": "a1", "name": "Morning", "enabled": False, "executionTargetType": "local", "executionTargetId": None,
                              "bot": {"botId": "id-Ned", "runsIn": "home", "resultsTo": "home", "chat": None}}]; self.put(s)
        self.ok(self.w.px("sync")); p = self.pending()
        self.assertIn("- Remove: Ned is not in bots/orca.yaml (retired); remove it in Orca's window; automations still bound to it: Morning", p)
        self.assertTrue(self.soul("Ned").startswith("Ned is retired: its work moved to Bea, the `editor` role."))
        self.ok(self.connect("--roles", "coordinator,editor"))
        self.assertEqual(self.pending().count("- Create: Bea (editor). From a Codex bot's chat run"), 1)

    def test_6_route_or_pin_changed(self):
        self.home(); self.bot("Alex"); self.ok(self.connect("--roles", "coordinator", "--adopt", "all", "--confirmed", "all")); self.ok(self.w.px("sync"))
        self.assertNotIn("Model: confirm", self.pending())
        m = (self.w.home / "bots/orca.yaml").read_text().replace("route: frontier", "route: standard\n    provider: openai")
        self.w.home.joinpath("bots/orca.yaml").write_text(m)   # a hand edit of the map is the owner's: px sync reads it as it is
        self.ok(self.w.px("sync")); s = self.soul("Alex"); p = self.pending()
        self.assertIn("model-s", s); self.assertIn("pinned to openai", s); self.assertIn("does no work until its agent is changed", s)
        self.assertIn("- Model: confirm", p); self.assertIn("- Agent: Alex runs on claude; its role is pinned to openai.", p)

    def test_7_rooms(self):
        self.home(); self.bot("Alex"); self.bot("Bea", agent="codex")
        self.ok(self.connect("--roles", "coordinator,editor", "--adopt", "all"))
        m = self.w.home / "bots/orca.yaml"
        m.write_text(m.read_text() + "rooms:\n  - {name: Desk, members: [Alex, Bea], purpose: the weekly plan}\n")
        s = self.get(); s["chats"]["Alex"].append({"id": "bot-group-member-1", "title": "Desk", "lastSaid": "hi"}); self.put(s)
        self.ok(self.w.px("sync")); self.assertIn("In the group room “Desk” (the weekly plan), with Bea", self.soul("Alex"))
        self.assertIn("- Room: add Bea to “Desk” in Orca's window", self.pending()); self.assertNotIn("add Alex", self.pending())
        m.write_text(m.read_text() + "  - {name: Studio, members: [Alex], purpose: drafts}\n"); self.ok(self.w.px("sync"))
        self.assertIn("- Room: Alex is listed in 2 rooms (Desk, Studio) and Orca cannot tell which room a bot is in", self.pending())

    def test_8_a_page_rewritten_by_hand_is_left(self):
        self.home(); self.bot("Alex"); self.ok(self.connect("--roles", "coordinator", "--adopt", "all")); self.ok(self.w.px("sync"))
        p = self.w.user / ".orca/bots/Alex/SOUL.md"; p.write_text(p.read_text() + "\nA line the bot added.\n"); mine = p.read_bytes()
        out = self.ok(self.w.px("sync")); self.assertIn("rewritten by the bot, in Orca or by hand", out); self.assertEqual(p.read_bytes(), mine)

    def test_9_orca_missing_or_not_ready(self):
        self.home(); (self.w.bin / "orca").rename(self.w.base / "orca-away"); before = self.w.head()
        rc, out = self.connect("--roles", "coordinator"); self.assertNotEqual(rc, 0); self.assertIn("no orca on PATH", out); self.assertEqual(self.w.head(), before)
        (self.w.base / "orca-away").rename(self.w.bin / "orca"); self.bot("Alex"); self.ok(self.connect("--roles", "coordinator", "--adopt", "all")); self.ok(self.w.px("sync"))
        page = self.soul("Alex"); s = self.get(); s["ready"] = False; self.put(s)
        rc, out = self.w.px("sync"); self.assertNotEqual(rc, 0); self.assertIn("Orca is not ready", out); self.assertEqual(self.soul("Alex"), page)
        rc, out = self.connect("--roles", "coordinator,editor"); self.assertNotEqual(rc, 0); self.assertIn("not ready", out)
        (self.w.bin / "orca").unlink(); out = self.ok(self.w.px("sync")); self.assertIn("Orca bots: skipped (Orca is not installed", out)

    def test_10_orca_updated_between_syncs_reports_only(self):
        self.home(); self.bot("Alex"); self.ok(self.connect("--roles", "coordinator", "--adopt", "all")); first = self.soul("Alex")
        m = self.w.home / "models.yaml"; m.write_text(m.read_text().replace("model-f", "model-g"))
        s = self.get(); s["version"] = "1.5.0"; self.put(s)
        out = self.ok(self.w.px("sync")); self.assertIn("report only until px connect orca runs again", out); self.assertIn("Alex: page not written", out)
        self.assertEqual(self.soul("Alex"), first)
        self.ok(self.connect()); out = self.ok(self.w.px("sync")); self.assertIn("pages written 1", out); self.assertIn("model-g", self.soul("Alex"))

    def test_11_satellite_only_reports(self):
        self.home(); self.bot("Alex", server="Home desk"); self.ok(self.connect("--roles", "coordinator"))
        out = self.ok(self.w.px("sync")); self.assertIn("Alex: report only (this bot lives on Home desk)", out)
        self.assertFalse((self.w.user / ".orca/bots").exists()); self.assertIn("- Model: confirm", self.pending())

    def test_status_line(self):
        self.home(); self.bot("Alex"); self.ok(self.connect("--roles", "coordinator", "--adopt", "all")); self.ok(self.w.px("sync"))
        self.assertRegex(self.ok(self.w.px("status")), r"orca: on \(1 bots\); 1 owner clicks pending")


    # a bot's folder is found by its verified identity (the id in its bot.json equal to the id Orca lists), never by its
    # display name; none or more than one refuses and names what was found; a bot on another computer stays out
    def all_bytes(self):
        root = self.w.user / ".orca/bots"
        return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()} if root.is_dir() else {}

    def test_folder_01_a_folder_not_named_as_the_bot_is_found_by_its_id(self):
        self.home(); self.bot("Alex", folder="desk-7")
        self.ok(self.connect("--roles", "coordinator", "--adopt", "Alex")); out = self.ok(self.w.px("sync"))
        page = (self.w.user / ".orca/bots/desk-7/SOUL.md").read_text()
        self.assertTrue(page.startswith("Alex is the `coordinator` role of Praxis."), out); self.assertFalse((self.w.user / ".orca/bots/Alex").exists())
        self.assertIn("pages written 0, unchanged 1", self.ok(self.w.px("sync")))
        self.ok(self.w.px("disconnect", "orca", "--by", "tester"))
        self.assertTrue((self.w.user / ".orca/bots/desk-7/SOUL.md").read_text().startswith("Alex is not connected to Praxis any more"))
        self.calls_only_read()

    def test_folder_02_same_name_and_other_name_side_by_side(self):
        self.home(); self.bot("Alex"); self.bot("Bea", agent="codex", folder="studio-b")
        out = self.ok(self.connect("--roles", "coordinator,editor", "--adopt", "all")); self.assertIn("pages written 2", out)
        self.assertTrue(self.soul("Alex").startswith("Alex is the `coordinator` role"))
        self.assertTrue((self.w.user / ".orca/bots/studio-b/SOUL.md").read_text().startswith("Bea is the `editor` role"))

    def test_folder_03_same_name_control(self):
        self.home(); self.bot("Alex")
        out = self.ok(self.connect("--roles", "coordinator", "--adopt", "Alex")); self.assertIn("pages written 1", out)
        self.assertTrue(self.soul("Alex").startswith("Alex is the `coordinator` role"))

    def test_folder_04_two_folders_with_the_bots_id_refuse(self):
        self.home(); self.bot("Alex"); self.ok(self.connect("--roles", "coordinator"))
        self.folder("alex-copy", "id-Alex", "Alex"); before = self.all_bytes()
        rc, out = self.w.px("sync"); self.assertNotEqual(rc, 0, out); self.assertIn("alex-copy", out); self.assertIn("Alex", out)
        rc, out = self.connect("--adopt", "Alex"); self.assertNotEqual(rc, 0, out); self.assertIn("alex-copy", out)
        self.assertEqual(self.all_bytes(), before); self.assertNotIn("Alex", json.loads((self.w.home / "state/orca/record.json").read_text())["adopted"])

    def test_folder_05_a_folder_of_the_bots_name_with_another_id_is_not_its(self):
        self.home(); self.bot("Alex", folder="desk-7"); other = self.folder("Alex", "id-someone-else", "Alex")
        self.ok(self.connect("--roles", "coordinator", "--adopt", "Alex"))
        self.assertTrue((self.w.user / ".orca/bots/desk-7/SOUL.md").read_text().startswith("Alex is the `coordinator` role"))
        self.assertEqual((other / "SOUL.md").read_text(), "Alex helps.\n")
        (self.w.user / ".orca/bots/desk-7/bot.json").unlink(); before = self.all_bytes()   # now no folder holds Alex's id
        rc, out = self.w.px("sync"); self.assertNotEqual(rc, 0, out); self.assertIn("id-Alex", out); self.assertIn("Alex (id-someone-else)", out)
        self.assertIn("desk-7 (no bot.json)", out); self.assertEqual(self.all_bytes(), before)

    def test_folder_06_a_bot_on_another_computer_stays_out_even_with_a_folder_here(self):
        self.home(); self.bot("Alex", server="Home desk", local=True, folder="desk-7"); before = self.all_bytes()
        self.ok(self.connect("--roles", "coordinator")); out = self.ok(self.w.px("sync"))
        self.assertIn("Alex: report only (this bot lives on Home desk)", out); self.assertEqual(self.all_bytes(), before)

    # every answer read from Orca is checked whole against the shape observed before use; another shape stops before any
    # write, and unknown never becomes an empty list
    def bound(self):
        self.home(); self.bot("Alex"); self.bot("Kit"); self.ok(self.connect("--roles", "coordinator", "--adopt", "all"))
        return [{"id": "job-1", "name": "Nightly digest", "enabled": True, "executionTargetType": "local", "executionTargetId": None,
                 "bot": {"botId": "id-Kit", "runsIn": "home", "resultsTo": "home", "chat": None}},
                {"id": "job-2", "name": "Unbound sweep", "enabled": True, "executionTargetType": "local", "executionTargetId": None}]

    def stopped(self, before_page, before_pending):
        rc, out = self.w.px("sync"); self.assertNotEqual(rc, 0, out); self.assertIn("Orca bots: FAILED, stopped", out)
        self.assertEqual(self.all_bytes(), before_page); self.assertEqual((self.w.home / "state/orca/pending.md").read_bytes(), before_pending)
        self.assertNotIn("- Remove: Kit", out.split("FAILED")[-1]); return out

    def test_shape_01_a_bot_bound_automation_in_the_observed_shape_is_named(self):
        jobs = self.bound(); s = self.get(); s["automations"] = jobs; self.put(s); self.ok(self.w.px("sync"))
        self.assertIn("- Remove: Kit is not in bots/orca.yaml; remove it in Orca's window; automations still bound to it: Nightly digest\n", self.pending())

    def test_shape_02_a_genuinely_empty_automation_list_control(self):
        self.bound(); s = self.get(); s["automations"] = []; self.put(s); self.ok(self.w.px("sync"))
        self.assertIn("- Remove: Kit is not in bots/orca.yaml; remove it in Orca's window\n", self.pending())

    def test_shape_03_automations_of_another_shape_or_missing_stop_before_any_write(self):
        jobs = self.bound(); s = self.get(); s["automations"] = jobs; self.put(s)
        p = self.w.user / ".orca/bots/Alex/SOUL.md"; p.write_text("Alex helps.\n")
        r = json.loads((self.w.home / "state/orca/record.json").read_text()); r["adopted"]["Alex"] = __import__("hashlib").sha256(b"Alex helps.\n").hexdigest()
        (self.w.home / "state/orca/record.json").write_text(json.dumps(r))
        bad = [{"automations": {"not": "a-list"}}, {"items": [], "orphanCount": 0}, {"automations": None}, {"automations": ["job-1"]},
               {"automations": [{**jobs[0], "bot": "id-Kit"}]}, {"automations": [{**jobs[0], "bot": {"runsIn": "home"}}]},
               {"automations": [{**jobs[0], "bot": {"botId": 7}}]}, {"automations": [{k: v for k, v in jobs[0].items() if k != "name"}]}, []]
        for result in bad:
            with self.subTest(result=result):
                s = self.get(); s["override"] = {"automations list": result}; self.put(s)
                before = self.all_bytes(); pend = (self.w.home / "state/orca/pending.md").read_bytes(); self.stopped(before, pend)
                self.assertEqual(p.read_text(), "Alex helps.\n")

    def test_shape_04_status_bot_list_and_chats_of_another_shape_stop_before_any_write(self):
        self.home(); self.bot("Alex"); self.ok(self.connect("--roles", "coordinator", "--adopt", "all"))
        p = self.w.user / ".orca/bots/Alex/SOUL.md"; p.write_text("Alex helps.\n")
        r = json.loads((self.w.home / "state/orca/record.json").read_text()); r["adopted"]["Alex"] = __import__("hashlib").sha256(b"Alex helps.\n").hexdigest()
        (self.w.home / "state/orca/record.json").write_text(json.dumps(r))
        rt = {"state": "ready", "reachable": True, "appVersion": "1.4.273", "capabilities": ["bots.v1"]}
        row = {"id": "id-Alex", "name": "Alex", "agent": "claude", "paused": False, "specialty": "Alex helps.", "linked": []}
        chat = {"id": "chat-Alex", "title": "Home", "lastActivityAt": 0, "lastAsked": None, "lastSaid": "ready", "home": True, "self": False, "closed": False}
        bad = [("status", {"app": {}, "runtime": {k: v for k, v in rt.items() if k != "appVersion"}}),
               ("status", {"app": {}, "runtime": {**rt, "capabilities": "bots.v1"}}), ("status", {"app": {}, "runtime": "ready"}),
               ("bot list", {"bots": [{k: v for k, v in row.items() if k != "id"}]}), ("bot list", {"bots": [{**row, "server": "Home desk"}]}),
               ("bot list", {"bots": [row, {**row, "id": "id-Other", "name": "alex"}]}), ("bot list", {"bots": {"Alex": row}}),
               ("bot chats", {"chats": [chat]}), ("bot chats", {"bot": {"id": "id-Alex"}, "chats": [{**chat, "lastSaid": 3}]}),
               ("bot chats", {"bot": {"id": "id-Alex"}, "chats": [{**chat, "id": None}]})]
        for cmd, result in bad:
            with self.subTest(cmd=cmd, result=result):
                s = self.get(); s["override"] = {cmd: result}; self.put(s)
                before = self.all_bytes(); pend = (self.w.home / "state/orca/pending.md").read_bytes(); self.stopped(before, pend)

    # a bot the owner made in Orca and has not set up yet (specialty null; tests/fixtures/orca-bot-list-not-set-up.json)
    # is a valid bot: unmapped, it is left alone; mapped, it is one Set up click; a shape never observed still stops
    FIX = json.loads((Path(__file__).resolve().parent / "fixtures/orca-bot-list-not-set-up.json").read_text())

    def not_set_up(self, name, server=None):
        s = self.get(); s["bots"].append({"id": f"id-{name}", "name": name, "agent": "claude", "not_set_up": True, **({"server": server} if server else {})})
        s["chats"][name] = [{"id": f"chat-{name}", "title": "Home", "lastSaid": "ready"}]; self.put(s)
        if not server: self.folder(name, f"id-{name}", name, purpose=f"# {name}\n\nDescribe {name} here: what it is for.")

    def surfaces(self):
        return (self.all_bytes(), self.pending(), (self.w.home / "state/orca/record.json").read_text())

    def test_new_bot_00_the_stand_in_answers_the_observed_shapes(self):
        self.home(); self.not_set_up("Moss Desk"); self.not_set_up("Fern Desk", server="Lantern"); self.bot("Wren", server="Lantern")
        rows = {b["name"]: b for b in json.loads(self.w.run("orca", "bot", "list", "--json")[1])["result"]["bots"]}
        shape = lambda r: {k: type(v).__name__ if not isinstance(v, dict) else sorted(v) for k, v in r.items()}
        for name, key in (("Moss Desk", "not_set_up_here"), ("Fern Desk", "not_set_up_elsewhere"), ("Wren", "set_up_elsewhere")):
            self.assertEqual(shape(rows[name]), shape(self.FIX[key]), name)

    def test_new_bot_01_unmapped_here_or_elsewhere_writes_the_same_surfaces(self):
        for server in (None, "Lantern"):
            with self.subTest(server=server):
                self.tearDown(); self.setUp(); self.home(); self.bot("Alex")
                self.ok(self.connect("--roles", "coordinator", "--adopt", "all")); before = self.surfaces(); orca_lines = lambda t: [l for l in t.splitlines() if l.startswith("orca:")]; st = orca_lines(self.ok(self.w.px("status")))
                self.not_set_up("Moss Desk", server=server); out = self.ok(self.w.px("sync"))
                self.assertEqual(out.count("Moss Desk"), 1, out)
                self.assertIn("  Moss Desk: not set up yet in Orca and not in bots/orca.yaml; Praxis leaves it alone\n", out)
                self.assertEqual(self.surfaces()[1:], before[1:]); self.assertEqual({k: v for k, v in self.surfaces()[0].items() if not k.startswith("Moss Desk/")}, before[0])
                self.assertEqual(orca_lines(self.ok(self.w.px("status"))), st); self.calls_only_read()

    def test_new_bot_02_mapped_not_set_up_is_one_click_and_no_stop(self):
        for server in (None, "Lantern"):
            with self.subTest(server=server):
                self.tearDown(); self.setUp(); self.home(); self.bot("Alex"); self.not_set_up("Bea", server=server)
                m = self.w.home / "bots/orca.yaml"
                out = self.ok(self.connect("--roles", "coordinator,editor", "--adopt", "all")); self.assertIn("pages written 1", out)
                m.write_text(m.read_text() + "rooms:\n  - {name: Desk, members: [Alex, Bea], purpose: the weekly plan}\n")
                out = self.ok(self.w.px("sync")); click = "Set up: Bea is not set up yet in Orca (it shows For: not set up yet). Set it up in Orca's window; the next px sync takes it from there"
                self.assertEqual(out.count("Bea"), 1, out); self.assertIn("  click: " + click + "\n", out)
                self.assertEqual(self.pending().count("Bea"), 1); self.assertIn("- " + click + "\n", self.pending())
                if not server: self.assertTrue(self.soul("Bea").startswith("# Bea\n\nDescribe Bea here"))
                st = self.ok(self.w.px("status")); self.assertEqual(st.count("Bea"), 1, st)
                self.assertIn("orca: Bea is not set up yet in Orca (it shows For: not set up yet)\n", st); self.calls_only_read()

    def test_new_bot_03_a_set_up_bot_elsewhere_in_a_room_is_not_asked_for_its_chats(self):
        self.home(); self.bot("Alex"); self.bot("Bea", server="Lantern"); m = self.w.home / "bots/orca.yaml"
        self.ok(self.connect("--roles", "coordinator,editor", "--adopt", "all"))
        m.write_text(m.read_text() + "rooms:\n  - {name: Desk, members: [Alex, Bea], purpose: the weekly plan}\n")
        out = self.ok(self.w.px("sync")); self.assertIn("Bea: its rooms cannot be checked from this computer (it lives on Lantern)", out)

    def test_new_bot_04_a_shape_never_observed_still_stops_before_any_write(self):
        self.home(); self.bot("Alex"); self.ok(self.connect("--roles", "coordinator", "--adopt", "all"))
        p = self.w.user / ".orca/bots/Alex/SOUL.md"; p.write_text("Alex helps.\n")
        r = json.loads((self.w.home / "state/orca/record.json").read_text()); r["adopted"]["Alex"] = __import__("hashlib").sha256(b"Alex helps.\n").hexdigest()
        (self.w.home / "state/orca/record.json").write_text(json.dumps(r))
        alex = {"id": "id-Alex", "name": "Alex", "agent": "claude", "paused": False, "specialty": "Alex helps.", "linked": []}
        moss = {k: v for k, v in self.FIX["not_set_up_here"].items()}
        for odd in ({**moss, "specialty": 3}, {k: v for k, v in moss.items() if k != "specialty"}, {**moss, "specialty": {"text": None}}):
            with self.subTest(odd=odd):
                s = self.get(); s["override"] = {"bot list": {"bots": [alex, odd]}}; self.put(s)
                out = self.stopped(self.all_bytes(), (self.w.home / "state/orca/pending.md").read_bytes()); self.assertIn("is not of the shape expected", out)

if __name__ == "__main__":
    unittest.main()
