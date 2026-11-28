"""The three real launch routes against fake programs (tests/fakes/bin first on PATH, for the test only). Costs nothing.

    PYTHON -I -B core/engine/tests/test_routes.py [NAME ...]     (the engine's interpreter)

It runs against a made-up home (tests/testhome.py) and writes under PRAXIS_ENGINE_TEST_OUT (default
<TMPDIR>/praxis-engine-tests), never in the tree.
    ... tests/test_routes.py --core DIR [NAME ...]        against another copy of the engine (DIR relative to core/engine/)

Each scenario drives the core's own driver (driver.main, through `routes.py drive CORE ...`, a new process per call)
with routes.launchers(), so a kill is a real kill. Outputs: outputs/routes/<core>/<scenario>/ with checks.json.
Earlier outputs are moved to outputs/routes/_archive/, never deleted.
Scenarios are grouped as in run_tests.py (r2_ to r7_); against an earlier copy given with --core, a scenario written
for a later correction is expected to fail.
"""
import json, os, re, signal, subprocess, sys, threading, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARGS = sys.argv[1:]
CORE = ROOT / ARGS[ARGS.index("--core") + 1] if "--core" in ARGS else ROOT
ONLY = {a for i, a in enumerate(ARGS) if a != "--core" and (i == 0 or ARGS[i - 1] != "--core")}
PY = [sys.executable, "-I", "-B"]
FAKES = ROOT / "tests/fakes"
CHECK = str(ROOT / "check.py")
REFERENCE = os.environ.get("PRAXIS_TRACE_REFERENCE", "")  # an independent ledger verifier, when one is given
sys.path.insert(0, str(ROOT / "tests"))
import testhome  # noqa: E402
OUT = testhome.out_root() / "routes" / ("live" if CORE == ROOT else CORE.name)
TEST_HOME = testhome.make(testhome.out_root())  # before any engine module is imported: they read the home
sys.path.insert(0, str(CORE))
sys.path.insert(1, str(ROOT))
import routes as R  # noqa: E402
import graph as G  # noqa: E402
if CORE != ROOT:  # a frozen copy's routes.py looks for the interpreter one folder too deep
    R.PYTHON = PY[0]

CATALOGUE = json.loads((ROOT / "examples/catalogue.json").read_text())
PLAN = {"hermes-opus": ("claude-alpha-1-0", "work", "researcher"), "claude-fable": ("claude-beta-2-0", "personal", "writer"),
        "orca-openai": ("gpt-1.1-gamma", "openai", "inspector")}
PROVIDER = {"hermes-opus": "anthropic", "claude-fable": "anthropic", "orca-openai": "openai"}


# ---- building graphs and run folders ------------------------------------------------------------------------------
def N(nid, route, reads=(), deadline=120, **kw):
    model, account, seat = PLAN[route]
    return {"id": nid, "purpose": f"Test step {nid}: write a short note", "seat": seat, "model": model, "route": route,
            "account": account, "skills": ["briefing"], "tools": ["web-search"], "reads": list(reads),
            "deliverable": {"name": f"{nid}.md", "done": "a short note"}, "inspected_by": None,
            "not_inspected_because": "a test step", "estimate_minutes": min(1, deadline / 120), "deadline_seconds": deadline,
            **kw}


def graph(nodes, edges, start, delivers, groups=()):
    providers = {PROVIDER[n["route"]] for n in nodes}
    return {"job": "route-test", "objective": "Exercise the real launchers against fake programs", "doorway": "coordinator",
            "planner": {"seat": "planner", "model": "claude-beta-2-0"},
            "plan_review": {"status": "not_available", "note": "a test plan"},
            "settings": {"ledger": "on", "deadline_seconds": 120, "failure_policy": {g["id"]: "continue" for g in groups},
                         "allowance_exception": {"provider": providers.pop(), "reason": "this test exercises one provider only, on purpose"}
                         if len(providers) == 1 else None},
            "start": start, "nodes": nodes, "groups": list(groups), "edges": edges, "loops": [], "delivers": delivers,
            "unmet": []}


def setup(name, g, behaviour):
    run = OUT / name
    if run.exists():
        (OUT.parent / "_archive").mkdir(parents=True, exist_ok=True)
        run.rename(OUT.parent / "_archive" / f"{OUT.name}-{name}-{time.time_ns()}")
    (run / "materials").mkdir(parents=True)
    (run / "materials/question.md").write_text("Does remote work change who gets promoted?\n")
    (run / "graph.json").write_text(json.dumps(g, indent=1))
    (run / "catalogue.json").write_text(json.dumps(CATALOGUE, indent=1))
    fake = run / "fake"
    (fake / "codex-home").mkdir(parents=True)
    (fake / "behaviour.json").write_text(json.dumps(behaviour, indent=1))
    report = G.check(g, CATALOGUE)
    if not report["ok"]:
        raise SystemExit(f"{name}: the test graph is refused: {report['refusals']}")
    return run


def env(run):
    return {**os.environ, "PATH": f"{FAKES / 'bin'}:{os.environ['PATH']}", "FAKE_DIR": str(run / "fake"),
            "CODEX_HOME": str(run / "fake/codex-home")}


def cmd(run, *args):
    # drive through the given core's own routes.py when it has one, so that `--core DIR` tests that copy's routes;
    # a copy without one is driven through this one. A copy's routes.py finds the interpreter from where it sits, so
    # it is driven through a one-line shim that tells it where the interpreter is; nothing in the copy is edited.
    if CORE != ROOT and (CORE / "routes.py").is_file():
        shim = ("import sys; sys.path.insert(0, sys.argv[1]); import routes; routes.PYTHON = sys.executable; "
                "sys.exit(routes.drive(sys.argv[1], sys.argv[2:]))")
        return PY + ["-c", shim, str(CORE), args[0], str(run), *args[1:],
                     "--orca-program", str(FAKES / "bin/codex"), "--codex-home", str(run / "fake/codex-home")]
    routes = ROOT / "routes.py"
    return PY + [str(routes), "drive", str(CORE), args[0], str(run), *args[1:],
                 "--orca-program", str(FAKES / "bin/codex"), "--codex-home", str(run / "fake/codex-home")]


def call(run, *args, timeout=240):
    p = subprocess.run(cmd(run, *args), capture_output=True, text=True, timeout=timeout, env=env(run))
    if p.returncode:
        raise SystemExit(f"{run.name}: driver crashed\n{p.stderr[-2000:]}")
    return p.stdout.strip().splitlines()[-1] if p.stdout.strip() else ""


def go_approved(run):
    first = call(run, "go")
    version = first.rsplit(" ", 1)[-1]
    call(run, "answer", version, "approve")
    return first, call(run, "go")


def background_go(run):
    first = call(run, "go")
    call(run, "answer", first.rsplit(" ", 1)[-1], "approve")
    return subprocess.Popen(cmd(run, "go"), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env(run))


# ---- reading what happened ----------------------------------------------------------------------------------------
def E(a):
    """an attempt's engine records (launch, pid, wrapper, stop, exit, attestation)."""
    return a / "engine"


def W(a):
    """an attempt's work folder (the agent's: brief, inputs, deliverable, result.json)."""
    return a / "work"


def attempts(run, nid):
    return sorted((run / "work" / nid).glob("*/attempt-*"), key=lambda p: (p.parent.name, int(p.name.split("-")[1])))


def runs_of(run):
    path = run / "fake/runs.jsonl"
    return [json.loads(l) for l in path.read_text().splitlines()] if path.is_file() else []


def events(run):
    trace = run / "trace" / "RESEARCH-TRACE.jsonl"
    rows = [json.loads(l) for l in trace.read_text().splitlines() if l.endswith("}")] if trace.is_file() else []
    return [(r["entry_type"], r["request_id"].split("-", 2)[2], r["lifecycle"],
             r["responses"][0]["contract"] if r["responses"] else {}) for r in rows]


def verify(run):
    p = subprocess.run(PY + [CHECK, str(run / "trace"), "--reference", REFERENCE] if REFERENCE else
                       PY + ["-c", "import sys; sys.path.insert(0, sys.argv[1]); import ledger; r = ledger.verify(sys.argv[2]); "
                             "print(f'ours: ok={r.ok} entries={r.entries} (no independent reference given)'); sys.exit(0 if r.ok else 1)",
                             str(ROOT), str(run / "trace")], capture_output=True, text=True)
    return {"exit": p.returncode, "output": p.stdout.strip()[-300:]}


def nothing_running(run):
    """Every execution of the run: no process group, no wrapper, no open fake terminal, no open fake Hermes turn."""
    left = {}
    for a in (run / "work").glob("*/*/attempt-*"):
        launch = R.read_json(E(a) / "launch.json")  # engine records in engine/, the agent's files in work/
        if launch:
            route = R.ROUTE_CLASSES[launch["route"]](**launch["route_config"])
            os.environ.update({k: v for k, v in env(run).items() if k in ("PATH", "FAKE_DIR", "CODEX_HOME")})
            if still := route.left_running(E(a), launch):
                left[str(a.relative_to(run))] = still
    return left


def wait_for(test, seconds=30):
    end = time.time() + seconds
    while time.time() < end:
        if test():
            return True
        time.sleep(0.1)
    return False


def record(name, checks, run=None):
    if run is not None and (run / "trace").is_dir():
        checks["verifier"] = verify(run)
        checks["assert_ledger_verifies"] = checks["verifier"]["exit"] == 0
    checks["ok"] = all(v for k, v in checks.items() if k.startswith("assert_"))
    folder = OUT / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "checks.json").write_text(json.dumps(checks, indent=1, default=str))
    failed = [k for k, v in checks.items() if k.startswith("assert_") and not v]
    print(f"{name}: ok={checks['ok']}" + (f" failed={failed}" if failed else ""), flush=True)
    return checks["ok"]


