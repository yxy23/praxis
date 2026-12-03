#!/usr/bin/env python3
"""The workflow command (the skill `workflow`, `px job take`) and the room doorway (`px room take`, the same program):
the owner's own message, in the chat of the bot or the session that runs it, carried to the workflow engine. Optional:
without it every job is planned, answered and followed by typed `px job` commands, as before.

    room.py take [MESSAGE_ID] [--home DIR]   run by the agent in its turn; in a group with the id of the room message
                                             Orca gave the turn, elsewhere with none; it prints the agent's reply
    room.py notify NOTICE.json [--home DIR]  the engine's notifier (engine.json "notifier"): a checkpoint shown, a run
                                             ended, a plan not made, told to the bot and chat the job came from

take reads the owner's words from one record only: the record of the session running the command, as the running
agent names its session to its commands (Claude Code: CLAUDE_CODE_SESSION_ID, the transcript
<$CLAUDE_CONFIG_DIR or ~/.claude>/projects/<the folder, every character but letters and digits as ->/<session>.jsonl;
Codex: CODEX_THREAD_ID, the one record <$CODEX_HOME or ~/.codex>/sessions/**/rollout-*-<thread>.jsonl whose
session_meta names that thread and this folder), read whole. In a bot's chat (Orca's `orca bot chats`, the row marked
as this one) that session must be the one Orca's own record of that chat names as its newest provider handle (its
session database, agent-session-domain.db, never opened in place: the database, its write-ahead log and the database
again are read whole, the two database reads the same, a rollback journal refusing; the copy is queried in a private
temporary folder); a chat id the agent gives (ORCA_AGENT_SESSION_ID) must be Orca's. Otherwise nothing is taken and the
typed `px job` commands stay the way. The turn calling now is that record's newest user turn (Claude: main chain, not
a tool result); one that cannot be taken (mail, a notice, an image or any part not read here) refuses, and no older
message is taken instead. Then:
- a group (`bot-group-member-...`): the turn must name exactly one room and bot in Orca's room preamble and, after its
  last "</quoted_room_history>", hold nothing but "Original human instruction (room message <id>):" with the id the
  agent was given, and his words. Orca gives that ending only to a message the owner typed; an automation's post, a
  bot's @mention, a worker's report, an item update, the room history and quoted data reach the agent otherwise and
  are refused. The group is the calling chat itself: the room a message names binds nothing.
- the bot's own chat, where Orca gives no id: the turn must be his (Claude: promptSource and turnOrigin "sdk"), Orca's
  known context blocks at its start set aside; a turn holding mail from a bot or a worker ("──── From:" with its
  payload and reply lines), item mail, a task or system notice, a group preamble or a memory tidy-up, anywhere, is not.
- no bot chat at all (a terminal session): a plan may start from the calling session's own record, bound to that
  session; an answer is refused with the line he types himself, because what reaches a terminal is recorded like his
  keys whoever sent it.
A message counts only when his words call the command (`/workflow ...` or `workflow: ...`, after any @mentions); in a
room the map names with this bot as its doorway (`rooms:` in bots/orca.yaml) the command word is not needed.

It is taken only while Orca is the version and capabilities `px connect orca` recorded (the turn's shape is Orca's own
and undocumented; a terminal session needs no Orca), and once: <home>/state/orca/room/taken/<key>.json (the message id,
or a hash of the record entry) is created exclusively before anything is carried; a repeated or late delivery finds it
and is refused. That file is the evidence the engine records with the answer: room, chat, bot, agent, the key and the
record entry, the time the record holds, his words as delivered, the record file and line, the line's SHA-256 and
Orca's version.

A job belongs to the bot and chat it was started in (<home>/state/orca/room/jobs/<job>.json): answers, the bare words
and status count only there, and a job of another chat is refused, naming both.

His lines: `plan: <request>` (a new job: `px job plan`, the planning seat plans it); `approve`, `send back <words>`,
`stop` (for the one checkpoint waiting among this chat's jobs; with more than one waiting, `<job> vN ...`, and either
may always be named); `status [<job>]`. An answer goes to `px job answer ... --evidence`; the engine takes it only for
the version shown and still waiting, and the chat is told what the engine recorded (the job's record read for a
decision carrying this message; a busy engine records nothing, and the chat is told so with its status and the typed
command). A stop from a chat answers only a version still waiting, under the run's lock; it never stops running work.
Approve is followed by `px job go`, send back by `px job plan <job> --again`.
Stopping running work, retry and everything else stay typed.

notify tells only a job started from a chat: `orca orchestration send --to bot:<bot> --chat <chat> --type handoff
--body-file <notice>`, which wakes the bot there, whose final message is what the chat shows; a job started in a
terminal session cannot be told, and the engine names that notice as not told. Exit 0 when sent (or when the job has
no chat), 1 otherwise; the engine records which.

Limits: the agent runs as the owner with its own tools; an agent that chose to write its own record could forge a turn.
That is cooperative custody, not containment. In a bot's own chat, his turn is told from others by the frames Orca
and its mail put on theirs: a sender that wrote into the chat with no frame at all would read as his."""
import hashlib, json, os, re, sqlite3, subprocess, sys, tempfile, time
from pathlib import Path
HERE = Path(os.path.realpath(__file__, strict=True) if sys.version_info >= (3, 10) else Path(__file__).resolve(strict=True)).parent
TREE = HERE.parents[1]; sys.path.insert(0, str(TREE / "adapters")); sys.path.insert(0, str(TREE / "core/tools")); sys.path.insert(0, str(HERE))
import plainfile  # noqa: E402
import build  # noqa: E402
sys.path.insert(0, str(TREE / "core/engine"))
import home as engine_home  # noqa: E402  (where the home's jobs are: the engine's own reading of the home)

