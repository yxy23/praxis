"""Project rooms: one doorway bot in several rooms, each room seeing and answering only its own jobs; and the three
defects the review recorded, each with the reviewer's reproduction as its test. The fixtures are the room suite's
(tests/test_workflow_room.py: a made-up home, the stand-in `orca`, made-up transcripts, the engine's stand-in agents);
no real Orca call and no model call.

    PYTHON -I -B tests/test_project_rooms.py [NAME ...]      (an interpreter with Burr, as the engine's tests)

Rooms here are made up: Studio, Garden, Harbor and Elsewhere, all with the doorway Juno."""
import fcntl, json, sys, unittest, uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_workflow_room as fx  # noqa: E402

room = fx.room


class ProjectRooms(fx.Room):
    def setUp(self):
        super().setUp()
        self.chats = {"Studio": self.chat}
        self.map_before = (fx.HOME / "bots/orca.yaml").read_text()
        self.addCleanup((fx.HOME / "bots/orca.yaml").write_text, self.map_before)

    # ---- several rooms, one doorway ------------------------------------------------------------------------------
    def rooms(self, *names):
        """The map lists these rooms besides Studio, each with Juno as its doorway; Juno has a chat in each."""
        extra = "".join(f"  - {{name: {n}, members: [Juno, Rex], purpose: the {n.lower()} project, doorway: Juno}}\n"
                        for n in names)
        (fx.HOME / "bots/orca.yaml").write_text(self.map_before + extra)
        for n in names:
            self.chats[n] = f"bot-group-member-{uuid.uuid4()}"
        self.in_room("Studio")

    def in_room(self, name):
        """The doorway's turn runs in the chat of this room: Orca marks that chat `self` (the calls log is kept)."""
        s = json.loads(self.state.read_text())
        s["chats"]["Juno"] = [{"id": c, "title": n, "self": n == name} for n, c in self.chats.items()] + \
            [{"id": "chat-home-juno", "title": "Home", "home": True}]
        self.state.write_text(json.dumps(s))

    def say_in(self, name, words, chat_of=None):
        """The owner types `words` in room `name`; the doorway's turn runs in the chat of `chat_of` (default: the
        same room, as Orca runs it)."""
        mid = str(uuid.uuid4())   # written into the session of the room it was typed in, then run where chat_of says
        self.turn(fx.owner_turn(mid, words, room_name=name), mid=mid, session=self.session_of(self.chats[name]))
        self.in_room(chat_of or name)
        return self.take(mid)

    def job_in(self, name, room_name):
        run = fx.HOME / "state/jobs" / name
        (run / "materials").mkdir(parents=True)
        (run / "materials/question.md").write_text("Does remote work change who gets promoted?\n")
        (run / "materials/submissions.md").write_text("Submissions, one per line.\n")
        (run / "graph.json").write_text((fx.EX / "research-small.json").read_text())
        (run / "catalogue.json").write_text((fx.EX / "catalogue.json").read_text())
        (run / "standin.json").write_text(json.dumps(fx.STANDIN))
        room.remember(fx.HOME, name, {"room": room_name, "chat": self.chats[room_name], "doorway": "Juno",
                                      "message": str(uuid.uuid4()), "t": 0})
        self.assertIn("waiting at checkpoint v1", self.driver("go", run))
        return run

    def chat_of_send(self, job):
        for c in self.sends():
            if f"Job {job}:" in c[c.index("--subject") + 1]:
                return c[c.index("--chat") + 1]

    def test_two_rooms_each_answers_only_its_own(self):
        self.rooms("Garden")
        a, b = self.job_in("studio-one", "Studio"), self.job_in("garden-one", "Garden")
        self.assertEqual(self.chat_of_send("studio-one"), self.chats["Studio"])
        self.assertEqual(self.chat_of_send("garden-one"), self.chats["Garden"])
        code, out = self.say_in("Studio", "approve")  # one waits in each room: the bare line counts this room's only
        self.assertEqual(code, 0, out); self.assertIn("Job studio-one: v1 approved", out)
        self.assertEqual([d["lifecycle"] for d in self.answers(a)], ["approve"]); self.assertEqual(self.answers(b), [])
        code, out = self.say_in("Garden", "status")
        self.assertEqual(code, 0, out); self.assertIn("garden-one:", out); self.assertNotIn("studio-one", out)
        code, out = self.say_in("Garden", "stop")
        self.assertEqual(code, 0, out); self.assertIn("Job garden-one: v1 stopped", out)
        self.assertEqual([d["lifecycle"] for d in self.answers(b)], ["stop"])
        self.assertEqual([d["lifecycle"] for d in self.answers(a)], ["approve"])

    def test_three_rooms_jobs_open_in_each(self):
        self.rooms("Garden", "Harbor")
        s1 = self.job_in("studio-a", "Studio")
        g1, g2 = self.job_in("garden-a", "Garden"), self.job_in("garden-b", "Garden")
        code, out = self.say_in("Harbor", "plan: a harbour survey")  # a plan belongs to the room it was typed in
        self.assertEqual(code, 0, out)
        job = self.asked[-1][3]
        self.assertEqual({k: room.recalled(fx.HOME, job)[k] for k in ("room", "chat")},
                         {"room": "Harbor", "chat": self.chats["Harbor"]})
        code, out = self.say_in("Garden", "approve")  # two wait in Garden: refused with Garden's list only
        self.assertEqual(code, 1, out)
        self.assertIn("garden-a v1", out); self.assertIn("garden-b v1", out); self.assertNotIn("studio-a", out)
        code, out = self.say_in("Studio", "approve")  # one waits in Studio, whatever waits elsewhere
        self.assertEqual(code, 0, out); self.assertIn("Job studio-a: v1 approved", out)
        code, out = self.say_in("Harbor", "approve")  # nothing of Harbor's waits
        self.assertEqual(code, 1, out); self.assertIn("0 checkpoints in this chat", out)
        code, out = self.say_in("Garden", "garden-b v1 approve")
        self.assertEqual(code, 0, out)
        self.assertEqual([len(self.answers(r)) for r in (s1, g1, g2)], [1, 0, 1])
        for j, r in (("studio-a", "Studio"), ("garden-a", "Garden"), ("garden-b", "Garden")):
            self.assertEqual(self.chat_of_send(j), self.chats[r], j)

    def test_a_job_of_another_room_named_in_this_room_is_refused_naming_both(self):
        self.rooms("Garden")
        g = self.job_in("garden-named", "Garden")
        code, out = self.say_in("Studio", "garden-named v1 approve")
        self.assertEqual(code, 1, out)
        self.assertIn("“Garden”", out); self.assertIn("“Studio”", out)
        self.assertEqual(self.answers(g), [])

    def test_the_doorway_page_says_each_room_is_its_own(self):
        import build
        self.rooms("Garden")
        rooms = build.rooms_of((fx.HOME / "bots/orca.yaml").read_text(), "map")
        page = build.page("Juno", "planner", "", "/home-of-praxis", [], "Model: x.", rooms, None)
        self.assertEqual(page.count("px room take"), 2)
        self.assertIn("I am the doorway of 2 rooms (“Studio”, “Garden”). A job belongs to the room it was asked in", page)
        one = build.page("Juno", "planner", "", "/home-of-praxis", [], "Model: x.", rooms[:1], None)
        self.assertNotIn("I am the doorway of", one)

    # ---- the review's defect 3 -----------------------------------------------------------------------------------
    def test_review_defect3_owner_message_from_another_mapped_room(self):
        """The reviewer's trigger: one doorway mapped in two rooms; a genuine owner turn typed in Elsewhere names this
        room's job, and the doorway's turn runs in this room's chat."""
        run = self.job("studio-job")
        self.rooms("Elsewhere")
        code, out = self.say_in("Elsewhere", "studio-job v1 approve", chat_of="Studio")
        self.assertEqual(code, 1, out)   # the message is not in the session of the chat the turn runs in
        self.assertEqual(self.answers(run), []); self.assertEqual(self.asked, [])
        self.assertFalse((room.place(fx.HOME) / "chats").exists())

    def test_a_message_typed_in_another_room_and_run_there_cannot_answer_this_job(self):
        run = self.job("studio-job2")
        self.rooms("Elsewhere")
        code, out = self.say_in("Elsewhere", "studio-job2 v1 approve")
        self.assertEqual(code, 1, out)
        self.assertIn("“Elsewhere”", out); self.assertIn("“Studio”", out)
        self.assertEqual(self.answers(run), [])

    # ---- the review's defect 1 -----------------------------------------------------------------------------------
    def test_review_defect1_room_stop_racing_a_typed_approval(self):
        """The reviewer's reproduction: a typed approval lands between the doorway's check and its answer."""
        run = self.job("stop-race")
        intervening = []

        def interleave(*args):
            if args[0] == "answer" and "stop" in args and "--evidence" in args:
                rc, out = self.real_engine("answer", run.name, "v1", "approve")
                self.assertEqual(rc, 0, out); self.assertIn("approved v1", out)
                intervening.append(out)
            return self.engine(*args)

        room.engine = interleave
        code, out = self.say("stop-race v1 stop")
        saved = json.loads((run / "state.json").read_text())
        self.assertEqual(len(intervening), 1)
        self.assertEqual(code, 1, out)
        self.assertIsNotNone(saved["next"], "the approved run was stopped")
        self.assertEqual([d["lifecycle"] for d in self.answers(run)], ["approve"])
        self.assertFalse((run / "stop-request.json").exists())

    # ---- the review's defect 2 -----------------------------------------------------------------------------------
    def test_review_defect2_busy_engine_is_not_posted_as_approval(self):
        """The reviewer's reproduction: the run's lock is held by another command when the owner approves."""
        run = self.job("busy-answer")
        with (run / ".lock").open("a+") as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            code, out = self.say("busy-answer v1 approve")
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
        self.assertEqual(code, 1, out)
        self.assertEqual(self.asked, [])
        self.assertEqual(self.answers(run), [])
        self.assertNotIn("approved by your message", out)
        self.assertIn("waiting at checkpoint v1", out)  # the engine's own status, as it says it
        self.assertIn("px job answer busy-answer v1 approve", out)


if __name__ == "__main__":
    names = sys.argv[1:] or sorted(n for n in vars(ProjectRooms) if n.startswith("test_"))
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(ProjectRooms(n) for n in names))
    sys.exit(not result.wasSuccessful())