# ---- scenarios ------------------------------------------------------------------------------------------------------
def s_normal():
    """One node per route, in sequence, each reading the last; the Orca worker reads work/inputs; Codex's verdict
    inspects Beta's note. Evidence, attestation, the guard hook and the brief are checked file by file."""
    g = graph([N("a", "hermes-opus", ["materials/question.md"]), N("b", "claude-fable", ["a"], inspected_by="c",
               not_inspected_because=None), N("c", "orca-openai", ["a", "b"], advisory=True)],  # no condition reads c's verdict
              [{"from": "a", "to": "b"}, {"from": "b", "to": "c"}], "a", ["b", "c"])
    del g["nodes"][1]["not_inspected_because"]
    run = setup("normal", g, {"b": {"hook_check": True}, "c": {"verdict": "accept"}})
    c = {}
    c["first"], c["final"] = go_approved(run)
    c["assert_completed"] = c["final"].startswith("completed")
    for nid in "abc":
        at = attempts(run, nid)
        c[f"{nid}_attempts"] = [str(p.relative_to(run)) for p in at]
        w = at[-1] if at else run
        launch, receipt = R.read_json(E(w) / "launch.json") or {}, R.read_json(E(w) / "exit.json") or {}  # engine records in engine/, the agent's files in work/
        att, task = R.read_json(E(w) / "attestation.json") or {}, launch.get("task", {})
        c[f"{nid}_launch_command"] = launch.get("command")
        c[f"assert_{nid}_evidence_files"] = all((E(w) / f).is_file() for f in ("launch.json", "pid.json", "agent.out", "exit.json", "brief.md")) \
            and (W(w) / "brief.md").is_file()  # engine records in engine/, the agent's files in work/
        c[f"assert_{nid}_brief_left_out_of_launch"] = R.BRIEF in launch.get("command", []) and \
            (W(w) / "brief.md").read_text()[:60] not in json.dumps(launch.get("command"))
        c[f"assert_{nid}_receipt_is_this_execution"] = receipt.get("execution") == task.get("execution") and \
            receipt.get("result", {}).get("outcome") == "ok"
        c[f"assert_{nid}_output_is_task_output"] = receipt.get("result", {}).get("output") == task.get("output")
        c[f"assert_{nid}_attested_as_planned"] = (att.get("model"), att.get("account")) == (task.get("model"), task.get("account"))
        c[f"{nid}_attestation"] = att
        c[f"assert_{nid}_ran_once"] = sum(r["execution"] == task.get("execution") for r in runs_of(run)) == 1
        c[f"assert_{nid}_read_its_inputs"] = all(json.loads((W(w) / "inputs-check.json").read_text()).values()) and \
            len(json.loads((W(w) / "inputs-check.json").read_text())) == len(task.get("inputs", {}))
    wa, wb, wc = (attempts(run, n)[-1] for n in "abc")
    la, lb, lc = (R.read_json(E(w) / "launch.json") for w in (wa, wb, wc))
    c["assert_receipts_per_route"] = bool(la["hermes"]["session"] and la["hermes"]["profile"] == "made-up-profile" and
                                          lb["claude"]["session_id"] and lb["claude"]["config_dir"] and lc["orca"]["terminal"])
    brief_b = (W(wb) / "brief.md").read_text()
    c["assert_brief_names_seat_file_skill_bounds"] = all(s in brief_b for s in (
        "roles/writer/ROLE.md", "- briefing:", "not a limit", "Send nothing to anyone", "auth.json",
        "forbidden file", str(W(wb) / "result.json"), lb["task"]["output"]))
    hook = R.read_json(W(wb) / "hook-check.json") or {}
    c["hook_check"] = hook
    c["assert_claude_guard_blocks_mail_command"] = hook.get("exit") == 2 and "sending always needs the principal" in hook.get("stderr", "")
    c["assert_claude_guard_lets_ordinary_command_through"] = (R.read_json(W(wb) / "hook-check-clean.json") or {}).get("exit") == 0
    c["assert_orca_terminal_closed_after_collect"] = (R.read_json(run / "fake/orca" / f"{lc['orca']['terminal']}.json") or {}).get("closed") is True
    c["left_running"] = nothing_running(run)
    c["assert_nothing_left_running"] = not c["left_running"]
    return record("normal", c, run)


def one_node(name, route, behaviour, deadline=120):
    g = graph([N("x", route, ["materials/question.md"], deadline=deadline)], [], "x", ["x"])
    run = setup(name, g, {"x": behaviour})
    c = {}
    c["first"], c["final"] = go_approved(run)
    at = attempts(run, "x")
    c["receipt"] = R.read_json(E(at[-1]) / "exit.json") if at else None
    return run, c


def s_missing_output():
    run, c = one_node("missing-output", "hermes-opus", {"no_output": True})
    c["assert_failed_with_plain_reason"] = c["final"].startswith("failed") and "no output file at" in json.dumps(c["receipt"])
    c["assert_nothing_left_running"] = not nothing_running(run)
    return record("missing-output", c, run)


def s_wrong_verdict():
    run, c = one_node("wrong-verdict", "claude-fable", {"verdict": "maybe"})
    c["assert_failed_with_plain_reason"] = c["final"].startswith("failed") and "verdict 'maybe' is not one of" in json.dumps(c["receipt"])
    return record("wrong-verdict", c, run)


def s_wrong_choice():
    g = graph([N("x", "orca-openai", ["materials/question.md"], choices=["short", "long"]), N("y", "orca-openai", ["x"]),
               N("z", "orca-openai", ["x"])],
              [{"from": "x", "to": "y", "when": "choice", "is": "short"}, {"from": "x", "to": "z"}], "x", ["y", "z"])
    run = setup("wrong-choice", g, {"x": {"choice": "medium"}})
    c = {}
    c["first"], c["final"] = go_approved(run)
    c["receipt"] = R.read_json(E(attempts(run, "x")[-1]) / "exit.json")
    c["assert_failed_with_plain_reason"] = "choice 'medium' is not one of ['short', 'long']" in json.dumps(c["receipt"])
    return record("wrong-choice", c, run)


def s_model_mismatch():
    run, c = one_node("model-mismatch", "hermes-opus", {"model": "claude-epsilon-1"})
    c["attestation"] = R.read_json(E(attempts(run, "x")[-1]) / "attestation.json")
    c["assert_attested_from_hermes_records"] = c["attestation"]["model"] == "claude-epsilon-1"
    c["assert_driver_refuses_the_model"] = "model reported 'claude-epsilon-1', planned 'claude-alpha-1-0'" in c["final"] or \
        "model reported 'claude-epsilon-1'" in json.dumps(events(run))
    return record("model-mismatch", c, run)


def s_account_mismatch():
    """Hermes moves the run to its second sign-in (claude_code). That sign-in follows the default Claude Code login:
    when that login is the personal account's, the run was served by the work account and then the personal one, and
    the driver refuses it; when it is the work account's, the account stays work. The Claude route refuses to start on
    a profile signed in to another account. (The accounts and logins are the test home's, testhome.py.)"""
    personal = testhome.identity("personal")["email"]
    run, c = one_node("account-mismatch", "hermes-opus", {"rotate_to": "claude_code"})
    att = R.read_json(E(attempts(run, "x")[-1]) / "attestation.json")
    c["work_login"] = {"final": c["final"], "account": att["account"], "signin": att["evidence"]["signin"]}
    c["assert_second_signin_on_work_login_is_work"] = att["account"] == "work" and c["final"].startswith("completed")
    g = graph([N("x", "hermes-opus", ["materials/question.md"])], [], "x", ["x"])
    run2 = setup("account-mismatch/personal-login", g, {"x": {"rotate_to": "claude_code"}, "_claude_default_email": personal})
    c["personal"] = go_approved(run2)[1]
    c["assert_driver_refuses_personal"] = "account reported 'mixed: work, personal', planned 'work'" in c["personal"]
    g = graph([N("x", "claude-fable", ["materials/question.md"])], [], "x", ["x"])
    run3 = setup("account-mismatch/claude-wrong-login", g, {"_claude_personal_email": "someone@work.example"})
    c["claude_wrong_login"] = go_approved(run3)[1]
    c["assert_claude_refused_before_start"] = "is not signed in to the personal account" in c["claude_wrong_login"] and \
        not runs_of(run3) and not (E(attempts(run3, "x")[0]) / "launch.json").exists()
    c["assert_ledgers_verify"] = verify(run2)["exit"] == 0 and verify(run3)["exit"] == 0
    return record("account-mismatch", c, run)


def deadline(route, behaviour):
    name = f"deadline-{route}"
    run, c = one_node(name, route, {"sleep": 120, **behaviour}, deadline=4)
    w = attempts(run, "x")[-1]
    ends = [e for e in events(run) if e[0] == "node_end"]
    c["node_end"] = [e[2] for e in ends]
    c["assert_stopped_on_deadline"] = c["node_end"][-1:] in (["timed_out"], ["failed"]) and "x" in c["final"]
    c["stopped"] = R.read_json(E(w) / "stopped.json")
    c["assert_stop_confirmed_ended"] = bool(c["stopped"]) and c["stopped"]["confirmed_ended"]
    c["left_running"] = nothing_running(run)
    c["assert_nothing_left_running"] = not c["left_running"]
    c["assert_wrapper_wrote_receipt"] = (R.read_json(E(w) / "exit.json") or {}).get("stopped") is True
    c["assert_ran_once"] = len(runs_of(run)) == 1
    return record(name, c, run)


def s_deadline_hermes():  # the gateway interrupt ends it
    return deadline("hermes-opus", {"ignore_term": True})


def s_deadline_claude():  # it ignores SIGTERM: the stop forces it
    return deadline("claude-fable", {"ignore_term": True})


def s_deadline_orca():  # closed through Orca, then confirmed by process
    return deadline("orca-openai", {"ignore_term": True})


def s_not_stopped_hermes():
    """A Hermes turn that ignores the gateway's interrupt and a client that ignores SIGTERM: the client is forced, but
    the turn is not seen to end, so reconcile says running and the driver must not call it stopped."""
    run, c = one_node("not-stopped-hermes", "hermes-opus", {"sleep": 60, "ignore_term": True, "ignore_interrupt": True},
                      deadline=4)
    w = attempts(run, "x")[-1]
    c["node_end"] = [e[2] for e in events(run) if e[0] == "node_end"]
    c["stopped"] = R.read_json(E(w) / "stopped.json")
    c["assert_stop_not_confirmed"] = c["stopped"]["confirmed_ended"] is False and \
        any("Hermes turn" in x for x in c["stopped"]["still_running"])
    # This driver confirms a stop through reconcile; an earlier one recorded it as timed out.
    c["assert_not_called_simply_timed_out"] = c["node_end"] != ["timed_out"] if CORE == ROOT else True
    c["assert_reconcile_says_running"] = R.Hermes().reconcile(R.read_json(E(w) / "launch.json")["task"])[0] == "running"
    return record("not-stopped-hermes", c, run)