SESSION_ID = re.compile(r"[0-9A-Za-z][0-9A-Za-z_.-]{0,127}")
MESSAGE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
JOB = re.compile(r"[a-z0-9][a-z0-9_-]{0,79}")
CLOSE = "\n</quoted_room_history>\n\n"
HEADER = "Original human instruction (room message {}):\n"
PREAMBLE = re.compile(r'(?m)^You are responding in the shared group "([^"\n]+)" as "([^"\n]+)"\.')
ANSWER = re.compile(r"(?is)^(?:(?!v[0-9]+\s)([a-z0-9][a-z0-9_-]{0,79})\s+)?(?:(v[1-9][0-9]*)\s+)?(approve|stop|send\s+back)(?:\s+(.*))?$")
FORMS = '"plan: <what you want>", "approve", "send back <your words>", "stop" (or "<job> vN approve" and so on), "status"'
TRIGGER = re.compile(r"(?is)\A(?:@\S+\s+)*(?:/workflow\b:?|workflow:)\s*(.*)\Z")
# Orca's own context blocks that may open a turn of a bot's own chat (not his words): a bracketed line, with or without a
# quoted block under it. Anything else that is not his: the frames below, wherever they stand in the turn.
CONTEXT = re.compile(r"\A\s*\[Orca: [^\n]*\]\n(?:<<<\n.*?\n>>>\n)?", re.S)
FRAMES = re.compile(r"^──── From: |From: ORCA:ITEMS|^\[Payload: |^\[Reply: |^\[To answer its sender|<system-reminder>|"
                    r"<task-notification>|^\[Orca: |You are responding in the shared group|<quoted_room_history>|"
                    r"Original human instruction|^Tidy-up:", re.M)


class Refused(Exception):
    pass


def place(home): return Path(home) / "state/orca/room"


