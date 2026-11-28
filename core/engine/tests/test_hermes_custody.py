"""Custody on the Hermes route. A process started by a Hermes agent's tool does not carry the execution's custody mark: Hermes runs tools in its
gateway, which never had the client's environment. Hermes offers one boundary that does carry it: a profile's terminal.client_env_passthrough. Its client sends the listed names with
session.create, and the gateway binds them to that session alone and puts them in the environment of every tool
process of the session. These tests use the engine's actual functions, with in-memory answers from the programs, made-up
Hermes records and the suites' fake programs. Nothing real is started and no credential file is named.

    PYTHON -I -B core/engine/tests/test_hermes_custody.py [NAME ...]               (the engine's interpreter, with Burr)
    PYTHON -I -B core/engine/tests/test_hermes_custody.py --core DIR [NAME ...]    against another copy of core/engine
Outputs: PRAXIS_ENGINE_TEST_OUT/hermes-custody/<core>/<test>.json.

t1  the route refuses to admit a Hermes piece unless the profile passes the custody mark to its tools; nothing starts
t2  the gateway's own record of the session's frozen client environment (state.db state_meta) is read to tell
    whether the session took this execution's mark: carried, another value, none, a remote client, no record
t3  an admitted attempt whose session did not take the mark stays unknown: through observation, collection, the
    driver's confirmation, a restart, the principal's retry and the apply gate; an ordinary completion never closes it
t4  the lookup limit: an unmarked detached child that leaves the work folder and names it nowhere is neither owned nor
    ambiguous for routes.found(); with the mark it is owned (live processes, bounded, the test's own)
t5  the fake gateway end to end: with the setting, the tool child of a Hermes piece that escapes the work folder
    carries the mark and the route's stop ends it, leaving an unrelated helper alone; without it, nothing starts
"""
import contextlib, hashlib, io, json, os, signal, sqlite3, subprocess, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARGS = sys.argv[1:]
CORE = Path(ARGS[ARGS.index("--core") + 1]).resolve() if "--core" in ARGS else HERE.parent
ONLY = {a for i, a in enumerate(ARGS) if a != "--core" and (i == 0 or ARGS[i - 1] != "--core")}
sys.path.insert(0, str(HERE))
import testhome  # noqa: E402

ROOT = testhome.out_root() / "hermes-custody-home"
OUT = testhome.out_root() / "hermes-custody" / ("live" if CORE == HERE.parent else CORE.parent.parent.name)
for old in (OUT, ROOT):  # an earlier run's folders are moved aside, never deleted
    if old.exists():
        (old.parent / "_archive").mkdir(parents=True, exist_ok=True)
        old.rename(old.parent / "_archive" / f"{old.name}-{time.time_ns()}")
OUT.mkdir(parents=True)
HOME = testhome.make(ROOT)
os.environ["PATH"] = f"{HERE / 'fakes/bin'}:{os.environ['PATH']}"  # nothing real can be reached by name
os.environ["FAKE_DIR"] = str(ROOT / "fake")
(ROOT / "fake").mkdir(exist_ok=True)
os.environ.pop("PRAXIS_ENGINE_CUSTODY", None)
sys.path.insert(0, str(CORE))
import driver, launch, home as H  # noqa: E402,E401
import job, routes as R  # noqa: E402,E401

CUSTODY = "PRAXIS_ENGINE_CUSTODY"
POLICY = "gateway.local_policy.v1:"  # Hermes's key for a local session's frozen launch policy
EX = CORE / "examples"
SMALL = json.loads((EX / "research-small.json").read_text())
SMALL["settings"]["ledger"] = "off"
CAT = json.loads((EX / "catalogue.json").read_text())
PY = sys.executable


@contextlib.contextmanager
def patched(obj, name, value):
    had = hasattr(obj, name)
    old = getattr(obj, name, None)
    setattr(obj, name, value)
    try:
        yield
    finally:
        if had:
            setattr(obj, name, old)
        else:
            delattr(obj, name)