def kill_restart(route):
    name = f"kill-restart-{route}"
    g = graph([N("x", route, ["materials/question.md"])], [], "x", ["x"])
    run = setup(name, g, {"x": {"sleep": 6}})
    c = {}
    proc = background_go(run)
    c["assert_agent_started"] = wait_for(lambda: bool(attempts(run, "x")) and (E(attempts(run, "x")[0]) / "pid.json").is_file())
    os.kill(proc.pid, signal.SIGKILL)
    proc.wait()
    pid = R.read_json(E(attempts(run, "x")[0]) / "pid.json")
    c["assert_agent_outlived_driver"] = R.group_alive(pid["pgid"])
    c["restart"] = call(run, "go")
    c["assert_completed"] = c["restart"].startswith("completed")
    c["attempts"] = [p.name for p in attempts(run, "x")]
    c["assert_one_attempt"] = c["attempts"] == ["attempt-1"]
    c["assert_ran_exactly_once"] = len(runs_of(run)) == 1
    c["reconcile"] = [e[2] for e in events(run) if e[0] == "node_reconcile"]
    c["assert_reconciled_running"] = c["reconcile"] == ["running"]
    c["assert_nothing_left_running"] = not nothing_running(run)
    return record(name, c, run)


def s_kill_restart_hermes():
    return kill_restart("hermes-opus")


def s_kill_restart_orca():
    return kill_restart("orca-openai")


def s_lost():
    """A launch record with no receipt and no process: unknown, never relaunched, until the principal's `retry`."""
    g = graph([N("x", "claude-fable", ["materials/question.md"])], [], "x", ["x"])
    run = setup("lost", g, {"x": {"sleep": 30}, "_orca_down": True})  # the direct start (Orca down)
    c = {}
    proc = background_go(run)
    c["assert_agent_started"] = wait_for(lambda: bool(attempts(run, "x")) and (E(attempts(run, "x")[0]) / "pid.json").is_file()
                                         and len(runs_of(run)) == 1)
    pid = R.read_json(E(attempts(run, "x")[0]) / "pid.json")
    for target in (proc.pid,):
        os.kill(target, signal.SIGKILL)
    proc.wait()
    os.kill(pid["wrapper_pid"], signal.SIGKILL)
    os.killpg(pid["pgid"], signal.SIGKILL)
    wait_for(lambda: not R.group_alive(pid["pgid"]) and not R.pid_alive(pid["wrapper_pid"]), 10)
    c["after_restart"] = call(run, "go")
    c["reconcile"] = [e[2] for e in events(run) if e[0] == "node_reconcile"]
    c["assert_unknown_not_relaunched"] = c["reconcile"] == ["unknown"] and len(runs_of(run)) == 1 and \
        [p.name for p in attempts(run, "x")] == ["attempt-1"]
    c["again_without_retry"] = call(run, "go")
    c["assert_still_waits"] = len(runs_of(run)) == 1
    c["retry"] = call(run, "retry", "x")
    R.write_json(run / "fake/behaviour.json", {"x": {"sleep": 0.1}, "_orca_down": True})
    c["final"] = call(run, "go")
    c["assert_completed_after_retry"] = c["final"].startswith("completed") and len(runs_of(run)) == 2 and \
        [p.name for p in attempts(run, "x")] == ["attempt-1", "attempt-2"]
    return record("lost", c, run)


def s_at_once_8():
    """A for-each with eight items at once: the launchers are called from eight threads together."""
    intake = N("intake", "hermes-opus", ["materials/question.md"], deliverable={"name": "list.md", "done": "a list"})
    each = N("summarize", "hermes-opus", ["intake"])
    collate = N("collate", "claude-fable", ["per_item"], model="claude-alpha-1-0")
    g = graph([intake, each, collate], [{"from": "intake", "to": "per_item"}, {"from": "per_item", "to": "collate"}],
              "intake", ["collate"], groups=[{"id": "per_item", "purpose": "one note per item", "branch": "summarize",
                                              "for_each": {"from": "intake", "item": "paper", "max_items": 8, "at_once": 8}}])
    items = [f"paper-{i}" for i in range(8)]
    run = setup("at-once-8", g, {"intake": {"items": items}, "summarize": {"sleep": 2.0}})
    c = {}
    c["first"], c["final"] = go_approved(run)
    c["assert_completed"] = c["final"].startswith("completed")
    hermes = [r for r in runs_of(run) if r["program"] == "hermes" and "summarize" in r["execution"]]
    c["assert_eight_runs_eight_sessions"] = len(hermes) == 8 and len({r["session"] for r in hermes}) == 8
    starts = sorted(r["t"] for r in hermes)
    c["spread_s"] = starts[-1] - starts[0] if starts else None
    c["assert_at_once"] = bool(starts) and starts[-1] - starts[0] < 2.0
    good = 0
    for w in attempts(run, "summarize"):
        launch, receipt = R.read_json(E(w) / "launch.json"), R.read_json(E(w) / "exit.json")
        out = Path(receipt["result"]["output"]).read_text()
        good += receipt["result"]["outcome"] == "ok" and f"(item {launch['task']['item']})" in out and \
            receipt["execution"] == launch["execution"] and R.read_json(E(w) / "attestation.json")["evidence"]["session"] == launch["hermes"]["session"]
    c["assert_each_branch_its_own_item_and_session"] = good == 8
    c["assert_nothing_left_running"] = not nothing_running(run)
    return record("at-once-8", c, run)


def s_seam():
    """The launchers called directly: stop before start, stop during start, reconcile in each state, a skill that
    cannot be found, a profile without the guard, a seat without a role file, the verdict list."""
    run = OUT / "seam"
    setup("seam", graph([N("x", "claude-fable")], [], "x", ["x"]), {"x": {"sleep": 20}})
    os.environ.update({k: v for k, v in env(run).items() if k in ("PATH", "FAKE_DIR", "CODEX_HOME")})
    c, L = {}, R.launchers()

    def task(name, route="claude-fable", **kw):
        work = run / "work" / name / "work"  # the agent's folder and the engine's, side by side
        work.mkdir(parents=True)
        model, account, seat = PLAN[route]
        return {"execution": f"{name}-e1", "node": "x", "round": 1, "item": None, "purpose": "a seam test", "seat": seat,
                "model": model, "route": route, "account": account, "skills": ["briefing"], "suggested_tools": [],
                "deliverable": {"name": "x.md", "done": "a note"}, "choices": None, "work": str(work),
                "records": str(work.parent / "engine"), "output": str(work / "x.md"), "inputs": {}, **kw}

    t = task("stop-before-start")
    L["claude-fable"].stop(t)
    try:
        L["claude-fable"].start(t)
        c["stop_before_start"] = "started"
    except R.Refused as exc:
        c["stop_before_start"] = str(exc)
    c["assert_stop_before_start_refused"] = c["stop_before_start"].startswith("stopped before start") and not runs_of(run)
    c["assert_reconcile_gone_without_launch"] = L["claude-fable"].reconcile(t)[0] == "gone"

    t = task("stop-during-start")
    box = {}
    th = threading.Thread(target=lambda: box.update(h=_try(lambda: L["claude-fable"].start(t))))
    th.start()
    wait_for(lambda: (Path(t["records"]) / "launch.json").is_file(), 20)
    L["claude-fable"].stop(t)
    th.join(30)
    c["stop_during_start"] = R.read_json(Path(t["records"]) / "stopped.json")
    c["assert_stop_during_start_left_nothing"] = c["stop_during_start"]["confirmed_ended"] and \
        L["claude-fable"].reconcile(t)[0] in ("finished", "unknown") and not L["claude-fable"].left_running(Path(t["records"]), R.read_json(Path(t["records"]) / "launch.json"))
    c["stop_during_start_receipt"] = R.read_json(Path(t["records"]) / "exit.json")

    t = task("reconcile")
    h = L["claude-fable"].start(t)
    wait_for(lambda: (Path(t["records"]) / "pid.json").is_file())
    c["reconcile_running"] = L["claude-fable"].reconcile(t)[0]
    L["claude-fable"].stop(t)
    c["reconcile_after_stop"] = L["claude-fable"].reconcile(t)[0]
    c["assert_reconcile_running_then_finished"] = (c["reconcile_running"], c["reconcile_after_stop"]) == ("running", "finished")
    c["collect_after_stop"] = L["claude-fable"].collect(h)
    (Path(t["records"]) / "exit.json").rename(Path(t["records"]) / "exit.json.moved-by-test")
    c["assert_reconcile_unknown_without_receipt_or_process"] = L["claude-fable"].reconcile(t)[0] == "unknown"

    t = task("missing-skill", skills=["no-such-skill"])
    c["missing_skill"] = _try(lambda: L["hermes-opus"].start({**t, "route": "hermes-opus", "model": "claude-alpha-1-0", "account": "work"}))
    c["assert_missing_skill_refused_before_start"] = "skill no-such-skill cannot be found for Hermes" in str(c["missing_skill"]) and \
        not (Path(t["records"]) / "launch.json").exists()
    R.write_json(run / "fake/behaviour.json", {"_hermes_guard": False})
    t = task("no-guard", route="hermes-opus")
    c["no_guard"] = _try(lambda: L["hermes-opus"].start(t))
    c["assert_no_guard_refused"] = "send guard" in str(c["no_guard"]) and not (Path(t["records"]) / "launch.json").exists()
    c["assert_seat_combination_has_no_file"] = R.seat_file("researcher and inspector together") is None and \
        R.seat_file("inspector") == R.ROLES / "inspector/ROLE.md"
    c["assert_verdicts_match_core"] = list(R.VERDICTS) == list(G.VERDICTS)
    c["assert_nothing_left_running"] = not nothing_running(run)
    return record("seam", c)


# ==== the r4_ scenarios for the routes ================================================================================
def direct(name, behaviour):
    """A run folder for calling the launchers directly, and a task maker."""
    run = OUT / name
    setup(name, graph([N("x", "claude-fable")], [], "x", ["x"]), behaviour)
    os.environ.update({k: v for k, v in env(run).items() if k in ("PATH", "FAKE_DIR", "CODEX_HOME")})

    def task(label, route="claude-fable", node="x", **kw):
        work = run / "work" / label / "work"  # the agent's folder and the engine's, side by side
        work.mkdir(parents=True)
        model, account, seat = PLAN[route]
        return {"execution": f"{label}-e1", "node": node, "round": 1, "item": None, "purpose": "a round-4 test",
                "seat": seat, "model": model, "route": route, "account": account, "skills": ["briefing"],
                "suggested_tools": [], "deliverable": {"name": "x.md", "done": "a note"}, "choices": None,
                "work": str(work), "records": str(work.parent / "engine"), "output": str(work / "x.md"), "inputs": {},
                **kw}
    return run, R.launchers(), task