def create(path, data):
    """data at path, created exclusively (never over anything, never through a link); False when path exists."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try: fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    except FileExistsError: return False
    with os.fdopen(fd, "wb") as fh: fh.write(data); fh.flush(); os.fsync(fh.fileno())
    return True


def whole_json(path):
    k, raw, _ = plainfile.read(path)
    if k == "absent": return None
    if k != "file": raise Refused(f"{path} is {plainfile.WHAT.get(k, k)}, not a plain file")
    try: return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError): raise Refused(f"{path} is not one JSON document")


def remember(home, job, rec):
    """The room a job came from, written once when the job is started from the room."""
    if not create(place(home) / "jobs" / f"{job}.json", (json.dumps(rec, ensure_ascii=False, indent=1) + "\n").encode()):
        raise Refused(f"job {job} already has a room")


def recalled(home, job):
    rec = whole_json(place(home) / "jobs" / f"{job}.json")
    if rec is not None and not (isinstance(rec, dict) and all(isinstance(rec.get(k), str) and rec[k] for k in ("room", "chat", "doorway"))):
        raise Refused(f"the room record of job {job} is not of the shape this doorway writes")
    return rec


def engine(*args):
    """One `px job` verb, by the engine of this tree (job.py hands itself to the home's engine interpreter)."""
    p = subprocess.run([sys.executable, "-I", "-B", str(TREE / "core/engine/job.py"), *args], capture_output=True,
                       text=True, timeout=600, stdin=subprocess.DEVNULL)
    return p.returncode, (p.stdout + p.stderr).strip()


def gate(home):
    """Orca's version, only when it is the one `px connect orca` recorded (with its capabilities)."""
    rec = whole_json(Path(home) / "state/orca/record.json") or {}
    seen = rec.get("seen") if isinstance(rec, dict) else None
    try: now = build.read_status()
    except build.Stop as e: raise Refused(f"Orca's state cannot be read ({e})")
    if now is None: raise Refused("Orca is not ready")
    if not isinstance(seen, dict) or (seen.get("version"), seen.get("capabilities")) != (now["version"], now["capabilities"]):
        raise Refused(f"Orca is {now['version']}, and the room doorway was checked with "
                      f"{(seen or {}).get('version') or 'no version'}: run px connect orca once the doorway is checked with it")
    return now["version"]


def whoami():
    """(bot name, chat id) of the chat this turn runs in, from Orca's own listing of the bot's chats."""
    try: r = build.orca("bot", "chats")
    except build.Stop as e: raise Refused(f"which chat this is cannot be told ({e})")
    bot, chats = r.get("bot"), r.get("chats")
    if not (isinstance(bot, dict) and isinstance(bot.get("name"), str) and bot["name"] and isinstance(chats, list)
            and all(isinstance(c, dict) and isinstance(c.get("id"), str) and isinstance(c.get("self"), bool) for c in chats)):
        raise Refused("`orca bot chats` answered no envelope of a bot and its chats, each with an id and self")
    mine = [c["id"] for c in chats if c["self"]]
    if len(mine) != 1: raise Refused(f"`orca bot chats` marks {len(mine)} chats as this one")
    return bot["name"], mine[0]


def doorway_room(home, bot, name):
    try:
        t = build.text(Path(home) / "bots/orca.yaml", need=True)
        rooms = build.rooms_of(t, str(Path(home) / "bots/orca.yaml"))
    except build.Stop as e: raise Refused(str(e))
    hits = [r for r in rooms if r["name"] == name and (r.get("doorway") or "").casefold() == bot.casefold()]
    if len(hits) != 1: raise Refused(f"{bot} is not the doorway of the room “{name}” in bots/orca.yaml")
    return hits[0]


def turn_words(text, mid):
    """(room, bot, words) when the text is what Orca delivers for a message the owner typed in a group, else None."""
    i = text.rfind(CLOSE)
    head = HEADER.format(mid)
    if i < 0 or not text[i + len(CLOSE):].startswith(head): return None
    who = PREAMBLE.findall(text[:i])
    if len(who) != 1: return None
    return who[0][0], who[0][1], text[i + len(CLOSE) + len(head):].strip()


def own_words(text):
    """His own words in a turn of a bot's own chat or a terminal session, or None: Orca's known context blocks at its
    start are set aside, and a turn that holds any other frame (mail from a bot or a worker, item mail, a task or
    system notice, a group preamble, quoted history, a memory tidy-up) anywhere is not his."""
    rest = text
    while True:
        m = CONTEXT.match(rest)
        if not m or not m.group(0): break
        rest = rest[m.end():]
    if FRAMES.search(rest): return None
    rest = rest.strip()
    return rest or None


def called(words):
    """The command's own words when the message calls it (`/workflow …` or `workflow: …`, after any @mentions), else None."""
    m = TRIGGER.match(words)
    return m.group(1).strip() if m else None


def parse(words):
    if m := re.match(r"(?is)^plan(?::\s*|\s+)(\S.*)$", words): return ("plan", m.group(1).strip())
    if m := re.match(r"(?i)^status(?:\s+(\S+))?$", words): return ("status", m.group(1))
    m = ANSWER.match(words)
    if not m: raise Refused(f"that line is not one of {FORMS}")
    job, version, word, rest = m.group(1), m.group(2), " ".join(m.group(3).lower().split()), (m.group(4) or "").strip()
    if word != "send back" and rest: raise Refused(f"“{word}” takes no words after it; {FORMS}")
    return ("answer", job, version.lower() if version else None, word, rest)


def where(rec):
    """A job's chat, in his words."""
    if rec["chat"].startswith("terminal:"): return "a terminal session"
    if rec["chat"].startswith("bot-group-member-"): return f"the room “{rec['room']}”"
    return f"{rec['doorway']}'s own chat"


def room_jobs(home, chat, bot):
    """The jobs started in this chat through this bot: their record names both."""
    folder = place(home) / "jobs"
    try: names = plainfile.names(folder) or []
    except plainfile.Unknown as e: raise Refused(f"this chat's jobs cannot be listed ({e})")
    out = []
    for n in sorted(x[:-5] for x in names if x.endswith(".json")):
        rec = recalled(home, n) or {}
        if rec.get("chat") == chat and rec.get("doorway") == bot: out.append(n)
    return out


def his_job(home, job, here):
    """A job named in a message: it must have been started in this chat, through this bot."""
    rec = recalled(home, job) if JOB.fullmatch(job) else None
    if rec is None: raise Refused(f"job {job} was not started in this room")
    if rec["chat"] != here["chat"] or rec["doorway"] != here["doorway"]:
        raise Refused(f"job {job} belongs to {where(rec)}, and your message came from {where(here)}; a chat answers "
                      "only its own jobs")


def recorded(job, mid):
    """The engine's recorded word for this message in the job's record ("approve", "send_back", "stop", "refused"),
    "" when none is there, None when the record cannot be read whole."""
    run = engine_home.jobs() / job
    trace, plain = run / "trace/RESEARCH-TRACE.jsonl", run / "record.jsonl"
    path = trace if plainfile.kind(trace) != "absent" else plain
    try: k, raw, _ = plainfile.read(path)
    except plainfile.Unknown: return None
    if k != "file": return None
    found = ""
    for line in raw.decode("utf-8", "replace").splitlines():
        if not line.strip(): continue
        try: e = json.loads(line)
        except ValueError: return None
        if path == trace: kind, life, c = e.get("entry_type"), e.get("lifecycle"), ((e.get("responses") or [{}])[0] or {}).get("contract") or {}
        else: kind, life, c = e.get("kind"), e.get("lifecycle"), e.get("contract") or {}
        if kind == "decision" and isinstance(c.get("evidence"), dict) and c["evidence"].get("message") == mid: found = life
    return found


def waiting(home, chat, bot):
    rc, out = engine("waiting", "--json")
    try: w = json.loads(out)["waiting"]
    except (ValueError, KeyError, TypeError): raise Refused(f"which jobs wait for your answer cannot be told ({out[-200:]})")
    if rc or not all(isinstance(x, dict) and isinstance(x.get("job"), str) and isinstance(x.get("version"), str) for x in w):
        raise Refused(f"which jobs wait for your answer cannot be told ({out[-200:]})")
    mine = set(room_jobs(home, chat, bot))
    return [x for x in w if x["job"] in mine]


NOT_TIED = ("this turn cannot be tied to this chat by Orca's own record of it, so nothing here is taken as yours; type it "
            "yourself: px job plan, px job answer <job> vN approve, px job status")


def calling_session():
    """(agent kind, session id) as the running agent names its own session to the commands it runs: Claude Code's
    CLAUDE_CODE_SESSION_ID, Codex's CODEX_THREAD_ID. Exactly one must be there, of the shape of an id."""
    c, x = os.environ.get("CLAUDE_CODE_SESSION_ID") or "", os.environ.get("CODEX_THREAD_ID") or ""
    if bool(c) == bool(x): raise Refused(NOT_TIED)
    kind, sid = ("claude", c) if c else ("codex", x)
    if not SESSION_ID.fullmatch(sid): raise Refused(NOT_TIED)
    return kind, sid


def app_session(chat):
    """(provider, the provider session id) Orca's own record names as this chat's newest handle, from its session
    database (agent-session-domain.db in Orca's data folder). Orca's files are only read, never opened by the database
    library: the database, its write-ahead log, and the database again are read whole, the two database reads must be
    the same bytes, and a rollback journal (a write under way) refuses; the copy is queried in a private temporary
    folder with a short timeout. Any error, a change while read, a missing record or a shape not of the kind read here
    is a refusal."""
    data = Path(os.environ.get("ORCA_USER_DATA_PATH") or Path.home() / "Library/Application Support/orca")
    db = data / "agent-session-domain.db"
    try:
        if plainfile.kind(data / "agent-session-domain.db-journal") != "absent": raise Refused(NOT_TIED)
        k1, first, _ = plainfile.read(db)
        kw, wal, _ = plainfile.read(data / "agent-session-domain.db-wal")
        k2, again, _ = plainfile.read(db)
    except plainfile.Unknown: raise Refused(NOT_TIED)
    if not (k1 == k2 == "file" and first == again and kw in ("file", "absent")): raise Refused(NOT_TIED)
    try:
        with tempfile.TemporaryDirectory(prefix="praxis-orca-read-") as tmp:
            copy = Path(tmp) / "agent-session-domain.db"
            copy.write_bytes(first)
            if kw == "file": (Path(tmp) / "agent-session-domain.db-wal").write_bytes(wal)
            con = sqlite3.connect(str(copy), timeout=2.0)
            try:
                con.execute("pragma query_only = on")
                rows = con.execute("select record_json from agent_session_records where session_id = ?", (chat,)).fetchall()
            finally:
                con.close()
    except (sqlite3.Error, OSError): raise Refused(NOT_TIED)
    if len(rows) != 1 or not isinstance(rows[0][0], str): raise Refused(NOT_TIED)
    try: rec = json.loads(rows[0][0])
    except ValueError: raise Refused(NOT_TIED)
    chain = rec.get("providerHandleChain") if isinstance(rec, dict) else None
    if not (isinstance(chain, list) and chain and all(isinstance(h, dict) and isinstance(h.get("handle"), dict)
                                                      and isinstance(h["handle"].get("provider"), str)
                                                      and isinstance(h["handle"].get("sessionId"), str) for h in chain)):
        raise Refused(NOT_TIED)
    at = [h.get("observedAt") for h in chain]
    if not all(isinstance(t, int) for t in at) or len(set(at)) != len(at): raise Refused(NOT_TIED)
    newest = max(chain, key=lambda h: h["observedAt"])
    if rec.get("provider") != newest["handle"]["provider"]: raise Refused(NOT_TIED)
    return newest["handle"]["provider"], newest["handle"]["sessionId"]


def current_turn(kind, sid, cwd):
    """The turn calling now: the newest user turn of the calling session's own record, and nothing older. Claude: the
    transcript <CLAUDE_CONFIG_DIR or ~/.claude>/projects/<folder>/<session>.jsonl, its newest main-chain user entry
    that is not a tool result. Codex: the one record <CODEX_HOME or ~/.codex>/sessions/**/rollout-*-<thread>.jsonl
    whose session_meta names this thread and folder, its newest user message. Each file is read whole. A turn with a
    part the command does not read (an image, or any other kind) is refused, never passed over for an older one."""
    if kind == "claude":
        path = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects" / re.sub(r"[^A-Za-z0-9]", "-", cwd) / f"{sid}.jsonl"
    else:
        base = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"
        try: hits = sorted(base.rglob(f"rollout-*-{sid}.jsonl")) if plainfile.kind(base) == "dir" else []
        except (OSError, plainfile.Unknown): raise Refused("this session's record cannot be listed")
        if len(hits) != 1: raise Refused(NOT_TIED)
        path = hits[0]
    try: k, raw, _ = plainfile.read(path)
    except plainfile.Unknown as e: raise Refused(f"this session's record cannot be read ({e})")
    if k == "absent": raise Refused("no message of yours is in this session's record")
    if k != "file": raise Refused(f"this session's record is {plainfile.WHAT.get(k, k)}, not a plain file read whole")
    lines = raw.split(b"\n")
    turns = []
    for i, line in enumerate(lines, 1):
        if not line.strip(): continue
        try: e = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, ValueError): raise Refused(f"{path}, line {i}, is not one JSON entry")
        if not isinstance(e, dict): continue
        if kind == "codex":
            if i == 1:
                p = e.get("payload") or {}
                if not (e.get("type") == "session_meta" and p.get("id") == sid and p.get("cwd") == cwd): raise Refused(NOT_TIED)
                continue
            p = e.get("payload") or {}
            if not (e.get("type") == "response_item" and p.get("type") == "message" and p.get("role") == "user"): continue
            parts = p.get("content") if isinstance(p.get("content"), list) else None
            ok = bool(parts) and all(isinstance(x, dict) and x.get("type") == "input_text" and isinstance(x.get("text"), str) for x in parts)
            turns.append({"ok": ok, "text": "\n".join(x["text"] for x in parts) if ok else "", "at": e.get("timestamp"),
                          "id": f"codex:{sid}:{i}", "owner_origin": True, "line": i, "raw": line})
        else:
            m = e.get("message")
            if not (e.get("type") == "user" and e.get("isSidechain") is False and isinstance(m, dict) and m.get("role") == "user"): continue
            c = m.get("content")
            if isinstance(c, list) and c and all(isinstance(x, dict) and x.get("type") == "tool_result" for x in c): continue
            ok = e.get("cwd") == cwd and isinstance(e.get("uuid"), str) and (
                isinstance(c, str) or isinstance(c, list) and bool(c) and all(isinstance(x, dict) and x.get("type") == "text" and isinstance(x.get("text"), str) for x in c))
            text = (c if isinstance(c, str) else "\n".join(x["text"] for x in c)) if ok else ""
            turns.append({"ok": ok, "text": text, "at": e.get("timestamp"), "id": f"claude:{e.get('uuid')}",
                          "owner_origin": e.get("promptSource") == "sdk" and e.get("turnOrigin") == "sdk", "line": i, "raw": line})
    if not turns: raise Refused("no message of yours is in this session's record")
    t = turns[-1]
    if not t["ok"] or not isinstance(t["at"], str):
        raise Refused("your newest message here holds a part the command does not read (an image, or another kind), "
                      "so nothing is taken, and no older message is taken instead")
    return {"agent": kind, "session": sid, "text": t["text"], "at": t["at"], "id": t["id"], "owner_origin": t["owner_origin"],
            "transcript": str(path), "line": t["line"], "line_sha256": hashlib.sha256(t["raw"]).hexdigest(),
            "all": [x["text"] for x in turns]}


