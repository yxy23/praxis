"""Failure paths of a planning seat's ending, the read-only gate and the OpenAI identity, reproduced with the engine's actual
functions, called in memory with doubles for the launchers, the process table and the programs. Nothing real is
started (the fake programs are first on PATH all the same) and no credential file is named.

    PYTHON -I -B core/engine/tests/test_endings_and_gate.py [NAME ...]               (the engine's interpreter, with Burr)
    PYTHON -I -B core/engine/tests/test_endings_and_gate.py --core DIR [NAME ...]    against another copy of core/engine (one
                                                                           without a correction fails its test)
Outputs: PRAXIS_ENGINE_TEST_OUT/endings-and-gate/<core>/<test>.json.
"""
import contextlib, hashlib, io, json, os, subprocess, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARGS = sys.argv[1:]
CORE = Path(ARGS[ARGS.index("--core") + 1]).resolve() if "--core" in ARGS else HERE.parent
ONLY = {a for i, a in enumerate(ARGS) if a != "--core" and (i == 0 or ARGS[i - 1] != "--core")}
TREE = CORE.parent.parent
sys.path.insert(0, str(HERE))
import testhome  # noqa: E402

ROOT = testhome.out_root() / "endings-and-gate-home"
OUT = testhome.out_root() / "endings-and-gate" / ("live" if CORE == HERE.parent else CORE.parent.parent.name)
for old in (OUT, ROOT):  # an earlier run's folders are moved aside, never deleted
    if old.exists():
        (old.parent / "_archive").mkdir(parents=True, exist_ok=True)
        old.rename(old.parent / "_archive" / f"{old.name}-{time.time_ns()}")
OUT.mkdir(parents=True)
HOME = testhome.make(ROOT)
os.environ["PATH"] = f"{HERE / 'fakes/bin'}:{os.environ['PATH']}"  # nothing real can be reached by name
os.environ["FAKE_DIR"] = str(ROOT / "fake")
(ROOT / "fake").mkdir(exist_ok=True)
sys.path.insert(0, str(CORE))
import driver, launch, home as H  # noqa: E402,E401
import job, plan as P, routes as R, catalogue as C  # noqa: E402,E401

EX = CORE / "examples"
SMALL = json.loads((EX / "research-small.json").read_text())
SMALL["settings"]["ledger"] = "off"
CAT = json.loads((EX / "catalogue.json").read_text())
REACHABLE = {**json.loads(json.dumps(CAT)), "built_at": "made up"}
for _m in REACHABLE["models"].values():
    _m["reachable_now"] = True
    for _r in _m.get("runs_on", []):
        _r["reachable"] = True


# ---- doubles ------------------------------------------------------------------------------------------------------
class Seat:
    """An in-memory launcher for the planning seat. start admits it (launch.json) and it runs; wait says it is done
    at once (`done`) or never; collect returns `result` whether or not it still runs (the case: a real
    Route.collect returns failed while its wrapper is still running); stop ends it unless `stubborn`; reconcile says
    running while it runs, else finished."""

    def __init__(self, result=None, stubborn=False, done=True, output=None, finished=False):
        self.result, self.stubborn, self.done, self.output = result, stubborn, done, output
        self.finished = finished  # the seat ends at once by itself (its exit receipt is written)
        self.calls, self.alive = [], {}

    def count(self, what):
        return sum(1 for w, _ in self.calls if w == what)

    def start(self, task):
        self.calls.append(("start", task["execution"]))
        rec = Path(task["records"])
        rec.mkdir(parents=True, exist_ok=True)
        (rec / "launch.json").write_text(json.dumps({"execution": task["execution"]}))
        if self.output is not None:
            Path(task["output"]).write_text(self.output)
        self.alive[task["execution"]] = not self.finished
        if self.finished:
            (rec / "exit.json").write_text(json.dumps({"execution": task["execution"]}))
        return {"execution": task["execution"], "records": rec, "task": task}

    def wait(self, h, seconds):
        self.calls.append(("wait", h["execution"]))
        if self.done or self.count("wait") > 400:  # never waits for ever: a test must not hang
            return True
        time.sleep(min(seconds, 0.05))
        return False

    def collect(self, h):
        self.calls.append(("collect", h["execution"]))
        task = h.get("task") or json.loads((Path(h["records"]).parent / "attempt.json").read_text())["task"]
        return dict(self.result or {"outcome": "ok", "output": task["output"], "model": task["model"],
                                    "account": task["account"]})

    def stop(self, task):
        self.calls.append(("stop", task["execution"]))
        rec = Path(task["records"])
        (rec / "stop.json").write_text(json.dumps({"execution": task["execution"]}))
        if not self.stubborn:
            self.alive[task["execution"]] = False

    def reconcile(self, task):
        e = task["execution"]
        self.calls.append(("reconcile", e))
        if e not in self.alive:
            return "gone", None
        return ("running" if self.alive[e] else "finished"), {"execution": e, "records": Path(task["records"]),
                                                              "task": task}

    def left_words(self, task):
        return "its made-up seat process" if self.alive.get(task["execution"]) else ""