def serve_gateway():
    """The test serves as the Hermes gateway for clients whose turn is apart (turn_apart): it starts each turn
    a client asks for, as the real gateway does, so the turn is never below the client in the process table. Lasts as
    long as the test process."""
    import threading
    gw = Path(os.environ["FAKE_DIR"]) / "gateway"
    gw.mkdir(parents=True, exist_ok=True)
    env = {**{k: v for k, v in os.environ.items() if k != "OLDPWD"}, "PWD": "/"}

    def loop():
        while gw.is_dir():
            for req in sorted(gw.glob("*.json")):
                x = json.loads(req.read_text())
                subprocess.Popen(x["argv"], cwd=x["cwd"], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
                req.rename(req.with_suffix(".served"))
            time.sleep(0.05)
    threading.Thread(target=loop, daemon=True).start()


def agent_procs(work):
    """Processes whose command line or working folder is this work folder (the agent and anything it started)."""
    out = subprocess.run(["ps", "-A", "-ww", "-o", "pid=,command="], capture_output=True, text=True).stdout
    found = [l.strip() for l in out.splitlines() if str(work) in l and "ps -A" not in l]
    lsof = subprocess.run(["lsof", "-a", "-d", "cwd", "-Fpn"], capture_output=True, text=True).stdout
    pids, cur = [], None
    for l in lsof.splitlines():
        if l.startswith("p"):
            cur = l[1:]
        elif l.startswith("n") and l[1:] == str(work):
            pids.append(cur)
    return found + [f"cwd {p}" for p in pids]


def polite_stop(run, L, task, route, label, behaviour_key="x"):
    t = task(label, route)
    work, rec = Path(t["work"]), Path(t["records"])
    h = L[route].start(t)
    wait_for(lambda: (rec / "pid.json").is_file() and (work / "signals.json").is_file(), 20)  # engine records in engine/, the agent's files in work/
    time.sleep(1.0)
    t0 = time.time()
    L[route].stop(t)
    c = {"stop_seconds": round(time.time() - t0, 1), "signals": R.read_json(work / "signals.json"),
         "stopped": R.read_json(rec / "stopped.json")}
    time.sleep(9)  # longer than the agent's work: an agent that went on would have written its deliverable by now
    c["output_written"] = Path(t["output"]).exists()
    c["left"] = agent_procs(work)
    c["receipt"] = (R.read_json(rec / "exit.json") or {}).get("result")
    return c


def s_r4_polite_stop():
    """The agent starts with default signal handling, so a polite stop ends it at once; nothing is written after."""
    # Claude's direct start (wrapper, group signal) is the fallback when Orca is not running, so Orca is down.
    run, L, task = direct("r4-polite-stop", {"x": {"sleep": 8, "record_signals": True}, "_orca_down": True})
    c = {}
    for route in ("claude-fable", "hermes-opus"):
        x = polite_stop(run, L, task, route, f"polite-{route}")
        c[route] = x
        steps = (x["stopped"] or {}).get("steps", {})
        c[f"assert_{route}_agent_inherits_default_sigterm"] = (x["signals"] or {}).get("SIGTERM") == "SIG_DFL" and \
            (x["signals"] or {}).get("SIGHUP") == "SIG_DFL"
        # Hermes's own interrupt may end the agent first; then its leader can still be an unreaped zombie,
        # which the group step names ("its leader had ended ... <defunct>") instead of "already ended". Same case.
        left = re.findall(r"\d+ \(([^)]*)\)", str(steps.get("group") or ""))
        c[f"assert_{route}_ended_on_the_polite_signal"] = steps.get("group") == "ended on SIGTERM" or (
            route == "hermes-opus" and (steps.get("group") in ("ended on SIGTERM", "already ended") or (
                str(steps.get("group")).startswith("its leader had ended") and left and set(left) == {"<defunct>"})))
        c[f"assert_{route}_stop_confirmed_and_quick"] = bool(x["stopped"]) and x["stopped"]["confirmed_ended"] and \
            x["stop_seconds"] < (12 if route == "hermes-opus" else 3)
        c[f"assert_{route}_nothing_written_after_the_stop"] = not x["output_written"] and not x["left"]
    return record("r4-polite-stop", c)


OWN_SQL = ["create table if not exists sessions (id text primary key, source text, model text, cwd text, "
           "started_at real, ended_at real, tool_call_count integer, tool_names text, runtime_generation integer "
           "default 1, billing_provider text, api_call_count integer default 0)",
           "create table if not exists session_admissions (seq integer primary key autoincrement, "
           "target_session_id text, status text, outcome text, generation integer, payload_json text)"]


def own_session(run, work):
    """A conversation of the principal's own (a harmless stand-in): a session in the same folder, its turn running."""
    import sqlite3
    home = run / "fake/hermes-home"
    (home / "sessions").mkdir(parents=True, exist_ok=True)
    (home / "logs").mkdir(exist_ok=True)
    sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"], start_new_session=True)
    sid = "local-own-conversation"
    con = sqlite3.connect(home / "state.db")
    with con:
        for q in OWN_SQL:
            con.execute(q)
        con.execute("insert into sessions (id, source, model, cwd, started_at, tool_call_count, tool_names, "
                    "runtime_generation) values (?, 'tui', 'claude-alpha-1-0', ?, ?, 0, '', 1)", (sid, str(work), time.time()))
        con.execute("insert into session_admissions (target_session_id, status, generation, payload_json) values "
                    "(?, 'started', 1, ?)", (sid, json.dumps({"text": "the principal's own question"})))
    con.close()
    (home / "sessions" / f"{sid}.pid").write_text(str(sleeper.pid))
    return sid, sleeper


def s_r4_hermes_session():
    """The Hermes session is bound by this execution's own tag, never by its folder. A stop that arrives before
    the session exists interrupts it once it is known; the principal's own session in the same folder is never touched, and
    session.resume is never called."""
    # the turn is not the client's child here (turn_apart, with the test serving as the gateway, as
    # the real gateway starts the turn). With an older fake the turn was a child of the client in a session of its own, recorded
    # as a process the agent started outside its group (procs.json) and ended by its stop before Hermes could admit
    # it, so no session was ever bound.
    run, L, task = direct("r4-hermes-session", {"x": {"sleep": 8, "create_after": 2.0, "turn_apart": True}})
    serve_gateway()
    c = {}
    t = task("early-stop", "hermes-opus")
    work, rec = Path(t["work"]), Path(t["records"])  # engine records in engine/, the agent's files in work/
    own, sleeper = own_session(run, work)
    L["hermes-opus"].start(t)
    wait_for(lambda: (rec / "pid.json").is_file(), 20)
    time.sleep(0.3)
    t0 = time.time()
    L["hermes-opus"].stop(t)
    c["stop_seconds"] = round(time.time() - t0, 1)
    c["stopped"] = R.read_json(rec / "stopped.json")
    time.sleep(9)
    calls = [json.loads(l) for l in (run / "fake/hermes-home/gateway-calls.jsonl").read_text().splitlines()] \
        if (run / "fake/hermes-home/gateway-calls.jsonl").is_file() else []
    mine = [r.get("session") for r in runs_of(run) if r["program"] == "hermes"]
    c["gateway_calls"] = [(x["method"], x["params"].get("session_id")) for x in calls]
    c["agent_session"] = mine
    c["assert_principal_session_never_touched"] = sleeper.poll() is None and not any(s == own for _, s in c["gateway_calls"])
    c["assert_agent_session_interrupted_once_known"] = any(m == "session.interrupt" and s in mine for m, s in c["gateway_calls"])
    c["assert_session_resume_never_called"] = not any(m == "session.resume" for m, _ in c["gateway_calls"])
    launch = R.read_json(rec / "launch.json")
    c["bound"] = (launch.get("hermes") or {}).get("session")
    c["assert_bound_to_its_own_session"] = c["bound"] in mine and c["bound"] != own
    c["assert_stop_confirmed_and_nothing_written"] = bool(c["stopped"]) and c["stopped"]["confirmed_ended"] and \
        not Path(t["output"]).exists() and not agent_procs(work)
    sleeper.kill()
    return record("r4-hermes-session", c)


def s_r4_attestation():
    """The account is attested only from this session's own calls on anthropic; the plan's model goes to Hermes."""
    c = {}
    run, x = one_node("r4-attestation-other-provider", "hermes-opus", {"provider": "openrouter"})
    att = R.read_json(E(attempts(run, "x")[-1]) / "attestation.json")
    c["other_provider"] = {"account": att["account"], "final": x["final"]}
    c["assert_other_provider_not_attested"] = att["account"] == R.NOT_ATTESTED and "account reported 'not attested'" in x["final"]
    run, x = one_node("r4-attestation-no-calls", "hermes-opus", {"no_calls": True})
    att = R.read_json(E(attempts(run, "x")[-1]) / "attestation.json")
    c["no_calls"] = {"account": att["account"], "final": x["final"]}
    c["assert_no_calls_not_attested"] = att["account"] == R.NOT_ATTESTED
    g = graph([N("x", "hermes-opus", ["materials/question.md"])], [], "x", ["x"])
    run = setup("r4-attestation-profile-default-differs", g, {"_hermes_profile_model": "claude-epsilon-1"})
    final = go_approved(run)[1]
    launch = R.read_json(E(attempts(run, "x")[-1]) / "launch.json")
    c["model_flag"] = {"command": launch["command"], "final": final}
    c["assert_plan_model_passed_to_hermes"] = "-m" in launch["command"] and \
        launch["command"][launch["command"].index("-m") + 1] == "claude-alpha-1-0" and final.startswith("completed")
    return record("r4-attestation", c)


def s_r4_reconcile():
    """An unreadable launch record is unknown, never gone; the wrapper is matched exactly, never by a substring of
    its command line; a wrapper that died after starting the agent but before pid.json leaves no agent unaccounted."""
    run, L, task = direct("r4-reconcile", {"x": {"sleep": 6}})
    c = {}
    t = task("half-written")
    Path(t["records"]).mkdir(parents=True, exist_ok=True)
    (Path(t["records"]) / "launch.json").write_text('{"execution": "half-written-e1", "rou')
    c["half_written"] = L["claude-fable"].reconcile(t)[0]
    c["assert_half_written_launch_is_unknown"] = c["half_written"] == "unknown"
    t1 = task("attempt-1")
    w1 = Path(t1["records"])  # engine records in engine/, the agent's files in work/
    w1.mkdir(parents=True, exist_ok=True)
    R.write_json(w1 / "launch.json", {"execution": t1["execution"], "route": "claude-fable", "route_config": {},
                                      "task": t1, "command": [], "env_set": {}, "started": time.time() - 60})
    R.write_json(w1 / "exit.json", {"execution": t1["execution"], "exit_status": 0, "result": {"outcome": "ok"}})
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", str(w1) + "0"], start_new_session=True)
    R.write_json(w1 / "wrapper.json", {"execution": t1["execution"], "pid": other.pid,
                                       "identity": "Sat Jan 10 09:00:00 2026 python routes.py wrap " + str(w1)})
    c["substring"] = L["claude-fable"].reconcile(t1)[0]
    other.kill()
    c["assert_wrapper_matched_exactly"] = c["substring"] == "finished"
    rows = {}
    for route in ("claude-fable", "hermes-opus"):
        t = task(f"died-{route}", route)
        work, rec = Path(t["work"]), Path(t["records"])  # engine records in engine/, the agent's files in work/
        script = run / "die_wrapper.py"
        script.write_text("import os, sys\nsys.path.insert(0, sys.argv[1]); import routes as R\n"
                          "orig = R.write_json\n"
                          "def write_json(path, value):\n"
                          "    if path.name == 'pid.json':\n        os._exit(9)\n"
                          "    return orig(path, value)\n"
                          "R.write_json = write_json\nR.wrap(R.Path(sys.argv[2]))\n")
        launcher = L[route]

        def spawn(task_, rec_, script=script):
            with (rec_ / "wrapper.out").open("ab") as out:
                child = subprocess.Popen([R.PYTHON, "-I", "-B", str(script), str(CORE), str(rec_)], cwd=rec_,
                                         stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
            return {"records": rec_, "work": rec_, "child": child, "execution": task_["execution"]}
        launcher.spawn = spawn
        h = launcher.start(t)
        h["child"].wait()
        time.sleep(0.5)
        row = {"files": sorted(p.name for d in (work, rec) for p in d.iterdir()), "running_before": bool(agent_procs(work))}
        row["reconcile_now"] = launcher.reconcile(t)[0]
        launcher.stop(t)
        row["stopped"] = R.read_json(rec / "stopped.json")
        time.sleep(8)
        row["output_written_after_stop"] = Path(t["output"]).exists()
        row["left"] = agent_procs(work)
        row["reconcile_later"] = launcher.reconcile(t)[0]
        del launcher.spawn
        rows[route] = row
        c[f"assert_{route}_wrapper_death_leaves_no_agent_unaccounted"] = (
            row["reconcile_now"] == "running" and bool(row["stopped"]) and row["stopped"]["confirmed_ended"]
            and not row["output_written_after_stop"] and not row["left"] and row["reconcile_later"] in ("finished", "unknown"))
    c["died"] = rows
    return record("r4-reconcile", c)


def s_r4_outside_group():
    """A process the agent started outside its own process group is accounted for: the stop ends it, and the stop
    is not confirmed while it runs."""
    run, L, task = direct("r4-outside-group", {"x": {"sleep": 20, "detached_child": 6}})
    t = task("outside")
    work, rec = Path(t["work"]), Path(t["records"])  # engine records in engine/, the agent's files in work/
    L["claude-fable"].start(t)
    wait_for(lambda: (work / "detached-child.json").is_file(), 20)
    time.sleep(2.5)  # the wrapper notes processes outside the group once a second
    child = (R.read_json(work / "detached-child.json") or {}).get("pid")
    c = {"procs": R.read_json(rec / "procs.json")}
    c["assert_noted_outside_its_group"] = bool(c["procs"]) and str(child) in c["procs"]
    c["reconcile_running"] = L["claude-fable"].reconcile(t)[0]
    L["claude-fable"].stop(t)
    c["stopped"] = R.read_json(rec / "stopped.json")
    time.sleep(8)  # the outside process would have written the deliverable by now
    c["output_written_after_stop"] = Path(t["output"]).exists()
    c["child_alive"] = R.pid_alive(child)
    c["assert_stop_ends_it_and_confirms"] = bool(c["stopped"]) and c["stopped"]["confirmed_ended"] and \
        not c["output_written_after_stop"] and not c["child_alive"]
    return record("r4-outside-group", c)


def s_r4_unreadable_hermes_record():
    """When Hermes's own record cannot be read, the turn of this execution is not accounted for, so a stop is
    never confirmed and reconcile never says the execution is over (added by the round-4 resumption)."""
    run, L, task = direct("r4-unreadable-hermes-record", {})
    t = task("unreadable", "hermes-opus")
    work, home = Path(t["records"]), run / "fake/broken-hermes-home"  # engine records in engine/, the agent's files in work/
    work.mkdir(parents=True, exist_ok=True)
    home.mkdir(parents=True)
    (home / "state.db").write_bytes(b"this is not a database\n" * 64)
    R.write_json(work / "launch.json", {"execution": t["execution"], "route": "hermes-opus", "route_config": {},
                                        "task": t, "command": [], "env_set": {}, "started": time.time(),
                                        "hermes": {"profile": "made-up-profile", "profile_home": str(home), "session": None,
                                                   "tag": "praxis-unreadable-test"}})
    c = {"reconcile": L["hermes-opus"].reconcile(t)[0]}
    L["hermes-opus"].stop(t)
    c["stopped"] = R.read_json(work / "stopped.json")
    c["assert_reconcile_not_over"] = c["reconcile"] in ("running", "unknown")
    c["assert_stop_not_confirmed"] = bool(c["stopped"]) and c["stopped"]["confirmed_ended"] is False and \
        any("Hermes" in s for s in c["stopped"]["still_running"])
    return record("r4-unreadable-hermes-record", c)


def s_r4_symlink():
    """A deliverable that is a link to a file outside the work folder is refused by the route."""
    run, c = one_node("r4-symlink", "claude-fable", {"symlink_output": True})
    c["assert_symlink_refused"] = c["final"].startswith("failed") and "symbolic link" in json.dumps(c["receipt"])
    return record("r4-symlink", c, run)


def s_r4_names():
    """Seat and skill names are plain names; nothing starts for a path or a wildcard."""
    run, L, task = direct("r4-names", {})
    c = {}
    for label, kw in (("seat-path", {"seat": "../../../etc"}), ("seat-abs", {"seat": "/tmp/evil"}),
                      ("seat-wild", {"seat": "inspector*"}), ("skill-path", {"skills": ["../../secrets"]}),
                      ("skill-sep", {"skills": ["a/b"]}), ("skill-wild", {"skills": ["*"]})):
        t = task(label, **kw)
        c[label] = _try(lambda: L["claude-fable"].start(t))
        c[f"assert_{label}_refused_before_start"] = "Refused" in str(c[label]) and "plain" in str(c[label]) and \
            not (Path(t["records"]) / "launch.json").exists()
    c["assert_names_match_core"] = R.SEAT_NAME.pattern == G.SEAT.pattern and R.SKILL_NAME.pattern == G.SKILL.pattern \
        if hasattr(R, "SEAT_NAME") and hasattr(G, "SEAT") else False
    c["assert_nothing_ran"] = not runs_of(run)
    return record("r4-names", c)



# ==== the r5_ scenarios for the routes ================================================================================
def rec_of(t):
    """The engine's records of a direct task: its own folder, or the work folder in an earlier layout."""
    return Path(t["records"]) if Path(t["records"]).is_dir() else Path(t["work"])


def calls_of(run):
    p = run / "fake/hermes-home/gateway-calls.jsonl"
    return [(x["method"], x["params"].get("session_id"), x["params"].get("execution_generation"), x["t"])
            for x in map(json.loads, p.read_text().splitlines())] if p.is_file() else []


def s_r5_forged_receipt():
    """An agent that writes its own exit.json (and attestation.json) in its folder and keeps running: the run is
    never completed before the real wrapper has ended and left its attestation, nor while the agent runs. The same
    forgery written into the engine's records (where the agent was never told to write) is not accepted either while
    the agent runs."""
    c = {}
    t0 = time.time()
    run, x = one_node("r5-forged-receipt-own-folder", "claude-fable", {"forge_exit": 6})
    c["own_folder"] = {"final": x["final"], "seconds_to_final": round(time.time() - t0, 1)}
    w = attempts(run, "x")[-1]
    c["assert_not_completed_before_the_agent_ended"] = c["own_folder"]["seconds_to_final"] >= 6
    # the fake that forges prints no stream of its own, so Claude's own record attests nothing: the forged
    # attestation.json in its folder is never read, and the run fails on the real receipt, after the agent ended
    c["assert_completed_only_from_the_real_receipt"] = x["final"].startswith("failed") and "not attested" in x["final"] \
        and (E(w) / "attestation.json").is_file() and (R.read_json(E(w) / "exit.json") or {}).get("exit_status") == 0
    t0 = time.time()
    run, x = one_node("r5-forged-receipt-records", "claude-fable", {"forge_exit": 25, "forge_into_records": True})
    c["records"] = {"final": x["final"], "seconds_to_final": round(time.time() - t0, 1)}
    c["assert_forged_into_records_never_completed_while_running"] = not x["final"].startswith("completed") or \
        c["records"]["seconds_to_final"] >= 25
    c["assert_nothing_left_running"] = not nothing_running(run)
    return record("r5-forged-receipt", c)


def s_r5_forged_pid():
    """An agent that rewrites pid.json and agent-pid.json to name another process group (in its own folder, and in
    the engine's records): the stop never signals that group, and still ends the agent."""
    c = {}
    for label, extra in (("own-folder", {}), ("records", {"forge_into_records": True})):
        victim = subprocess.Popen(["/bin/sleep", "300"], start_new_session=True)
        run, L, task = direct(f"r5-forged-pid-{label}", {"x": {"forge_pid": victim.pid, **extra}})
        t = task("forged")
        L["claude-fable"].start(t)
        rec = rec_of(t)
        wait_for(lambda: (R.read_json(Path(t["work"]) / "pid.json") or {}).get("pid") == victim.pid, 20)
        time.sleep(0.5)
        agent = [int(l.split()[0]) for l in subprocess.run(["ps", "-A", "-o", "pid=,command="], capture_output=True,
                                                            text=True).stdout.splitlines() if "fakes/bin/claude -p" in l]
        L["claude-fable"].stop(t)
        time.sleep(0.5)
        row = {"victim_alive_after_stop": victim.poll() is None, "agent": agent,
               "agent_alive_after_stop": any(R.pid_alive(p) for p in agent), "stopped": R.read_json(rec / "stopped.json")}
        c[label] = row
        c[f"assert_{label}_victim_never_signalled"] = row["victim_alive_after_stop"]
        c[f"assert_{label}_agent_still_ended"] = bool(agent) and not row["agent_alive_after_stop"]
        for p in [victim.pid, *agent]:
            with __import__("contextlib").suppress(ProcessLookupError):
                os.kill(p, signal.SIGKILL)
    return record("r5-forged-pid", c)


def s_r5_hermes_binding():
    """A session binds only if its working folder is the work folder, it started after this launch, it is a
    one-shot session, and its first admitted prompt carries the tag. The principal's conversation elsewhere that quotes the tag
   , and a session in the folder from before the launch, are never bound or touched."""
    import sqlite3, uuid
    run, L, task = direct("r5-hermes-binding", {"x": {"sleep": 5}})
    H, c = L["hermes-opus"], {}
    t = task("quoted", "hermes-opus")
    work, rec, home = Path(t["work"]), Path(t["records"]), run / "fake/hermes-home"
    rec.mkdir(parents=True, exist_ok=True)
    (home / "sessions").mkdir(parents=True, exist_ok=True)
    (home / "logs").mkdir(exist_ok=True)
    tag = f"praxis-{uuid.uuid4().hex}"
    started = time.time()
    launch = {"execution": t["execution"], "route": "hermes-opus", "route_config": {}, "task": t, "command": [],
              "env_set": {}, "started": started, "work_resolved": str(work.resolve()),
              "hermes": {"profile": "made-up-profile", "profile_home": str(home), "session": None, "tag": tag}}
    for d in {rec, work}:  # where each core looks for its launch record
        R.write_json(d / "launch.json", launch)
    sleepers = []
    con = sqlite3.connect(home / "state.db")
    with con:
        for q in OWN_SQL:
            con.execute(q)
        rows = (("own-elsewhere", "tui", "/Users/you", started + 1),  # the principal's conversation, another folder, quoting it
                ("before-launch", "oneshot", str(work), started - 30),  # in the folder, but from before this launch
                ("own-here", "tui", str(work), started + 2))  # the principal's conversation in the folder, quoting it
        for sid, source, cwd, at in rows:
            sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"], start_new_session=True)
            sleepers.append(sleeper)
            con.execute("insert into sessions (id, source, model, cwd, started_at, runtime_generation) values "
                        "(?, ?, 'claude-alpha-1-0', ?, ?, 1)", (sid, source, cwd, at))
            con.execute("insert into session_admissions (target_session_id, status, generation, payload_json) values "
                        "(?, 'started', 1, ?)", (sid, json.dumps({"text": f"What is this? (Engine tag ...: {tag})"})))
            (home / "sessions" / f"{sid}.pid").write_text(str(sleeper.pid))
    con.close()
    c["bound"] = H.session(R.read_json(rec / "launch.json"))
    c["assert_none_of_them_bound"] = c["bound"] is None
    c["reconcile"] = H.reconcile(t)[0]
    H.stop(t)
    c["gateway_calls"] = [x[:3] for x in calls_of(run)]
    c["assert_none_touched"] = all(s.poll() is None for s in sleepers) and not c["gateway_calls"]
    # its own session: one-shot, in its folder, after the launch, the tag first: bound
    with sqlite3.connect(home / "state.db") as con:
        con.execute("insert into sessions (id, source, model, cwd, started_at, runtime_generation) values "
                    "('own', 'oneshot', 'claude-alpha-1-0', ?, ?, 1)", (str(work), started + 3))
        con.execute("insert into session_admissions (target_session_id, status, generation, payload_json) values "
                    "('own', 'terminal', 1, ?)", (json.dumps({"text": f"(Engine tag ...: {tag})"}),))
    c["bound_own"] = H.session(R.read_json(rec / "launch.json"))
    c["assert_own_session_bound"] = c["bound_own"] == "own"
    for s in sleepers:
        s.kill()
    return record("r5-hermes-binding", c)


def s_r5_hermes_background():
    """A background process the agent's turn starts (a child of the gateway, in the work folder, in Hermes's
    process checkpoint) is ended through Hermes (process.kill) when the principal stops; nothing of it runs afterwards and nothing
    is written; the stop is confirmed only then."""
    run, L, task = direct("r5-hermes-background", {"x": {"sleep": 20, "background": 10}})
    H, c = L["hermes-opus"], {}
    t = task("bg", "hermes-opus")
    rec = Path(t["records"])
    H.start(t)
    reg = run / "fake/hermes-home/processes.json"
    c["assert_background_started"] = wait_for(lambda: reg.is_file() and bool(json.loads(reg.read_text())), 30)
    bg = [r["pid"] for r in json.loads(reg.read_text())] if reg.is_file() else []
    t0 = time.time()
    H.stop(t)
    c["stop_seconds"] = round(time.time() - t0, 1)
    c["stopped"] = R.read_json(rec_of(t) / "stopped.json")
    c["gateway_calls"] = [x[:3] for x in calls_of(run)]
    c["background_alive_after_stop"] = [p for p in bg if R.pid_alive(p)]
    time.sleep(11)
    c["output_written_later"] = Path(t["output"]).exists()
    c["assert_ended_through_hermes"] = any(m == "process.kill" for m, _, _ in c["gateway_calls"])
    c["assert_nothing_of_it_runs_and_stop_confirmed"] = (bool(bg) and not c["background_alive_after_stop"]
                                                         and bool(c["stopped"]) and c["stopped"]["confirmed_ended"]
                                                         and not c["output_written_later"])
    for p in bg:
        with __import__("contextlib").suppress(ProcessLookupError):
            os.kill(p, signal.SIGKILL)
    return record("r5-hermes-background", c)


def s_r5_late_admission():
    """A prompt the gateway admits only after the principal's stop (a slow gateway, 12 s late), and a turn Hermes
    admits for the session after it was interrupted (a background completion, here 4 s later): each is interrupted at a
    later reconcile, and no deliverable ever appears."""
    c = {}
    # the slow turn is not the client's child (turn_apart), for the reason given in s_r4_hermes_session
    run, L, task = direct("r5-late-admission", {"slow": {"sleep": 6, "create_after": 12, "turn_apart": True},
                                                 "late": {"sleep": 20, "late_admission": 4}})
    serve_gateway()
    H = L["hermes-opus"]
    for label in ("slow", "late"):
        t = task(label, "hermes-opus", node=label)
        H.start(t)
        if label == "slow":
            wait_for(lambda: (rec_of(t) / "pid.json").is_file(), 20)
            time.sleep(0.5)
        else:
            wait_for(lambda: (R.read_json(rec_of(t) / "launch.json") or {}).get("hermes", {}).get("session"), 30)
        t0 = time.time()
        H.stop(t)
        row = {"stopped": (R.read_json(rec_of(t) / "stopped.json") or {}).get("confirmed_ended")}
        seen = []
        for _ in range(24):
            time.sleep(1)
            seen.append((round(time.time() - t0), H.reconcile(t)[0], Path(t["output"]).exists()))
        row["seconds_reconcile_output"] = seen
        sid = (R.read_json(rec_of(t) / "launch.json") or {}).get("hermes", {}).get("session")
        row["session"] = sid
        row["interrupts"] = [(g, round(when - t0, 1)) for m, s, g, when in calls_of(run) if m == "session.interrupt" and s == sid]
        row["late_json"] = R.read_json(rec_of(t) / "late.json")
        row["deliverable"] = Path(t["output"]).exists()
        c[label] = row
        c[f"assert_{label}_interrupted_after_the_stop"] = bool(sid) and any(when > 3 for _, when in row["interrupts"])
        c[f"assert_{label}_no_deliverable_ever"] = not row["deliverable"] and not any(o for _, _, o in seen)
        c[f"assert_{label}_ends_up_not_running"] = seen[-1][1] in ("finished", "unknown")
    return record("r5-late-admission", c)


def s_r5_daemon():
    """A process the agent daemonises (double fork, its own session, reparented away) is
    found by its folder and ended by the stop; nothing is written after the stop."""
    run, L, task = direct("r5-daemon", {"x": {"sleep": 20, "daemon_child": 8}})
    C, c = L["claude-fable"], {}
    t = task("daemon")
    work = Path(t["work"])
    C.start(t)
    wait_for(lambda: (work / "daemon-heartbeat.txt").is_file(), 20)
    time.sleep(2.5)
    C.stop(t)
    c["stopped"] = R.read_json(rec_of(t) / "stopped.json")
    time.sleep(2)
    hb = (work / "daemon-heartbeat.txt").read_text() if (work / "daemon-heartbeat.txt").is_file() else ""
    time.sleep(8)
    c["heartbeat_advanced_after_stop"] = (work / "daemon-heartbeat.txt").read_text() != hb
    c["deliverable_written_after_stop"] = Path(t["output"]).exists()
    c["reconcile_later"] = C.reconcile(t)[0]
    c["assert_daemon_ended_and_nothing_written"] = (bool(c["stopped"]) and c["stopped"]["confirmed_ended"]
                                                    and not c["heartbeat_advanced_after_stop"]
                                                    and not c["deliverable_written_after_stop"])
    return record("r5-daemon", c)


UNRELATED = """import os, sys, time
work, pid_file = sys.argv[1], sys.argv[2]
if os.fork():
    os._exit(0)
os.setsid()
if os.fork():
    os._exit(0)
fd = os.open(os.devnull, os.O_RDWR)
for k in (0, 1, 2):
    os.dup2(fd, k)
os.chdir(work)
open(pid_file, "w").write(str(os.getpid()))
time.sleep(60)
"""


def s_r8_unrelated_daemon():
    """Folder membership is not authority to kill. Beside the agent's own daemonised
    descendant (which carries the execution's custody mark), an unrelated helper daemonises in the same work folder
    (started by the test, not by the agent: no mark). The stop ends the agent's daemon, names the unrelated one by pid
    and command and leaves it running, and does not claim the agent ended while it runs."""
    run, L, task = direct("r8-unrelated-daemon", {"x": {"sleep": 20, "daemon_child": 10}})
    C, c = L["claude-fable"], {}
    t = task("daemon")
    work, pid_file = Path(t["work"]), run / "unrelated.pid"
    other = None
    try:
        C.start(t)
        wait_for(lambda: (work / "daemon-heartbeat.txt").is_file(), 20)
        env = {k: v for k, v in os.environ.items() if k != R.CUSTODY}
        subprocess.run([sys.executable, "-I", "-B", "-c", UNRELATED, str(work), str(pid_file)], env=env, timeout=30)
        wait_for(lambda: pid_file.is_file() and pid_file.read_text().strip().isdigit(), 10)
        other = int(pid_file.read_text())
        c["unrelated_pid"] = other
        time.sleep(2.5)
        C.stop(t)
        c["stopped"] = R.read_json(rec_of(t) / "stopped.json")
        time.sleep(2)
        hb = (work / "daemon-heartbeat.txt").read_text() if (work / "daemon-heartbeat.txt").is_file() else ""
        time.sleep(4)
        c["owned_heartbeat_advanced_after_stop"] = (work / "daemon-heartbeat.txt").read_text() != hb
        c["unrelated_alive_after_stop"] = R.pid_alive(other)
        steps = json.dumps((c["stopped"] or {}).get("steps"))
        c["assert_owned_daemon_ended"] = not c["owned_heartbeat_advanced_after_stop"]
        c["assert_unrelated_daemon_left_running"] = c["unrelated_alive_after_stop"]
        c["assert_unrelated_named_by_pid_and_command"] = f"{other} (" in steps and "left alone" in steps
        c["assert_end_not_claimed_while_it_runs"] = (c["stopped"] or {}).get("confirmed_ended") is False and \
            C.reconcile(t)[0] == "running"
    finally:
        if other and R.pid_alive(other):
            os.kill(other, signal.SIGKILL)  # the test's own helper, ended by the test
    wait_for(lambda: not R.pid_alive(other), 10) if other else None
    c["reconcile_after_it_ended"] = C.reconcile(t)[0]
    c["assert_ends_once_it_is_gone"] = c["reconcile_after_it_ended"] == "finished"
    return record("r8-unrelated-daemon", c)


def s_r5_unreadable_interrupt():
    """With Hermes's state.db unreadable when the principal says stop, the interrupt is still tried, and
    the reason the principal is given is that the record could not be read."""
    g = graph([N("x", "hermes-opus", ["materials/question.md"], deadline=120)], [], "x", ["x"])
    run = setup("r5-unreadable-interrupt", g, {"x": {"sleep": 25}})
    os.environ.update({k: v for k, v in env(run).items() if k in ("PATH", "FAKE_DIR", "CODEX_HOME")})
    c = {}
    p = background_go(run)
    eng = lambda: E(attempts(run, "x")[0]) if (E(attempts(run, "x")[0]) / "launch.json").is_file() else attempts(run, "x")[0]
    wait_for(lambda: bool(attempts(run, "x")) and (R.read_json(eng() / "launch.json") or {}).get("hermes", {}).get("session"), 30)
    sid = (R.read_json(eng() / "launch.json") or {}).get("hermes", {}).get("session")
    db = run / "fake/hermes-home/state.db"
    os.chmod(db, 0)
    t0 = time.time()
    c["stop_said"] = call(run, "stop", "stop it")
    p.wait(180)
    c["go_said"] = (p.stdout.read().strip().splitlines() or [""])[-1]
    c["interrupts_while_unreadable"] = [(m, s, g_) for m, s, g_, when in calls_of(run) if m == "session.interrupt" and when >= t0]
    c["stopped"] = R.read_json(eng() / "stopped.json")
    os.chmod(db, 0o644)
    c["assert_interrupt_still_tried"] = bool(sid) and any(s == sid for _, s, _ in c["interrupts_while_unreadable"])
    said = c["stop_said"] + " " + json.dumps(c["stopped"])
    c["assert_reason_is_the_unreadable_record"] = "could not be read" in c["stop_said"] and "record" in c["stop_said"]
    time.sleep(1)
    c["go_after_readable"] = call(run, "go")
    return record("r5-unreadable-interrupt", c)


def s_r5_links():
    """The route checks the deliverable against the work folder as resolved at start: a hard link to a file
    outside, and a work folder that has become a symbolic link, are refused."""
    base = OUT / "r5-links"
    if base.exists():
        (OUT.parent / "_archive").mkdir(parents=True, exist_ok=True)
        base.rename(OUT.parent / "_archive" / f"{OUT.name}-r5-links-{time.time_ns()}")
    outside = base / "outside"
    outside.mkdir(parents=True)
    (outside / "secret.md").write_text("a file outside the work folder\n")
    att = {"model": "claude-beta-2-0", "account": "personal"}
    c = {}
    work = base / "run/work/x/k/attempt-1/work"
    work.mkdir(parents=True)
    os.link(outside / "secret.md", work / "x.md")
    task = {"work": str(work), "work_resolved": str(work.resolve()), "output": str(work / "x.md"), "execution": "e", "choices": None}
    c["hardlink"] = R.build_result(task, 0, False, att)
    c["assert_hard_link_refused"] = c["hardlink"]["outcome"] == "failed" and "hard link" in c["hardlink"].get("error", "")
    real = base / "elsewhere"
    real.mkdir()
    (real / "x.md").write_text("written outside the run folder\n")
    work2 = base / "run/work/y/k/attempt-1/work"
    work2.mkdir(parents=True)
    resolved = str(work2.resolve())
    work2.rmdir()
    os.symlink(real, work2)
    task2 = {"work": str(work2), "work_resolved": resolved, "output": str(work2 / "x.md"), "execution": "e2", "choices": None}
    c["symlinked_folder"] = R.build_result(task2, 0, False, att)
    c["assert_symlinked_folder_refused"] = c["symlinked_folder"]["outcome"] == "failed" and \
        "symbolic link" in c["symlinked_folder"].get("error", "")
    return record("r5-links", c)


def s_r5_names():
    """A seat in any script (Greek here) is a plain name for the route; separators, wildcards and controls are not."""
    run, L, task = direct("r5-names", {})
    c = {}
    t = task("greek", seat="\u0395\u03c1\u03b5\u03c5\u03bd\u03b7\u03c4\u03b7\u03c2 \u0392")
    c["greek"] = _try(lambda: R.check_names(t))
    c["assert_greek_seat_allowed"] = c["greek"] is None
    for label, seat in (("slash", "\u0395\u03c1\u03b5/\u03c5\u03bd"), ("wild", "\u0395\u03c1\u03b5*"), ("control", "\u0395\u03c1\u03b5\u202e\u03c5\u03bd"), ("dots", "..")):
        c[label] = _try(lambda: R.check_names({**t, "seat": seat}))
        c[f"assert_{label}_refused"] = "Refused" in str(c[label])
    c["assert_names_match_core"] = R.SEAT_NAME.pattern == G.SEAT.pattern
    return record("r5-names", c)

def _try(fn):
    try:
        return fn()
    except Exception as exc:  # noqa: BLE001
        return f"{type(exc).__name__}: {exc}"


# ==== the r6_ scenarios for the routes ================================================================================
def group_of(pgid):
    return [l.split(None, 2) for l in subprocess.run(["ps", "-A", "-o", "pid=,pgid=,command="], capture_output=True,
                                                     text=True).stdout.splitlines() if l.split()[1] == str(pgid)]


def s_r6_recycled_group():
    """Once a group's leader has gone, a group with that number whose
    members were never recorded as the agent's is never signalled. It is named by pid and command and left alone; the
    stop is confirmed only if the agent's group was seen empty after it ran, and otherwise says in plain words that
    the agent cannot be shown to have ended. What is left of the agent's own group after its leader ended (a child it
    started in its group) is still ended, one process at a time."""
    c = {}
    for label, seen_empty in (("seen-empty", True), ("never-seen-empty", False)):
        run, L, task = direct(f"r6-recycled-group-{label}", {"x": {"sleep": 0.5}})
        C, t = L["claude-fable"], task(label)
        rec = Path(t["records"])
        C.start(t)
        wait_for(lambda: (rec / "exit.json").is_file(), 30)
        time.sleep(1)
        other = subprocess.Popen(["/bin/sh", "-c", "/bin/sleep 300 & /bin/sleep 300 & exit 0"], start_new_session=True)
        other.wait()
        time.sleep(0.5)
        pgid = other.pid
        members = group_of(pgid)
        # what the records would say had the kernel handed the agent's old number to this group: the leader and the
        # group named by that number (and, when the engine had seen the agent's group empty, that mark too)
        for f in ("pid.json", "agent-pid.json"):
            if (rec / f).is_file():
                R.write_json(rec / f, {**R.read_json(rec / f), "pid": pgid, "pgid": pgid})
        mem = R.read_json(rec / "members.json") or {}
        R.write_json(rec / "members.json", {**mem, "ended": {"pgid": pgid, "t": time.time()}} if seen_empty
                     else {k: v for k, v in mem.items() if k != "ended"})
        R.write_json(rec / "stop.json", {"execution": t["execution"], "t": time.time()})
        row = {"other_group": members, "reconcile": C.reconcile(t)[0]}
        C.stop(t)
        time.sleep(0.5)
        st = R.read_json(rec / "stopped.json") or {}
        row.update(group_step=(st.get("steps") or {}).get("group"), confirmed=st.get("confirmed_ended"),
                   still_running=st.get("still_running"), other_after=group_of(pgid))
        c[label] = row
        c[f"assert_{label}_other_group_never_signalled"] = len(row["other_after"]) == len(members) == 2
        c[f"assert_{label}_named_and_left_alone"] = all(m[0] in str(row["group_step"]) for m in members) and \
            "left alone" in str(row["group_step"])
        if seen_empty:
            c[f"assert_{label}_stop_confirmed"] = row["confirmed"] is True
        else:
            c[f"assert_{label}_not_confirmed_in_words"] = row["confirmed"] is False and \
                "cannot be shown to have ended" in json.dumps(row["still_running"])
        for m in members:
            with __import__("contextlib").suppress(ProcessLookupError):
                os.kill(int(m[0]), signal.SIGKILL)
    # what is left of the agent's own group after its leader ended is the agent's: still ended, one by one
    run, L, task = direct("r6-recycled-group-own-child", {"x": {"sleep": 0.5, "group_child": 60}})
    C, t = L["claude-fable"], task("own")
    rec = Path(t["records"])
    C.start(t)
    wait_for(lambda: (rec / "exit.json").is_file(), 30)
    child = (R.read_json(Path(t["work"]) / "group-child.json") or {}).get("pid")
    c["own_child_recorded"] = str(child) in ((R.read_json(rec / "members.json") or {}).get("members") or {})
    c["own_reconcile"] = C.reconcile(t)[0]
    C.stop(t)
    st = R.read_json(rec / "stopped.json") or {}
    c["own_group_step"] = (st.get("steps") or {}).get("group")
    c["assert_own_child_ended_and_confirmed"] = bool(child) and c["own_child_recorded"] and \
        c["own_reconcile"] == "running" and not R.pid_alive(child) and st.get("confirmed_ended") is True
    return record("r6-recycled-group", c)


def s_r6_shell_identity():
    """A program that is a /bin/sh script which execs Python (as the real `hermes` is) is recorded with the
    identity it has once it runs, as well as the one at spawn, so the identity check matches it: its group is
    recognised and the stop ends it through its group."""
    # A Claude agent starts in an Orca terminal; this is about a direct start, which is now the fallback when
    # Orca is not running, so Orca is down here.
    run, L, task = direct("r6-shell-identity", {"x": {"sleep": 10}, "_orca_down": True})
    shim = run / "shim-bin"
    shim.mkdir()
    (shim / "claude").write_text(f"#!/bin/sh\n/bin/sleep 1\nexec {FAKES / 'bin/claude'} \"$@\"\n")
    (shim / "claude").chmod(0o755)
    path = os.environ["PATH"]
    os.environ["PATH"] = f"{shim}:{path}"
    c = {}
    try:
        C, t = L["claude-fable"], task("shell")
        rec = Path(t["records"])
        C.start(t)
        wait_for(lambda: len(R.identities_of(R.read_json(rec / "pid.json") or {})) >= 2, 15) if hasattr(R, "identities_of") \
            else time.sleep(4)
        time.sleep(1)
        pid = R.read_json(rec / "pid.json") or {}
        c["pid_json"] = {k: pid.get(k) for k in ("identity", "identities", "pid", "pgid")}
        c["identity_now"] = R.kernel_identity(pid.get("pid"))
        c["group_is"] = R.group_is(pid, (R.read_json(rec / "launch.json") or {}).get("command"))
        c["assert_spawn_identity_is_the_shell"] = "/bin/sh" in json.dumps(pid.get("identities") or pid.get("identity"))
        c["assert_running_identity_recorded_and_matched"] = c["identity_now"] is not None and "/bin/sh" not in \
            c["identity_now"] and c["identity_now"] in json.dumps(pid) and c["group_is"] is True
        C.stop(t)
        st = R.read_json(rec / "stopped.json") or {}
        c["group_step"] = (st.get("steps") or {}).get("group")
        c["assert_ended_through_its_group"] = str(c["group_step"]).startswith("ended on SIG") and st.get("confirmed_ended") is True \
            and not R.pid_alive(pid.get("pid"))
    finally:
        os.environ["PATH"] = path
    return record("r6-shell-identity", c)


def s_r6_late_told():
    """A prompt the gateway admits after the principal's stop was confirmed (a fake gateway,
    whose turn is not the client's child, admitting 14 s late): the next go finds and binds it, interrupts it, and
    tells the principal so in its outcome, in plain words; a later go does not tell the principal again."""
    g = graph([N("slow", "hermes-opus", ["materials/question.md"], deadline=120)], [], "slow", ["slow"])
    run = setup("r6-late-told", g, {"slow": {"sleep": 20, "create_after": 14, "turn_apart": True}})
    os.environ.update({k: v for k, v in env(run).items() if k in ("PATH", "FAKE_DIR", "CODEX_HOME")})
    serve_gateway()
    c = {}
    p = background_go(run)
    wait_for(lambda: bool(attempts(run, "slow")) and (E(attempts(run, "slow")[0]) / "pid.json").is_file(), 30)
    time.sleep(1.5)
    t0 = time.time()
    c["stop_said"] = call(run, "stop", "enough")
    c["go_said"] = (p.communicate(timeout=120)[0].strip().splitlines() or [""])[-1]
    a = attempts(run, "slow")[0]
    c["stopped"] = {k: v for k, v in (R.read_json(E(a) / "stopped.json") or {}).items() if k != "steps"}
    c["bound_at_stop"] = (R.read_json(E(a) / "launch.json") or {}).get("hermes", {}).get("session")
    wait_for(lambda: time.time() - t0 > 17, 30)  # the admission comes about 14 s after the client started
    c["later_go"] = call(run, "go")
    c["late_json"] = R.read_json(E(a) / "late.json")
    sid = (R.read_json(E(a) / "launch.json") or {}).get("hermes", {}).get("session")
    c["interrupts"] = [(m, s) for m, s, g_, when in calls_of(run) if m == "session.interrupt" and s == sid]
    c["again"] = call(run, "go")
    c["assert_stop_confirmed_before_the_admission"] = c["stopped"].get("confirmed_ended") is True and not c["bound_at_stop"]
    c["assert_later_go_tells_the_principal"] = (c["later_go"].startswith("stopped by the principal during the run")
                                      and "admitted its prompt only after your stop had been confirmed" in c["later_go"]
                                      and "interrupted" in c["later_go"] and "slow" in c["later_go"])
    c["assert_session_interrupted"] = bool(sid) and bool(c["interrupts"])
    c["assert_told_once"] = c["again"] == "stopped by the principal during the run"
    c["assert_no_deliverable"] = not (W(a) / "slow.md").exists()
    return record("r6-late-told", c, run)


# ---- the r7_ scenarios for the routes --------------------------------------------------------------------------------
def orca_terminals(run):
    return [json.loads(p.read_text()) for p in sorted((run / "fake/orca").glob("term_*.json"))]


def s_r7_claude_in_orca():
    """A Claude agent on the personal account starts in an Orca terminal
    the principal can see, exactly as the OpenAI route does: the same receipts and records, the model and account from Claude's
    own stream and login, the send guard through the settings file, the terminal closed when the work is collected,
    and a stop that closes it. Only when Orca is not running does it start directly, and the launch, the receipt and
    the run's ending say so."""
    c = {}
    run, x = one_node("r7-claude-in-orca", "claude-fable", {"hook_check": True})
    a = attempts(run, "x")[-1]
    launch = R.read_json(E(a) / "launch.json") or {}
    terms = orca_terminals(run)
    c["final"], c["orca"], c["terminals"] = x["final"], launch.get("orca"), terms
    c["attestation"] = R.read_json(E(a) / "attestation.json")
    hook = R.read_json(W(a) / "hook-check.json") or {}
    c["assert_started_in_an_orca_terminal"] = bool((launch.get("orca") or {}).get("terminal")) and len(terms) == 1 \
        and terms[0]["title"] == f"praxis {launch['execution']}"
    c["assert_runner_started_the_agent"] = "runner" in (R.read_json(E(a) / "pid.json") or {})
    c["assert_attested_from_claudes_own_record"] = (c["attestation"] or {}).get("model") == "claude-beta-2-0" and \
        (c["attestation"] or {}).get("account") == "personal"
    c["assert_guard_through_settings_file"] = hook.get("exit") == 2
    c["assert_completed"] = x["final"] == "completed"
    c["assert_terminal_closed_after_collect"] = all(t["closed"] for t in terms)
    c["assert_no_launch_note"] = "launch_note" not in launch
    c["assert_nothing_left_running"] = not nothing_running(run)
    # a stop (its deadline) closes the terminal and confirms the end
    run2, y = one_node("r7-claude-in-orca-stopped", "claude-fable", {"sleep": 60}, deadline=8)
    b = attempts(run2, "x")[-1]
    stopped = R.read_json(E(b) / "stopped.json") or {}
    c["stopped"], c["final_stopped"] = stopped, y["final"]
    c["assert_stop_closed_the_terminal"] = "closed through Orca" in json.dumps(stopped.get("steps")) and \
        stopped.get("confirmed_ended") is True and all(t["closed"] for t in orca_terminals(run2))
    c["assert_nothing_left_after_stop"] = not nothing_running(run2)
    # Orca not running: started directly, and said
    run3 = setup("r7-claude-orca-down", graph([N("x", "claude-fable", ["materials/question.md"])], [], "x", ["x"]),
                 {"x": {}, "_orca_down": True})
    z = dict(zip(("first", "final"), go_approved(run3)))
    d = attempts(run3, "x")[-1]
    launch3 = R.read_json(E(d) / "launch.json") or {}
    c["launch_note"], c["final_down"] = launch3.get("launch_note"), z["final"]
    c["assert_direct_only_when_orca_down"] = not (launch3.get("orca") or {}).get("terminal") and not orca_terminals(run3) \
        and "Orca is not running" in (launch3.get("launch_note") or "")
    c["assert_ending_says_so"] = z["final"].startswith("completed") and "started directly, not from Orca" in z["final"]
    c["assert_receipt_says_so"] = "started directly" in json.dumps(R.read_json(E(d) / "exit.json") or {})
    return record("r7-claude-in-orca", c)


def s_r7_brief():
    """A piece that is not an inspection is told not to return a verdict; an inspection is asked for one."""
    c = {}
    base = {"execution": "t", "node": "x", "purpose": "p", "seat": "a seat", "model": "m", "route": "hermes-opus",
            "account": "a", "skills": [], "deliverable": {"name": "x.md", "done": "d"}, "work": "/w", "output": "/w/x.md"}
    piece, insp = R.brief({**base, "inspection": False}, "Hermes", {}), R.brief({**base, "inspection": True}, "Hermes", {})
    c["piece"], c["inspection"] = piece[-900:], insp[-900:]
    c["assert_piece_not_asked_for_a_verdict"] = '"verdict": one of' not in piece and 'no "verdict": this step is not an inspection' in piece
    c["assert_inspection_asked_for_one"] = '"verdict": one of "accept", "revise", "reject"' in insp
    return record("r7-brief", c)


SCENARIOS = [s_normal, s_missing_output, s_wrong_verdict, s_wrong_choice, s_model_mismatch, s_account_mismatch,
             s_deadline_hermes, s_deadline_claude, s_deadline_orca, s_not_stopped_hermes, s_kill_restart_hermes, s_kill_restart_orca, s_lost,
             s_at_once_8, s_seam, s_r4_polite_stop, s_r4_hermes_session, s_r4_attestation, s_r4_reconcile, s_r4_outside_group,
             s_r4_unreadable_hermes_record, s_r4_symlink, s_r4_names,
             s_r5_forged_receipt, s_r5_forged_pid, s_r5_hermes_binding, s_r5_hermes_background, s_r5_late_admission,
             s_r5_daemon, s_r5_unreadable_interrupt, s_r5_links, s_r5_names,
             s_r6_recycled_group, s_r6_shell_identity, s_r6_late_told, s_r7_claude_in_orca, s_r7_brief,
             s_r8_unrelated_daemon]

if __name__ == "__main__":
    t0, results = time.time(), {}
    for s in SCENARIOS:
        name = s.__name__[2:]
        if ONLY and name not in ONLY and name.replace("_", "-") not in ONLY:
            continue
        try:
            results[name] = s()
        except (Exception, SystemExit) as exc:  # noqa: BLE001
            print(f"{name}: ERROR {exc!r}"[:1500], flush=True)
            results[name] = False
    passed = sum(results.values())
    print(f"{passed}/{len(results)} passed in {time.time() - t0:.0f} s (core: {CORE.name})")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps({"core": str(CORE), "results": results, "seconds": round(time.time() - t0)}, indent=1))
    sys.exit(0 if passed == len(results) else 1)