def here_and_words(home, mid):
    """Where this turn runs, the turn calling now and his words in it, all proven from records: (here, seen, words,
    Orca's version). The calling session must be the one Orca's own record names for the chat it marks as this one;
    in a terminal session (no bot chat) a plan may start from the calling session's own record, and nothing answers."""
    cwd = os.getcwd()
    kind, sid = calling_session()
    try: bot, chat = whoami()
    except Refused: bot = chat = None
    if bot is None:   # no Orca bot chat runs this: a terminal session
        seen = current_turn(kind, sid, cwd)
        words = own_words(seen["text"])
        words = called(words) if words is not None else None
        if words is None: raise Refused("that message does not call /workflow")
        here = {"room": "terminal session", "chat": f"terminal:{sid}", "doorway": "terminal", "agent": kind}
        return here, {**seen, "words": seen["text"].strip()}, words, None
    version = gate(home)
    envchat = os.environ.get("ORCA_AGENT_SESSION_ID")
    if envchat and envchat != chat: raise Refused(NOT_TIED)
    if app_session(chat) != (kind, sid): raise Refused(NOT_TIED)
    seen = current_turn(kind, sid, cwd)
    if chat.startswith("bot-group-member-"):
        if not (mid and MESSAGE.fullmatch(mid)): raise Refused("in a group, the command needs the room message id Orca gave this turn")
        got = turn_words(seen["text"], mid)
        if not got or got[1] != bot: raise Refused(f"room message {mid} is not the message of this turn, as Orca delivered it to {bot}")
        if any((turn_words(t, mid) or (None, None, got[2]))[2] != got[2] for t in seen["all"]):
            raise Refused(f"Orca's record holds room message {mid} with different words")
        here = {"room": got[0], "chat": chat, "doorway": bot, "agent": kind}
        seen = {**seen, "words": got[2], "key": mid}
        words = called(got[2])
        if words is None:
            try: doorway_room(home, bot, got[0])   # a room the map names, with this bot as its doorway: no command word needed
            except Refused: raise Refused("that message does not call /workflow")
            words = got[2]
        return here, seen, words, version
    mine = own_words(seen["text"]) if seen["owner_origin"] else None   # the bot's own chat: no id; this turn, or nothing
    if mine is None: raise Refused("the message of this turn is not one of yours (mail, a notice or Orca's own words)")
    here = {"room": "own chat", "chat": chat, "doorway": bot, "agent": kind}
    words = called(mine)
    if words is None: raise Refused("that message does not call /workflow")
    return here, {**seen, "words": mine}, words, version


