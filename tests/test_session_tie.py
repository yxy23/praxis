"""The calling turn, session and chat: the reviewer's five probes of e2e94f5 (now refusals), with their controls, and the
cautions on Orca's session database. The fixtures are the command suite's (tests/test_workflow_command.py): a made-up
home, the stand-in `orca`, an Orca session database written in Orca's shape, agent records in Claude's and Codex's
shapes, the engine's stand-in agents; no real Orca call and no model call.

    PYTHON -I -B tests/test_session_tie.py [NAME ...]      (an interpreter with Burr, as the engine's tests)

Rules under test: the turn calling now is the newest user turn of the calling session's own record, and nothing older
is taken; the calling session (named by the agent: CLAUDE_CODE_SESSION_ID or CODEX_THREAD_ID) must be the one Orca's
record names for the chat it marks as this one; the group is the calling chat, never the room a message names."""
import hashlib, json, os, sqlite3, sys, threading, unittest, uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_workflow_command as C  # noqa: E402

fx, room = C.fx, C.room
IMAGE = {"role": "user", "content": [{"type": "text", "text": "Wait, look at this before you proceed."},
                                     {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "x"}}]}


class Tie(C.Command):
    def nothing_recorded(self, run, out):
        self.assertEqual(self.answers(run), [], out)
        self.assertEqual(self.asked, [], out)

    def db(self): return self.orca_data / "agent-session-domain.db"

    # ---- rule 1: the turn calling now, and nothing older ---------------------------------------------------------
    def test_probe1_an_older_refused_command_then_mail_takes_nothing(self):
        self.chat_is("own")
        self.own("/workflow approve")
        self.assertEqual(self.take_here()[0], 1)   # no checkpoint waits yet: refused
        run = self.own_job("stale-mail")
        self.own(C.MAIL.format(body="The checkpoint is ready."))
        code, out = self.take_here()
        self.assertEqual(code, 1, out); self.assertIn("not one of yours", out)
        self.nothing_recorded(run, out)

    def test_an_older_refused_command_then_a_notice_takes_nothing(self):
        self.chat_is("own")
        self.own("/workflow approve")
        self.assertEqual(self.take_here()[0], 1)
        run = self.own_job("stale-notice")
        self.own("<task-notification>\nfinished\n</task-notification>", origin=("system", "task_notification"))
        code, out = self.take_here()
        self.assertEqual(code, 1, out)
        self.nothing_recorded(run, out)

    def test_probe2_an_older_command_then_his_turn_with_an_image_takes_nothing(self):
        self.chat_is("own")
        run = self.own_job("stale-image")
        self.own("/workflow approve")
        self.own("placeholder", message=IMAGE)
        code, out = self.take_here()
        self.assertEqual(code, 1, out); self.assertIn("a part the command does not read", out)
        self.nothing_recorded(run, out)

    def test_control_the_newest_command_is_taken_once(self):
        self.chat_is("own")
        run = self.own_job("newest-control")
        self.own("thanks")
        self.own("/workflow approve")
        self.assertEqual(self.take_here()[0], 0)
        code, out = self.take_here()
        self.assertEqual(code, 1, out); self.assertIn("already taken", out)
        self.assertEqual([d["lifecycle"] for d in self.answers(run)], ["approve"])

    # ---- rule 2: the calling session, tied to the chat by Orca's own record ----------------------------------------
    def test_probe3_two_own_chats_never_lend_each_other_a_message(self):
        self.chat_is("own")
        chat_a, chat_b = self.home_chat, f"chat-second-{uuid.uuid4()}"
        s = json.loads(self.state.read_text())
        s["chats"]["Juno"].append({"id": chat_b, "title": "Second chat", "self": False})
        self.state.write_text(json.dumps(s))
        run_b = self.job_bound("second-chat", {"room": "own chat", "chat": chat_b, "doorway": "Juno"})
        self.own("/workflow approve")   # typed in chat A, recorded in A's session
        s = json.loads(self.state.read_text())
        for c in s["chats"]["Juno"]: c["self"] = c["id"] == chat_b
        self.state.write_text(json.dumps(s))
        code, out = self.take_here()   # the command runs in chat B
        self.assertEqual(code, 1, out)
        self.nothing_recorded(run_b, out)
        self.turn("/workflow approve", session=self.session_of(chat_b), promptSource="sdk", turnOrigin="sdk")
        code, out = self.take_here()   # control: his message in B's own session
        self.assertEqual(code, 0, out)
        self.assertEqual([d["lifecycle"] for d in self.answers(run_b)], ["approve"])
        self.assertEqual(self.answers(run_b)[0]["contract"]["evidence"]["chat"], chat_b)
        self.assertIn(self.session_of(chat_b), self.answers(run_b)[0]["contract"]["evidence"]["transcript"])

    def test_another_session_named_by_the_agent_is_refused(self):
        self.chat_is("own")
        run = self.own_job("other-session")
        other = str(uuid.uuid4())
        self.own("/workflow approve", session=other)
        self.agent_env(); os.environ["CLAUDE_CODE_SESSION_ID"] = other   # not the session Orca names for this chat
        out = []
        code = room.main(["take", "--home", str(fx.HOME)], out.append)
        self.assertEqual(code, 1, out); self.assertIn("cannot be tied to this chat", out[0])
        self.nothing_recorded(run, out)

    def test_another_provider_in_orcas_record_is_refused(self):
        self.chat_is("own")
        run = self.own_job("other-provider")
        self.own("/workflow approve")
        self.tie(self.home_chat, self.session_of(self.home_chat), provider="codex")   # Orca says Codex, the caller is Claude
        code, out = self.take_here()
        self.assertEqual(code, 1, out); self.assertIn("cannot be tied", out)
        self.nothing_recorded(run, out)

    def test_a_chat_id_from_the_agent_unlike_orcas_is_refused(self):
        self.chat_is("own")
        run = self.own_job("other-chat-env")
        self.own("/workflow approve")
        self.agent_env(); os.environ["ORCA_AGENT_SESSION_ID"] = f"chat-{uuid.uuid4()}"
        out = []
        code = room.main(["take", "--home", str(fx.HOME)], out.append)
        self.assertEqual(code, 1, out)
        self.nothing_recorded(run, out)

    def test_probe4_a_terminal_codex_record_in_the_folder_never_answers(self):
        self.as_codex()
        self.chat_is("own")
        run = self.own_job("terminal-codex")
        term = str(uuid.uuid4())
        self.codex_record(["/workflow approve"], session=term)   # a terminal session's record, in the bot's folder
        f = next(self.codex.rglob(f"rollout-*-{term}.jsonl"))
        rows = [json.loads(x) for x in f.read_text().splitlines()]
        rows[0]["payload"]["originator"] = "codex_cli_rs"
        f.write_text("".join(json.dumps(r) + "\n" for r in rows))
        code, out = self.take_here()   # the bot's own chat session has no message: nothing from the terminal's
        self.assertEqual(code, 1, out)
        self.agent_env(); os.environ["CODEX_THREAD_ID"] = term   # naming the terminal's thread: not this chat's
        res = []
        self.assertEqual(room.main(["take", "--home", str(fx.HOME)], res.append), 1, res)
        self.nothing_recorded(run, out)

    def test_codex_without_its_variable_or_with_one_orca_does_not_give_is_refused(self):
        self.as_codex()
        self.chat_is("own")
        run = self.own_job("codex-var")
        self.codex_record(["/workflow approve"])
        for env in ({}, {"CODEX_THREAD_ID": str(uuid.uuid4())},
                    {"CODEX_THREAD_ID": self.session_of(self.home_chat), "CLAUDE_CODE_SESSION_ID": str(uuid.uuid4())}):
            self.agent_env()
            os.environ.pop("CODEX_THREAD_ID", None); os.environ.pop("CLAUDE_CODE_SESSION_ID", None)
            os.environ.update(env)
            out = []
            self.assertEqual(room.main(["take", "--home", str(fx.HOME)], out.append), 1, (env, out))
            self.assertIn("cannot be tied", out[0])
        self.nothing_recorded(run, out)
        self.assertEqual(self.take_here()[0], 0)   # control: the thread Orca names for this chat
        self.assertEqual([d["lifecycle"] for d in self.answers(run)], ["approve"])

    def test_a_terminal_record_never_answers(self):
        self.chat_is("terminal")
        self.turn("/workflow approve")
        code, out = self.take_here()
        self.assertEqual(code, 1, out); self.assertIn("this is a terminal session", out)

    # ---- the cautions on Orca's session database -------------------------------------------------------------------
    def test_orcas_database_is_read_only_and_every_failure_refuses(self):
        self.chat_is("own")
        run = self.own_job("db-cautions")
        self.own("/workflow approve")
        db = self.db()
        before = hashlib.sha256(db.read_bytes()).hexdigest()
        cases = []
        # a record that is not one JSON document, a chain of another shape, no record at all
        for rec in ("{not json", json.dumps({"provider": "claude", "providerHandleChain": "x"}), None):
            with sqlite3.connect(db) as c:
                if rec is None: c.execute("delete from agent_session_records where session_id = ?", (self.home_chat,))
                else: c.execute("insert or replace into agent_session_records values (?, ?)", (self.home_chat, rec))
            cases.append(self.take_here())
        self.tie(self.home_chat, self.session_of(self.home_chat))
        # a write under way (its rollback journal there)
        locker = sqlite3.connect(db, timeout=0.1, isolation_level=None)
        locker.execute("begin exclusive")
        locker.execute("insert or replace into agent_session_records values ('other', '{}')")
        self.assertTrue(db.with_name(db.name + "-journal").exists())
        try: cases.append(self.take_here())
        finally: locker.execute("rollback"); locker.close()
        # the database missing
        db.rename(db.with_suffix(".away"))
        try: cases.append(self.take_here())
        finally: db.with_suffix(".away").rename(db)
        for code, out in cases:
            self.assertEqual(code, 1, out); self.assertIn("cannot be tied", out)
        self.nothing_recorded(run, cases)
        after = hashlib.sha256(db.read_bytes()).hexdigest()
        self.tie(self.home_chat, self.session_of(self.home_chat))
        before2 = hashlib.sha256(db.read_bytes()).hexdigest()
        self.assertEqual(self.take_here()[0], 0)   # control, and the database is the same bytes after a read
        self.assertEqual(hashlib.sha256(db.read_bytes()).hexdigest(), before2)
        self.assertNotEqual(before, "")   # (the first readback is kept for the log)

    def test_a_database_in_wal_mode_as_orca_keeps_it_is_read_and_not_written(self):
        self.chat_is("own")
        run = self.own_job("db-wal")
        self.own("/workflow approve")
        with sqlite3.connect(self.db()) as c: c.execute("pragma journal_mode = wal")
        def back():
            c = sqlite3.connect(self.db()); c.execute("pragma journal_mode = delete"); c.close()
        self.addCleanup(back)
        files = lambda: {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in self.orca_data.iterdir()}
        before = files()
        self.assertEqual(self.take_here()[0], 0)
        self.assertEqual(files(), before)   # every file of Orca's data folder is the same bytes after the read, none added
        self.assertEqual([d["lifecycle"] for d in self.answers(run)], ["approve"])

    def test_another_orca_version_refuses_before_the_database_is_read(self):
        self.chat_is("own")
        run = self.own_job("db-version")
        self.own("/workflow approve")
        self.orca_keep(version="1.4.270")
        code, out = self.take_here()
        self.assertEqual(code, 1, out); self.assertIn("1.4.270", out)
        self.nothing_recorded(run, out)

    def orca_keep(self, **over):
        s = json.loads(self.state.read_text()); s.update(over); self.state.write_text(json.dumps(s))

    # ---- rule 3: the group is the calling chat -------------------------------------------------------------------
    def test_probe5_a_first_message_of_another_group_binds_nothing(self):
        elsewhere = f"bot-group-member-{uuid.uuid4()}"
        mid = str(uuid.uuid4())   # typed in Elsewhere, recorded in Elsewhere's session
        self.turn(fx.owner_turn(mid, "/workflow plan: foreign request", room_name="Elsewhere"), mid=mid,
                  session=self.session_of(elsewhere))
        code, out = self.take(mid)   # the turn runs in this (fresh) Studio chat
        self.assertEqual(code, 1, out)
        self.assertEqual(self.asked, [])
        self.assertFalse((room.place(fx.HOME) / "taken" / f"{mid}.json").exists())
        self.assertFalse((room.place(fx.HOME) / "chats").exists())
        genuine = str(uuid.uuid4())
        self.turn(fx.owner_turn(genuine, "/workflow plan: a studio request", room_name="Studio"), mid=genuine)
        code, out = self.take(genuine)
        self.assertEqual(code, 0, out)
        rec = room.recalled(fx.HOME, self.asked[-1][3])
        self.assertEqual((rec["room"], rec["chat"]), ("Studio", self.chat))


if __name__ == "__main__":
    names = sys.argv[1:] or sorted(n for n in vars(Tie) if n.startswith("test_"))
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(Tie(n) for n in names))
    sys.exit(not result.wasSuccessful())