def launchers(d):
    return {r: d for r in launch.ROUTES}


class Proc:
    pid = 0

    def poll(self):
        return None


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


def planning_job(name, d):
    """`px job plan` with a double for the seat; the finisher is not started (its Popen is a stand-in)."""
    request = OUT / f"{name}-request.md"
    request.write_text("A made-up request.\n")
    with patched(launch, "REAL", launchers(d)), patched(job.subprocess, "Popen", lambda *a, **k: Proc()):
        code, said = quiet(job.plan, [str(request), "--id", name])
    return H.jobs() / name, said


def fake_submit(g, path, run):
    run.mkdir(parents=True, exist_ok=True)
    (run / "catalogue.json").write_text(json.dumps(CAT))
    (run / "graph.json").write_text(json.dumps(SMALL))
    return {"ok": True, "words": f"Submitted: job {run.name}"}


# ---- 1. the planning seat is confirmed ended before any collected result closes it ------------------------------
def t1_planning_confirmed():
    """seat_outcome/finalize with a launcher that reports the seat running, wait done, and collect returning failed
    (or ok) while it runs. The attempt is closed only once the seat is seen to end; one that cannot be stopped stays
    open (not-stopped.json) and blocks another start."""
    c = {}
    failed = {"outcome": "failed", "error": "an exit receipt is there but its wrapper is still running, so it is not "
                                            "accepted"}
    cases = {"failed_stubborn": Seat(result=failed, stubborn=True), "failed_ends": Seat(result=failed),
             "ok_while_live_stubborn": Seat(stubborn=True, output=json.dumps(SMALL)),
             "ok_while_live_ends": Seat(output=json.dumps(SMALL))}
    for label, d in cases.items():
        run, said = planning_job(f"eg-plan-{label.replace('_', '-')}", d)
        a = run / "planning/attempt-1"
        with patched(launch, "REAL", launchers(d)), patched(P, "submit", fake_submit):
            c[f"{label}_finish"] = quiet(job.finish_plan, run, "attempt-1")
        ended = read(a / "ended.json")
        c[f"{label}_ended"], c[f"{label}_calls"] = ended, d.calls
        c[f"{label}_status"] = job.one_status(run)
        c[f"assert_{label}_seat_was_stopped"] = d.count("stop") >= 1
        c[f"assert_{label}_not_submitted"] = not (run / "graph.json").is_file()
        if label.endswith("stubborn"):
            c[f"assert_{label}_kept_open"] = ended is None and job.planning_open(run) == "attempt-1" and \
                (a / "not-stopped.json").is_file()
            popen = []
            with patched(launch, "REAL", launchers(d)), patched(job.subprocess, "Popen",
                                                                lambda *x, **k: popen.append(x) or Proc()):
                c[f"{label}_go"] = quiet(job.go, [run.name])
            c[f"assert_{label}_blocks_another_start"] = not popen and c[f"{label}_go"][0] == 1 and \
                "may still be running" in c[f"{label}_go"][1]
        else:
            c[f"assert_{label}_closed_as_failed_after_a_confirmed_end"] = (ended or {}).get("status") == "failed" \
                and "stopped" in str((ended or {}).get("error")) and not job.planning_open(run)
    return record("t1_planning_confirmed", c)