def take(home, mid, say):
    here, seen, words, version = here_and_words(home, mid)
    key = seen.get("key") or hashlib.sha256(seen["id"].encode()).hexdigest()[:32]
    action = parse(words)
    when = seen["at"]
    chat, bot = here["chat"], here["doorway"]
    if action[0] == "status":
        if action[1]: his_job(home, action[1], here)
        jobs = [action[1]] if action[1] else room_jobs(home, chat, bot)
        say("\n".join(f"{j}: {engine('status', j)[1]}" for j in jobs) or "No job was started in this chat.")
        return 0
    marker = place(home) / "taken" / f"{key}.json"
    if plainfile.kind(marker) != "absent":
        raise Refused(f"that message was already taken ({marker}); it counts once")
    if action[0] == "answer":
        _, job, v, word, comments = action
        if chat.startswith("terminal:"):
            raise Refused("this is a terminal session: no record can show a message there is yours. To answer, type it "
                          f"yourself: px job answer {job or '<job>'} {v or 'vN'} {word}" + (f" {comments}" if comments else ""))
        if job is not None:
            his_job(home, job, here)
            if v is None:
                w = [x for x in waiting(home, chat, bot) if x["job"] == job]
                if not w: raise Refused(f"job {job} has no checkpoint waiting for your answer")
                v = w[0]["version"]
        else:
            w = [x for x in waiting(home, chat, bot) if v is None or x["version"] == v]
            if len(w) != 1:
                listed = "; ".join(f"“/workflow {x['job']} {x['version']} {word}”" for x in waiting(home, chat, bot))
                raise Refused(f"{len(w)} checkpoints in this chat wait for your answer" +
                              (f"; name one: {listed}" if listed else ""))
            job, v = w[0]["job"], w[0]["version"]
        if word == "stop" and not any(x["job"] == job and x["version"] == v for x in waiting(home, chat, bot)):
            raise Refused(f"job {job} {v} is not waiting for your answer, and a stop of running work is typed: px job stop {job}")
        if comments.startswith("-"):
            raise Refused("your words after “send back” may not start with “-” (they would read as an option)")
    evidence = {"room": here["room"], "chat": chat, "bot": bot, "agent": here["agent"], "message": key,
                "record_entry": seen["id"], "delivered_at": when, "words": seen["words"], "transcript": seen["transcript"],
                "line": seen["line"], "line_sha256": seen["line_sha256"], "orca_version": version, "taken_at": time.time()}
    if action[0] == "plan":
        job = re.sub(r"[^a-z0-9_-]+", "-", action[1].lower()).strip("-")[:40].strip("-") or "job"
        job = f"{job}-{time.strftime('%Y%m%d-%H%M%S')}"
        evidence["action"] = {"plan": job}
    else:
        evidence["action"] = {"answer": job, "version": v, "word": word}
    if not create(marker, (json.dumps(evidence, ensure_ascii=False, indent=1) + "\n").encode()):
        raise Refused(f"that message was already taken ({marker}); it counts once")
    if action[0] == "plan":
        request = place(home) / "requests" / f"{key}.md"
        if not create(request, (action[1] + "\n").encode()): raise Refused(f"{request} exists already")
        remember(home, job, {"room": here["room"], "chat": chat, "doorway": bot, "agent": here["agent"], "message": key,
                             "t": time.time()})
        rc, out = engine("plan", str(request), "--id", job)
        say(f"Job {job}: {out} Taken from your message {key} ({when}).")
        return 0 if rc == 0 else 1
    rc, out = engine("answer", job, v, *word.split(), *([comments] if comments else []), "--evidence", str(marker))
    if out.startswith("refused"):
        raise Refused(f"the engine refused it for job {job} {v}: {out[len('refused: '):] if out.startswith('refused: ') else out}")
    got = recorded(job, key)   # what the engine recorded, not what a command printed: a busy engine records nothing
    if got != {"approve": "approve", "send back": "send_back", "stop": "stop"}[word]:
        _, now = engine("status", job)
        typed = f"px job answer {job} {v} {word}" + (f" {comments}" if comments else "")
        raise Refused(f"the engine did not record your answer for job {job} {v} (it said: {out or 'nothing'}); its own "
                      f"status: {now.rstrip('.')}. Your message counts once; to answer, type: {typed}")
    head = f"Job {job}: {v} " + {"approve": "approved", "send back": "sent back with your words", "stop": "stopped"}[word] + \
        f" by your message {key} ({when})."
    if word == "approve":
        rc, more = engine("go", job)
    elif word == "send back":
        rc, more = engine("plan", job, "--again")
    else:
        rc, more = 0, out
    say(f"{head} {more}")
    return 0