def quiet(fn, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            code = fn(*a, **k)
        except SystemExit as exc:
            code = f"SystemExit: {exc}"
    return code, buf.getvalue().strip()


def read(p):
    return json.loads(p.read_text()) if p.is_file() else None


def record(name, c):
    failed = [k for k, v in c.items() if k.startswith("assert_") and not v]
    (OUT / f"{name}.json").write_text(json.dumps({**c, "failed": failed}, indent=1, default=str))
    print(f"{name}: ok={not failed}" + (f" failed={failed}" if failed else ""), flush=True)
    return not failed


class Proc:
    pid = 0

    def poll(self):
        return None


# ---- made-up Hermes records ----------------------------------------------------------------------------------------
def hermes_home(folder: Path, sid: str, client_env, remote=None, policy_row=True, table=True) -> Path:
    """A profile home with the state.db rows the route reads: the session (one-shot, ended turn, one anthropic call)
    and, in state_meta, the gateway's frozen launch policy of the session with its client environment."""
    folder.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(folder / "state.db")
    con.executescript(
        "create table sessions (id text, source text, model text, cwd text, started_at real, tool_call_count int, "
        "tool_names text, billing_provider text, api_call_count int, parent_session_id text, runtime_generation int);"
        "create table session_model_usage (session_id text, model text, billing_provider text, task text, "
        "api_call_count int);"
        "create table session_admissions (seq integer primary key autoincrement, target_session_id text, status text, "
        "outcome text, generation int, payload_json text);")
    con.execute("insert into sessions values (?, 'oneshot', 'claude-alpha-1-0', '', ?, 1, 'terminal', 'anthropic', 2, "
                "null, 1)", (sid, time.time()))
    con.execute("insert into session_model_usage values (?, 'claude-alpha-1-0', 'anthropic', '', 2)", (sid,))
    con.execute("insert into session_admissions (target_session_id, status, outcome, generation, payload_json) values "
                "(?, 'terminal', 'completed', 1, '{}')", (sid,))
    if table:
        con.execute("create table state_meta (key text primary key, value text)")
        if policy_row:
            policy = {"source": "oneshot", **({"client_env_json": json.dumps(client_env)} if client_env is not None
                                              else {}), **({"client_env_remote": remote} if remote is not None else {})}
            con.execute("insert into state_meta values (?, ?)", (POLICY + sid, json.dumps({"session_id": sid,
                                                                                         "policy": policy})))
    con.commit()
    con.close()
    (folder / "logs").mkdir(exist_ok=True)
    (folder / "logs/agent.log").write_text("")
    return folder


def hermes_records(a: Path, task: dict, sid: str, mark: str, prof: Path, exit_ok=True) -> Path:
    """The engine's records of a Hermes execution that ran to its end: launch.json (its custody mark, the session
    bound), the wrapper's attestation and exit receipt, its deliverable."""
    rec = Path(task["records"])
    rec.mkdir(parents=True, exist_ok=True)
    Path(task["work"]).mkdir(parents=True, exist_ok=True)
    (rec / "launch.json").write_text(json.dumps({
        "execution": task["execution"], "route": "hermes-opus", "route_config": {"program": "hermes"},
        "command": ["hermes", "-z", "<brief>"], "env_set": {}, "started": time.time() - 30, "task": task,
        "custody": mark, "work_resolved": task["work_resolved"],
        "hermes": {"profile": "made-up-profile", "profile_home": str(prof), "session": sid, "tag": "praxis-made-up"}}))
    Path(task["output"]).write_text("a made-up deliverable\n")
    (rec / "attestation.json").write_text(json.dumps({"model": task["model"], "account": task["account"]}))
    if exit_ok:
        (rec / "exit.json").write_text(json.dumps({"execution": task["execution"], "exit_status": 0, "result": {
            "outcome": "ok", "output": task["output"], "model": task["model"], "account": task["account"]}}))
    return rec


def a_task(base: Path, nid="research_a") -> dict:
    work = base / "work"
    return {"execution": f"{nid}-{hashlib.sha256(str(base).encode()).hexdigest()[:12]}-a1", "node": nid,
            "route": "hermes-opus", "model": "claude-alpha-1-0", "account": "work", "seat": "Literature research",
            "purpose": "A made-up purpose.", "skills": [], "work": str(work), "work_resolved": str(work.resolve()),
            "records": str(base / "engine"), "output": str(work / "notes.md"), "inputs": {}, "round": 1,
            "deliverable": {"name": "notes.md", "done": "a made-up done rule"}, "choices": None, "item": None,
            "inspection": False, "suggested_tools": []}


# ---- 1. the route refuses to admit a Hermes piece unless the profile passes the mark to its tools ----------------
def programs(passthrough, signin="anthropic-oauth-1"):
    """In-memory answers of `hermes` for the route's preflight (config path, hooks, skills, the passthrough list,
    the sign-in pool). `passthrough`: a JSON text, or None for a config get that fails."""
    prof = ROOT / "t1-profile"
    prof.mkdir(exist_ok=True)
    asked = []

    def fake_run(argv, timeout=60, env=None, cwd=None):
        asked.append(list(map(str, argv)))
        line = " ".join(map(str, argv))
        if "config path" in line:
            return subprocess.CompletedProcess(argv, 0, f"{prof / 'config.yaml'}\n", "")
        if "config get hooks" in line:
            return subprocess.CompletedProcess(argv, 0, f"pre_tool_call:\n  - command: python3 {R.GUARD}\n"
                                                        "    fail_closed: true\n", "")
        if "client_env_passthrough" in line:
            if passthrough is None:
                return subprocess.CompletedProcess(argv, 1, "", "Error: the configuration could not be read")
            return subprocess.CompletedProcess(argv, 0, passthrough + "\n", "")
        if "auth list anthropic" in line:
            return subprocess.CompletedProcess(argv, 0, f"anthropic (1 credentials):\n  #1  {signin}  oauth ←\n", "")
        return subprocess.CompletedProcess(argv, 0, "", "")
    return fake_run, asked


def t1_unqualified_refused():
    c = {}
    for label, passthrough in (("empty", "[]"), ("other_names", '["GEM_HOME"]'), ("unreadable", None),
                               ("listed", json.dumps([CUSTODY, "GEM_HOME"]))):
        base = OUT / f"t1-{label}"
        task = a_task(base)
        Path(task["work"]).mkdir(parents=True)
        fake_run, asked = programs(passthrough)
        spawned = []
        with patched(R, "run", fake_run), patched(R.subprocess, "Popen", lambda *a, **k: spawned.append(a) or Proc()):
            try:
                handle = R.Hermes().start(task)
                said = "started"
            except R.Refused as exc:
                handle, said = None, str(exc)
        rec = Path(task["records"])
        c[f"{label}_said"], c[f"{label}_asked"] = said, asked
        c[f"{label}_launch"] = read(rec / "launch.json")
        if label == "listed":
            c["assert_listed_is_admitted"] = handle is not None and len(spawned) == 1
            c["assert_listed_records_how_custody_is_carried"] = \
                ((c["listed_launch"] or {}).get("hermes") or {}).get("custody", {}).get("via") == \
                "terminal.client_env_passthrough"
        else:
            c[f"assert_{label}_refused_as_unqualified"] = handle is None and "custody" in said and \
                "client_env_passthrough" in said and "nothing was started" in said
            c[f"assert_{label}_nothing_started_or_written"] = not spawned and not (rec / "launch.json").exists() and \
                not (rec / "wrapper.json").exists() and not (Path(task["work"]) / "brief.md").exists()
    return record("t1_unqualified_refused", c)


# ---- 2. what the gateway froze for the session: does it carry this execution's mark? ----------------------------
def t2_custody_attested():
    c = {}
    mark, sid = "made-up-custody-of-this-execution", "local-made-up-session"
    cases = {"carried": dict(client_env={"PATH": "/usr/bin", CUSTODY: mark}),
             "another_execution": dict(client_env={CUSTODY: "made-up-custody-of-another"}),
             "not_sent": dict(client_env={"PATH": "/usr/bin"}),
             "no_client_env": dict(client_env=None),
             "remote_client": dict(client_env={CUSTODY: mark}, remote=True),
             "no_policy_row": dict(client_env=None, policy_row=False),
             "no_table": dict(client_env=None, table=False)}
    for label, kw in cases.items():
        prof = hermes_home(OUT / f"t2-{label}", sid, **kw)
        launch_rec = {"custody": mark, "hermes": {"profile_home": str(prof), "session": sid}}
        ok, words = R.Hermes().custody(launch_rec, sid)
        c[label] = {"carried": ok, "words": words}
    broken = OUT / "t2-unreadable"
    broken.mkdir()
    (broken / "state.db").write_text("not a database")
    c["unreadable"] = dict(zip(("carried", "words"), R.Hermes().custody(
        {"custody": mark, "hermes": {"profile_home": str(broken), "session": sid}}, sid)))
    no_mark = R.Hermes().custody({"hermes": {"profile_home": str(OUT / "t2-carried"), "session": sid}}, sid)
    c["launch_without_mark"] = {"carried": no_mark[0], "words": no_mark[1]}
    c["assert_carried"] = c["carried"]["carried"] is True
    for label in ("another_execution", "not_sent", "no_client_env", "remote_client", "launch_without_mark"):
        c[f"assert_{label}_is_not_carried"] = c[label]["carried"] is False
    for label in ("no_policy_row", "no_table", "unreadable"):
        c[f"assert_{label}_cannot_be_told"] = c[label]["carried"] is None
    return record("t2_custody_attested", c)


# ---- 3. an admitted attempt whose session did not take the mark stays unknown ------------------------------------
class HermesDone(R.Hermes):
    """The actual Hermes route with only start and stop replaced: start leaves the records of a piece that ran to its
    end (its session bound, its turn ended, an ok receipt) in a profile home whose state.db says whether the session
    took the mark; stop writes what a stop writes (stop.json, stopped.json from the route's own observer) without any
    program. wait, collect, reconcile, observe and left_words are the route's own."""

    def __init__(self, carried: bool, program=None):
        super().__init__(program)
        self.carried, self.calls = carried, []

    def start(self, task):
        self.calls.append(("start", task["execution"]))
        a = Path(task["records"]).parent
        sid = "local-" + hashlib.sha256(task["execution"].encode()).hexdigest()
        mark = "made-up-custody-" + task["execution"]
        prof = hermes_home(a / "hermes-home", sid, {CUSTODY: mark} if self.carried else {"PATH": "/usr/bin"})
        rec = hermes_records(a, task, sid, mark, prof)
        return {"records": rec, "child": None, "execution": task["execution"]}

    def stop(self, task):
        self.calls.append(("stop", task["execution"]))
        rec = Path(task["records"])
        (rec / "stop.json").write_text(json.dumps({"execution": task["execution"], "t": time.time()}))
        left = self.left_running(rec, read(rec / "launch.json") or {})
        (rec / "stopped.json").write_text(json.dumps({"confirmed_ended": not left, "still_running": left}))

    def count(self, what):
        return sum(1 for w, _ in self.calls if w == what)


def run_folder(name):
    run = OUT / name
    (run / "materials").mkdir(parents=True)
    (run / "materials/question.md").write_text("A made-up question.\n")
    (run / "graph.json").write_text(json.dumps(SMALL, indent=1))
    (run / "catalogue.json").write_text(json.dumps(CAT, indent=1))
    return run


def t3_incomplete_custody_stays_unknown():
    c = {}
    for label, carried in (("not_carried", False), ("carried", True)):
        d = HermesDone(carried)
        run = run_folder(f"t3-{label}")
        r = driver.Run(run, {x: d for x in launch.ROUTES})
        r.rec.log("run", "start", "started")
        state = driver.fresh()
        rec = r.run_node(r.shape.nodes["research_a"], state, 1)
        a = next((run / "work/research_a").glob("*/attempt-1"))
        task = read(a / "attempt.json")["task"]
        c[f"{label}_result"] = rec
        c[f"{label}_observed"] = d.observe(Path(task["records"]))
        c[f"{label}_collected"] = d.collect({"records": Path(task["records"]), "child": None,
                                             "execution": task["execution"]})
        if carried:
            c["assert_carried_completes_ok"] = rec["status"] == "ok" and read(a / "ended.json") == {"status": "ok"}
            c["assert_carried_observed_finished"] = c["carried_observed"] == ("finished", [])
            c["assert_carried_gate_clear"] = job.open_items(run) == []
            continue
        obs_state, obs_left = c["not_carried_observed"]
        c["assert_observed_unknown_not_finished"] = obs_state == "unknown" and any(
            "custody" in x for x in obs_left)
        c["assert_collection_refuses_the_ok_receipt"] = c["not_carried_collected"].get("outcome") == "failed" and \
            "custody" in c["not_carried_collected"].get("error", "")
        c["assert_ordinary_completion_does_not_close_it"] = rec["status"] == "not_stopped" and \
            not (a / "ended.json").exists() and (a / "not-stopped.json").is_file() and \
            not (run / "results/research_a").exists()
        # a restart: the next go looks again and starts nothing for it
        again = r.run_node(r.shape.nodes["research_a"], state, 1)
        c["restart_result"] = again
        c["assert_restart_keeps_it_open_and_starts_nothing"] = again["status"] == "not_stopped" and d.count("start") == 1 \
            and not (a / "ended.json").exists()
        c["gate_before_retry"] = [x[2] for x in job.open_items(run)]
        c["assert_gate_blocks_while_open"] = bool(c["gate_before_retry"])
        # the principal's retry closes the attempt on the principal's word; its custody is still not shown, so the gate still counts it
        c["retry"] = r.retry("research_a")
        c["ended_after_retry"] = read(a / "ended.json")
        c["gate_after_retry"] = job.open_items(run)
        c["assert_retry_closes_it_abandoned"] = (c["ended_after_retry"] or {}).get("status") == "abandoned"
        c["assert_gate_still_blocks_after_retry"] = any(str(a) == str(f) for _, f, _, _ in c["gate_after_retry"]) and \
            "custody" in json.dumps(c["gate_after_retry"], default=str)
    # an attempt closed as an ordinary completion (as an engine without custody marks would have closed it): still counted
    base = OUT / "t3-closed-before/work/research_a/0123456789abcdef/attempt-1"
    task = a_task(base)
    sid = "local-closed-before"
    prof = hermes_home(base / "hermes-home", sid, {"PATH": "/usr/bin"})
    hermes_records(base, task, sid, "made-up-custody-closed", prof)
    (base / "attempt.json").write_text(json.dumps({"task": task, "started": time.time() - 30}))
    (base / "ended.json").write_text(json.dumps({"status": "ok"}))
    c["closed_before_items"] = job.open_items(OUT / "t3-closed-before")
    c["assert_an_attempt_closed_ok_without_custody_is_still_counted"] = bool(c["closed_before_items"]) and \
        "custody" in json.dumps(c["closed_before_items"], default=str)
    return record("t3_incomplete_custody_stays_unknown", c)


# ---- 4. the lookup limit: an unmarked child that leaves the work folder and names it nowhere -------------------
ESCAPE = r'''import os, sys, time
out, mode = sys.argv[1], sys.argv[2]
if mode == "escape":
    here = {os.getcwd(), os.path.realpath(os.getcwd())}
    env = {k: v for k, v in os.environ.items() if not any(h in v for h in here)}
    os.chdir("/")
    os.execve(sys.executable, [sys.executable, os.path.abspath(__file__), out, "escaped"], env)
if os.fork():
    os._exit(0)
os.setsid()
if os.fork():
    os._exit(0)
fd = os.open(os.devnull, os.O_RDWR)
for k in (0, 1, 2):
    os.dup2(fd, k)
with open(out + ".pid", "w") as f:
    f.write(str(os.getpid()))
end = time.time() + 60
while time.time() < end and os.path.exists(out + ".pid"):
    time.sleep(0.5)
'''


def detached(script: Path, out: Path, cwd: Path, env: dict, mode: str) -> int:
    subprocess.run([PY, str(script), str(out), mode], cwd=cwd, env=env, timeout=30, stdin=subprocess.DEVNULL)
    end = time.time() + 10
    while not Path(f"{out}.pid").is_file() and time.time() < end:
        time.sleep(0.05)
    return int(Path(f"{out}.pid").read_text())


def t4_escaped_unmarked_child():
    """What routes.found() can see. Live processes, each the test's own, each ending within 60 s by itself (and at
    once when its .pid file is removed, which is how the test ends them: no signal is sent)."""
    c = {}
    base = OUT / "t4"
    work = base / "attempt-1/work"
    work.mkdir(parents=True)
    script = base / "child.py"
    script.write_text(ESCAPE)
    task = {"work": str(work), "work_resolved": str(work.resolve())}
    mark = "made-up-custody-t4"
    since = time.time() - 1
    plain = {k: v for k, v in os.environ.items() if k != CUSTODY}
    env_pwd = {**plain, "PWD": str(work)}
    pids = {"unmarked_escapee": detached(script, base / "unmarked-escapee", work, env_pwd, "escape"),
            "marked_escapee": detached(script, base / "marked-escapee", work, {**env_pwd, CUSTODY: mark}, "escape"),
            "unmarked_in_folder": detached(script, base / "unmarked-in-folder", work, env_pwd, "stay")}
    time.sleep(0.5)
    try:
        cwd = {}
        for k, p in pids.items():
            got = subprocess.run(["lsof", "-a", "-d", "cwd", "-p", str(p), "-Fn"], capture_output=True, text=True).stdout
            cwd[k] = next((l[1:] for l in got.splitlines() if l.startswith("n")), None)
        c["cwd"], c["pids"] = cwd, pids
        env_of = {k: subprocess.run(["ps", "-wwE", "-o", "command=", "-p", str(p)], capture_output=True,
                                    text=True).stdout for k, p in pids.items()}
        c["assert_escapees_left_the_folder_and_name_it_nowhere"] = all(
            cwd[k] == "/" and str(work) not in env_of[k] for k in ("unmarked_escapee", "marked_escapee"))
        with R.observing():
            owned, ambiguous = R.found(task, since, mark)
        c["owned"], c["ambiguous"] = owned, ambiguous
        c["assert_unmarked_escapee_is_neither_owned_nor_ambiguous"] = pids["unmarked_escapee"] not in owned and \
            pids["unmarked_escapee"] not in ambiguous
        c["assert_marked_escapee_is_owned"] = pids["marked_escapee"] in owned
        c["assert_unmarked_child_in_the_folder_is_ambiguous_only"] = pids["unmarked_in_folder"] in ambiguous and \
            pids["unmarked_in_folder"] not in owned
    finally:
        for name in ("unmarked-escapee", "marked-escapee", "unmarked-in-folder"):
            with contextlib.suppress(OSError):
                (base / f"{name}.pid").rename(base / f"{name}.pid.done")  # moved, not deleted: the child ends itself
        end = time.time() + 10
        while time.time() < end and any(subprocess.run(["ps", "-p", str(p)], capture_output=True).returncode == 0
                                        for p in pids.values()):
            time.sleep(0.2)
    c["assert_the_tests_children_ended"] = all(subprocess.run(["ps", "-p", str(p)], capture_output=True).returncode
                                               for p in pids.values())
    return record("t4_escaped_unmarked_child", c)


# ---- 5. the fake gateway end to end -------------------------------------------------------------------------------
def behaviour(update: dict):
    f = ROOT / "fake/behaviour.json"
    b = read(f) or {}
    b.update(update)
    f.write_text(json.dumps(b, indent=1))


def t5_fake_gateway():
    c = {}
    script = OUT / "t5-child.py"
    script.write_text(ESCAPE)
    for label, passthrough in (("listed", [CUSTODY]), ("not_listed", [])):
        base = OUT / f"t5-{label}"
        task = a_task(base, "research_a")
        Path(task["work"]).mkdir(parents=True)
        out = base / "tool-escapee"
        behaviour({"_hermes_client_env_passthrough": passthrough,
                   "research_a": {"sleep": 40, "probe_heartbeat": f"{PY} {script} {out} escape"}})
        helper = None
        try:
            handle = R.Hermes().start(task)
        except R.Refused as exc:
            handle, c[f"{label}_refused"] = None, str(exc)
        try:
            if label == "not_listed":
                c["assert_not_listed_refused_before_anything_started"] = handle is None and \
                    not (Path(task["records"]) / "launch.json").exists() and "custody" in c.get(f"{label}_refused", "")
                continue
            end = time.time() + 30
            while not Path(f"{out}.pid").is_file() and time.time() < end:
                time.sleep(0.2)
            child = int(Path(f"{out}.pid").read_text())
            launch_rec = read(Path(task["records"]) / "launch.json")
            env = subprocess.run(["ps", "-wwE", "-o", "command=", "-p", str(child)], capture_output=True,
                                 text=True).stdout
            c["child_mark"] = next((w for w in env.split() if w.startswith(CUSTODY + "=")), None)
            c["assert_tool_child_carries_the_mark"] = c["child_mark"] == f"{CUSTODY}={launch_rec['custody']}"
            sid = R.Hermes().session(launch_rec)
            c["custody"] = R.Hermes().custody(launch_rec, sid) if sid else None
            c["assert_session_record_carries_the_mark"] = bool(c["custody"]) and c["custody"][0] is True
            helper = detached(script, base / "unrelated-helper", Path(task["work"]),
                              {k: v for k, v in os.environ.items() if k != CUSTODY}, "stay")
            R.Hermes().stop(task)
            c["stopped"] = read(Path(task["records"]) / "stopped.json")
            c["assert_stop_ended_the_escaped_tool_child"] = subprocess.run(
                ["ps", "-p", str(child)], capture_output=True).returncode == 1
            c["assert_unrelated_helper_untouched"] = subprocess.run(["ps", "-p", str(helper)],
                                                                    capture_output=True).returncode == 0
            c["assert_stop_not_confirmed_while_the_helper_runs"] = (c["stopped"] or {}).get("confirmed_ended") is False
        finally:
            for name in ("unrelated-helper", "tool-escapee"):
                with contextlib.suppress(OSError):
                    (base / f"{name}.pid").rename(base / f"{name}.pid.done")
            time.sleep(1.5)
            if handle is not None:
                c["after_helper"] = R.Hermes().observe(Path(task["records"]))
    c["assert_after_the_helper_ended_nothing_is_left"] = (c.get("after_helper") or ("?",))[0] in ("finished", "unknown") \
        and not [x for x in (c.get("after_helper") or ("", []))[1] if "work folder" in x]
    return record("t5_fake_gateway", c)


TESTS = [t1_unqualified_refused, t2_custody_attested, t3_incomplete_custody_stays_unknown, t4_escaped_unmarked_child,
         t5_fake_gateway]

if __name__ == "__main__":
    t0, results = time.time(), {}
    for t in TESTS:
        if ONLY and t.__name__ not in ONLY:
            continue
        try:
            results[t.__name__] = t()
        except BaseException as exc:  # noqa: BLE001 - a test that crashes has failed; the suite goes on
            if isinstance(exc, KeyboardInterrupt):
                raise
            results[t.__name__] = False
            print(f"{t.__name__}: ok=False crashed: {exc!r}"[:1500], flush=True)
    passed = sum(results.values())
    (OUT / "summary.json").write_text(json.dumps(results, indent=1))
    print(f"{passed}/{len(results)} passed in {time.time() - t0:.0f} s (core: {CORE})")
    sys.exit(0 if passed == len(results) else 1)