# ---- 2. the apply gate sees what the route sees, and keeps uncertainty -----------------------------------------
LATER = time.strftime("%a %b %d %H:%M:%S %Y", time.localtime(time.time() - 20))
IDENT = f"{LATER} made-up-escaped-child"


def gate_attempt(run, nid, ended=None, exit_receipt=True, procs=None, launch_json=True):
    """An attempt as the real route leaves it: attempt.json, the agent's work folder, and the engine's records
    (launch.json with its task and custody mark, the wrapper's exit receipt, procs.json), and ended.json if closed."""
    key = hashlib.sha256(f"{run.name}{nid}".encode()).hexdigest()
    a = run / "work" / nid / key[:16] / "attempt-1"
    (a / "work").mkdir(parents=True)
    rec = a / "engine"
    rec.mkdir()
    task = {"execution": f"{nid}-{key[:12]}-a1", "node": nid, "route": "claude-fable", "model": "claude-beta-2-0",
            "account": "personal", "work": str(a / "work"), "work_resolved": str((a / "work").resolve()),
            "records": str(rec), "output": str(a / "work/x.md")}
    (a / "attempt.json").write_text(json.dumps({"task": task, "started": time.time() - 30}))
    if launch_json:
        (rec / "launch.json").write_text(json.dumps({"execution": task["execution"], "route": "claude-fable",
                                                     "route_config": {}, "task": task, "custody": "made-up-custody",
                                                     "started": time.time() - 30, "command": ["made-up-agent"]}))
    if exit_receipt:
        (rec / "exit.json").write_text(json.dumps({"execution": task["execution"], "result": {"outcome": "ok"}}))
    if procs:
        (rec / "procs.json").write_text(json.dumps(procs))
    if ended is not None:
        (a / "ended.json").write_text(json.dumps(ended))
    return a


def snapshot(root):
    return {str(p): (p.stat().st_mtime_ns, p.stat().st_size) for p in sorted(root.rglob("*")) if not p.is_symlink()}


def table(rows, env_rows):
    """A made-up process table for routes' observer: ps and lsof answer from it."""
    def fake_run(argv, timeout=60, env=None, cwd=None):
        line = " ".join(map(str, argv))
        if argv[0] == "lsof":
            return subprocess.CompletedProcess(argv, 0, "", "")
        if "pid=,tty=,command=" in line:
            return subprocess.CompletedProcess(argv, 0, "".join(f"  {p} ??  {c}\n" for p, c in env_rows), "")
        if "pid=,command=" in line:
            return subprocess.CompletedProcess(argv, 0, "".join(f"  {p} {c}\n" for p, c in env_rows), "")
        if "pgid=,stat=" in line:
            return subprocess.CompletedProcess(argv, 0, "".join(f"{g} S\n" for _, _, g, _ in rows), "")
        if "pid=,ppid=,pgid=,lstart=" in line:
            return subprocess.CompletedProcess(argv, 0, "".join(f"{p} {pp} {g} {s}\n" for p, pp, g, s in rows), "")
        return subprocess.CompletedProcess(argv, 0, "", "")
    return fake_run