def notify(home, path, say):
    n = whole_json(Path(path))
    if not (isinstance(n, dict) and all(isinstance(n.get(k), str) and n[k] for k in ("job", "key", "kind", "words"))):
        raise Refused(f"{path} is not a notice of the engine's shape (job, key, kind, words)")
    rec = recalled(home, n["job"])
    if rec is None:
        say(f"job {n['job']} was not started in a room: there is no room to tell")
        return 0
    if rec["chat"].startswith("terminal:"):
        raise Refused(f"job {n['job']} was started in a terminal session, which no notice can reach; px job status {n['job']} says where it stands")
    gate(home)
    words = f"Notice for job {n['job']} (from the engine, not an answer): {n['words']}"
    if n["kind"] == "checkpoint":
        v = n["key"].split("-", 1)[1]
        words += (f" Answer here with one line: “/workflow approve”, “/workflow send back <your words>” or “/workflow stop”; "
                  f"when more than one job is waiting, “/workflow {n['job']} {v} approve” and so on.")
    body = (f"{words}\n\nPost the notice above as your final message in this chat, word for word, and nothing else. It "
            "is not a message from your owner: do not run px job take for it.\n")
    out = place(home) / "outbox" / f"{n['job']}-{n['key']}-{time.time_ns()}.md"
    if not create(out, body.encode()): raise Refused(f"{out} exists already")
    try:
        p = subprocess.run(["orca", "orchestration", "send", "--to", f"bot:{rec['doorway']}", "--chat", rec["chat"],
                            "--type", "handoff", "--subject", f"Job {n['job']}: {n['kind']}", "--body-file", str(out)],
                           capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        raise Refused(f"`orca orchestration send` cannot be run ({e})")
    if p.returncode:
        raise Refused(f"`orca orchestration send` failed (exit {p.returncode}): {(p.stderr or p.stdout).strip()[-300:]}")
    say(f"told {where(rec)} through {rec['doorway']}")
    return 0


def main(argv, say=print):
    a = list(argv)
    home = Path(os.environ.get("PRAXIS_HOME") or "~/Praxis").expanduser()
    if "--home" in a:
        i = a.index("--home"); home = Path(a[i + 1]).expanduser(); del a[i:i + 2]
    if not (a[:1] == ["take"] and len(a) in (1, 2) or a[:1] == ["notify"] and len(a) == 2):
        say(__doc__); return 2
    os.environ["PRAXIS_HOME"] = str(home)
    try:
        return take(home, a[1] if len(a) == 2 else None, say) if a[0] == "take" else notify(home, a[1], say)
    except (Refused, build.Stop, plainfile.Unknown) as e:
        say(f"Not taken: {e}. Nothing was recorded as your answer." if a[0] == "take" else f"not told: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