def t2_gate():
    c = {}
    jobs = H.jobs()
    jobs.mkdir(parents=True, exist_ok=True)
    for old in jobs.glob("*"):  # this test looks at a home of its own making
        (ROOT / "_moved-jobs").mkdir(exist_ok=True)
        old.rename(ROOT / "_moved-jobs" / old.name)
    # the cases
    escaped = gate_attempt(jobs / "escaped-after-retry", "research_a",
                           ended={"status": "abandoned", "by": "the principal", "stopped_again": "ended"},
                           procs={"900": {"pgid": 900, "started": LATER, "identity": IDENT, "identities": [IDENT]}})
    unknown = gate_attempt(jobs / "unknown-abandonment", "research_a", exit_receipt=False,
                           ended={"status": "abandoned", "by": "the principal", "stopped_again": "in an unknown state"})
    unrecorded = gate_attempt(jobs / "abandoned-as-retry-writes-it", "research_a", exit_receipt=False,
                              ended={"status": "abandoned", "by": "the principal"})
    enumeration = gate_attempt(jobs / "failed-enumeration", "research_a", ended={"status": "ok"})
    settled = gate_attempt(jobs / "settled", "research_b", ended={"status": "ok"})
    # beside the two existing cases: an agent whose driver died, a planning attempt whose finisher died
    died = gate_attempt(jobs / "agent-driver-died", "research_a", exit_receipt=False)
    pl = jobs / "planner-finisher-died" / "planning" / "attempt-1"
    (pl / "engine").mkdir(parents=True)
    (pl / "attempt.json").write_text(json.dumps({"task": {"execution": "plan-x-a1", "route": "claude-fable",
                                                          "records": str(pl / "engine")}, "started": time.time()}))
    calls = []
    spy = lambda name: (lambda *a, **k: calls.append(name))
    rows = [(900, 1, 900, LATER)]
    env_rows = [(900, "made-up-escaped-child")]
    before = snapshot(ROOT)
    with patched(R, "run", table(rows, env_rows)), patched(R, "processes", lambda: rows), \
            patched(R, "kernel_identity", lambda p: IDENT if p == 900 else None), \
            patched(R, "pid_alive", lambda p: p == 900), patched(R, "group_alive", lambda g: g == 900), \
            patched(R.Route, "reconcile", spy("reconcile")), patched(R.Route, "after_stop", spy("after_stop")), \
            patched(R.Route, "stop", spy("stop")), patched(R, "mark_group_ended", spy("mark_group_ended")), \
            patched(R, "end_pids", spy("end_pids")):
        items = {r.name: job.open_items(r) for r in (escaped.parents[3], unknown.parents[3], unrecorded.parents[3],
                                                      settled.parents[3], died.parents[3], pl.parents[1])}
        code, said = quiet(job.main, ["unresolved"])
    c["items"], c["said"], c["code"] = items, said, code
    c["assert_escaped_child_after_retry_blocks"] = bool(items["escaped-after-retry"]) and "900" in json.dumps(
        items["escaped-after-retry"], default=str)
    c["assert_unknown_abandonment_blocks"] = bool(items["unknown-abandonment"])
    c["assert_abandonment_without_a_recorded_confirmation_blocks"] = bool(items["abandoned-as-retry-writes-it"])
    c["assert_settled_closed_attempt_is_clear"] = items["settled"] == []
    c["assert_driver_death_blocks"] = bool(items["agent-driver-died"])
    c["assert_finisher_death_blocks"] = bool(items["planner-finisher-died"])
    c["assert_gate_exit_1"] = code == 1
    c["gate_calls"] = calls
    c["assert_gate_never_reconciles_stops_or_signals"] = calls == []
    # a process enumeration that fails is "could not observe", never an empty set (injected under ps and lsof)
    real = subprocess.run

    def failing(argv, *a, **k):
        if argv and Path(str(argv[0])).name in ("ps", "lsof"):
            return subprocess.CompletedProcess(argv, 1, "", f"{argv[0]}: an injected failure to read the process table")
        return real(argv, *a, **k)
    with patched(subprocess, "run", failing):
        c["enumeration_items"] = job.open_items(enumeration.parents[3])
        c["settled_items_while_failing"] = job.open_items(settled.parents[3])
    c["assert_failed_enumeration_blocks"] = bool(c["enumeration_items"]) and "observ" in json.dumps(
        c["enumeration_items"], default=str)
    c["assert_failed_enumeration_blocks_even_a_settled_attempt"] = bool(c["settled_items_while_failing"])
    c["assert_read_only"] = snapshot(ROOT) == before
    return record("t2_gate", c)


# ---- 3. a lock that was not acquired is honoured ------------------------------------------------------------------
def holding_but(refused):
    """job.holding, except that the lock file named `refused` is never acquired (the time-out path)."""
    real = job.holding

    @contextlib.contextmanager
    def fake(path, wait):
        if Path(path).name == refused:
            yield False
            return
        with real(path, wait) as got:
            yield got
    return fake


def t3_lock_not_acquired():
    c = {}
    # a: finalize after its lock wait timed out: nothing is finalised, the attempt stays open; go recovers it
    d = Seat(output=json.dumps(SMALL), finished=True)
    run, _ = planning_job("eg-lock-finalize", d)
    a = run / "planning/attempt-1"
    submitted = []
    sub = lambda g, p, r: submitted.append(r) or fake_submit(g, p, r)
    with patched(launch, "REAL", launchers(d)), patched(P, "submit", sub), \
            patched(job, "holding", holding_but(".finalize.lock")):
        c["a_finish"] = quiet(job.finish_plan, run, "attempt-1")
    c["a_ended"], c["a_status"] = read(a / "ended.json"), job.one_status(run)
    c["assert_a_no_finalisation_without_the_lock"] = c["a_ended"] is None and not submitted and \
        job.planning_open(run) == "attempt-1"
    with patched(launch, "REAL", launchers(d)), patched(P, "submit", sub):
        quiet(job.finish_plan, run, "attempt-1")
    c["a_ended_after_recovery"] = read(a / "ended.json")
    c["assert_a_recovery_finalises_once"] = (c["a_ended_after_recovery"] or {}).get("status") == "submitted" and \
        len(submitted) == 1
    # b: the principal's stop after its lock wait timed out: kept durably and reported pending; no stop, no ending; recovered
    d = Seat(done=False)
    run, _ = planning_job("eg-lock-stop", d)
    a = run / "planning/attempt-1"
    with patched(launch, "REAL", launchers(d)), patched(job, "holding", holding_but(".finalize.lock")):
        c["b_stop"] = quiet(job.stop, [run.name, "stop", "it"])
    c["b_calls"] = list(d.calls)
    pending = [p.name for p in a.glob("*") if "stop" in p.name and p.is_file()]
    c["b_pending_files"] = pending
    c["assert_b_no_terminal_state_without_the_lock"] = d.count("stop") == 0 and not (a / "ended.json").is_file() \
        and not (a / "not-stopped.json").is_file()
    c["assert_b_stop_kept_durably"] = bool(pending)
    c["assert_b_reported_pending"] = "pending" in c["b_stop"][1] and c["b_stop"][0] != 0
    c["b_gate"] = [x[2] for x in job.open_items(run)]
    c["assert_b_gate_counts_the_pending_stop"] = any("stop" in w for w in c["b_gate"])
    with patched(launch, "REAL", launchers(d)), patched(P, "submit", fake_submit):
        c["b_recover"] = quiet(job.finish_plan, run, "attempt-1")
    c["b_ended"] = read(a / "ended.json")
    c["assert_b_recovery_completes_principal_stop"] = (c["b_ended"] or {}).get("status") == "stopped" and \
        d.count("stop") >= 1 and not (run / "graph.json").is_file() and not job.planning_open(run)
    return record("t3_lock_not_acquired", c)


# ---- 4. the examples' skills can be carried out by one engine piece -----------------------------------------------
INSPECTIONS = {("research-small.json", "review"), ("research-allowance.json", "review"), ("workshop-panel.json", "check")}


def t4_single_piece():
    """How compatibility is decided: by what the skill declares, never by a guess at its text. A skill whose
    frontmatter needs the parallel-agents capability (core/contracts/skill.md: it has other agents work) cannot be a
    piece's skill, because a piece is one agent that works by itself and writes only in its work folder."""
    c = {}
    found = C.read_skills({})[1]
    used = {}
    for f in sorted(EX.glob("*.json")):
        if f.name == "catalogue.json":
            continue
        for n in json.loads(f.read_text())["nodes"]:
            used[(f.name, n["id"])] = n
    c["skills"] = {f"{k[0]}:{k[1]}": n.get("skills") for k, n in used.items()}
    multi = {f"{k[0]}:{k[1]}": s for k, n in used.items() for s in n.get("skills") or []
             if "parallel-agents" in (found.get(s) or {}).get("capabilities", [])}
    c["needs_other_agents"] = multi
    c["assert_no_example_piece_needs_other_agents"] = not multi
    c["assert_the_three_inspections_name_no_unrelated_skill"] = all(
        used[k].get("skills") in ([], None) for k in INSPECTIONS)
    c["inspection_purposes"] = {k[1]: used[k]["purpose"] for k in INSPECTIONS}
    c["assert_the_three_inspections_say_how_to_inspect_alone"] = all(
        "by yourself" in used[k]["purpose"] and "verdict" in used[k]["purpose"] for k in INSPECTIONS)
    # the checker reads the same declared property: a piece given such a skill is refused, with the reason
    cat = {**REACHABLE, "skill_details": found, "skills": {**REACHABLE["skills"], "council": "verified"}}
    question = OUT / "t4-question.md"
    question.write_text("A made-up question.\n")
    g = json.loads(json.dumps(SMALL))
    g["materials"] = {"materials/question.md": str(question)}
    clean = json.loads(json.dumps(g))
    next(n for n in g["nodes"] if n["id"] == "review")["skills"] = ["council"]
    r = P.full_check(g, cat)
    c["council_refusals"] = r["planner_refusals"]
    c["assert_checker_refuses_a_piece_whose_skill_needs_other_agents"] = not r["ok"] and any(
        "parallel-agents" in x for x in r["planner_refusals"])
    r = P.full_check(clean, cat)
    c["example_refusals"] = r["planner_refusals"] + r["engine_refusals"]
    c["assert_the_example_itself_passes_with_a_reachable_catalogue"] = r["ok"]
    return record("t4_single_piece", c)


# ---- 5. the OpenAI identity: Orca.attest with the shape of the machine-local engine.json --------------------------
def made_up_config():
    """An engine.json with made-up values: one Anthropic account recognised by email domain, another by email and
    organisation, OpenAI by Codex's account id; Hermes accepts a configured association, the OpenAI route does not."""
    return {"schema": "praxis-engine-config-v2", "python": sys.executable, "send_guard": str(HERE / "fakes/no_send.py"),
            "accounts": {"work": {"words": "on your work account", "provider": "anthropic",
                                  "identity": {"email_domain": "work.example"}},
                         "personal": {"words": "on your personal account", "provider": "anthropic",
                                      "identity": {"email": "principal@personal.example", "orgId": "personal-org"}},
                         "openai": {"words": "on your OpenAI account", "provider": "openai",
                                    "identity": {"account_id": "made-up-openai-account"}}},
            "routes": {"hermes-opus": {"account": "work", "profile": "made-up-profile", "models": ["claude-alpha-1-0"],
                                       "signins": {"anthropic-oauth-1": {"account": "work", "source": "made up"}},
                                       "accept_configured_association": True},
                       "claude-fable": {"account": "personal", "config_dir": str(HOME / "claude-profile"),
                                        "models": ["claude-beta-2-0", "claude-alpha-1-0"]},
                       "orca-openai": {"account": "openai", "models": ["gpt-1.1-gamma", "gpt-1-delta"]}}}


def codex_session(base, account_id, model="gpt-1-delta"):
    """agent.out with Codex's thread event, and the session record Codex keeps for it."""
    rec, codex = base / "engine", base / "codex-home"
    rec.mkdir(parents=True)
    thread = hashlib.sha256(str(base).encode()).hexdigest()[:32]
    (rec / "agent.out").write_text(json.dumps({"type": "thread.started", "thread_id": thread}) + "\n")
    f = codex / "sessions/2030/01/15" / f"rollout-2030-01-15T09-00-00-{thread}.jsonl"
    f.parent.mkdir(parents=True)
    meta = {"id": thread, "model_provider": "openai", **({"creator_account_id": account_id} if account_id else {})}
    f.write_text(json.dumps({"type": "session_meta", "payload": meta}) + "\n"
                 + json.dumps({"type": "turn_context", "payload": {"model": model}}) + "\n")
    return rec, codex


def t5_openai_identity():
    c = {}
    configs = {"made_up": made_up_config()}
    saved = (HOME / "engine.json").read_text()
    try:
        for label, cfg in configs.items():
            route = (cfg.get("routes") or {}).get("orca-openai") or {}
            acct = route.get("account")
            ident = ((cfg.get("accounts") or {}).get(acct) or {}).get("identity") or {}
            c[f"{label}_openai_account"], c[f"{label}_has_account_id"] = acct, bool(ident.get("account_id"))
            c[f"assert_{label}_names_an_account_id"] = bool(ident.get("account_id"))
            c[f"assert_{label}_openai_route_does_not_accept_a_configured_association"] = \
                route.get("accept_configured_association") is not True
            (HOME / "engine.json").write_text(json.dumps(cfg))
            c[f"{label}_identity_problems"] = H.identity_problems()
            c[f"assert_{label}_identities_do_not_overlap"] = not c[f"{label}_identity_problems"]
            for case, sid in (("matching", ident.get("account_id")), ("different", "made-up-other-account"),
                              ("missing", None)):
                rec, codex = codex_session(OUT / f"t5-{label}-{case}", sid)
                att = R.Orca(codex_home=str(codex)).attest({}, rec, {}, {})
                c[f"{label}_{case}"] = {k: att.get(k) for k in ("model", "account", "account_evidence", "account_note")}
            m, d_, x = c[f"{label}_matching"], c[f"{label}_different"], c[f"{label}_missing"]
            c[f"assert_{label}_matching_id_is_observed"] = m["model"] == "gpt-1-delta" and m["account"] == acct and \
                m["account_evidence"] == "observed"
            c[f"assert_{label}_different_id_fails_the_account_check"] = d_["account"] != acct and \
                d_["account_evidence"] != "observed"
            c[f"assert_{label}_missing_id_is_not_attested"] = x["account"] == R.NOT_ATTESTED and \
                x["account_evidence"] == "not attested"
            # a file with no identity: the same valid session is not attested
            old = json.loads(json.dumps(cfg))
            old["accounts"][acct].pop("identity", None)
            (HOME / "engine.json").write_text(json.dumps(old))
            rec, codex = codex_session(OUT / f"t5-{label}-without-identity", ident.get("account_id"))
            att = R.Orca(codex_home=str(codex)).attest({}, rec, {}, {})
            c[f"{label}_without_identity"] = {k: att.get(k) for k in ("account", "account_evidence")}
            c[f"assert_{label}_without_identity_it_was_not_attested"] = att.get("account") == R.NOT_ATTESTED
    finally:
        (HOME / "engine.json").write_text(saved)
    return record("t5_openai_identity", c)


TESTS = [t1_planning_confirmed, t2_gate, t3_lock_not_acquired, t4_single_piece, t5_openai_identity]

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
