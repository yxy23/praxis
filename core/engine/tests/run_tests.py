"""The engine's test suite, with stand-in agents. One command, with the engine's interpreter (one that has Burr):

    PYTHON -I -B core/engine/tests/run_tests.py [NAME ...]

It runs against a made-up home (tests/testhome.py) and writes under PRAXIS_ENGINE_TEST_OUT (default
<TMPDIR>/praxis-engine-tests), never in the tree. The scenario names keep the group they were added in (r2_ to r7_).

Every driver call is a new process (driver.py COMMAND RUN --stand-in), so each resume is from our own JSON.
Each scenario leaves outputs/<name>/ (run folders) with checks.json: what was asserted and what was observed.
The principal's answers are simulated by writing decision.json (version and hash) or by `driver.py answer RUN v1 approve`.
Earlier outputs are moved to outputs/_archive/, never deleted.

  run_tests.py [NAME ...]                 only these scenarios
  run_tests.py --core DIR [NAME ...]      against another copy of the engine (DIR relative to core/engine/), with
                                          its outputs apart
Scenarios are grouped by the part of the engine they cover: r2_* the checker, the format, use and accounts, the page
and the launch seam; r3_* answers, loop rounds, the seam, panels, honest endings, the empty list, reruns and the
page; r4_* the driver's part of stopping and recovery, crossings and the deadline (the routes' part is in
tests/test_routes.py); r5_* to r7_* later conditions of the same kinds.
"""
import hashlib, json, os, re, shutil, signal, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARGS = sys.argv[1:]
CORE = ROOT / ARGS[ARGS.index("--core") + 1] if "--core" in ARGS else ROOT
ONLY = {a for i, a in enumerate(ARGS) if a != "--core" and (i == 0 or ARGS[i - 1] != "--core")}
PY = [sys.executable, "-I", "-B"]
DRIVER, INJECT = str(CORE / "driver.py"), str(ROOT / "tests/inject.py")
CHECK = str(ROOT / "check.py")
REFERENCE = os.environ.get("PRAXIS_TRACE_REFERENCE", "")  # an independent ledger verifier, when one is given
sys.path.insert(0, str(ROOT / "tests"))
import testhome  # noqa: E402
OUT, EX = testhome.out_root() / "core" / (f"_{CORE.name}" if CORE != ROOT else ""), ROOT / "examples"
TEST_HOME = testhome.make(testhome.out_root())  # before any engine module is imported: they read the home
sys.path.insert(0, str(CORE))
import graph as G  # noqa: E402

CATALOGUE = json.loads((EX / "catalogue.json").read_text())
SMALL = json.loads((EX / "research-small.json").read_text())
ALLOWANCE = json.loads((EX / "research-allowance.json").read_text())
WORKSHOP = json.loads((EX / "workshop-panel.json").read_text())
STANDIN = {"research_a": {"sleep": 1.0, "more_needed": True}, "research_b": {"sleep": 1.0},
           "review": {"verdicts": ["revise", "accept"]}}
FAST = {"research_a": {"sleep": 0.02, "more_needed": True}, "research_b": {"sleep": 0.05},
        "review": {"verdicts": ["revise", "accept"]}}


def copy(value):
    return json.loads(json.dumps(value))


def sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def node(g, nid):
    return next(n for n in g["nodes"] if n["id"] == nid)


def catalogue_for_core():
    """An earlier checker (`--core`) that reads one route per model gets the first, so the same graphs can be tried there."""
    cat = copy(CATALOGUE)
    if CORE != ROOT and not (CORE / "launch.py").is_file():
        for m in cat["models"].values():
            m["route"] = m["runs_on"][0]["route"]
    return cat


def setup(name, graph=SMALL, standin=STANDIN):
    run = OUT / name
    if run.exists():
        (OUT / "_archive").mkdir(parents=True, exist_ok=True)
        run.rename(OUT / "_archive" / f"{name.replace('/', '-')}-{time.time_ns()}")
    (run / "materials").mkdir(parents=True)
    (run / "materials/question.md").write_text("Does remote work change who gets promoted?\n")
    (run / "materials/submissions.md").write_text("Submissions to the workshop, one per line.\n")
    (run / "graph.json").write_text(json.dumps(graph, indent=1))
    (run / "catalogue.json").write_text(json.dumps(catalogue_for_core(), indent=1))
    (run / "standin.json").write_text(json.dumps(standin, indent=1))
    return run


def call(run, *args, timeout=180):
    p = subprocess.run(PY + [DRIVER, *args[:1], str(run), *args[1:], "--stand-in"], capture_output=True, text=True,
                       timeout=timeout)
    if p.returncode:
        raise SystemExit(f"{run.name}: driver crashed\n{p.stderr[-1500:]}")
    return p.stdout.strip().splitlines()[-1]


def drive(run):
    return call(run, "go")


def inject(run, mode, *args, timeout=180):
    return subprocess.run(PY + [INJECT, str(CORE), mode, *(args or ("go",))[:1], str(run), *args[1:], "--stand-in"],
                          capture_output=True, text=True, timeout=timeout)


def replan(run, graph, mode=None):
    path = run / f"next-graph-{time.time_ns()}.json"
    path.write_text(json.dumps(graph, indent=1))
    if mode:
        return inject(run, mode, "replan", str(path))
    return call(run, "replan", str(path))


def events(run):
    """(sequence, kind, step, lifecycle, contract) from whichever record the run keeps."""
    trace = run / "trace" / "RESEARCH-TRACE.jsonl"
    if trace.exists():
        rows = [json.loads(l) for l in trace.read_text().splitlines() if l.endswith("}")]
        return [(r["sequence"], r["entry_type"], r["request_id"].split("-", 2)[2], r["lifecycle"],
                 r["responses"][0]["contract"] if r["responses"] else {}) for r in rows]
    path = run / "record.jsonl"
    rows = [json.loads(l) for l in path.read_text().splitlines() if l.endswith("}")] if path.exists() else []
    return [(i, r["kind"], r["step"], r["lifecycle"], r["contract"]) for i, r in enumerate(rows, 1)]


def showing(run):
    """(version label or None, sha256 of shown.json) for what is shown now, in either core's layout."""
    folder = run / "checkpoints" / sha(json.loads((run / "graph.json").read_text()))[:16]  # an earlier layout: one folder per graph hash
    if not folder.is_dir():
        folder = max((run / "checkpoints").glob("v*"), key=lambda p: int(p.name[1:]))
    shown = folder / "shown.json"
    return json.loads(shown.read_text()).get("version"), hashlib.sha256(shown.read_bytes()).hexdigest()


def shown(run):
    return showing(run)[1]


def page(run):
    return max((run / "checkpoints").glob("*/checkpoint.html"), key=lambda p: p.stat().st_mtime_ns).read_text()


def decide(run, word, digest=None, comments="", version=None):
    v, h = showing(run)
    d = {"decision": word, "comments": comments, "sha256": digest or h}
    if version or v:
        d["version"] = version or v
    (run / "decision.json").write_text(json.dumps(d))


def approve_and_run(run):
    first = drive(run)
    decide(run, "approve")
    return first, drive(run)


def starts(rows, kind, step=None):
    return [r for r in rows if r[1] == kind and (step is None or r[2] == step)]


def started(rows):
    return sorted(r[2] for r in rows if r[1] in ("node_start", "branch_start") and "." in r[2] or r[1] == "node_start"
                  and r[2] in {n["id"] for n in SMALL["nodes"]})


def after_last(rows, kind, lifecycle=None):
    marks = [r[0] for r in rows if r[1] == kind and (lifecycle is None or r[3] == lifecycle)]
    return [r for r in rows if r[0] > marks[-1]] if marks else rows


def twice(rows):
    """Keys that ended ok more than once: work that finished and still ran again."""
    seen = {}
    for r in rows:
        if r[1] in ("node_end", "branch_end") and r[3] == "ok":
            seen[r[4]["key"]] = seen.get(r[4]["key"], 0) + 1
    return [k for k, n in seen.items() if n > 1]


def verify(run):
    p = subprocess.run(PY + [CHECK, str(run / "trace"), "--reference", REFERENCE] if REFERENCE else
                       PY + ["-c", "import sys; sys.path.insert(0, sys.argv[1]); import ledger; r = ledger.verify(sys.argv[2]); "
                             "print(f'ours: ok={r.ok} entries={r.entries} (no independent reference given)'); sys.exit(0 if r.ok else 1)",
                             str(ROOT), str(run / "trace")], capture_output=True, text=True)
    return {"exit": p.returncode, "output": p.stdout.strip()[-300:]}


def audit_rows(run):
    return [json.loads(l) for l in (run / "audit.jsonl").read_text().splitlines()]


def audit_clean(run):
    """No pickle, multiprocessing, Burr tracking or parallel module; the only processes started are the d2 render
    and, where a test asks for it, a detached stand-in agent."""
    rows = audit_rows(run)
    # ps too, which reads a process's start time and program before it is signalled
    return all(not a["modules_loaded"] and all(e[0] in ("subprocess.Popen", "os.posix_spawn")
                                               and ("/bin/d2" in e[1] or "launch.py" in e[1]
                                                    or e[1].startswith("('ps', ['ps', '-o', 'lstart=,comm=',"))
                                               for e in a["watched_events"])
               for a in rows), rows


def record(run, checks, ledger=True):
    if ledger:
        checks["verifier"] = verify(run)
    checks["ok"] = all(v for k, v in checks.items() if k.startswith("assert_")) and (
        not ledger or checks["verifier"]["exit"] == 0)
    run.mkdir(parents=True, exist_ok=True)
    (run / "checks.json").write_text(json.dumps(checks, indent=1, default=str))
    failed = [k for k, v in checks.items() if k.startswith("assert_") and not v]
    print(f"{run.name}: ok={checks['ok']}" + (f" failed={failed}" if failed else ""), flush=True)
    return checks["ok"]


# ==== the first scenarios (adapted only where the interface changed on purpose) =====================================
def s_main():
    """The checkpoint (wrong hash, send back, stale approval, approve), fan-out and join, a condition, the loop."""
    run = setup("01-main")
    c = {}
    c["first"] = drive(run)
    c["assert_waiting_at_checkpoint"] = c["first"].startswith("waiting at checkpoint")
    folder = next((run / "checkpoints").iterdir())
    c["assert_picture_and_page"] = all((folder / f).is_file() for f in ("graph.d2", "graph.svg", "checkpoint.html"))
    first_sha = shown(run)
    decide(run, "approve", "0" * 64)
    c["wrong_hash"] = drive(run)
    c["assert_wrong_hash_refused"] = c["wrong_hash"].startswith("refused")
    decide(run, "send_back", first_sha, comments="Have the writer restate the question first.")
    c["sent_back"] = drive(run)
    c["again"] = drive(run)
    c["assert_sent_back_waits"] = c["sent_back"].startswith("sent back") and c["again"].startswith("sent back")
    c["assert_nothing_ran_before_approval"] = not starts(events(run), "node_start")
    revised = copy(SMALL)
    node(revised, "write")["deliverable"]["done"] = "two pages; the question restated first; every claim cites a finding"
    c["replan"] = replan(run, revised)
    c["after_replan"] = drive(run)
    c["assert_new_checkpoint_new_hash"] = c["after_replan"].startswith("waiting at checkpoint") and shown(run) != first_sha
    decide(run, "approve", first_sha)
    c["stale_approval"] = drive(run)
    c["assert_stale_approval_refused"] = c["stale_approval"].startswith("refused")
    decide(run, "approve")
    c["final"] = drive(run)
    c["assert_completed"] = c["final"] == "completed"
    rows = events(run)
    br = [r for r in rows if r[1] in ("branch_start", "branch_end")]
    c["branch_entries"] = br
    c["assert_both_started_before_either_ended"] = (
        max(r[0] for r in br if r[1] == "branch_start") < min(r[0] for r in br if r[1] == "branch_end"))
    t0 = starts(rows, "node_start", "research")[0][4]["t"]
    t1 = starts(rows, "join", "research")[0][4]["t"]
    c["research_wall_seconds"] = round(t1 - t0, 2)
    c["assert_parallel_not_serial"] = t1 - t0 < 1.7  # two 1.0 s stand-ins
    c["branch_threads"] = sorted({r[4]["thread"] for r in br})
    c["assert_threads_in_one_process"] = len(c["branch_threads"]) == 2 and len({r[4]["pid"] for r in br}) == 1
    fan, join = starts(rows, "node_start", "research")[0][0], starts(rows, "join", "research")[0][0]
    c["assert_branches_inside_fanout_and_join"] = all(fan < r[0] < join for r in br)
    c["assert_condition_took_extra_search"] = bool(starts(rows, "node_start", "extra_search"))
    c["review_verdicts"] = [r[4].get("verdict") for r in rows if r[1] == "node_end" and r[2] == "review"]
    c["assert_loop_accepted_at_round_2"] = (c["review_verdicts"] == ["revise", "accept"]
                                            and len(starts(rows, "node_start", "write")) == 2)
    c["node_order"] = [f"{r[0]}:{r[1]}:{r[2]}" for r in rows if r[1] in ("node_start", "join", "checkpoint", "decision",
                                                                          "replan")]
    c["again_after_end"] = drive(run)
    c["assert_finished_stays_finished"] = (c["again_after_end"] == "completed"
                                           and len(starts(events(run), "node_start")) == len(starts(rows, "node_start")))
    c["assert_audit_clean"], c["audit"] = audit_clean(run)
    return record(run, c)


def s_enough_ledger_off():
    """The condition's other path, with the ledger off: a plain JSON-lines record with the same events, no chain."""
    g = copy(SMALL)
    g["settings"]["ledger"] = "off"
    run = setup("02-enough-ledger-off", g, {**STANDIN, "research_a": {"sleep": 0.3}})
    c = {}
    c["first"], c["final"] = approve_and_run(run)
    rows = events(run)
    c["assert_completed"] = c["final"].startswith("completed")
    c["assert_enough_skipped_extra_search"] = not starts(rows, "node_start", "extra_search")
    c["kinds"] = sorted({r[1] for r in rows})
    c["assert_same_events"] = {"run", "checkpoint", "decision", "state", "node_start", "node_end", "branch_start",
                               "branch_end", "join"} <= set(c["kinds"])
    c["assert_no_ledger"] = not (run / "trace").exists() and "record_hash" not in (run / "record.jsonl").read_text()
    return record(run, c, ledger=False)


def s_exhausted():
    run = setup("03-exhausted", standin={**STANDIN, "review": {"verdicts": ["revise"]}})
    c = {}
    c["first"], c["final"] = approve_and_run(run)
    rows = events(run)
    c["assert_three_rounds_then_end"] = (len(starts(rows, "node_start", "write")) == 3
                                         and len(starts(rows, "node_start", "review")) == 3)
    # a run whose final review never accepted no longer ends as "completed"; it says so.
    # the ending names the inspector, its verdict and where its report is.
    c["assert_outcome_says_exhausted"] = c["final"].startswith(
        "ended without acceptance: review did not accept (its verdict: revise, its report: ") and \
        "review_loop reached its limit of 3 rounds" in c["final"]
    return record(run, c)


def s_stop():
    run = setup("03b-stop-at-checkpoint")
    c = {}
    c["first"] = drive(run)
    decide(run, "stop")
    c["final"] = drive(run)
    c["again"] = drive(run)
    c["assert_stopped"] = c["final"] == c["again"] == "stopped by the principal at the checkpoint"
    c["assert_nothing_ran"] = not starts(events(run), "node_start")
    c["replan_after_stop"] = replan(run, SMALL)
    c["assert_no_replan_after_stop"] = c["replan_after_stop"].startswith("refused")
    return record(run, c)


def tail_graph():
    """The rest after the search is replaced: the writer covers both questions and a parallel fact check
    (two checkers on different models) runs before the review."""
    g = copy(SMALL)
    node(g, "write")["purpose"] = "Write the two-page briefing on both questions"
    for nid, seat, model, route, account in (("fact_a", "researcher", "claude-alpha-1-0", "hermes-opus", "work"),
                                             ("fact_b", "inspector", "gpt-1.1-gamma", "orca-openai", "openai")):
        g["nodes"].append({"id": nid, "purpose": "Check each cited finding exists and says what the briefing says",
                           "seat": seat, "model": model, "route": route, "account": account,
                           "skills": ["reading"], "tools": ["openalex"], "reads": ["write"],
                           "estimate_minutes": 5, "inspected_by": None,
                           "not_inspected_because": "the review reads both checks against the briefing",
                           "deliverable": {"name": f"{nid}.md", "done": "one line per citation: found or not"}})
    g["groups"].append({"id": "fact_check", "purpose": "Check the citations on two models", "branches": ["fact_a", "fact_b"]})
    g["settings"]["failure_policy"]["fact_check"] = "continue"
    node(g, "review")["reads"].append("fact_check")
    g["edges"] = [e for e in g["edges"] if (e["from"], e["to"]) != ("write", "review")]
    g["edges"][-1:-1] = [{"from": "write", "to": "fact_check"}, {"from": "fact_check", "to": "review"}]
    return g


def will(run):
    """What the latest checkpoint said would be kept and would run (from the record)."""
    shows = [r[4] for r in events(run) if r[1] == "checkpoint" and r[3] == "waiting"]
    return shows[-1] if shows else {}


def s_replan_tail():
    """A node's result asks for a re-plan; the new graph replaces only what follows; nothing finished reruns."""
    run = setup("04-replan-tail", standin={**STANDIN, "extra_search": {"replan_request": "the findings raise a second question"}})
    c = {}
    c["first"], c["halted"] = approve_and_run(run)
    c["assert_halted_for_replan"] = c["halted"].startswith("re-plan requested by extra_search")
    old_sha = shown(run)
    c["replan"] = replan(run, tail_graph())
    c["after_replan"] = drive(run)
    c["will"] = will(run)
    c["assert_keep_computed"] = (sorted(c["will"].get("will_reuse", [])) == ["extra_search", "research_a", "research_b"]
                                 and c["will"].get("will_run") == ["write"])
    c["assert_asks_again"] = c["after_replan"].startswith("waiting at checkpoint")
    c["assert_page_shows_kept"] = "Kept, not run again" in page(run)
    decide(run, "approve", old_sha)
    c["old_approval"] = drive(run)
    c["assert_approval_does_not_carry_over"] = c["old_approval"].startswith("refused")
    decide(run, "approve")
    c["final"] = drive(run)
    rows = events(run)
    after = after_last(rows, "replan")
    c["started_after_replan"] = [r[2] for r in after if r[1] in ("node_start", "branch_start")]
    c["reused_after_replan"] = [r[2] for r in after if r[1].endswith("_reused")]
    # The group itself starts and joins again (it does no work of its own); its finished branches are reused.
    c["assert_nothing_finished_reran"] = not {"research.research_a", "research.research_b",
                                              "extra_search"} & set(c["started_after_replan"])
    c["assert_finished_reused"] = {"research.research_a", "research.research_b", "extra_search"} <= set(c["reused_after_replan"])
    c["assert_new_part_ran"] = {"fact_check.fact_a", "fact_check.fact_b"} <= set(c["started_after_replan"])
    c["assert_completed"] = c["final"] == "completed"
    return record(run, c)


def s_replan_upstream():
    """A third researcher joins the group: the two finished branches are reused, the new one runs, and the
    writing and review downstream run again."""
    standin = {**STANDIN, "research_a": {"sleep": 0.3},
               "review": {"verdicts": ["accept"], "replan_request": "a third source is needed"}}
    run = setup("05-replan-upstream", standin=standin)
    c = {}
    c["first"], c["halted"] = approve_and_run(run)
    c["assert_halted_for_replan"] = c["halted"].startswith("re-plan requested by review")
    standin["review"].pop("replan_request")  # the planner has answered it
    (run / "standin.json").write_text(json.dumps(standin))
    g = copy(SMALL)
    g["nodes"].append({**copy(node(SMALL, "research_a")), "id": "research_c", "seat": "a new combination: Beta with the survey skill",
                       "model": "claude-beta-2-0", "route": "claude-fable", "account": "personal", "tools": ["openalex"],
                       "deliverable": {"name": "findings-c.md", "done": "at least five findings, each with a citation"}})
    g["groups"][0]["branches"].append("research_c")
    c["replan"] = replan(run, g)
    c["after_replan"] = drive(run)
    c["will"] = will(run)
    c["assert_keep_and_rerun"] = (sorted(c["will"].get("will_reuse", [])) == ["research_a", "research_b"]
                                  and c["will"].get("will_run") == ["research_c"]
                                  and {"write", "review"} <= set(c["will"].get("then_maybe", [])))
    decide(run, "approve")
    c["final"] = drive(run)
    rows = events(run)
    after = after_last(rows, "replan")
    c["branches_after_replan"] = [(r[1], r[2]) for r in after if r[1].startswith("branch_")]
    c["assert_old_branches_reused_new_one_ran"] = (
        sorted(s for k, s in c["branches_after_replan"] if k == "branch_reused") == ["research.research_a", "research.research_b"]
        and [s for k, s in c["branches_after_replan"] if k == "branch_start"] == ["research.research_c"])
    c["assert_downstream_reran"] = bool(starts(after, "node_start", "write")) and bool(starts(after, "node_start", "review"))
    c["assert_asked_again_then_completed"] = c["after_replan"].startswith("waiting at checkpoint") and c["final"] == "completed"
    return record(run, c)


def s_fail_continue():
    """research_b hangs past its deadline: the join records timed_out, the policy continues, the condition sends
    the run through the extra search (a branch did not finish)."""
    g = copy(SMALL)
    node(g, "research_b")["deadline_seconds"] = 1.5
    node(g, "research_b")["estimate_minutes"] = 0.02
    run = setup("06-timeout-continue", g, {**STANDIN, "research_a": {"sleep": 0.3},
                                          "research_b": {"sleep": 0.2, "fail": "hang"}})
    c = {}
    c["first"], c["final"] = approve_and_run(run)
    rows = events(run)
    c["join"] = starts(rows, "join", "research")[0][4]["statuses"]
    c["assert_join_records_timeout"] = c["join"] == {"research_a": "ok", "research_b": "timed_out"}
    c["assert_continued_through_extra_search"] = bool(starts(rows, "node_start", "extra_search"))
    # a run that lost a branch ends "completed with losses" and names it, never plain "completed".
    c["assert_completed"] = c["final"] == "completed with losses: lost in research: research_b timed_out"
    t0, t1 = starts(rows, "node_start", "research")[0][4]["t"], starts(rows, "join", "research")[0][4]["t"]
    c["assert_deadline_kept"] = t1 - t0 < 3
    return record(run, c)


def s_fail_stop():
    """research_b raises under a stop policy: the run stops cleanly; once the cause is fixed, the next go reuses
    research_a's finished result and runs research_b again."""
    standin = {**STANDIN, "research_a": {"sleep": 0.5}, "research_b": {"sleep": 0.2, "fail": "raise"}}
    g = copy(SMALL)
    g["settings"]["failure_policy"]["research"] = "stop"
    run = setup("07-fail-stop", g, standin)
    c = {}
    c["first"], c["stopped"] = approve_and_run(run)
    c["assert_stopped_cleanly"] = c["stopped"] == "stopped: in research, research_b failed"
    standin["research_b"].pop("fail")
    (run / "standin.json").write_text(json.dumps(standin))
    c["final"] = drive(run)
    rows = events(run)
    c["branch_entries"] = [(r[1], r[2], r[4].get("attempt")) for r in rows if r[1].startswith("branch_")]
    c["assert_finished_branch_reused"] = (len(starts(rows, "branch_start", "research.research_a")) == 1
                                          and len(starts(rows, "branch_reused", "research.research_a")) == 1)
    c["assert_failed_branch_ran_again"] = [r[4]["attempt"] for r in starts(rows, "branch_start", "research.research_b")] == [1, 2]
    c["assert_completed"] = c["final"] == "completed"
    return record(run, c)


def s_tampered():
    """Resume refuses a state.json that is not the anchored resume point, and a graph changed outside a re-plan."""
    run = setup("08-tampered")
    c = {}
    c["first"] = drive(run)
    good = (run / "state.json").read_bytes()
    st = json.loads(good)
    st["state"]["results"]["write"] = {"status": "ok"}
    (run / "state.json").write_text(json.dumps(st, indent=2, sort_keys=True) + "\n")
    c["tampered_state"] = drive(run)
    c["assert_state_refused"] = c["tampered_state"].startswith("refused: state.json differs")
    (run / "state.json").write_bytes(good)
    g = copy(SMALL)
    node(g, "write")["estimate_minutes"] = 25  # a hand edit the checker accepts
    (run / "graph.json").write_text(json.dumps(g, indent=1))
    c["edited_graph"] = drive(run)
    c["assert_graph_edit_refused"] = c["edited_graph"] == "refused: graph.json changed outside a re-plan"
    return record(run, c)


def s_kill():
    """SIGKILL while research_a has finished and research_b is running; the restart reuses research_a and runs
    research_b again (a thread stand-in dies with the driver, so its reconcile says gone)."""
    run = setup("09-kill", standin={**STANDIN, "research_a": {"sleep": 0.5}, "research_b": {"sleep": 3.0}})
    c = {}
    c["first"] = drive(run)
    decide(run, "approve")
    proc = subprocess.Popen(PY + [DRIVER, "go", str(run), "--stand-in"], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)
    wait_for(run, lambda rows: starts(rows, "branch_end", "research.research_a") and starts(rows, "branch_start", "research.research_b"))
    time.sleep(0.2)  # let the ledger finish the append it is in (a kill inside an append is r2_kill_anywhere's job)
    os.kill(proc.pid, signal.SIGKILL)
    proc.wait()
    c["killed_returncode"] = proc.returncode
    c["verifier_after_kill"] = verify(run)
    c["assert_trace_verifies_after_kill"] = c["verifier_after_kill"]["exit"] == 0
    c["restart"] = drive(run)
    rows = events(run)
    attempts = lambda nid: sorted(p.name for p in (run / "work" / nid).glob("*/attempt-*"))
    c["attempts_a"], c["attempts_b"] = attempts("research_a"), attempts("research_b")
    c["assert_finished_branch_not_rerun"] = c["attempts_a"] == ["attempt-1"] and bool(
        starts(rows, "branch_reused", "research.research_a"))
    c["assert_interrupted_branch_ran_again"] = c["attempts_b"] == ["attempt-1", "attempt-2"]
    c["assert_completed"] = c["restart"] == "completed"
    c["unfinished_branch_start_kept_in_ledger"] = [r[:4] for r in starts(rows, "branch_start", "research.research_b")]
    return record(run, c)


def wait_for(run, test, seconds=30):
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            if test(events(run)):
                return True
        except (json.JSONDecodeError, KeyError, IndexError):
            pass
        time.sleep(0.05)
    return False


def s_model_mismatch():
    run = setup("10-model-mismatch", standin={**STANDIN, "write": {"model": "gpt-1.1-gamma"}})
    c = {}
    c["first"], c["final"] = approve_and_run(run)
    c["assert_refused_the_wrong_model"] = c["final"].startswith("failed: write failed (model reported 'gpt-1.1-gamma'")
    return record(run, c)


def s_allowance():
    """The allowance exception: accepted with a note, shown on the page, run with the ledger off; refused without it."""
    run = setup("11-allowance", ALLOWANCE, {"review": {"verdicts": ["revise", "accept"]}})
    c = {}
    c["report"] = G.check(ALLOWANCE, CATALOGUE)
    c["assert_accepted_with_note"] = c["report"]["ok"] and any(n.startswith("Allowance exception: review inspects write")
                                                               for n in c["report"]["notes"])
    c["first"], c["final"] = approve_and_run(run)
    text = page(run)
    c["assert_page_states_exception"] = "OpenAI has no allowance left this week" in text and "allowance exception: same provider" in text
    c["assert_completed_without_ledger"] = c["final"] == "completed" and not (run / "trace").exists()
    bare = copy(ALLOWANCE)
    bare["settings"]["allowance_exception"] = None
    c["without_exception"] = G.check(bare, CATALOGUE)["refusals"]
    c["assert_refused_without_exception"] = any("needs an allowance exception" in r for r in c["without_exception"])
    return record(run, c, ledger=False)


def s_checker():
    """The checker's refusals, each on one change to the small research graph."""
    def changed(fn):
        g = copy(SMALL); fn(g); return g

    def unreachable(g):
        g["nodes"].append({**copy(node(g, "extra_search")), "id": "orphan"}); g["delivers"].append("orphan")

    def unread(g):
        node(g, "write")["reads"].remove("review"); g["delivers"].remove("review")

    def wrong_order(g):
        node(g, "research_a")["reads"].append("write")

    cases = {
        "unreachable node": (unreachable, "orphan is unreachable"),
        "cycle with no bounded loop": (lambda g: g.update(loops=[]), "a cycle with no bounded loop"),
        "loop without a limit": (lambda g: g["loops"][0].pop("max_rounds"), "needs a round limit"),
        "deliverable nobody reads or receives": (unread, "node review: its deliverable is read by no node and delivered"),
        "unknown skill": (lambda g: node(g, "write")["skills"].append("ghost-writing"), "skill 'ghost-writing' cannot be resolved"),
        "self-inspection": (lambda g: node(g, "write").update(inspected_by="write"), "inspected by the node that made it"),
        "same provider, no exception": (lambda g: node(g, "review").update(model="claude-alpha-1-0", route="hermes-opus", account="work"),
                                        "needs an allowance exception"),
        "unknown condition": (lambda g: g["edges"][0].update(when="looks_good"), "unknown condition 'looks_good'"),
        "unknown route": (lambda g: node(g, "write").update(route="codex"), "route 'codex' must be one of"),
        "model on the wrong route": (lambda g: node(g, "write").update(route="hermes-opus"), "does not run hermes-opus"),
        "missing failure policy": (lambda g: g["settings"].update(failure_policy={}), "failure_policy must say"),
        "reads a later deliverable": (wrong_order, "reads write, which does not come before it"),
        "otherwise edge not last": (lambda g: g["edges"].insert(0, g["edges"].pop(1)), "otherwise edge must be its last"),
    }
    run = setup("12-checker")
    c = {"base_ok": G.check(SMALL, CATALOGUE)}
    for name, (fn, expect) in cases.items():
        refusals = G.check(changed(fn), CATALOGUE)["refusals"]
        c[f"refusals: {name}"] = refusals
        c[f"assert_refused: {name}"] = any(expect in r for r in refusals)
    many = copy(SMALL)  # no fixed cast: any seats, any number
    for i in range(3, 9):
        many["nodes"].append({**copy(node(SMALL, "research_a")), "id": f"research_{i}", "seat": f"Seat number {i}"})
        many["groups"][0]["branches"].append(f"research_{i}")
    c["assert_base_accepted"] = c["base_ok"]["ok"]
    c["assert_any_seats_any_number"] = G.check(many, CATALOGUE)["ok"]
    return record(run, c, ledger=False)


def s_pictures():
    """The checkpoint page for the example graphs."""
    run = setup("13-pictures")
    c = {}
    for name in ("research-small", "research-allowance", "workshop-panel"):
        p = subprocess.run(PY + [str(CORE / "picture.py"), str(EX / f"{name}.json"), str(EX / "catalogue.json"),
                                 str(run / name)], capture_output=True, text=True)
        text = (run / name / "checkpoint.html").read_text() if p.returncode == 0 else ""
        nodes = len(json.loads((EX / f"{name}.json").read_text())["nodes"])
        c[f"assert_{name}_rendered"] = p.returncode == 0 and (run / name / "graph.svg").stat().st_size > 1000
        c[f"assert_{name}_one_row_per_node"] = text.count("<tr><td>") == nodes
        c[f"assert_{name}_has_estimate_and_unmet"] = "Time estimate" in text and "could not satisfy" in text
    text = (run / "research-small" / "checkpoint.html").read_text() if (run / "research-small" / "checkpoint.html").exists() else ""
    c["assert_marks_loop_read"] = "review: inspection-report.md (from the previous round, if any)" in text
    return record(run, c, ledger=False)


# ==== the r2_ scenarios ==============================================================================================
# ---- A kill at any point recovers, without anyone editing files ----------------------------------------
def fresh_folder(name):
    """Move an earlier run of a whole sweep to outputs/_archive/ (never deleted)."""
    if (OUT / name).exists():
        (OUT / "_archive").mkdir(parents=True, exist_ok=True)
        (OUT / name).rename(OUT / "_archive" / f"{name}-{time.time_ns()}")


def kill_sweep(name, g, standin, modes):
    """Prepare a run at the checkpoint with the principal's approval written, then for every record event N kill the go at N
    (each mode) on a fresh copy, restart once, and check the run completes, nothing finished ran twice, the ledger
    verifies."""
    fresh_folder(name)
    tpl = setup(f"{name}/template", g, standin)
    drive(tpl)
    decide(tpl, "approve")
    points = []
    for mode in modes:
        for n in range(1, 200):
            run = OUT / name / f"{mode.replace('_', '-')}-{n:03d}"
            shutil.copytree(tpl, run)
            p = inject(run, f"{mode}:{n}")
            if p.returncode == 0:  # N is past the last event: nothing was killed (this copy simply completed)
                break
            try:
                final = drive(run)
            except SystemExit as exc:
                final = f"crashed: {str(exc)[-300:]}"
            rows = events(run) if not final.startswith("crashed") else []
            points.append({"mode": mode, "n": n, "killed_rc": p.returncode, "final": final, "twice": twice(rows),
                           "verifier": verify(run)["exit"] if (run / "trace").is_dir() else None})
    return points


def s_r2_kill_anywhere():
    """Every record event of an approved run, ledger on: die right after it, die right before it, and die inside
    the ledger's own append. Then restart once."""
    c = {"points": kill_sweep("r2-kill-anywhere-on", SMALL, FAST, ["die_after_log", "die_before_log", "die_in_append"])}
    pts = c["points"]
    c["kill_points"] = len(pts)
    c["failures"] = [p for p in pts if p["final"] != "completed" or p["twice"] or p["verifier"] not in (0, None)]
    c["assert_many_points_tried"] = len(pts) > 60
    c["assert_every_kill_recovers_and_completes"] = all(p["final"] == "completed" for p in pts)
    c["assert_nothing_finished_twice"] = all(not p["twice"] for p in pts)
    c["assert_ledger_verifies_after_every_kill"] = all(p["verifier"] == 0 for p in pts)
    return record(OUT / "r2-kill-anywhere-on", c, ledger=False)


def s_r2_kill_anywhere_off():
    """The kill sweep with the ledger off: the same sweep (after and before each event)."""
    g = copy(SMALL)
    g["settings"]["ledger"] = "off"
    c = {"points": kill_sweep("r2-kill-anywhere-off", g, FAST, ["die_after_log", "die_before_log"])}
    pts = c["points"]
    c["kill_points"] = len(pts)
    c["failures"] = [p for p in pts if p["final"] != "completed" or p["twice"]]
    c["assert_many_points_tried"] = len(pts) > 40
    c["assert_every_kill_recovers_and_completes"] = all(p["final"] == "completed" for p in pts)
    c["assert_nothing_finished_twice"] = all(not p["twice"] for p in pts)
    return record(OUT / "r2-kill-anywhere-off", c, ledger=False)


def s_r2_kill_in_replan():
    """A kill inside a re-plan, at every record event and on both sides of it: the next go shows the new plan,
    the principal approves, it completes, and nothing finished runs again."""
    name = "r2-kill-in-replan"
    fresh_folder(name)
    tpl = setup(f"{name}/template", standin={**FAST, "extra_search": {"replan_request": "a second question"}})
    approve_and_run(tpl)
    points = []
    for mode in ("die_after_log", "die_before_log"):
        for n in range(1, 20):
            run = OUT / name / f"{mode.replace('_', '-')}-{n:03d}"
            shutil.copytree(tpl, run)
            p = replan(run, tail_graph(), mode=f"{mode}:{n}")
            if p.returncode == 0:
                break
            try:
                shown_now = drive(run)  # the next command rolls a recorded re-plan forward
                rolled_back = not shown_now.startswith("waiting at checkpoint")
                if rolled_back:  # killed before the re-plan was recorded: it never happened; the planner sends it again
                    replan(run, tail_graph())
                    shown_now = drive(run)
                decide(run, "approve")
                final = drive(run)
            except SystemExit as exc:
                rolled_back, shown_now, final = None, "", f"crashed: {str(exc)[-300:]}"
            rows = events(run) if not final.startswith("crashed") else []
            graph_now = json.loads((run / "graph.json").read_text())
            reran = {"research.research_a", "research.research_b", "extra_search"} & {
                r[2] for r in after_last(rows, "decision") if r[1] in ("node_start", "branch_start")}
            points.append({"mode": mode, "n": n, "rolled_back": rolled_back, "go": shown_now, "final": final,
                           "reran": sorted(reran),
                           "graph": "new" if sha(graph_now) == sha(tail_graph()) else "old", "twice": twice(rows),
                           "verifier": verify(run)["exit"]})
    c = {"points": points, "kill_points": len(points)}
    c["assert_points_tried"] = len(points) >= 4
    c["assert_every_kill_recovers"] = all(p["go"].startswith("waiting at checkpoint") and p["final"] == "completed"
                                          for p in points)
    c["assert_nothing_finished_reran"] = all(not p["reran"] and not p["twice"] for p in points)
    c["assert_ledger_verifies"] = all(p["verifier"] == 0 for p in points)
    return record(OUT / name, c, ledger=False)


def s_r2_torn_record():
    """A torn last line in record.jsonl (ledger off) is set aside, kept, and the run goes on."""
    g = copy(SMALL)
    g["settings"]["ledger"] = "off"
    run = setup("r2-torn-record", g, FAST)
    c = {"first": drive(run)}
    with (run / "record.jsonl").open("a") as fh:
        fh.write('{"kind": "state", "st')  # a write cut off by a kill
    decide(run, "approve")
    try:
        c["final"] = drive(run)
    except SystemExit as exc:
        c["final"] = f"crashed: {str(exc)[-300:]}"
    c["assert_completed"] = c["final"] == "completed"
    c["assert_torn_bytes_kept"] = (run / "record.torn.txt").is_file() and '"st' in (run / "record.torn.txt").read_text()
    c["assert_record_reads"] = all(l.endswith("}") for l in (run / "record.jsonl").read_text().splitlines())
    # Ledger on: a torn line with no recovery receipt is not something a kill inside ledger.log leaves (that case is
    # journaled and rolled forward; see r2_kill_anywhere, die_in_append). The ledger refuses it as tampering; the
    # driver must say so plainly, not crash.
    run_on = setup("r2-torn-record/ledger-on", SMALL, FAST)
    drive(run_on)
    with (run_on / "trace/RESEARCH-TRACE.jsonl").open("a") as fh:
        fh.write('{"kind": "state", "st')
    try:
        c["ledger_on"] = drive(run_on)
    except SystemExit as exc:
        c["ledger_on"] = f"crashed: {str(exc)[-300:]}"
    c["assert_ledger_on_refuses_plainly"] = c["ledger_on"].startswith("refused: the record cannot be read")
    return record(run, c, ledger=False)


# ---- The re-plan page says exactly what will run again -------------------------------------------------
def page_lists(text):
    """The page's re-plan lists, with "write (2 rounds)" read back as write, write."""
    found = dict(re.findall(r"<li data-replan='(\w+)'>[^:]*: ([^<]*)</li>", text))
    expand = lambda x: (lambda m: [m.group(1)] * int(m.group(2)) if m else [x])(re.fullmatch(r"(.+) \((\d+) rounds\)", x))
    return {k: [] if v == "nothing" else [y for x in v.split(", ") for y in expand(x)] for k, v in found.items()}


def replan_case(name, first, standin_first, standin_after, new):
    run = setup(name, first, standin_first)
    approve_and_run(run)
    (run / "standin.json").write_text(json.dumps(standin_after))
    replan(run, new)
    drive(run)
    said = page_lists(page(run))
    decide(run, "approve")
    final = drive(run)
    after = after_last(events(run), "decision")
    ran = [r[2].split(".")[-1] for r in after if r[1] in ("node_start", "branch_start") and r[2] not in {
        x["id"] for x in new.get("groups", [])}]
    reused = [r[2].split(".")[-1] for r in after if r[1].endswith("_reused")]
    return {"page_said": said, "ran": ran, "reused": reused, "final": final}


def s_r2_replan_page():
    """The page's kept / runs-again lists come from the driver's own key, and the key holds only what changes
    the work: an estimate, a group's wording or a route and account change rerun nothing; after a timed-out branch
    only that branch runs again first, and everything that then runs was named as possible."""
    c = {}
    g = copy(SMALL); node(g, "research_a")["estimate_minutes"] = 25
    c["estimate_only"] = replan_case("r2-replan-page/estimate", SMALL, FAST, FAST, g)
    g = copy(SMALL); g["groups"][0]["purpose"] = "Search the literature on two models (reworded)"
    c["group_wording"] = replan_case("r2-replan-page/group-wording", SMALL, FAST, FAST, g)
    g = copy(SMALL); node(g, "write")["account"] = "work"  # Beta moves to the work account: same model, same work
    c["account_change"] = replan_case("r2-replan-page/account", SMALL, FAST, FAST, g)
    g6 = copy(SMALL); node(g6, "research_b").update(deadline_seconds=1, estimate_minutes=0.01)
    g7 = copy(g6); g7["unmet"] = ["re-planned with nothing changed but this line"]
    c["after_timeout"] = replan_case("r2-replan-page/after-timeout", g6, {**FAST, "research_b": {"sleep": 0.1, "fail": "hang"}},
                                     FAST, g7)
    for k in ("estimate_only", "group_wording", "account_change"):
        x = c[k]
        c[f"assert_{k}_runs_nothing_and_page_says_so"] = (x["ran"] == [] and x["page_said"].get("run") == []
                                                          and sorted(x["page_said"].get("keep", [])) == sorted(x["reused"])
                                                          and x["final"].startswith("completed"))
    x = c["after_timeout"]
    said = x["page_said"]
    c["assert_after_timeout_first_run_named"] = said.get("run") == ["research_b"] and x["ran"][:1] == ["research_b"]
    c["assert_after_timeout_everything_run_was_named"] = set(x["ran"]) <= set(said.get("run", []) + said.get("maybe", []))
    c["assert_after_timeout_kept_is_reused"] = set(said.get("keep", [])) <= set(x["reused"]) and "research_a" in said.get("keep", [])
    return record(OUT / "r2-replan-page", c, ledger=False)


# ---- Materials hashed into the key; outputs rechecked before reuse; inputs handed over as files ----------
def s_r2_stale():
    run = setup("r2-stale", standin=FAST)
    c = {}
    c["first"], c["final"] = approve_and_run(run)
    first_a = sorted(p.name for p in (run / "work/research_a").glob("*/attempt-*/work/findings-a.md"))
    (run / "materials/question.md").write_text("Does remote work change PAY? (question changed)\n")
    g = copy(SMALL); g["unmet"] = ["question changed"]
    replan(run, g); drive(run)
    c["page_after_material"] = page_lists(page(run))
    decide(run, "approve"); c["final2"] = drive(run)
    rows = after_last(events(run), "decision")
    c["assert_material_change_reruns_its_readers"] = (
        {"research.research_a", "research.research_b"} <= {r[2] for r in rows if r[1] == "branch_start"}
        and set(c["page_after_material"].get("run", [])) == {"research_a", "research_b"})
    f = max((run / "work/research_a").glob("*/attempt-*/work/findings-a.md"), key=lambda p: p.stat().st_mtime_ns)
    f.chmod(0o644)
    f.write_text("overwritten by a later agent\n")
    g2 = copy(SMALL); g2["unmet"] = ["deliverable overwritten"]
    replan(run, g2); drive(run)
    c["page_after_overwrite"] = page_lists(page(run))
    decide(run, "approve"); c["final3"] = drive(run)
    rows = after_last(events(run), "decision")
    c["assert_overwritten_output_not_reused"] = ("research.research_a" in {r[2] for r in rows if r[1] == "branch_start"}
                                                and "research_a" in c["page_after_overwrite"].get("run", []))
    c["assert_stale_result_moved_aside"] = bool(list((run / "results/research_a/stale").glob("*.json"))) if (run / "results/research_a/stale").is_dir() else False
    task = json.loads(max((run / "work/research_a").glob("*/attempt-*/engine/task-received.json"),
                          key=lambda p: p.stat().st_mtime_ns).read_text()) if list((run / "work/research_a").glob("*/attempt-*/engine/task-received.json")) else {}
    staged = (task.get("inputs") or {}).get("material:materials/question.md") or {}
    c["staged"] = staged
    c["assert_material_handed_over_as_a_checked_file"] = (
        bool(staged) and Path(staged["path"]).is_file() and str(run / "work") in staged["path"]
        and hashlib.sha256(Path(staged["path"]).read_bytes()).hexdigest() == staged["sha256"]
        and not os.access(staged["path"], os.W_OK))
    c["assert_completed"] = c["final3"] == "completed"
    return record(run, c)


# ---- The approval is anchored in the record; each showing is unique ------------------------------------
def s_r2_approval():
    run = setup("r2-approval", standin=FAST)
    c = {"first": drive(run)}
    v1, sha1 = showing(run)
    b = copy(SMALL); b["unmet"] = ["variant B"]
    replan(run, b); drive(run)
    replan(run, SMALL); c["third"] = drive(run)
    v3, sha3 = showing(run)
    c["versions"] = [v1, v3]
    c["assert_each_showing_unique"] = sha3 != sha1 and v3 != v1
    c["assert_page_says_after_replan"] = "After the re-plan" in page(run)
    (run / "decision.json").write_text(json.dumps({"version": v1 or "v1", "sha256": sha1, "decision": "approve"}))
    c["old_version"] = drive(run)
    c["assert_old_version_refused"] = c["old_version"].startswith("refused")
    (run / "approval.json").write_text(json.dumps({"sha256": shown(run)}))  # written by hand, no decision
    c["forged"] = drive(run)
    rows = events(run)
    c["assert_forged_approval_runs_nothing"] = (c["forged"].startswith("waiting at checkpoint")
                                                and not starts(rows, "node_start") and not starts(rows, "branch_start"))
    decide(run, "approve")
    c["final"] = drive(run)
    rows = events(run)
    approvals = [r[4] for r in rows if r[1] == "decision" and r[3] == "approve"]
    c["assert_approval_is_a_record_entry_for_this_showing"] = (
        c["final"] == "completed" and len(approvals) == 1 and approvals[0].get("shown_sha256") == shown(run))
    return record(run, c)


# ---- Never "completed" with nothing delivered, or after a group lost every branch -------------------------
def s_r2_no_false_completed():
    c = {}
    dead = copy(SMALL)  # no otherwise edge from research: when no more is needed the run would just end
    dead["edges"] = [e for e in dead["edges"] if not (e["from"] == "research" and e["to"] == "write")]
    c["dead_end"] = G.check(dead, CATALOGUE)["refusals"]
    c["assert_dead_end_refused"] = any("can end at research" in r for r in c["dead_end"])
    run = setup("r2-no-false-completed/all-fail", standin={**FAST, "research_a": {"fail": "raise"},
                                                            "research_b": {"fail": "raise"}})
    c["all_fail"] = approve_and_run(run)[1]
    rows = events(run)
    c["assert_group_lost_every_branch_not_completed"] = (not c["all_fail"].startswith("completed")
                                                          and not starts(rows, "node_start", "write"))
    # finish() itself, on a state where nothing was delivered (the driver of either core, in this process)
    run = setup("r2-no-false-completed/finish", standin=FAST)
    drive(run)
    sys.path.insert(0, str(CORE))
    import driver as D
    from burr.core import State
    r = D.Run(run, {})
    st = {**D.fresh(), "results": {"research_a": {"status": "ok", "output": "x"}}, "last": "research"}
    st.setdefault("loops", {}); st.setdefault("last", "research")
    c["finish_nothing_delivered"] = r.finish(State(st))
    c["assert_nothing_delivered_not_completed"] = not c["finish_nothing_delivered"].startswith("completed")
    return record(OUT / "r2-no-false-completed", c, ledger=False)


# ---- The checker's gaps ----------------------------------------------------------------------------------
def s_r2_checker_gaps():
    def changed(fn):
        g = copy(SMALL); fn(g); return g

    def one_provider(g):
        for n in g["nodes"]:
            n.update(model="claude-alpha-1-0", route="hermes-opus", account="work", inspected_by=None,
                     not_inspected_because="nobody checks it in this plan")

    def exception_x(g):
        node(g, "review").update(model="claude-alpha-1-0", route="hermes-opus", account="work")
        g["settings"]["allowance_exception"] = "x"

    def exception_wrong_provider(g):
        node(g, "review").update(model="claude-alpha-1-0", route="hermes-opus", account="work")
        g["settings"]["allowance_exception"] = {"provider": "openai", "reason": "OpenAI has credit for both this week, not Anthropic"}

    cases = {
        "node deadline as text": (lambda g: node(g, "write").update(deadline_seconds="600"), "deadline_seconds must be a positive"),
        "node deadline zero": (lambda g: node(g, "write").update(deadline_seconds=0), "deadline_seconds must be a positive"),
        "node deadline negative": (lambda g: node(g, "write").update(deadline_seconds=-5), "deadline_seconds must be a positive"),
        "job deadline as text": (lambda g: g["settings"].update(deadline_seconds="600"), "settings.deadline_seconds must be"),
        "estimate true": (lambda g: node(g, "write").update(estimate_minutes=True), "estimate_minutes must be a positive"),
        "estimate longer than deadline": (lambda g: node(g, "write").update(estimate_minutes=90), "is longer than its deadline"),
        "single provider, no inspection, no exception": (one_provider, "every piece runs on one provider"),
        "uninspected with no reason": (lambda g: node(g, "research_a").pop("not_inspected_because"), "say why in not_inspected_because"),
        "exception text x": (exception_x, "allowance_exception must name the provider"),
        "exception names another provider": (exception_wrong_provider, "needs an allowance exception naming anthropic"),
    }
    c = {}
    for name, (fn, expect) in cases.items():
        c[f"refusals: {name}"] = G.check(changed(fn), CATALOGUE)["refusals"]
        c[f"assert_refused: {name}"] = any(expect in r for r in c[f"refusals: {name}"])
    ok = changed(lambda g: (node(g, "review").update(model="claude-alpha-1-0", route="hermes-opus", account="work"),
                            g["settings"].update(allowance_exception={"provider": "anthropic", "reason": "OpenAI has no allowance left this week"})))
    c["scoped_exception"] = G.check(ok, CATALOGUE)
    # one allowance note per page, worded "each on the same provider as the work it inspects"
    c["assert_exception_applies_to_the_provider_it_names"] = c["scoped_exception"]["ok"] and any(
        "same provider as the work it inspects (anthropic)" in n and "review inspects write" in n
        for n in c["scoped_exception"]["notes"])
    return record(OUT / "r2-checker-gaps", c, ledger=False)


# ---- B: what a serious research job needs ------------------------------------------------------------------------
def fanout_graph():
    g = copy(SMALL)
    g["nodes"] = [n for n in g["nodes"] if n["id"] not in ("research_a", "research_b", "extra_search")]
    g["nodes"] += [
        {**copy(node(SMALL, "research_a")), "id": "intake", "purpose": "List the papers to read",
         "deliverable": {"name": "papers.md", "done": "one line per paper"}, "not_inspected_because": "each reader works from the paper itself"},
        {**copy(node(SMALL, "research_b")), "id": "summarize", "purpose": "Summarize one paper", "reads": ["intake"],
         "deliverable": {"name": "summary.md", "done": "a half-page summary with its citation"}}]
    g["groups"] = [{"id": "per_paper", "purpose": "Read every paper found", "branch": "summarize",
                    "for_each": {"from": "intake", "item": "paper", "max_items": 5}}]
    g["settings"]["failure_policy"] = {"per_paper": "continue"}
    g["start"] = "intake"
    node(g, "write")["reads"] = ["materials/question.md", "per_paper", "review"]
    node(g, "review")["reads"] = ["write", "per_paper"]
    g["edges"] = [{"from": "intake", "to": "per_paper"}, {"from": "per_paper", "to": "write"},
                  {"from": "write", "to": "review"}, {"from": "review", "to": "write", "when": "not_accepted"}]
    return g


def s_r2_fan_out():
    """B. Fan-out over a list found at run time: one branch per paper, in parallel, inside the approved graph, with
    one checkpoint; more papers than the plan allows halts for a re-plan."""
    g = fanout_graph()
    c = {"check": G.check(g, CATALOGUE)}
    run = setup("r2-fan-out/three", g, {"intake": {"items": ["paper-1", "paper-2", "paper-3"]},
                                         "summarize": {"sleep": 0.6}, "review": {"verdicts": ["accept"]}})
    c["first"], c["final"] = approve_and_run(run)
    rows = events(run)
    br = starts(rows, "branch_start")
    c["branches"] = [r[2] for r in br]
    c["assert_one_branch_per_item"] = sorted(c["branches"]) == ["per_paper.summarize[0]", "per_paper.summarize[1]",
                                                               "per_paper.summarize[2]"]
    c["assert_one_checkpoint"] = len([r for r in rows if r[1] == "checkpoint"]) == 1
    t0 = starts(rows, "node_start", "per_paper")[0][4]["t"] if starts(rows, "node_start", "per_paper") else 0
    t1 = starts(rows, "join", "per_paper")[0][4]["t"] if starts(rows, "join", "per_paper") else 99
    c["assert_in_parallel"] = t1 - t0 < 1.5  # three 0.6 s branches
    task = json.loads(next((run / "work/write").glob("*/attempt-1/engine/task-received.json")).read_text()) if (run / "work/write").is_dir() else {}
    c["assert_writer_reads_every_summary"] = sorted(k for k in task.get("inputs", {}) if k.startswith("summarize")) == [
        "summarize[0]", "summarize[1]", "summarize[2]"]
    c["assert_completed"] = c["final"] == "completed"
    run = setup("r2-fan-out/too-many", g, {"intake": {"items": [f"paper-{i}" for i in range(7)]}})
    c["too_many"] = approve_and_run(run)[1]
    c["assert_too_many_halts_for_replan"] = c["too_many"].startswith("re-plan needed")
    return record(OUT / "r2-fan-out", c, ledger=False)


def choice_graph():
    g = copy(SMALL)
    base = node(SMALL, "write")
    g["nodes"] = [
        {**copy(node(SMALL, "review")), "id": "triage", "purpose": "Decide how much the draft needs",
         "reads": ["materials/question.md"], "choices": ["minor", "major", "reject"],
         "deliverable": {"name": "triage.md", "done": "one of minor, major or reject, with reasons"},
         "not_inspected_because": "the path it chooses is shown to you with the deliverable"}]
    for nid, purpose in (("light_edit", "Edit lightly"), ("deep_revision", "Revise deeply"), ("decline_note", "Write why it is declined")):
        g["nodes"].append({**copy(base), "id": nid, "purpose": purpose, "reads": ["triage"], "inspected_by": None,
                           "not_inspected_because": "a stand-in example of a path; you read it directly",
                           "deliverable": {"name": f"{nid}.md", "done": "done"}})
    g["groups"], g["loops"], g["settings"]["failure_policy"] = [], [], {}
    g["start"] = "triage"
    g["edges"] = [{"from": "triage", "to": t, "when": "choice", "is": o}
                  for o, t in (("minor", "light_edit"), ("major", "deep_revision"), ("reject", "decline_note"))]
    g["delivers"] = ["light_edit", "deep_revision", "decline_note"]
    return g


def s_r2_choice():
    """B. A condition with several named outcomes chooses one of three paths."""
    g = choice_graph()
    c = {"check": G.check(g, CATALOGUE)}
    c["assert_accepted_by_checker"] = c["check"]["ok"]
    for outcome, target in (("major", "deep_revision"), ("reject", "decline_note")):
        run = setup(f"r2-choice/{outcome}", g, {"triage": {"choices": [outcome]}})
        c[f"{outcome}_final"] = approve_and_run(run)[1]
        ran = [r[2] for r in starts(events(run), "node_start")]
        c[f"assert_{outcome}_takes_only_its_path"] = ran == ["triage", target] and c[f"{outcome}_final"].startswith("completed")
    bad = copy(g); bad["edges"][0]["is"] = "maybe"
    c["assert_unknown_outcome_refused"] = any("needs 'is'" in r for r in G.check(bad, CATALOGUE)["refusals"])
    run = setup("r2-choice/undeclared", g, {"triage": {"choices": ["sideways"]}})
    c["undeclared"] = approve_and_run(run)[1]
    c["assert_undeclared_choice_fails"] = c["undeclared"].startswith("failed: triage failed (choice 'sideways'")
    return record(OUT / "r2-choice", c, ledger=False)


def panel_graph(rule):
    g = copy(SMALL)
    g["nodes"] = [n for n in g["nodes"] if n["id"] != "review"]
    base = node(SMALL, "review")
    g["nodes"] += [{**copy(base), "id": "review_x", "seat": "inspector"},
                   {**copy(base), "id": "review_y", "seat": "researcher", "model": "gpt-1-delta"}]
    g["groups"].append({"id": "panel", "purpose": "Two inspectors on two models", "branches": ["review_x", "review_y"],
                        "accept_rule": rule})
    g["settings"]["failure_policy"]["panel"] = "continue"
    node(g, "write")["reads"] = [r if r != "review" else "panel" for r in node(g, "write")["reads"]]
    node(g, "write")["inspected_by"] = "panel"
    g["edges"] = [e for e in g["edges"] if "review" not in (e["from"], e["to"])]
    g["edges"] += [{"from": "write", "to": "panel"}, {"from": "panel", "to": "write", "when": "not_accepted"}]
    g["loops"] = [{"id": "review_loop", "from": "panel", "to": "write", "max_rounds": 3}]
    g["delivers"] = ["write", "review_x", "review_y"]
    return g


def s_r2_panel():
    """B. A review panel: inspectors on different models, with a stated rule for when the panel accepts."""
    c = {}
    for rule, x, y, writes in (("all", ["accept"], ["accept"], 1), ("majority", ["accept"], ["revise", "accept"], 2),
                               ("any", ["revise"], ["accept"], 1), ("all", ["accept"], ["revise", "revise", "accept"], 3)):
        name = f"{rule}-{len(y)}"
        g = panel_graph(rule)
        run = setup(f"r2-panel/{name}", g, {**FAST, "research_a": {"sleep": 0.02}, "review_x": {"verdicts": x},
                                             "review_y": {"verdicts": y}})
        final = approve_and_run(run)[1]
        n = len(starts(events(run), "node_start", "write"))
        c[f"{name}"] = {"final": final, "writes": n}
        # a panel that accepts by its rule ends "completed", and names a member that did not
        c[f"assert_{name}_panel_decides_by_its_rule"] = n == writes and (final == "completed" or (
            final.startswith("completed; the review panel panel accepted by its rule, but ") and "did not accept" in final))
    same = panel_graph("all"); node(same, "review_y")["model"] = "gpt-1.1-gamma"
    c["assert_panel_on_one_model_refused"] = any("different models" in r for r in G.check(same, CATALOGUE)["refusals"])
    c["assert_panel_as_inspector_accepted"] = G.check(panel_graph("all"), CATALOGUE)["ok"]
    unnamed = panel_graph("all"); node(unnamed, "write")["inspected_by"] = "review_y"
    c["assert_panel_members_count_as_inspections"] = G.check(unnamed, CATALOGUE)["ok"]
    return record(OUT / "r2-panel", c, ledger=False)


def lane_graph():
    g = copy(SMALL)
    g["nodes"] = [n for n in g["nodes"] if n["id"] != "extra_search"]
    g["nodes"].append({**copy(node(SMALL, "extra_search")), "id": "extra_a", "reads": ["research_a"]})
    g["groups"][0]["branches"] = [["research_a", "extra_a"], "research_b"]
    g["edges"] = [{"from": "research_a", "to": "extra_a", "when": "more_needed"},
                  {"from": "research", "to": "write"}, {"from": "write", "to": "review"},
                  {"from": "review", "to": "write", "when": "not_accepted"}]
    node(g, "write")["reads"] = ["materials/question.md", "research", "review"]
    node(g, "review")["reads"] = ["write", "research"]
    return g


def s_r2_lane():
    """B. A branch that is itself a short sequence, with a condition on that one branch."""
    g = lane_graph()
    c = {"check": G.check(g, CATALOGUE)}
    run = setup("r2-lane/more", g, {**FAST, "research_a": {"sleep": 0.3, "more_needed": True}, "extra_a": {"sleep": 0.3},
                                     "research_b": {"sleep": 0.8}})
    c["final"] = approve_and_run(run)[1]
    rows = events(run)
    br = {r[2]: r for r in rows if r[1] in ("branch_start", "branch_end")}
    join = starts(rows, "join", "research")
    c["assert_extra_runs_inside_the_branch"] = (
        "research.extra_a" in br and bool(join) and br["research.extra_a"][0] < join[0][0]
        and br["research.extra_a"][4]["thread"] == br["research.research_a"][4]["thread"])
    c["assert_other_branch_in_parallel"] = starts(rows, "branch_start", "research.research_b")[0][0] < starts(rows, "branch_end", "research.research_a")[0][0] if starts(rows, "branch_start", "research.research_b") else False
    task = json.loads(next((run / "work/write").glob("*/attempt-1/engine/task-received.json")).read_text()) if (run / "work/write").is_dir() else {}
    c["assert_writer_reads_the_extra"] = "extra_a" in task.get("inputs", {})
    c["assert_completed"] = c["final"] == "completed"
    run = setup("r2-lane/enough", g, {**FAST, "research_a": {"sleep": 0.02}})
    c["final_enough"] = approve_and_run(run)[1]
    c["assert_condition_skips_on_that_branch"] = (not starts(events(run), "branch_start", "research.extra_a")
                                                  and c["final_enough"] == "completed")
    return record(OUT / "r2-lane", c, ledger=False)


def nested_graph():
    g = copy(SMALL)
    w, r = node(SMALL, "write"), node(SMALL, "review")
    g["nodes"] = [
        {**copy(node(SMALL, "research_a")), "id": "outline", "purpose": "Outline the paper", "seat": "organization-theorist",
         "reads": ["materials/question.md", "outer_review"], "inspected_by": "outer_review",
         "deliverable": {"name": "outline.md", "done": "an outline"}},
        {**copy(w), "id": "draft", "reads": ["outline", "check"], "inspected_by": "check"},
        {**copy(r), "id": "check", "reads": ["draft"]},
        {**copy(r), "id": "outer_review", "seat": "inspector", "model": "gpt-1-delta", "reads": ["outline", "draft"]}]
    for n in g["nodes"]:
        n.pop("not_inspected_because", None)
    g["groups"], g["settings"]["failure_policy"], g["start"] = [], {}, "outline"
    g["edges"] = [{"from": "outline", "to": "draft"}, {"from": "draft", "to": "check"},
                  {"from": "check", "to": "draft", "when": "not_accepted"}, {"from": "check", "to": "outer_review"},
                  {"from": "outer_review", "to": "outline", "when": "not_accepted"}]
    g["loops"] = [{"id": "inner", "from": "check", "to": "draft", "max_rounds": 2},
                  {"id": "outer", "from": "outer_review", "to": "outline", "max_rounds": 3}]
    g["delivers"] = ["draft", "outer_review"]
    return g


def s_r2_loops():
    """B. Loops beyond ten rounds when the plan says why; nested loops with per-loop round counts."""
    c = {}
    g = copy(SMALL); g["loops"][0]["max_rounds"] = 12
    c["twelve_no_reason"] = G.check(g, CATALOGUE)["refusals"]
    c["assert_twelve_needs_a_reason"] = any("needs the plan's reason" in r for r in c["twelve_no_reason"])
    g["loops"][0]["reason"] = "up to twelve rounds of revision for a long paper"
    run = setup("r2-loops/twelve", g, {**FAST, "review": {"verdicts": ["revise"]}})
    c["twelve_final"] = approve_and_run(run)[1]
    c["twelve_writes"] = len(starts(events(run), "node_start", "write"))
    c["assert_twelve_rounds_run"] = c["twelve_writes"] == 12 and "limit of 12 rounds" in c["twelve_final"]
    g = nested_graph()
    c["nested_check"] = G.check(g, CATALOGUE)
    run = setup("r2-loops/nested", g, {"check": {"verdicts": ["revise"]}, "outer_review": {"verdicts": ["revise"]}})
    c["nested_final"] = approve_and_run(run)[1]
    rows = events(run)
    c["nested_counts"] = {n: len(starts(rows, "node_start", n)) for n in ("outline", "draft", "check", "outer_review")}
    c["assert_inner_loop_counts_afresh_each_outer_round"] = c["nested_counts"] == {"outline": 3, "draft": 6, "check": 6,
                                                                                    "outer_review": 3}
    return record(OUT / "r2-loops", c, ledger=False)


def s_r2_planner_fields():
    """B. The planner's model and the plan review are fields: checked, shown and recorded."""
    c = {}
    g = copy(SMALL); g.pop("planner")
    c["assert_planner_required"] = any("planner must" in r for r in G.check(g, CATALOGUE)["refusals"])
    g = copy(SMALL); g["plan_review"] = {"status": "reviewed", "model": "claude-alpha-1-0", "note": "looked fine to it"}
    c["assert_review_on_planner_provider_refused"] = any("different provider" in r for r in G.check(g, CATALOGUE)["refusals"])
    g = copy(SMALL); g["plan_review"] = {"status": "reviewed", "model": "gpt-1-delta", "note": "asked for a second searcher"}
    run = setup("r2-planner-fields", g, FAST)
    c["first"] = drive(run)
    text = page(run)
    c["assert_page_shows_planner_and_review"] = ("Planned by planner on Beta 2.0" in text
                                                 and "Reviewed before you by GPT-1 Delta" in text)
    start = starts(events(run), "run", "start")
    c["assert_recorded_as_fields"] = bool(start) and start[0][4].get("planner", {}).get("model") == "claude-beta-2-0" \
        and start[0][4].get("plan_review", {}).get("model") == "gpt-1-delta"
    return record(run, c)


def s_r2_workshop():
    """B. The workshop example runs end to end: fan-out over submissions found at run time, each branch a short
    sequence with its own condition, a two-model panel with an accept rule, nested loops, more than ten outer rounds
    allowed, planner and plan review as fields."""
    standin = {"intake": {"items": ["sub-01", "sub-02", "sub-03", "sub-04"]},
               "assess": {"choices": {"sub-02": ["unclear"], "*": ["clear"]}, "sleep": 0.3},
               "second_read": {"sleep": 0.1}, "check": {"verdicts": ["revise", "accept"]},
               "panel_a": {"verdicts": ["revise", "accept"]}, "panel_b": {"verdicts": ["accept"]}}
    run = setup("r2-workshop", WORKSHOP, standin)
    c = {"check": G.check(WORKSHOP, CATALOGUE)}
    c["first"], c["final"] = approve_and_run(run)
    rows = events(run)
    c["branches"] = sorted(r[2] for r in starts(rows, "branch_start"))
    c["assert_completed"] = c["final"] == "completed"
    c["assert_one_checkpoint"] = len([r for r in rows if r[1] == "checkpoint"]) == 1
    c["assert_four_submissions_one_second_read"] = (
        len([b for b in c["branches"] if ".assess[" in b]) == 4 and [b for b in c["branches"] if ".second_read[" in b] == [
            "per_submission.second_read[1]"])
    c["counts"] = {n: len(starts(rows, "node_start", n)) for n in ("synthesize", "check", "panel")}
    # synthesize 1, check revises; synthesize 2, check accepts; panel: a revises; synthesize 3 (inner loop counts
    # afresh), check accepts; panel accepts.
    c["assert_nested_rounds"] = c["counts"] == {"synthesize": 3, "check": 3, "panel": 2}
    return record(run, c)


# ---- C: use and accounts -------------------------------------------------------------------------------------------
def s_r2_use_accounts():
    c = {}
    g = copy(SMALL); node(g, "review")["tools"].append("crystal-ball")
    c["missing_tool"] = G.check(g, CATALOGUE)
    c["assert_missing_tool_is_a_warning"] = c["missing_tool"]["ok"] and any("crystal-ball" in n for n in c["missing_tool"]["notes"])
    node(g, "write").update(model="claude-alpha-1-0", route="claude-fable", account="personal")  # Alpha on the principal's personal account
    c["alpha_personal"] = G.check(g, CATALOGUE)
    c["assert_opus_on_personal_accepted"] = c["alpha_personal"]["ok"]
    run = setup("r2-use-accounts/run", g, FAST)
    c["first"], c["final"] = approve_and_run(run)
    c["assert_page_warns"] = "crystal-ball" in page(run) and "warning only" in page(run)
    tasks = [json.loads(p.read_text()) for p in (run / "work").glob("*/*/attempt-*/engine/task-received.json")]
    c["assert_tools_never_an_allow_list"] = bool(tasks) and all(
        not {"tools", "allowed_tools", "allowlist", "allow"} & set(t) and "suggested_tools" in t for t in tasks)
    ends = [r[4] for r in events(run) if r[1] == "node_end" and r[2] == "write"]
    c["write_ends"] = [{k: e.get(k) for k in ("model_reported", "account_reported", "route")} for e in ends]
    c["assert_record_shows_which_ran"] = bool(ends) and all(
        e.get("account_reported") == "personal" and e.get("route") == "claude-fable" and e.get("model_reported") == "claude-alpha-1-0"
        for e in ends)
    c["assert_completed"] = c["final"] == "completed"
    run = setup("r2-use-accounts/mismatch", SMALL, {**FAST, "write": {"account": "work"}})
    c["mismatch"] = approve_and_run(run)[1]
    c["assert_wrong_account_fails"] = c["mismatch"].startswith("failed: write failed (account reported 'work'")
    return record(OUT / "r2-use-accounts", c, ledger=False)


# ---- D: the checkpoint page, and answering by version label ------------------------------------------------------
def s_r2_page():
    run = setup("r2-page", standin=FAST)
    c = {"first": drive(run)}
    text = page(run)
    checks = {
        "answer_by_version_and_word": "v1 approve" in text and "v1 send back" in text and "v1 stop" in text,
        "no_hash_to_type": "never type a hash" in text and "sha256 of" not in text,
        "legend": "How to read the picture" in text and "gold dashed" in text and "double\nborder" in text,  # no delivery arrow
        "loop_runs_out": "When a review loop runs out" in text and "the run ends there" in text,
        "not_inspected_and_why": "Pieces nobody inspects" in text and "the review checks every claim" in text,
        "continue_rests_on": "may then rest on fewer" in text,
        "who_judges": "Who judges each condition" in text and "judged by review (inspector, GPT-1.1 Gamma)" in text,
        "seats_explained": "Seats in this plan" in text and "<b>researcher</b>: Literature research." in text,
        "real_model_names": all(x in text for x in ("Alpha 1.0", "GPT-1.1 Gamma", "Beta 2.0")) and "placeholder" not in text,
    }
    c.update({f"assert_page_{k}": v for k, v in checks.items()})
    c["answer"] = call(run, "answer", "v1", "approve")
    c["assert_answer_by_label"] = c["answer"].startswith("approved v1")
    decisions = [r[4] for r in events(run) if r[1] == "decision" and r[3] == "approve"]
    c["assert_hash_underneath"] = bool(decisions) and decisions[0].get("version") == "v1" and decisions[0].get("shown_sha256") == shown(run)
    c["final"] = drive(run)
    c["assert_completed"] = c["final"] == "completed"
    run2 = setup("r2-page/send-back", standin=FAST)
    drive(run2)
    c["send_back"] = call(run2, "answer", "v1", "send", "back", "restate", "the", "question")
    c["assert_send_back_by_label"] = c["send_back"].startswith("sent back")
    return record(run, c)


# ---- E: the launch seam --------------------------------------------------------------------------------------------
def s_r2_seam_deadline():
    """E. The deadline covers start as well as wait and collect, and the stop reaches the agent."""
    g = copy(SMALL)
    for n in ("research_a", "research_b"):
        node(g, n).update(deadline_seconds=1, estimate_minutes=0.01)
    run = setup("r2-seam-deadline", g, {**FAST, "research_a": {"sleep": 0.1}, "research_b": {"sleep": 0.1}})
    drive(run); decide(run, "approve")
    t0 = time.time()
    p = inject(run, "slow_start:3")
    c = {"final": p.stdout.strip().splitlines()[-1] if p.stdout.strip() else p.stderr[-300:], "wall": round(time.time() - t0, 1)}
    rows = events(run)
    join = starts(rows, "join", "research")
    c["join"] = join[0][4].get("statuses") if join else None
    t0, t1 = (starts(rows, "node_start", "research")[0][4]["t"], join[0][4]["t"]) if join else (0, 99)
    c["assert_slow_start_times_out_on_time"] = c["join"] == {"research_a": "timed_out", "research_b": "timed_out"} and t1 - t0 < 2.5
    g2 = copy(SMALL); node(g2, "research_b").update(deadline_seconds=1, estimate_minutes=0.01)
    run = setup("r2-seam-deadline/hang", g2, {**FAST, "research_b": {"sleep": 0.1, "fail": "hang"}})
    approve_and_run(run)
    alive = audit_rows(run)[-1]["threads_alive_at_exit"]
    c["threads_alive_at_exit"] = alive
    c["assert_timed_out_agent_was_stopped"] = "agent-research_b" not in alive
    return record(OUT / "r2-seam-deadline", c, ledger=False)


def s_r2_seam_stop():
    """E. The principal's stop reaches a running agent: the driver stops it, records the principal's decision, and ends the run."""
    run = setup("r2-seam-stop", standin={**FAST, "research_b": {"sleep": 30}})
    drive(run); decide(run, "approve")
    proc = subprocess.Popen(PY + [DRIVER, "go", str(run), "--stand-in"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    wait_for(run, lambda rows: starts(rows, "branch_start", "research.research_b"))
    t0 = time.time()
    s = subprocess.run(PY + [DRIVER, "stop", str(run), "please", "stop", "--stand-in"], capture_output=True, text=True)
    out, _ = proc.communicate(timeout=60)
    c = {"stop_said": (s.stdout or s.stderr).strip()[-200:], "go_said": out.strip()[-200:], "seconds": round(time.time() - t0, 1)}
    c["assert_run_stopped_quickly"] = c["go_said"].endswith("stopped by the principal during the run") and c["seconds"] < 10
    c["assert_agent_stopped"] = "agent-research_b" not in audit_rows(run)[-1]["threads_alive_at_exit"]
    rows = events(run)
    c["assert_stop_is_principal_recorded_decision"] = any(r[1] == "decision" and r[3] == "stop" for r in rows)
    c["assert_stays_stopped"] = drive(run) == "stopped by the principal during the run"
    return record(run, c)


def s_r2_seam_reconcile():
    """E. Reconciling an agent that was running when the driver died: a detached stand-in agent keeps running, the
    restarted driver reconciles and collects it instead of launching it again; a lost agent stays unknown until the principal's
    word (retry)."""
    c = {}
    for case in ("running", "lost"):
        run = setup(f"r2-seam-reconcile/{case}", standin={**FAST, "research_a": {"sleep": 0.02},
                                                          "write": {"process": True, "sleep": 2.5}, "review": {"verdicts": ["accept"]}})
        drive(run); decide(run, "approve")
        proc = subprocess.Popen(PY + [DRIVER, "go", str(run), "--stand-in"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        deadline = time.time() + 30
        while time.time() < deadline and not list((run / "work/write").glob("*/attempt-1/engine/pid.json")):
            time.sleep(0.05)
        os.kill(proc.pid, signal.SIGKILL); proc.wait()
        pid_file = next((run / "work/write").glob("*/attempt-1/engine/pid.json"), None)
        if case == "lost" and pid_file:
            try:
                os.killpg(json.loads(pid_file.read_text())["pid"], signal.SIGKILL)
            except ProcessLookupError:
                pass
            time.sleep(0.3)
        c[f"{case}_restart"] = drive(run)
        attempts = lambda: sorted(p.name for p in (run / "work/write").glob("*/attempt-*"))
        if case == "running":
            rec = [r for r in events(run) if r[1] == "node_reconcile"]
            c["assert_running_agent_reconciled_not_relaunched"] = (
                c["running_restart"] == "completed" and attempts() == ["attempt-1"] and bool(rec) and rec[0][3] == "running")
        else:
            c["lost_again"] = drive(run)
            c["assert_lost_agent_not_relaunched"] = (c["lost_restart"].startswith("unknown") and c["lost_again"].startswith("unknown")
                                                     and attempts() == ["attempt-1"])
            c["retry"] = call(run, "retry", "write")
            c["lost_final"] = drive(run)
            c["assert_principal_retry_starts_it_again"] = c["lost_final"] == "completed" and attempts() == ["attempt-1", "attempt-2"]
        c[f"assert_{case}_audit_clean"] = audit_clean(run)[0]
    return record(OUT / "r2-seam-reconcile", c, ledger=False)


GROUP1 = {"main": s_main, "enough": s_enough_ledger_off, "exhausted": s_exhausted, "stop": s_stop,
          "replan_tail": s_replan_tail, "replan_upstream": s_replan_upstream, "fail_continue": s_fail_continue,
          "fail_stop": s_fail_stop, "tampered": s_tampered, "kill": s_kill, "model": s_model_mismatch,
          "allowance": s_allowance, "checker": s_checker, "pictures": s_pictures}
GROUP2 = {"r2_kill_anywhere": s_r2_kill_anywhere, "r2_kill_anywhere_off": s_r2_kill_anywhere_off,
          "r2_kill_in_replan": s_r2_kill_in_replan, "r2_torn_record": s_r2_torn_record,
          "r2_replan_page": s_r2_replan_page, "r2_stale": s_r2_stale, "r2_approval": s_r2_approval,
          "r2_no_false_completed": s_r2_no_false_completed, "r2_checker_gaps": s_r2_checker_gaps,
          "r2_fan_out": s_r2_fan_out, "r2_choice": s_r2_choice, "r2_panel": s_r2_panel, "r2_lane": s_r2_lane,
          "r2_loops": s_r2_loops, "r2_planner_fields": s_r2_planner_fields, "r2_workshop": s_r2_workshop,
          "r2_use_accounts": s_r2_use_accounts, "r2_page": s_r2_page, "r2_seam_deadline": s_r2_seam_deadline,
          "r2_seam_stop": s_r2_seam_stop, "r2_seam_reconcile": s_r2_seam_reconcile}

# ==== the r3_ scenarios ==============================================================================================
WORKSHOP_BASE = {"intake": {"items": ["sub-01", "sub-02", "sub-03"]}, "assess": {"choices": {"sub-02": ["unclear"], "*": ["clear"]}},
             "check": {"verdicts": ["accept"]}, "panel_a": {"verdicts": ["accept"]}, "panel_b": {"verdicts": ["accept"]}}


def off(g):
    g = copy(g)
    g["settings"]["ledger"] = "off"
    return g


def workshop_graph(if_none=None, policy=None, rule=None):
    """The workshop example with the ledger off; without an if_none unless one is given."""
    g = off(WORKSHOP)
    g["settings"]["failure_policy"].update(policy or {})
    if rule is not None:
        g["groups"][1]["accept_rule"] = rule
    g["groups"][0]["for_each"].pop("if_none", None)
    if if_none is not None:
        g["groups"][0]["for_each"]["if_none"] = if_none
    return g


def last_line(p):
    return p.stdout.strip().splitlines()[-1] if p.stdout.strip() else f"rc={p.returncode} {p.stderr.strip()[-300:]}"


def attempts_of(run, nid):
    return sorted(p for p in (run / "work" / nid).glob("*/attempt-*")) if (run / "work" / nid).is_dir() else []


# ---- An answer counts only for the version recorded as shown and waiting ---------------------------------------
def s_r3_answers():
    c = {}
    run = setup("r3-answers/before-any-page", off(SMALL), FAST)
    c["a_answer"] = call(run, "answer", "v1", "approve")
    c["a_first_go"], c["a_second_go"] = drive(run), drive(run)
    rows = events(run)
    c["assert_a_refused_and_set_aside"] = c["a_answer"].startswith("refused") and not (run / "decision.json").exists() \
        and bool(list((run / "decisions").glob("*refused*"))) if (run / "decisions").is_dir() else False
    c["assert_a_never_takes_effect_later"] = (c["a_first_go"] == c["a_second_go"] == "waiting at checkpoint v1"
                                              and not starts(rows, "node_start") and not starts(rows, "branch_start"))
    run = setup("r3-answers/ahead-of-replan", off(SMALL), {**FAST, "extra_search": {"replan_request": "need more"}})
    drive(run)
    c["b_v1"] = call(run, "answer", "v1", "approve")
    c["b_halted"] = drive(run)
    c["b_v2_while_v1_approved"] = call(run, "answer", "v2", "approve")
    c["b_v1_again"] = call(run, "answer", "v1", "approve")
    b = copy(off(SMALL)); b["unmet"] = ["variant B"]
    replan(run, b)
    c["b_v2_before_it_is_shown"] = call(run, "answer", "v2", "approve")
    c["b_go_after_replan"] = drive(run)
    c["b_v1_for_v2"] = call(run, "answer", "v1", "approve")
    after = after_last(events(run), "replan")
    c["assert_b_answers_for_other_versions_refused"] = all(c[k].startswith("refused") for k in (
        "b_v2_while_v1_approved", "b_v1_again", "b_v2_before_it_is_shown", "b_v1_for_v2"))
    c["assert_b_unseen_version_never_runs"] = (c["b_go_after_replan"] == "waiting at checkpoint v2"
                                               and not [r for r in after if r[1] in ("node_start", "branch_start")])
    c["b_v2"] = call(run, "answer", "v2", "approve")
    c["b_final"] = drive(run)
    c["assert_b_v2_runs_on_its_own_answer"] = c["b_v2"].startswith("approved v2") and c["b_final"].startswith("completed")
    run = setup("r3-answers/file-before-showing", off(SMALL), FAST)
    (run / "decision.json").write_text(json.dumps({"version": "v1", "decision": "approve"}))
    c["c_first_go"], c["c_second_go"] = drive(run), drive(run)
    c["assert_c_file_older_than_the_page_never_counts"] = (
        c["c_first_go"] == c["c_second_go"] == "waiting at checkpoint v1" and not starts(events(run), "node_start")
        and not (run / "decision.json").exists())
    return record(OUT / "r3-answers", c, ledger=False)


# ---- Loops that share a target each keep their own limit --------------------------------------------------------
def s_r3_shared_loops():
    c = {}
    st = {"intake": {"items": ["sub-01", "sub-02"]}, "assess": {"choices": ["clear"]},
          "check": {"verdicts": ["revise", "accept"] * 40}, "panel_a": {"verdicts": ["revise"]}, "panel_b": {"verdicts": ["accept"]}}
    run = setup("r3-shared-loops/alternating", workshop_graph(if_none="deliver"), st)
    t0 = time.time()
    c["final"] = approve_and_run(run)[1]
    c["seconds"] = round(time.time() - t0, 1)
    rows = events(run)
    c["counts"] = {n: len(starts(rows, "node_start", n)) for n in ("synthesize", "check", "panel")}
    c["assert_each_loop_stops_at_its_own_limit"] = c["counts"] == {"synthesize": 14, "check": 14, "panel": 12}
    c["assert_outcome_says_which_limits_and_how_many_rounds"] = (
        "trace_loop reached its limit of 3 rounds" in c["final"] and "panel_loop reached its limit of 12 rounds" in c["final"]
        and "synthesize ran 14 times in all" in c["final"])
    text = page(run)
    c["assert_page_states_how_the_two_loops_interact"] = ("trace_loop and panel_loop share synthesize" in text
                                                          and "synthesize runs at most 14 times in all" in text)
    c["assert_page_maximum_is_what_ran"] = "At most, in all: check 14 times, panel 12 times, synthesize 14 times." in text
    run = setup("r3-shared-loops/trace-only", workshop_graph(if_none="deliver"),
                {**st, "check": {"verdicts": ["revise"]}, "panel_a": {"verdicts": ["accept"]}})
    c["trace_only_final"] = approve_and_run(run)[1]
    rows = events(run)
    c["trace_only_counts"] = {n: len(starts(rows, "node_start", n)) for n in ("synthesize", "check", "panel")}
    # check never accepted, so the run ends "ended without acceptance" naming it, though the loop
    # ran out and the panel then accepted (an inspector on the path taken that did not accept is never hidden)
    c["assert_trace_loop_stops_at_3_and_the_panel_still_decides"] = (
        c["trace_only_counts"] == {"synthesize": 3, "check": 3, "panel": 1}
        and c["trace_only_final"].startswith("ended without acceptance: check did not accept (its verdict: revise")
        and "trace_loop reached its limit of 3 rounds" in c["trace_only_final"]
        and "panel_loop" not in c["trace_only_final"])
    # a loop inside a for-each lane: the outcome counts every item's rounds (2 items, 2 rounds each)
    g = workshop_graph(if_none="deliver")
    a = node(g, "assess"); a.pop("choices"); a.pop("not_inspected_because", None); a["inspected_by"] = "check_one"
    g["nodes"] = [n for n in g["nodes"] if n["id"] != "second_read"] + [
        {**copy(node(WORKSHOP, "second_read")), "id": "check_one", "purpose": "Check one assessment", "reads": ["assess"],
         "deliverable": {"name": "check-one.md", "done": "a verdict"}}]
    node(g, "check_one").pop("not_inspected_because")
    g["groups"][0]["branch"] = ["assess", "check_one"]
    g["edges"] = [e for e in g["edges"] if e["from"] != "assess"] + [
        {"from": "assess", "to": "check_one"}, {"from": "check_one", "to": "assess", "when": "not_accepted"}]
    g["loops"].append({"id": "per_item_loop", "from": "check_one", "to": "assess", "max_rounds": 2})
    c["lane_loop_check"] = G.check(g, CATALOGUE)
    run = setup("r3-shared-loops/lane-loop", g, {**WORKSHOP_BASE, "intake": {"items": ["sub-01", "sub-02"]},
                                                  "check_one": {"verdicts": ["revise"]}})
    c["lane_loop_final"] = approve_and_run(run)[1]
    c["assert_lane_loop_outcome_counts_every_item"] = (
        "per_item_loop reached its limit of 2 rounds" in c["lane_loop_final"] and "assess ran 4 times in all" in c["lane_loop_final"]
        and len([r for r in starts(events(run), "branch_start") if r[2].startswith("per_submission.")]) == 8)
    return record(OUT / "r3-shared-loops", c, ledger=False)


# ---- The seam -------------------------------------------------------------------------------------------------
def s_r3_seam():
    c = {}
    g = off(SMALL); node(g, "research_a").update(deadline_seconds=1, estimate_minutes=0.01)
    # (a) the deadline's stop lands while start() is still running: the agent must never start
    run = setup("r3-seam/stop-during-start", g, {**FAST, "research_a": {"sleep": 1.0, "process": True},
                                                 "research_b": {"sleep": 2.0}})
    drive(run); decide(run, "approve")
    c["a_go"] = last_line(inject(run, "slow_start:1.6"))
    time.sleep(2.5)  # long enough for an agent that had started to finish and write its deliverable
    a1 = attempts_of(run, "research_a")[0]
    c["a_files"] = sorted(x.name for d in (a1, a1 / "engine", a1 / "work") if d.is_dir() for x in d.iterdir())  # the agent's folder is work/, the engine's records are engine/
    c["assert_a_agent_never_ran"] = not {"exit.json", "findings-a.md", "pid.json"} & set(c["a_files"])
    c["assert_a_stop_json_written"] = (a1 / "engine/stop.json").is_file() and json.loads((a1 / "engine/stop.json").read_text()).get(
        "execution", "").startswith("research_a")
    ends = [r for r in events(run) if r[1] == "branch_end" and r[2] == "research.research_a"]
    c["a_end"] = [(r[3], r[4].get("stop_confirmed")) for r in ends]
    c["assert_a_stop_confirmed"] = c["a_end"] == [("timed_out", "ended")]
    # (b) an agent that ignores the stop: recorded as not stopped, the run halts for the principal, nothing starts again
    run = setup("r3-seam/will-not-stop", g, {**FAST, "research_a": {"sleep": 60, "process": True, "ignore_stop": True}})
    drive(run); decide(run, "approve")
    try:
        c["b_go"] = drive(run)
        c["b_go_again"] = drive(run)
        rows = events(run)
        ends = [r for r in rows if r[1] == "branch_end" and r[2] == "research.research_a"]
        c["b_ends"] = [(r[3], r[4].get("stop_confirmed")) for r in ends]
        c["assert_b_recorded_as_not_stopped_never_timed_out"] = bool(ends) and all(r[3] == "not_stopped" for r in ends) \
            and c["b_ends"][0][1] == "still running"
        c["assert_b_run_halts_for_the_principal"] = all(c[k].startswith("halted: the agent for research_a could not be stopped")
                                              for k in ("b_go", "b_go_again"))
        c["assert_b_nothing_starts_while_it_runs"] = (len(attempts_of(run, "research_a")) == 1
                                                      and not starts(rows, "node_start", "write"))
    finally:
        for pid_file in (run / "work/research_a").glob("*/attempt-*/engine/pid.json"):
            try:
                os.killpg(json.loads(pid_file.read_text())["pid"], signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
    time.sleep(0.3)
    c["b_after_kill"] = drive(run)  # killed without an exit receipt: not seen to end, so it still waits for the principal
    c["b_retry"] = call(run, "retry", "research_a")
    (run / "standin.json").write_text(json.dumps({**FAST, "research_a": {"sleep": 0.05}}))
    c["b_final"] = drive(run)
    c["assert_b_principal_retry_then_completes"] = (c["b_after_kill"].startswith("halted") and c["b_final"] == "completed"
                                              and [x.name for x in attempts_of(run, "research_a")] == ["attempt-1", "attempt-2"])
    # (c) a result whose output is not the task's output path
    run = setup("r3-seam/foreign-output", off(SMALL), FAST)
    drive(run); decide(run, "approve")
    p = inject(run, "foreign_output:write")
    c["c_go"], c["c_rc"] = last_line(p), p.returncode
    c["assert_c_foreign_output_is_a_plain_failure"] = p.returncode == 0 and c["c_go"].startswith(
        "failed: write failed (it reported its deliverable at")
    # (d) ok with a missing output file: a recorded failure, never a traceback; no attempt is left open
    run = setup("r3-seam/missing-output", off(SMALL), FAST)
    drive(run); decide(run, "approve")
    p1, p2 = inject(run, "missing_output:write"), inject(run, "missing_output:write")
    c["d_go"], c["d_go_again"], c["d_rc"] = last_line(p1), last_line(p2), [p1.returncode, p2.returncode]
    att = attempts_of(run, "write")
    c["d_attempts"] = [(x.name, (x / "ended.json").read_text() if (x / "ended.json").is_file() else None) for x in att]
    c["assert_d_missing_output_is_a_recorded_failure"] = c["d_rc"] == [0, 0] and all(
        c[k].startswith("failed: write failed (it reported success, but its deliverable") for k in ("d_go", "d_go_again"))
    c["assert_d_no_attempt_left_open"] = (len(att) == 2 and all(e for _, e in c["d_attempts"])
                                          and not [r for r in events(run) if r[1] == "node_reconcile"])
    return record(OUT / "r3-seam", c, ledger=False)


# ---- A lost inspector is not a rejection ------------------------------------------------------------------------
def s_r3_panels():
    c = {}
    for case, cfg, rule in (("fail", {"fail": "raise"}, "all"), ("fail-any", {"fail": "raise"}, "any"),
                            ("hang", {"fail": "hang"}, "all"), ("no-verdict", {}, "all")):
        g = workshop_graph(if_none="deliver", rule=rule)
        if case == "hang":
            node(g, "panel_b").update(deadline_seconds=2, estimate_minutes=0.02)
        run = setup(f"r3-panels/{case}", g, {**WORKSHOP_BASE, "panel_b": cfg})
        final = approve_and_run(run)[1]
        rows = events(run)
        n = {x: len(starts(rows, "node_start", x)) for x in ("synthesize", "panel")}
        c[case] = {"final": final, "runs": n}
        c[f"assert_{case}_panel_halts_naming_the_lost_inspector"] = (
            final.startswith("halted: the review panel 'panel' lost panel_b") and n == {"synthesize": 1, "panel": 1})
        if case == "no-verdict":
            end = [json.loads(l) for l in (run / "record.jsonl").read_text().splitlines()
                   if '"branch_end"' in l and '"panel.panel_b"' in l]
            c["assert_missing_verdict_is_a_failed_outcome"] = bool(end) and end[0]["lifecycle"] == "failed" and \
                "gave no verdict" in end[0]["body"]
            (run / "standin.json").write_text(json.dumps({**WORKSHOP_BASE, "panel_b": {"verdicts": ["accept"]}}))
            c["after_fix"] = drive(run)
            rows = events(run)
            c["assert_after_fix_finished_inspection_kept"] = (
                c["after_fix"] == "completed" and bool(starts(rows, "branch_reused", "panel.panel_a"))
                and len(starts(rows, "node_start", "synthesize")) == 1)
    run = setup("r3-panels/review-no-verdict", off(SMALL), {**FAST, "review": {}})
    c["review_no_verdict"] = approve_and_run(run)[1]
    c["assert_node_that_must_give_a_verdict_fails_without_one"] = c["review_no_verdict"].startswith(
        "failed: review failed (it gave no verdict")
    return record(OUT / "r3-panels", c, ledger=False)


# ---- honest endings -------------------------------------------------------------------------------------------------
def s_r3_endings():
    c = {}
    run = setup("r3-endings/branch", off(SMALL), {**FAST, "research_b": {"fail": "raise"}})
    c["branch"] = approve_and_run(run)[1]
    c["assert_lost_branch_named"] = c["branch"] == "completed with losses: lost in research: research_b failed"
    run = setup("r3-endings/item", workshop_graph(if_none="deliver"), {**WORKSHOP_BASE, "second_read": {"fail": "raise"}})
    c["item"] = approve_and_run(run)[1]
    c["assert_lost_item_named_by_itself"] = (c["item"].startswith("completed with losses: lost in per_submission: "
                                                                  "submission sub-02 failed") and "[1]" not in c["item"])
    run = setup("r3-endings/item-stop", workshop_graph(if_none="deliver", policy={"per_submission": "stop"}),
                {**WORKSHOP_BASE, "second_read": {"fail": "raise"}})
    c["item_stop"] = approve_and_run(run)[1]
    c["assert_halt_names_the_item"] = c["item_stop"] == "stopped: in per_submission, submission sub-02 failed"
    run = setup("r3-endings/stop-after-end", off(SMALL), FAST)
    c["before"] = approve_and_run(run)[1]
    state_before = (run / "state.json").read_bytes()
    c["stop"] = call(run, "stop", "too", "late")
    c["go_after"] = drive(run)
    c["assert_stop_after_end_changes_nothing_and_says_so"] = (
        c["before"] == "completed" and "changes nothing" in c["stop"] and (run / "state.json").read_bytes() == state_before
        and c["go_after"] == "completed" and not [r for r in events(run) if r[1] == "run" and r[3] == "stopped"])
    return record(OUT / "r3-endings", c, ledger=False)


# ---- An empty list ------------------------------------------------------------------------------------------------
def s_r3_empty_list():
    c = {}
    run = setup("r3-empty-list/deliver", workshop_graph(if_none="deliver"), {**WORKSHOP_BASE, "intake": {"items": []}})
    c["deliver"] = approve_and_run(run)[1]
    c["deliver_again"] = drive(run)
    c["assert_deliver_ends_saying_nothing_to_do"] = (
        c["deliver"] == c["deliver_again"] == "ended: nothing to do: intake listed no submissions for per_submission, "
        "so the run ends there, as the plan says" and not starts(events(run), "node_start", "synthesize"))
    g = fanout_graph(); g["groups"][0]["for_each"]["if_none"] = "write"
    c["go_on_check"] = G.check(g, CATALOGUE)
    run = setup("r3-empty-list/go-on", g, {"intake": {"items": []}, "review": {"verdicts": ["accept"]}})
    c["go_on"] = approve_and_run(run)[1]
    rows = events(run)
    c["assert_if_none_place_goes_on_without_a_replan"] = (c["go_on"] == "completed" and len(starts(rows, "node_start", "write")) == 1
                                                          and not starts(rows, "branch_start"))
    run = setup("r3-empty-list/no-path", workshop_graph(), {**WORKSHOP_BASE, "intake": {"items": []}})
    drive(run)
    text = page(run)
    decide(run, "approve")
    c["no_path"] = drive(run)
    c["assert_no_if_none_keeps_the_halt"] = c["no_path"].startswith("failed: intake listed no submissions for per_submission")
    c["assert_page_warns_no_path_for_an_empty_list"] = "per_submission has no path for an empty list" in text
    bad = {"the group itself": workshop_graph(if_none="per_submission"), "a node inside a group": workshop_graph(if_none="assess"),
           "no such place": workshop_graph(if_none="nowhere")}
    c["refusals"] = {k: G.check(v, CATALOGUE)["refusals"] for k, v in bad.items()}
    c["assert_checker_refuses_a_bad_if_none"] = all(any("if_none must name a place" in r for r in v) for v in c["refusals"].values())
    return record(OUT / "r3-empty-list", c, ledger=False)


# ---- Tools are not part of what a finished result is filed under -----------------------------------------------
def s_r3_tools_key():
    g = copy(SMALL); node(g, "research_a")["tools"] = node(g, "research_a")["tools"] + ["web-search"]
    c = {"x": replan_case("r3-tools-key/run", SMALL, FAST, FAST, g)}
    x = c["x"]
    c["assert_adding_a_tool_reruns_nothing"] = (x["ran"] == [] and x["page_said"].get("run") == []
                                                and "research_a" in x["page_said"].get("keep", []) and x["final"] == "completed")
    return record(OUT / "r3-tools-key", c, ledger=False)


# ---- the page, read as the principal; one source for one rule -----------------------------------------------------------------
def s_r3_page():
    import html as H
    c = {}
    run = setup("r3-page", workshop_graph(), WORKSHOP_BASE)
    drive(run)
    raw = page(run)
    text = H.unescape(raw)
    R = str(run)
    li = lambda gid: (re.search(rf"<li><b>{gid}</b>.*?</li>", text, re.S) or re.search("x", "x")).group(0)
    c["assert_1_true_loop_limits"] = ("synthesize runs at most 14 times in all" in text
                                      and "after 12 rounds of synthesize" not in text)
    c["assert_2_panel_failure_as_the_driver_does_it"] = ("is not a rejection" in li("panel") and "go on without it" not in li("panel")
                                                         and "second_read" not in li("per_submission"))
    c["assert_3_no_panel_panel"] = "the panel panel" not in text
    c["assert_4_one_seat_two_models_in_one_line"] = "inspector appears on 2 models" in text
    c["assert_5_6_empty_and_too_many"] = (
        'If intake lists no submissions, the run says: "failed: intake listed no submissions for per_submission' in text
        and 'If it lists more than 30, the run says: "re-plan needed: intake found 31 submissions' in text)
    c["assert_7_words_that_resume"] = bool(re.search(r"stops there and waits for you.{0,600}px job go " + re.escape(R),
                                                      li("panel"), re.S))
    c["assert_8_only_the_answer_route_that_exists"] = (f"px job answer {R} v1 approve" in text and "comes later" in text
                                                       and "coordinator, assistant" not in text)
    unchecked = re.findall(r"<li><b>(\w+)</b>:", text.split("Pieces nobody inspects")[1].split("<h2>")[0])
    c["unchecked_on_page"] = unchecked
    try:
        # check is now declared synthesize's inspector in the example, so it is no longer
        # among the pieces nobody inspects
        c["assert_page_uninspected_is_the_checkers"] = unchecked == G.uninspected(G.Shape(workshop_graph())) == [
            "intake", "assess", "second_read"]
    except AttributeError as exc:
        c["assert_page_uninspected_is_the_checkers"], c["error"] = False, repr(exc)
    # what the page says the driver says is what the driver says, word for word
    for label, items in (("empty", []), ("too-many", [f"sub-{i:02d}" for i in range(31)])):
        r2 = setup(f"r3-page/{label}", workshop_graph(), {**WORKSHOP_BASE, "intake": {"items": items}})
        out = approve_and_run(r2)[1]
        c[f"{label}_driver_said"] = out
        c[f"assert_page_quotes_the_driver_{label}"] = f'the run says: "{out}"' in text
    return record(OUT / "r3-page", c, ledger=False)


GROUP3 = {"r3_answers": s_r3_answers, "r3_shared_loops": s_r3_shared_loops, "r3_seam": s_r3_seam,
          "r3_panels": s_r3_panels, "r3_endings": s_r3_endings, "r3_empty_list": s_r3_empty_list,
          "r3_tools_key": s_r3_tools_key, "r3_page": s_r3_page}


# ==== the r4_ scenarios: stopping, recovery, crossings and the deadline ==============================================
def raw_driver(run, *args, timeout=180):
    """The driver as the page tells the principal to run it: no --stand-in."""
    p = subprocess.run(PY + [DRIVER, *args[:1], str(run), *args[1:]], capture_output=True, text=True, timeout=timeout,
                       env={**os.environ, "PATH": f"{ROOT / 'tests/fakes/bin'}:{os.environ['PATH']}"})
    return last_line(p)


def will_not_stop(name, sleep=6):
    g = off(SMALL); node(g, "research_a").update(deadline_seconds=1, estimate_minutes=0.01)
    run = setup(name, g, {**FAST, "research_a": {"sleep": sleep, "process": True, "ignore_stop": True}})
    drive(run); decide(run, "approve")
    return run, drive(run)


def agent_ended(run, nid, seconds=20):
    a = attempts_of(run, nid)[-1]
    return wait_for(run, lambda rows: (a / "engine" / "exit.json").is_file(), seconds)  # the agent's folder is work/, the engine's records are engine/


# ---- an agent that would not stop is stopped again when the principal says stop again or retries ------
def s_r4_stop_again():
    c = {}
    run, c["halted"] = will_not_stop("r4-stop-again/stop", sleep=20)
    c["stop"] = call(run, "stop", "stop", "it")
    rows = events(run)
    again = [r for r in rows if r[1] == "stop_again"]
    c["stop_again_entries"] = [(r[2], r[3]) for r in again]
    c["assert_stop_reaches_the_stuck_agent"] = (c["halted"].startswith("halted: the agent for research_a could not be stopped")
                                               and bool(again) and again[0][2] == "research_a")
    c["assert_stop_says_it_may_still_run"] = "the agent for research_a could not be stopped and may still be running" in c["stop"]
    agent_ended(run, "research_a", 40)
    c["stop_after_it_ended"] = call(run, "stop", "again")
    a = attempts_of(run, "research_a")[-1]
    c["assert_stop_after_end_stops_it_again_and_sees_it_end"] = (
        "changes nothing" in c["stop_after_it_ended"] and "stopped again and has ended" in c["stop_after_it_ended"]
        and (a / "ended.json").is_file() and json.loads((a / "ended.json").read_text()).get("ended_later") is True)
    run, c["r_halted"] = will_not_stop("r4-stop-again/retry", sleep=12)
    agent_ended(run, "research_a", 40)
    c["retry"] = call(run, "retry", "research_a")
    (run / "standin.json").write_text(json.dumps({**FAST, "research_a": {"sleep": 0.05}}))
    c["r_final"] = drive(run)
    rows = events(run)
    c["assert_retry_stops_the_earlier_agent_first"] = (
        "its earlier agent was stopped again and has ended" in c["retry"]
        and [(r[2], r[3]) for r in rows if r[1] == "stop_again"] == [("research_a", "ended")] and c["r_final"] == "completed")
    return record(OUT / "r4-stop-again", c, ledger=False)


# ---- The principal's recorded word survives a kill at any point; a stop never lingers to stop a plan the principal has not seen --------
def sweep(name, base, args, expect, after=("go",)):
    """Kill the command `args` at every fault point (a copy of the base run each time), then run `after` and expect
    its answer to start with `expect`."""
    cnt = base.parent / f"{base.name}-count.txt"
    probe = OUT / name / "count-run"
    shutil.copytree(base, probe)
    os.environ["INJECT_COUNT_FILE"] = str(cnt)
    inject(probe, "count", *args)
    n = int(cnt.read_text()) if cnt.is_file() else 0
    unchanged = call(shutil.copytree(base, OUT / name / "unkilled"), *after)  # what `after` says if the principal's word never landed
    bad, rows = [], []
    for i in range(1, n + 1):
        run = OUT / name / f"kill-{i}"
        shutil.copytree(base, run)
        pt = run / "point.txt"
        os.environ["INJECT_COUNT_FILE"] = str(pt)
        inject(run, f"die_at:{i}", *args)
        # The principal's word reached the disk once its file (decision.json, stop-request.json) or its record entry exists, or
        # it was already filed; a kill before that is a command that failed in front of the principal, and changes nothing.
        filed = lambda r: {x.name for x in (r / "decisions").iterdir()} if (r / "decisions").is_dir() else set()
        landed = (any((run / f).exists() for f in ("decision.json", "stop-request.json")) or bool(filed(run) - filed(base))
                  or any(r[1] == "decision" and r[3] in ("stop", "send_back") for r in events(run)))
        outs = [call(run, *after), call(run, *after)]
        v = verify(run)["exit"] if (run / "trace").is_dir() else 0
        ok = all(o.startswith(expect) for o in outs) if landed else outs == [unchanged, unchanged]
        rows.append({"i": i, "point": pt.read_text() if pt.is_file() else "", "landed": landed, "outs": outs, "verify": v})
        if not ok or v != 0 or starts(events(run), "node_start", "write"):
            bad.append(rows[-1])
    os.environ.pop("INJECT_COUNT_FILE", None)
    return {"points": n, "landed": sum(r["landed"] for r in rows), "bad": bad}


def s_r4_word_survives_kill():
    c = {}
    if (OUT / "r4-word").exists():
        (OUT / "_archive").mkdir(parents=True, exist_ok=True)
        (OUT / "r4-word").rename(OUT / "_archive" / f"r4-word-{time.time_ns()}")
    # (a) the principal's stop at the checkpoint, killed at every point of the command that takes it (ledger on)
    base = setup("r4-word/base-checkpoint", SMALL, FAST)
    drive(base)
    for word, expect in (("stop", "stopped by the principal at the checkpoint"), ("send back", "sent back with comments")):
        c[word] = sweep(f"r4-word/{word.replace(' ', '-')}", base, ("answer", "v1", *word.split()), expect)
        c[f"assert_{word.replace(' ', '_')}_survives_every_kill"] = c[word]["points"] > 10 and not c[word]["bad"]
    # (b) the principal's stop of a halted run (a panel lost an inspector), killed at every point (ledger on)
    st = {"intake": {"items": ["sub-01"]}, "assess": {"choices": ["clear"]}, "check": {"verdicts": ["accept"]},
          "panel_a": {"verdicts": ["accept"]}, "panel_b": {"fail": "raise"}}
    base = setup("r4-word/base-halted", WORKSHOP, st)
    drive(base); decide(base, "approve")
    c["halted"] = drive(base)
    c["stop_halted"] = sweep("r4-word/stop-halted", base, ("stop", "probe"), "stopped by the principal during the run")
    c["assert_stop_of_a_halted_run_survives_every_kill"] = (c["halted"].startswith("halted") and c["stop_halted"]["points"] > 10
                                                            and not c["stop_halted"]["bad"])
    # (c) a stop given while a go holds the lock is settled for that go, then reported; nothing is left behind
    g = off(SMALL)
    run = setup("r4-word/stop-while-running", g, {**FAST, "research_b": {"sleep": 3.0}})
    drive(run); decide(run, "approve")
    proc = subprocess.Popen(PY + [DRIVER, "go", str(run), "--stand-in"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    wait_for(run, lambda rows: bool(starts(rows, "branch_start")), 20)
    c["stop_while_running"] = call(run, "stop", "now")
    c["go_while_running"] = last_line(subprocess.CompletedProcess([], 0, *proc.communicate(timeout=120)))
    c["assert_stop_while_running_is_applied_and_reported"] = (
        c["stop_while_running"].startswith("stopped by the principal during the run") and not (run / "stop-request.json").exists()
        and drive(run).startswith("stopped by the principal during the run"))
    # (d) a stop request left behind (its command died before it was applied) is never applied to the new plan the principal has
    # not seen. it is no longer cleared at re-plan; it is applied as go would apply it, and the
    # re-plan is refused, so nothing of the new plan runs.
    run = setup("r4-word/stale-stop", g, FAST)
    drive(run); decide(run, "send_back", comments="restate the question")
    c["sent_back"] = drive(run)
    (run / "stop-request.json").write_text(json.dumps({"decision": "stop", "comments": "", "t": time.time(), "id": "x1",
                                                      "graph_sha256": sha(g)}))
    revised = copy(g); node(revised, "write")["deliverable"]["done"] = "two pages; the question restated first"
    c["replan"] = replan(run, revised)
    c["after_replan"] = drive(run)
    c["assert_stale_stop_cleared_at_replan"] = (c["replan"].startswith("refused: a stop of yours was waiting")
                                                and c["after_replan"].startswith("stopped by the principal")
                                                and not (run / "stop-request.json").exists())
    c["assert_new_plan_runs_on_principal_approval"] = not starts(events(run), "node_start")
    return record(OUT / "r4-word", c, ledger=False)


# ---- The command the page gives the principal works with the real routes; --stand-in never imports them ------------------
def s_r4_real_wired():
    c = {}
    run = setup("r4-real-wired", off(SMALL), FAST)
    c["go"] = raw_driver(run, "go")
    text = page(run) if (run / "checkpoints").is_dir() else ""
    c["assert_go_without_stand_in_reaches_the_checkpoint"] = c["go"] == "waiting at checkpoint v1"
    c["assert_page_gives_that_command"] = f"px job go {run}" in text
    probe = ("import sys; sys.path.insert(0, %r); import driver; driver.main(['go', %r, '--stand-in']); "
             "print('routes' in sys.modules)") % (str(CORE), str(run))
    p = subprocess.run(PY + ["-c", probe], capture_output=True, text=True, timeout=120)
    c["stand_in_imports_routes"] = p.stdout.strip().splitlines()[-1:] if p.stdout.strip() else p.stderr[-300:]
    c["assert_stand_in_never_imports_routes"] = c["stand_in_imports_routes"] == ["False"]
    probe = ("import sys; sys.path.insert(0, %r); import launch; r = launch.real(); "
             "print(sorted(k for k, v in r.items() if hasattr(v, 'start') and hasattr(v, 'reconcile')))") % str(CORE)
    p = subprocess.run(PY + ["-c", probe], capture_output=True, text=True, timeout=60)
    c["real"] = p.stdout.strip() or p.stderr[-300:]
    c["assert_launch_real_filled_from_routes"] = c["real"] == "['claude-fable', 'hermes-opus', 'orca-openai']"
    return record(run, c, ledger=False)


# ---- A deliverable that is a link, or lies outside its folder, is refused ---------------------------------------
def s_r4_deliverable():
    c = {}
    run = setup("r4-deliverable", off(SMALL), FAST)
    drive(run); decide(run, "approve")
    p = inject(run, "symlink_output:write")
    c["go"], c["rc"] = last_line(p), p.returncode
    c["assert_symlink_refused"] = p.returncode == 0 and c["go"].startswith("failed: write failed (its deliverable") \
        and "symbolic link" in c["go"]
    return record(run, c, ledger=False)


# ---- Crossing loops are refused; the page and the estimate never understate -----------------------------------
def s_r4_crossing():
    c = {}
    N = lambda i, reads=(): {**copy(node(SMALL, "write")), "id": i, "purpose": f"Piece {i}", "reads": list(reads),
                             "deliverable": {"name": f"{i}.md", "done": "a note"}, "inspected_by": None,
                             "not_inspected_because": "a probe of loop counting", "estimate_minutes": 1}
    g = {**copy(off(SMALL)), "start": "a", "groups": [], "delivers": ["e"], "unmet": [],
         "nodes": [N("a"), N("b", ["a"]), N("c", ["b"]), N("d", ["c"]), N("e", ["d"])],
         "edges": [{"from": "a", "to": "b"}, {"from": "b", "to": "c"}, {"from": "c", "to": "a", "when": "not_accepted"},
                   {"from": "c", "to": "d"}, {"from": "d", "to": "b", "when": "not_accepted"}, {"from": "d", "to": "e"}],
         "loops": [{"id": "la", "from": "c", "to": "a", "max_rounds": 2}, {"id": "lb", "from": "d", "to": "b", "max_rounds": 2}]}
    g["settings"]["failure_policy"] = {}
    rep = G.check(g, CATALOGUE)
    c["refusals"] = rep["refusals"]
    c["assert_crossing_loops_refused_plainly"] = not rep["ok"] and any(
        "loops la and lb cross" in r and "Nest one loop inside the other" in r for r in rep["refusals"])
    nested = copy(g); nested["loops"][1].update({"from": "d", "to": "a"}); nested["edges"][4]["to"] = "a"
    c["nested_ok"] = G.check(nested, CATALOGUE)["refusals"]
    c["assert_loops_sharing_a_target_still_allowed"] = not any("cross" in r for r in c["nested_ok"])
    # a loop inside a for-each branch: the page's maximum and the high estimate count it
    gi = workshop_graph(if_none="deliver")
    a = node(gi, "assess"); a.pop("choices"); a.pop("not_inspected_because", None); a["inspected_by"] = "check_one"
    gi["nodes"] = [n for n in gi["nodes"] if n["id"] != "second_read"] + [
        {**copy(node(WORKSHOP, "second_read")), "id": "check_one", "purpose": "Check one assessment", "reads": ["assess"],
         "deliverable": {"name": "check-one.md", "done": "a verdict"}}]
    node(gi, "check_one").pop("not_inspected_because")
    gi["groups"][0]["branch"] = ["assess", "check_one"]
    gi["edges"] = [e for e in gi["edges"] if e["from"] != "assess"] + [
        {"from": "assess", "to": "check_one"}, {"from": "check_one", "to": "assess", "when": "not_accepted"}]
    gi["loops"].append({"id": "per_item_loop", "from": "check_one", "to": "assess", "max_rounds": 2})
    run = setup("r4-crossing/lane-loop", gi, WORKSHOP_BASE)
    drive(run)
    import html as H
    text = H.unescape(page(run))
    c["page_at_most"] = (re.search(r"At most, in all: [^<]*", text) or re.search("", "")).group(0)
    k = G.lane_runs(gi).get("assess", 1) * G.most_runs(gi).get("per_submission", 1) if hasattr(G, "lane_runs") else 2
    c["assert_page_counts_the_loop_inside_a_branch"] = k >= 2 and f"assess {k} times for each submission" in c["page_at_most"]
    sys.path.insert(0, str(CORE))
    import picture as P
    low, high = P.estimate(gi)
    plain_high = P.estimate({**gi, "loops": [l for l in gi["loops"] if l["id"] != "per_item_loop"]})[1]
    c["estimate"] = [low, high, plain_high]
    c["assert_estimate_counts_the_loop_inside_a_branch"] = high > plain_high
    return record(OUT / "r4-crossing", c, ledger=False)


# ---- The deadline: plain names; an ending that says the final review did not accept --------------------------
def s_r4_names_and_endings():
    c = {}
    bad = {"seat_path": ("seat", "../../../etc"), "seat_abs": ("seat", "/tmp/evil"), "seat_wild": ("seat", "inspector*"),
           "skill_path": ("skills", ["../../secrets"]), "skill_sep": ("skills", ["a/b"]), "skill_wild": ("skills", ["*"])}
    c["refused"] = {}
    for k, (field, value) in bad.items():
        g = copy(SMALL); node(g, "write")[field] = value
        c["refused"][k] = [r for r in G.check(g, CATALOGUE)["refusals"] if "write" in r]
    c["assert_bad_names_refused"] = all(c["refused"][k] for k in bad)
    g = copy(SMALL); node(g, "write")["seat"] = "researcher and inspector together"
    c["assert_plain_new_combination_allowed"] = G.check(g, CATALOGUE)["ok"]
    c["deadlines"] = {}
    for label, v in (("infinite", float("inf")), ("absurd", 10 ** 9), ("nan", float("nan"))):
        g = copy(SMALL); g["settings"]["deadline_seconds"] = v
        g2 = copy(SMALL); node(g2, "write")["deadline_seconds"] = v
        c["deadlines"][label] = [G.check(g, CATALOGUE)["ok"], G.check(g2, CATALOGUE)["ok"]]
    c["assert_infinite_or_absurd_deadline_refused"] = all(v == [False, False] for v in c["deadlines"].values())
    run = setup("r4-names-and-endings/not-accepted", off(SMALL), {**FAST, "review": {"verdicts": ["revise"]}})
    c["final"] = approve_and_run(run)[1]
    end = [r for r in events(run) if r[1] == "run" and r[2] == "end"]
    c["end_entry"] = end[-1] if end else None
    # the ending names the inspector, its verdict and where its report is.
    c["assert_final_review_not_accepted_says_so"] = (
        c["final"].startswith("ended without acceptance: review did not accept (its verdict: revise, its report: ")
        and "review_loop reached its limit of 3 rounds" in c["final"] and bool(end) and end[-1][3] == "ended")
    return record(OUT / "r4-names-and-endings", c, ledger=False)


GROUP4 = {"r4_stop_again": s_r4_stop_again, "r4_word_survives_kill": s_r4_word_survives_kill,
          "r4_real_wired": s_r4_real_wired, "r4_deliverable": s_r4_deliverable, "r4_crossing": s_r4_crossing,
          "r4_names_and_endings": s_r4_names_and_endings}


# ==== the r5_ scenarios ==============================================================================================
def engine_of(att):
    """Where a core keeps an execution's engine records: engine/ beside work/, or the attempt folder."""
    return att / "engine" if (att / "engine").is_dir() else att


def s_r5_records_apart():
    """The agent's folder holds only its brief, inputs, deliverable and result; the engine's records sit beside it,
    and a stop.json or exit.json forged inside the agent's folder changes nothing. A process is signalled only while it
    is still the one recorded at spawn."""
    c = {}
    run = setup("r5-records-apart/layout", off(SMALL), {**FAST, "research_b": {"sleep": 0.3, "process": True}})
    c["first"], c["final"] = approve_and_run(run)
    att = attempts_of(run, "research_b")[-1]
    work, rec = att / "work", att / "engine"
    c["work_files"] = sorted(p.name for p in work.rglob("*") if p.is_file()) if work.is_dir() else None
    c["engine_files"] = sorted(p.name for p in rec.iterdir()) if rec.is_dir() else None
    engine_names = {"launch.json", "pid.json", "exit.json", "stop.json", "task-received.json", "agent.out", "attestation.json"}
    c["assert_completed"] = c["final"] == "completed"
    c["assert_no_engine_record_in_the_agents_folder"] = c["work_files"] is not None and not engine_names & set(c["work_files"])
    c["assert_engine_records_beside_it"] = bool(c["engine_files"]) and {"launch.json", "pid.json", "exit.json"} <= set(c["engine_files"])
    task = json.loads((rec / "task-received.json").read_text()) if (rec / "task-received.json").is_file() else {}
    c["assert_task_names_both_folders"] = (task.get("records") == str(rec) and task.get("work") == str(work)
                                           and task.get("work_resolved") == str(work.resolve()))
    # a stop.json and an exit.json forged in the agent's own folder while it runs change nothing
    run = setup("r5-records-apart/forged", off(SMALL), {**FAST, "research_b": {"sleep": 2.0, "process": True}})
    drive(run); decide(run, "approve")
    proc = subprocess.Popen(PY + [DRIVER, "go", str(run), "--stand-in"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    wait_for(run, lambda rows: bool(attempts_of(run, "research_b")) and (attempts_of(run, "research_b")[-1] / "work").is_dir(), 20)
    w = (attempts_of(run, "research_b") or [run])[-1] / "work"
    if w.is_dir():
        (w / "stop.json").write_text(json.dumps({"execution": "forged", "t": time.time()}))
        (w / "exit.json").write_text(json.dumps({"execution": "forged", "result": {"outcome": "failed", "error": "forged"}}))
    c["forged_final"] = last_line(subprocess.CompletedProcess([], 0, *proc.communicate(timeout=120)))
    c["assert_forgery_in_its_folder_has_no_effect"] = w.is_dir() and c["forged_final"] == "completed"
    # a pid record rewritten to name another process (a reused or rewritten number): the stop never signals it
    sys.path.insert(0, str(CORE))
    import launch as L
    run = setup("r5-records-apart/rewritten-pid", off(SMALL), {"x": {"sleep": 30, "process": True}})
    victim = subprocess.Popen(["/bin/sleep", "60"], start_new_session=True)
    att = run / "work/x/k/attempt-1"
    (att / "work").mkdir(parents=True)
    task = {"execution": "x-e1", "node": "x", "round": 1, "item": None, "purpose": "a probe", "seat": "researcher",
            "model": "claude-alpha-1-0", "route": "hermes-opus", "account": "work", "skills": [], "suggested_tools": [],
            "deliverable": {"name": "x.md", "done": "a note"}, "choices": None, "work": str(att / "work"),
            "records": str(att / "engine"), "work_resolved": str((att / "work").resolve()),
            "output": str(att / "work/x.md"), "inputs": {}}
    s = L.StandIn(run / "standin.json")
    s.start(task)
    rec = Path(task["records"]) if (Path(task["records"]) / "pid.json").exists() or (Path(task["records"])).is_dir() else Path(task["work"])
    wait_for(run, lambda rows: (rec / "pid.json").is_file(), 10)
    real = json.loads((rec / "pid.json").read_text())["pid"] if (rec / "pid.json").is_file() else None
    (rec / "pid.json").write_text(json.dumps({"pid": victim.pid, "execution": "x-e1", "identity": "Mon Jan  1 00:00:00 2024 x"}))
    s.stop(task)
    time.sleep(0.5)
    c["victim_alive_after_stop"] = victim.poll() is None
    c["assert_rewritten_pid_never_signalled"] = c["victim_alive_after_stop"]
    for p in (victim.pid, real):
        try:
            os.killpg(p, signal.SIGKILL)
        except (ProcessLookupError, PermissionError, TypeError):
            pass
    return record(OUT / "r5-records-apart", c, ledger=False)


def s_r5_word_after_end():
    """Once a run has ended or been stopped, approve and send back are refused with the reason, and nothing is
    recorded as approved. A stop request found at re-plan is applied as go would apply it and the re-plan refused."""
    c = {}
    run = setup("r5-word/stopped", off(SMALL), FAST)
    drive(run)
    c["stop"] = call(run, "stop", "no", "thanks")
    c["approve_after_stop"] = call(run, "answer", "v1", "approve")
    c["send_back_after_stop"] = call(run, "answer", "v1", "send", "back", "shorter")
    approved = [r for r in events(run) if r[1] == "decision" and r[3] in ("approve", "approved")]
    c["assert_approve_after_stop_refused_with_reason"] = (c["approve_after_stop"].startswith("refused")
                                                          and "you stopped this run" in c["approve_after_stop"]
                                                          and "nothing was recorded as approved" in c["approve_after_stop"])
    c["assert_send_back_after_stop_refused"] = c["send_back_after_stop"].startswith("refused") and \
        "you stopped this run" in c["send_back_after_stop"]
    c["assert_nothing_recorded_as_approved"] = not approved and not starts(events(run), "node_start")
    run = setup("r5-word/completed", off(SMALL), FAST)
    approve_and_run(run)
    c["approve_after_end"] = call(run, "answer", "v1", "approve")
    c["assert_approve_after_end_refused"] = c["approve_after_end"].startswith("refused") and "the run has ended" in c["approve_after_end"]
    # a stop request left by a stop command that died, then a re-plan; the agent that would not stop is stopped again
    run, c["halted"] = will_not_stop("r5-word/replan-with-stop", sleep=12)
    g2 = off(SMALL); node(g2, "write")["purpose"] = "Write the briefing, shorter"
    (run / "stop-request.json").write_text(json.dumps({"decision": "stop", "comments": "stop it", "t": time.time(),
                                                       "id": "died", "graph_sha256": sha(json.loads((run / "graph.json").read_text()))}))
    c["replan"] = replan(run, g2)
    rows = events(run)
    c["stop_again"] = [(r[2], r[3]) for r in rows if r[1] == "stop_again"]
    c["after"] = drive(run)
    c["assert_replan_refused_and_stop_applied"] = (c["replan"].startswith("refused: a stop of yours was waiting")
                                                   and c["after"].startswith("stopped by the principal")
                                                   and json.loads((run / "graph.json").read_text()) != g2)
    c["assert_stuck_agent_stopped_again"] = bool(c["stop_again"]) and c["stop_again"][0][0] == "research_a"
    agent_ended(run, "research_a", 30)
    return record(OUT / "r5-word", c, ledger=False)


def polish_graph():
    """A shape: write -> review; review -> write when not accepted (a loop of 2 rounds); otherwise
    review -> polish, which delivers."""
    g = off(SMALL)
    pol = copy(node(g, "write")); pol.update(id="polish", purpose="Polish the briefing for the principal", reads=["write"],
                                             deliverable={"name": "polish.md", "done": "polished"}, inspected_by=None,
                                             not_inspected_because="formatting only, after the review")
    g["nodes"].append(pol)
    g["edges"].append({"from": "review", "to": "polish"})
    g["loops"][0]["max_rounds"] = 2
    g["delivers"] = ["polish", "review"]
    return g


def s_r5_endings():
    """Every inspector on the path taken that did not accept is named in the ending and first in the delivery
    report, wherever it sits; the checker refuses an unread verdict unless the plan marks it advisory, and the page
    then says so in plain words."""
    c = {}
    g = polish_graph()
    c["after_check"] = G.check(g, CATALOGUE)["refusals"]
    run = setup("r5-endings/after", g, {**FAST, "review": {"verdicts": ["revise"]}})
    c["after_final"] = approve_and_run(run)[1]
    c["assert_review_before_a_further_step_ends_without_acceptance"] = (
        c["after_final"].startswith("ended without acceptance: review did not accept (its verdict: revise, its report: ")
        and "inspection-report.md" in c["after_final"])
    report = (run / "delivery.md").read_text() if (run / "delivery.md").is_file() else ""
    c["delivery_head"] = report[:600]
    c["assert_delivery_report_opens_with_what_was_not_accepted"] = (
        "## Not accepted" in report and report.index("## Not accepted") < report.index("## Delivered")
        and "review did not accept" in report)
    # an inspector whose verdict nothing reads: refused, unless the plan marks it advisory
    g = off(SMALL)
    g["edges"] = [e for e in g["edges"] if not (e["from"] == "review" and e["to"] == "write")]
    g["loops"] = []
    node(g, "write")["reads"] = [r for r in node(g, "write")["reads"] if r != "review"]
    rep = G.check(g, CATALOGUE)
    c["unread_refusals"] = rep["refusals"]
    c["assert_unread_verdict_refused"] = not rep["ok"] and any("no condition reads its verdict" in r and "advisory" in r
                                                               for r in rep["refusals"])
    node(g, "review")["advisory"] = True
    rep = G.check(g, CATALOGUE)
    c["advisory_refusals"] = rep["refusals"]
    c["assert_advisory_allowed"] = rep["ok"]
    bad = copy(g); node(bad, "review")["advisory"] = "yes"
    c["assert_advisory_must_be_true"] = not G.check(bad, CATALOGUE)["ok"]
    if rep["ok"]:
        run = setup("r5-endings/advisory", g, {**FAST, "review": {"verdicts": ["revise"]}})
        first = drive(run)
        import html as H
        text = H.unescape(page(run))
        plain = re.sub(r"<[^>]+>", "", text)
        c["page_advisory"] = re.findall(r"[^.]*advisory[^.]*", plain)[:4]
        c["assert_page_says_advisory_in_words"] = ("is advisory: it inspects write, and its verdict is reported to you and "
                                                   "not acted on" in plain)
        decide(run, "approve")
        c["advisory_final"] = drive(run)
        c["assert_advisory_not_accepting_is_named"] = (c["advisory_final"].startswith("ended without acceptance: review did not accept")
                                                       and "an advisory inspection" in c["advisory_final"])
    return record(OUT / "r5-endings", c, ledger=False)


def s_r5_stop_wording():
    """The principal's stop command waits until its stop is settled, or says exactly that it is written down and not yet
    applied, that it will be applied or refused if the run has ended first, and how to see which."""
    c = {}
    run, _ = None, None
    g = off(SMALL); node(g, "research_a").update(deadline_seconds=30, estimate_minutes=0.5)
    run = setup("r5-stop-wording", g, {**FAST, "research_a": {"sleep": 10, "process": True, "ignore_stop": True}})
    drive(run); decide(run, "approve")
    proc = subprocess.Popen(PY + [DRIVER, "go", str(run), "--stand-in"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    wait_for(run, lambda rows: bool(starts(rows, "branch_start")), 20)
    time.sleep(0.5)
    t0 = time.time()
    p = subprocess.run(PY + [DRIVER, "stop", str(run), "now", "--stand-in"], capture_output=True, text=True, timeout=200,
                       env={**os.environ, "PRAXIS_STOP_SETTLE": "2"})
    c["stop_seconds"] = round(time.time() - t0, 1)
    c["stop_said"] = p.stdout.strip().splitlines()[-1] if p.stdout.strip() else p.stderr[-300:]
    c["status_while_held"] = call(run, "status")
    c["assert_says_written_down_not_yet_applied"] = (
        c["stop_said"].startswith("written down, not yet applied") and "it will be applied" in c["stop_said"]
        and "or refused if the run has ended first" in c["stop_said"] and f"px job status {run}" in c["stop_said"])
    c["go_said"] = last_line(subprocess.CompletedProcess([], 0, *proc.communicate(timeout=120)))
    c["status_after"] = call(run, "status")
    c["assert_status_shows_what_became_of_it"] = ("your latest stop was applied" in c["status_after"].lower()
                                                  and "stopped by the principal" in c["status_after"])
    agent_ended(run, "research_a", 30)
    # a stop with nothing holding the run is settled at once and says so
    run2 = setup("r5-stop-wording/idle", off(SMALL), FAST)
    drive(run2); decide(run2, "approve")
    c["idle_stop"] = call(run2, "stop", "now")
    c["assert_idle_stop_settled"] = c["idle_stop"].startswith("stopped by the principal")
    return record(OUT / "r5-stop-wording", c, ledger=False)


def s_r5_empty_loops():
    """Two nodes that each loop to the other, and a node that loops to itself, are
    refused: their loop bodies are empty, so the page and the estimate would understate how often they run."""
    c = {}
    tmpl = {n["id"]: n for n in SMALL["nodes"]}

    def mk(nid, like, reads):
        n = copy(tmpl[like]); n.update(id=nid, reads=reads, inspected_by=None, not_inspected_because="a probe step",
                                       deliverable={"name": f"{nid}.md", "done": "a note"})
        n.pop("choices", None)
        return n

    def graph(nodes, edges, loops, delivers):
        g = copy(SMALL); g.update(nodes=nodes, edges=edges, loops=loops, delivers=delivers, start="s", groups=[])
        g["settings"]["failure_policy"] = {}
        return g
    ping = graph([mk("s", "research_a", ["materials/question.md"]), mk("x", "write", ["s"]), mk("y", "review", ["x"]),
                  mk("done", "write", ["x", "y"])],
                 [{"from": "s", "to": "x"}, {"from": "x", "to": "y", "when": "more_needed"}, {"from": "x", "to": "done"},
                  {"from": "y", "to": "x", "when": "more_needed"}, {"from": "y", "to": "done"}],
                 [{"id": "l1", "from": "x", "to": "y", "max_rounds": 3}, {"id": "l2", "from": "y", "to": "x", "max_rounds": 3}],
                 ["done"])
    selfloop = graph([mk("s", "research_a", ["materials/question.md"]), mk("x", "write", ["s"])],
                     [{"from": "s", "to": "x"}, {"from": "x", "to": "x", "when": "more_needed"}],
                     [{"id": "l1", "from": "x", "to": "x", "max_rounds": 3}], ["x"])
    rep = G.check(ping, CATALOGUE)
    c["ping_pong"] = rep["refusals"]
    c["assert_ping_pong_refused"] = not rep["ok"] and any("passes through nothing the plan runs forward" in r
                                                          for r in rep["refusals"])
    # a node that loops to itself has a body (itself): it must be counted exactly, on the page and in what runs
    selfloop["settings"]["allowance_exception"] = {"provider": "anthropic", "reason": "a probe of loop counting, one provider"}
    rep = G.check(selfloop, CATALOGUE)
    c["self"] = rep["refusals"]
    if rep["ok"]:
        most = G.most_runs(selfloop)
        run = setup("r5-empty-loops/self", selfloop, {"s": {"sleep": 0.02}, "x": {"sleep": 0.02, "more_needed": True}})
        c["self_final"] = approve_and_run(run)[1]
        ran = len(starts(events(run), "node_start", "x"))
        c["self_most_runs_and_ran"] = [most.get("x"), ran]
        c["assert_self_counted_exactly"] = most.get("x") == ran == 3
    else:
        c["assert_self_counted_exactly"] = any("passes through nothing" in r for r in rep["refusals"])
    c["assert_research_small_still_allowed"] = G.check(SMALL, CATALOGUE)["ok"]
    return record(OUT / "r5-empty-loops", c, ledger=False)


def s_r5_links():
    """Deliverables are checked against the work folder as resolved at start; a work folder that is a symbolic
    link, and a deliverable with more than one hard link, are refused by the driver."""
    import driver as D
    c = {}
    base = OUT / "r5-links"
    if base.exists():
        (OUT / "_archive").mkdir(parents=True, exist_ok=True)
        base.rename(OUT / "_archive" / f"r5-links-{time.time_ns()}")
    outside = base / "outside"
    outside.mkdir(parents=True)
    (outside / "secret.md").write_text("a file outside the work folder\n")
    run = object.__new__(D.Run)
    run.shape = D.G.Shape({"nodes": [{"id": "y"}], "edges": []})
    node_ = {"id": "y", "model": "claude-beta-2-0", "account": "personal"}
    ok = {"model": "claude-beta-2-0", "account": "personal", "outcome": "ok", "status": "ok"}
    # a hard link to a file outside
    work = base / "run/work/x/k/attempt-1/work"
    work.mkdir(parents=True)
    os.link(outside / "secret.md", work / "x.md")
    task = {"work": str(work), "work_resolved": str(work.resolve()), "records": str(work.parent / "engine"),
            "output": str(work / "x.md"), "execution": "e", "choices": None}
    got = run.accept(node_, {**ok, "output": task["output"]}, task)
    c["hardlink"] = {k: got.get(k) for k in ("status", "error")}
    c["assert_hard_link_refused"] = got.get("status") == "failed" and "hard link" in str(got.get("error"))
    # a work folder that became a symbolic link to a folder elsewhere after start
    real = base / "elsewhere"
    real.mkdir()
    (real / "x.md").write_text("written outside the run folder\n")
    work2 = base / "run/work/y/k/attempt-1/work"
    work2.mkdir(parents=True)
    resolved = str(work2.resolve())
    work2.rmdir()
    os.symlink(real, work2)
    task2 = {"work": str(work2), "work_resolved": resolved, "records": str(work2.parent / "engine"),
             "output": str(work2 / "x.md"), "execution": "e2", "choices": None}
    got = run.accept(node_, {**ok, "output": task2["output"]}, task2)
    c["symlinked_folder"] = {k: got.get(k) for k in ("status", "error")}
    c["assert_symlinked_work_folder_refused"] = got.get("status") == "failed" and "symbolic link" in str(got.get("error"))
    # a plain file is still accepted
    work3 = base / "run/work/z/k/attempt-1/work"
    work3.mkdir(parents=True)
    (work3 / "x.md").write_text("a note\n")
    task3 = {"work": str(work3), "work_resolved": str(work3.resolve()), "records": str(work3.parent / "engine"),
             "output": str(work3 / "x.md"), "execution": "e3", "choices": None}
    got = run.accept(node_, {**ok, "output": task3["output"]}, task3)
    c["assert_plain_file_accepted"] = got.get("status") == "ok"
    return record(OUT / "r5-links", c, ledger=False)


def s_r5_names():
    """Seat and deliverable names in other scripts (Greek, Cyrillic and Devanagari here) pass the checker and run;
    path separators, wildcards and control characters are still refused."""
    c = {}
    names = {"greek": ("\u0395\u03c1\u03b5\u03c5\u03bd\u03b7\u03c4\u03b7\u03c2", "\u03b1\u03bd\u03b1\u03c6\u03bf\u03c1\u03b1.md"),
             "cyrillic": ("\u0418\u0441\u0441\u043b\u0435\u0434\u043e\u0432\u0430\u0442\u0435\u043b\u044c", "\u043e\u0442\u0447\u0435\u0442.md"),
             "devanagari": ("\u0936\u094b\u0927\u0915", "\u0930\u093f\u092a\u094b\u0930\u094d\u091f.md")}
    for script, (seat, file) in names.items():
        g = off(SMALL)
        node(g, "write")["seat"] = seat
        node(g, "write")["deliverable"]["name"] = file
        rep = G.check(g, CATALOGUE)
        c[f"{script}_refusals"] = rep["refusals"]
        c[f"assert_{script}_names_allowed"] = rep["ok"]
        if rep["ok"]:
            run = setup(f"r5-names/{script}", g, FAST)
            c[f"{script}_final"] = approve_and_run(run)[1]
            out = [p for p in (run / "work/write").rglob(file)]
            c[f"assert_runs_and_writes_the_{script}_file"] = c[f"{script}_final"] == "completed" and bool(out)
    seat, file = names["greek"]
    bad = {"seat_slash": ("seat", seat[:4] + "/" + seat[4:]), "seat_wild": ("seat", seat + "*"),
           "seat_control": ("seat", seat[:4] + "\u202e" + seat[4:]),
           "file_slash": ("deliverable", "a/" + file), "file_wild": ("deliverable", file.replace(".md", "?.md")),
           "file_dots": ("deliverable", "../" + file)}
    c["bad"] = {}
    for k, (field, value) in bad.items():
        g2 = off(SMALL)
        if field == "deliverable":
            node(g2, "write")["deliverable"]["name"] = value
        else:
            node(g2, "write")[field] = value
        c["bad"][k] = [r for r in G.check(g2, CATALOGUE)["refusals"] if "write" in r]
    c["assert_separators_wildcards_controls_refused"] = all(c["bad"].values())
    return record(OUT / "r5-names", c, ledger=False)


def s_r5_open_points():
    """The review's open points: (b) an execution with a stop recorded is treated as stopped, whatever its launcher
    then returns; a result that finished after its deadline while no driver was running says so."""
    c = {}
    g = off(SMALL); node(g, "research_a").update(deadline_seconds=1, estimate_minutes=0.01)
    # a stop recorded, then the driver killed; the agent ignores the stop and finishes ok while no driver runs
    run = setup("r5-open/stop-recorded", g, {**FAST, "research_a": {"sleep": 4, "process": True, "ignore_stop": True}})
    drive(run); decide(run, "approve")
    proc = subprocess.Popen(PY + [DRIVER, "go", str(run), "--stand-in"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    seen = wait_for(run, lambda rows: bool(attempts_of(run, "research_a")) and (
        engine_of(attempts_of(run, "research_a")[-1]) / "stop.json").is_file(), 20)
    proc.kill(); proc.wait()
    c["stop_seen_before_kill"] = seen
    agent_ended(run, "research_a", 30)
    c["after_restart"] = drive(run)
    ends = [(r[3], r[4].get("stop_confirmed")) for r in events(run) if r[1] == "branch_end" and r[2] == "research.research_a"]
    c["research_a_ends"] = ends
    c["assert_stopped_execution_never_ok"] = seen and bool(ends) and ends[-1][0] != "ok"
    # killed before its deadline; it finishes past the deadline while no driver runs: kept, and said so
    run = setup("r5-open/late", g, {**FAST, "research_a": {"sleep": 3, "process": True}})
    drive(run); decide(run, "approve")
    proc = subprocess.Popen(PY + [DRIVER, "go", str(run), "--stand-in"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    wait_for(run, lambda rows: bool(attempts_of(run, "research_a")) and (
        engine_of(attempts_of(run, "research_a")[-1]) / "pid.json").is_file(), 20)
    proc.kill(); proc.wait()
    agent_ended(run, "research_a", 30)
    c["late_final"] = drive(run)
    c["assert_late_result_says_so"] = "past its deadline" in c["late_final"] and "research_a" in c["late_final"]
    return record(OUT / "r5-open", c, ledger=False)


GROUP5 = {"r5_records_apart": s_r5_records_apart, "r5_word_after_end": s_r5_word_after_end, "r5_endings": s_r5_endings,
          "r5_stop_wording": s_r5_stop_wording, "r5_empty_loops": s_r5_empty_loops, "r5_links": s_r5_links,
          "r5_names": s_r5_names, "r5_open_points": s_r5_open_points}


# ==== the r6_ scenarios (the routes' part is in test_routes.py) ======================================================
def answer(run, *words, env=None, timeout=200):
    p = subprocess.run(PY + [DRIVER, "answer", str(run), *words, "--stand-in"], capture_output=True, text=True,
                       timeout=timeout, env={**os.environ, **(env or {})})
    return last_line(p)


def s_r6_answer_stop():
    """`answer RUN v1 stop` after the principal approved, or during a go, does what `driver.py stop RUN` does, with the
    same replies (including "written down, not yet applied"); it is never refused as already answered and never
    "busy" with nothing written. At a waiting checkpoint it is still the principal's answer to that version. The page names the
    stop command where it offers the answers."""
    c = {}
    # (a) approved, nothing running: the same reply as `driver.py stop` gives on a twin run
    twin = {}
    for label in ("answer", "stop"):
        run = setup(f"r6-answer-stop/approved-{label}", off(SMALL), FAST)
        drive(run); answer(run, "v1", "approve")  # recorded as approved now (decision.json waits for the next go)
        twin[label] = answer(run, "v1", "stop", "enough") if label == "answer" else call(run, "stop", "enough")
        twin[f"{label}_status"] = call(run, "status")
    c["approved"] = twin
    c["assert_after_approval_same_as_stop"] = (twin["answer"] == twin["stop"] and twin["answer"].startswith("stopped by the principal")
                                              and twin["answer_status"] == twin["stop_status"])
    c["assert_never_already_answered"] = "already answered" not in twin["answer"]
    page_text = page(run)
    c["assert_page_names_the_stop_command"] = (f"px job stop {run}" in page_text
                                               and page_text.index(f"px job stop {run}") < page_text.index("<div class=\"pic\">"))
    # (b) during a go: the go applies it, and the answer reports what stop reports
    g = off(SMALL)
    run = setup("r6-answer-stop/during-go", g, {**FAST, "research_a": {"sleep": 8, "process": True}})
    drive(run); decide(run, "approve")
    proc = subprocess.Popen(PY + [DRIVER, "go", str(run), "--stand-in"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    wait_for(run, lambda rows: bool(starts(rows, "branch_start")), 20)
    time.sleep(0.5)
    c["during_go"] = answer(run, "v1", "stop", "stop", "it")
    c["during_go_go_said"] = last_line(subprocess.CompletedProcess([], 0, *proc.communicate(timeout=120)))
    c["assert_during_go_stops_the_run"] = (c["during_go"].startswith("stopped by the principal during the run")
                                          and c["during_go_go_said"].startswith("stopped by the principal during the run")
                                          and not c["during_go"].startswith("busy"))
    agent_ended(run, "research_a", 30)
    # (c) a go that holds the run past the settle time: "written down, not yet applied", and status says what became of it
    g = off(SMALL); node(g, "research_a").update(deadline_seconds=30, estimate_minutes=0.5)
    run = setup("r6-answer-stop/held", g, {**FAST, "research_a": {"sleep": 10, "process": True, "ignore_stop": True}})
    drive(run); decide(run, "approve")
    proc = subprocess.Popen(PY + [DRIVER, "go", str(run), "--stand-in"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    wait_for(run, lambda rows: bool(starts(rows, "branch_start")), 20)
    time.sleep(0.5)
    c["held"] = answer(run, "v1", "stop", "now", env={"PRAXIS_STOP_SETTLE": "2"})
    c["held_request_written"] = (run / "stop-request.json").is_file() or any((run / "decisions").glob("*stop*.json"))
    c["assert_held_written_down_not_yet_applied"] = (c["held"].startswith("written down, not yet applied")
                                                     and f"px job status {run}" in c["held"] and c["held_request_written"])
    c["held_go_said"] = last_line(subprocess.CompletedProcess([], 0, *proc.communicate(timeout=120)))
    c["held_status_after"] = call(run, "status")
    c["assert_held_then_applied"] = "your latest stop was applied" in c["held_status_after"].lower()
    agent_ended(run, "research_a", 30)
    # (d) at a waiting checkpoint it is the principal's answer to that version, as before; another version is refused
    run = setup("r6-answer-stop/waiting", off(SMALL), FAST)
    drive(run)
    c["waiting_wrong_version"] = answer(run, "v2", "stop")
    c["waiting"] = answer(run, "v1", "stop")
    c["assert_waiting_answer_as_before"] = (c["waiting_wrong_version"].startswith("refused")
                                            and c["waiting"] == "stopped by the principal at the checkpoint")
    return record(OUT / "r6-answer-stop", c, ledger=False)


def r6_graph(nodes, edges, start, delivers, groups=(), loops=()):
    g = off(SMALL)
    g.update(nodes=nodes, edges=edges, start=start, delivers=delivers, groups=list(groups), loops=list(loops))
    g["settings"]["failure_policy"] = {x["id"]: "continue" for x in groups}
    return g


def r6_node(nid, like, reads, **kw):
    n = copy(node(SMALL, like))
    n.update(id=nid, purpose=f"Step {nid}", reads=reads, deliverable={"name": f"{nid}.md", "done": "a note"},
             inspected_by=None, not_inspected_because="a test step, nothing to check")
    n.pop("advisory", None)
    n.update(kw)
    if n.get("inspected_by"):
        n.pop("not_inspected_because", None)
    return n


def s_r6_endings():
    """Every non-accepting verdict on the path taken is in the ending and in delivery.md, first: one given
    before an empty for-each that ends the run, and one from a node the plan does not declare an
    inspection. The checker refuses a plan that reads the verdict of a node that is not declared an inspection,
    and states the fix."""
    c = {}
    # chk rejects lister's list (read, both ways on), then the for-each finds nothing and the plan says deliver
    g5 = r6_graph([r6_node("lister", "research_a", ["materials/question.md"], inspected_by="chk"),
                   r6_node("chk", "review", ["lister"]), r6_node("draft", "write", ["lister"]),
                   r6_node("summary", "write", ["each", "chk"])],
                  [{"from": "lister", "to": "chk"}, {"from": "chk", "to": "each", "when": "accepted"},
                   {"from": "chk", "to": "each"}, {"from": "each", "to": "summary"}], "lister", ["lister", "summary"],
                  groups=[{"id": "each", "purpose": "one draft per item", "branch": ["draft"],
                           "for_each": {"from": "lister", "item": "paper", "max_items": 5, "if_none": "deliver"}}])
    c["e5_check"] = G.check(g5, CATALOGUE)["refusals"]
    run = setup("r6-endings/reject-then-nothing", g5, {"lister": {"items": []}, "chk": {"verdicts": ["reject"]}})
    c["e5_final"] = approve_and_run(run)[1]
    report = (run / "delivery.md").read_text() if (run / "delivery.md").is_file() else ""
    c["e5_delivery_head"] = report[:500]
    c["assert_e5_rejection_first_in_the_ending"] = (
        c["e5_final"].startswith("ended without acceptance: chk did not accept (its verdict: reject")
        and "then nothing to do: lister listed no papers" in c["e5_final"])
    c["assert_e5_delivery_report_opens_with_it"] = ("## Not accepted" in report and "chk did not accept" in report
                                                   and report.index("## Not accepted") < report.index("## Delivered"))
    # verify is no inspection, and nothing reads its verdict; it says reject
    g7 = r6_graph([r6_node("write", "write", ["materials/question.md"]), r6_node("verify", "review", ["write"])],
                  [{"from": "write", "to": "verify"}], "write", ["write", "verify"])
    c["e7_check"] = G.check(g7, CATALOGUE)["refusals"]
    run = setup("r6-endings/undeclared-judge", g7, {"verify": {"verdicts": ["reject"]}})
    c["e7_final"] = approve_and_run(run)[1]
    report = (run / "delivery.md").read_text() if (run / "delivery.md").is_file() else ""
    # only an inspection's verdict decides acceptance. verify is no inspection, so its reject is kept
    # and said under its own heading after the true ending, never as "ended without acceptance".
    c["assert_e7_named_in_the_ending"] = (c["e7_final"].startswith("completed; said by a piece that is not an "
                                                                   "inspection")
                                          and "verify wrote the verdict reject" in c["e7_final"])
    c["assert_e7_first_in_delivery_report"] = ("## Said by a piece that is not an inspection" in report
                                               and "## Not accepted" not in report
                                               and report.index("## Delivered") < report.index("## Said by a piece"))
    # the checker: a condition reads the verdict of a node nobody names in inspected_by
    g8 = r6_graph([r6_node("write", "write", ["materials/question.md"]), r6_node("verify", "review", ["write"]),
                   r6_node("final", "research_a", ["write"])],
                  [{"from": "write", "to": "verify"}, {"from": "verify", "to": "final", "when": "accepted"}],
                  "write", ["write", "verify", "final"])
    rep = G.check(g8, CATALOGUE)
    c["undeclared_refusals"] = rep["refusals"]
    c["assert_undeclared_verdict_refused_with_the_fix"] = (not rep["ok"] and any(
        "verify" in r and "not declared an inspection" in r and "inspected_by" in r for r in rep["refusals"]))
    node(g8, "write")["inspected_by"] = "verify"; node(g8, "write").pop("not_inspected_because", None)
    c["declared_refusals"] = G.check(g8, CATALOGUE)["refusals"]
    c["assert_declared_passes"] = not c["declared_refusals"]
    return record(OUT / "r6-endings", c, ledger=False)


def s_r6_page():
    """Where a loop sits inside a for-each branch, the page says what the driver does (only that branch
    ends at its limit; the run goes on), in the driver's own words (G.loop_limit), and the driver's ending says the
    same; the allowance note appears once per page; the refusal of an unread panel names what it inspects."""
    import html as H
    c = {}
    g = workshop_graph(if_none="deliver")
    a = node(g, "assess"); a.pop("choices"); a.pop("not_inspected_because", None); a["inspected_by"] = "check_one"
    g["nodes"] = [n for n in g["nodes"] if n["id"] != "second_read"] + [
        {**copy(node(WORKSHOP, "second_read")), "id": "check_one", "purpose": "Check one assessment", "reads": ["assess"],
         "deliverable": {"name": "check-one.md", "done": "a verdict"}}]
    node(g, "check_one").pop("not_inspected_because")
    g["groups"][0]["branch"] = ["assess", "check_one"]
    g["edges"] = [e for e in g["edges"] if e["from"] != "assess"] + [
        {"from": "assess", "to": "check_one"}, {"from": "check_one", "to": "assess", "when": "not_accepted"}]
    g["loops"].append({"id": "per_item_loop", "from": "check_one", "to": "assess", "max_rounds": 2})
    c["lane_check"] = G.check(g, CATALOGUE)["refusals"]
    run = setup("r6-page/loop-in-branch", g, {**WORKSHOP_BASE, "intake": {"items": ["sub-01", "sub-02"]},
                                              "check_one": {"verdicts": ["revise"]}})
    first = drive(run)
    text = re.sub(r"<[^>]+>", "", H.unescape(page(run)))
    words = getattr(G, "loop_limit", lambda *a: "")(g, next(l for l in g["loops"] if l["id"] == "per_item_loop"))
    c["driver_words"] = words
    at = text.find("per_item_loop: ")
    c["page_line"] = text[at:at + 500] if at >= 0 else ""
    c["assert_page_says_only_that_branch_ends"] = (bool(words) and "only that submission's branch" in words
                                                   and "the run does not end" in words and words in c["page_line"]
                                                   and "the run ends there" not in c["page_line"])
    decide(run, "approve")
    c["final"] = drive(run)
    c["assert_driver_says_the_same_words"] = bool(words) and words in c["final"] and "synthesize" in json.dumps(
        [r[2] for r in starts(events(run), "node_start")])
    # the allowance note: once per page, naming every same-provider pair
    al = copy(ALLOWANCE)
    extra = copy(node(al, "review")); extra.update(id="review_two", purpose="A second check of the briefing")
    al["nodes"].append(extra)
    for n in al["nodes"]:
        if n["id"] == "research_a":
            n["inspected_by"] = "review_two"; n.pop("not_inspected_because", None)
    al["edges"].append({"from": "review", "to": "review_two"})
    al["edges"].append({"from": "review_two", "to": "write", "when": "not_accepted"})
    rep = G.check(al, CATALOGUE)
    c["allowance_refusals"], c["allowance_notes"] = rep["refusals"], rep["notes"]
    c["assert_allowance_note_once"] = sum(n.startswith("Allowance exception") for n in rep["notes"]) == 1 and \
        "review inspects write" in json.dumps(rep["notes"])
    # the refusal of a panel whose acceptance nothing reads, when the inspected node names one member: it names it
    p = workshop_graph(if_none="deliver")
    p["edges"] = [e for e in p["edges"] if not (e["from"] == "panel" and e.get("when"))]
    p["loops"] = [l for l in p["loops"] if l["from"] != "panel"]
    node(p, "check")["inspected_by"] = "panel_a"; node(p, "check").pop("not_inspected_because", None)
    rep = G.check(p, CATALOGUE)
    c["panel_refusals"] = rep["refusals"]
    c["assert_refusal_names_the_node"] = any("the review panel panel inspects check" in r for r in rep["refusals"]) and \
        not any("inspects ," in r for r in rep["refusals"])
    return record(OUT / "r6-page", c, ledger=False)


def s_r6_long_path():
    """The record of what the driver started keeps the whole command, however long the folder holding the
    engine is (a copy cut at 200 characters fails the check of what was started). The
    environment is left out of it. The engine is copied, unchanged, into a folder with a long name and run there."""
    c = {}
    long_core = OUT / "r6-long-path" / ("an-engine-copy-in-a-folder-whose-name-is-long-enough-to-push-the-command-"
                                        "past-two-hundred-characters")
    if long_core.parent.exists():
        (OUT / "_archive").mkdir(parents=True, exist_ok=True)
        long_core.parent.rename(OUT / "_archive" / f"r6-long-path-{time.time_ns()}")
    long_core.mkdir(parents=True)
    for f in ("graph.py", "driver.py", "launch.py", "picture.py", "routes.py", "home.py", "ledger.py", "notice.py"):
        shutil.copy2(CORE / f, long_core / f)
    (long_core.parent / "tools").mkdir()  # home.py finds praxis_home.py in ../tools, as core/engine finds core/tools
    shutil.copy2(CORE.parent / "tools/praxis_home.py", long_core.parent / "tools/praxis_home.py")
    driver = str(long_core / "driver.py")
    run = setup("r6-long-path/run", off(SMALL), {**FAST, "research_a": {"sleep": 0.02},
                                                  "write": {"process": True, "sleep": 0.5}, "review": {"verdicts": ["accept"]}})
    go = lambda: last_line(subprocess.run(PY + [driver, "go", str(run), "--stand-in"], capture_output=True, text=True, timeout=180))
    go(); decide(run, "approve")
    c["restart"] = go()  # write runs as a detached stand-in process: the go starts it with launch.py
    rows = audit_rows(run)
    c["launch_events"] = [e[1][:400] for a in rows for e in a["watched_events"] if "launch.py" in e[1]]
    c["longest_event"] = max((len(e[1]) for a in rows for e in a["watched_events"]), default=0)
    c["assert_completed"] = c["restart"] == "completed"
    c["assert_audit_clean"] = audit_clean(run)[0]
    c["assert_command_kept_whole"] = c["longest_event"] > 200 and bool(c["launch_events"])
    c["assert_no_environment_written"] = all("'PATH'" not in e[1] and "HOME" not in e[1]
                                             for a in rows for e in a["watched_events"])
    return record(OUT / "r6-long-path", c, ledger=False)


GROUP6 = {"r6_answer_stop": s_r6_answer_stop, "r6_endings": s_r6_endings, "r6_page": s_r6_page,
          "r6_long_path": s_r6_long_path}

# ==== the r7_ scenarios ==============================================================================================
def task_received(run, nid):
    found = sorted(run.glob(f"work/{nid}/*/attempt-*/engine/task-received.json"))
    return json.loads(found[-1].read_text()) if found else {}


def s_r7_verdict():
    """Only an inspection's verdict decides acceptance. A piece that is not an inspection is told not to give a
    verdict (task "inspection": false; an inspection's is true); one that gives one anyway (for example "revise") has it
    kept in the record and shown under its own heading after the true ending,
    which is "completed" when the inspection accepted. A declared inspection that does not accept still ends "ended
    without acceptance"."""
    c = {}
    g = r6_graph([r6_node("facts", "research_a", ["materials/question.md"]),
                  r6_node("draft", "write", ["facts"], inspected_by="inspect"),
                  r6_node("inspect", "review", ["draft", "facts"])],
                 [{"from": "facts", "to": "draft"}, {"from": "draft", "to": "inspect"},
                  {"from": "inspect", "to": "draft", "when": "not_accepted"}], "facts", ["draft", "inspect", "facts"],
                 loops=[{"id": "again", "from": "inspect", "to": "draft", "max_rounds": 2}])
    c["check"] = G.check(g, CATALOGUE)["refusals"]
    run = setup("r7-verdict/fact-check-says-revise", g, {"facts": {"verdicts": ["revise"]}, "inspect": {"verdicts": ["revise", "accept"]}})
    c["final"] = approve_and_run(run)[1]
    report = (run / "delivery.md").read_text() if (run / "delivery.md").is_file() else ""
    c["delivery"] = report[:900]
    c["told"] = {n: task_received(run, n).get("inspection") for n in ("facts", "draft", "inspect")}
    saved = json.loads((run / "state.json").read_text())["state"]["results"]
    c["assert_ending_is_the_inspections"] = c["final"].startswith("completed; said by a piece that is not an inspection")
    c["assert_its_verdict_is_said_after_the_ending"] = "facts wrote the verdict revise" in c["final"]
    c["assert_not_an_ending_without_acceptance"] = "without acceptance" not in c["final"] and "## Not accepted" not in report
    c["assert_delivery_heading_after_delivered"] = ("## Said by a piece that is not an inspection" in report and
                                                    report.index("## Delivered") < report.index("## Said by a piece"))
    c["assert_verdict_kept_in_the_record"] = saved.get("facts", {}).get("verdict") == "revise"
    c["assert_only_the_inspection_is_asked"] = c["told"] == {"facts": False, "draft": False, "inspect": True}
    # a declared inspection that does not accept: unchanged
    run = setup("r7-verdict/inspection-rejects", g, {"inspect": {"verdicts": ["reject", "reject"]}})
    c["final_reject"] = approve_and_run(run)[1]
    c["assert_inspection_still_decides"] = c["final_reject"].startswith("ended without acceptance: inspect did not accept")
    return record(OUT / "r7-verdict", c, ledger=False)


def s_r7_page():
    """Each piece's own time limit is on the page; a plan that delivers many files keeps a readable picture
    (no oval with one arrow per delivery; labels wrapped); the top line says who planned and who revised, from
    planner.revised, and the checker refuses words in planned_at."""
    import html as H
    import re
    c = {}
    g = r6_graph([r6_node(f"piece_{i}", "research_a", ["materials/question.md"], deadline_seconds=600 * (i + 1),
                          estimate_minutes=5, purpose=f"Write the long section number {i} of a report that has many sections and long names")
                  for i in range(8)],
                 [], "all", [f"piece_{i}" for i in range(8)],
                 groups=[{"id": "all", "purpose": "every section at once", "branches": [f"piece_{i}" for i in range(8)]}])
    g["planner"] = {**g["planner"], "planned_at": "2030-01-15T09:05:00+00:00",
                    "revised": [{"seat": g["planner"]["seat"], "model": g["planner"]["model"],
                                 "revised_at": "2030-01-15T14:20:00+00:00", "why": "after you sent version 1 back"}]}
    g["settings"]["allowance_exception"] = {"provider": "anthropic", "reason": "a page test: one provider on purpose"}
    c["check"] = G.check(g, CATALOGUE)["refusals"]
    run = setup("r7-page/many-deliveries", g, {})
    drive(run)
    text = (run / "checkpoints/v1/checkpoint.html").read_text()
    svg = (run / "checkpoints/v1/graph.svg").read_text()
    width = float(re.search(r'viewBox="[\d.\-]+ [\d.\-]+ ([\d.]+)', svg).group(1))
    c["width"] = width
    c["limits"] = re.findall(r"data-limit='(\d+)'>([^<]+)<", text)
    c["top"] = H.unescape(re.search(r'<p id="planned"><b>(.*?)</b>', text, re.S).group(1))
    c["assert_each_piece_has_its_own_limit"] = [x[0] for x in c["limits"]] == [str(600 * (i + 1)) for i in range(8)] \
        and c["limits"][0][1].startswith("10 minutes") and c["limits"][-1][1].startswith("1 hour 20 minutes")
    c["assert_picture_not_wide"] = width <= 1600 and "delivered_to" not in (run / "checkpoints/v1/graph.d2").read_text()
    c["assert_deliveries_listed"] = all(f"piece_{i}.md, from piece_{i}" in text for i in range(8))
    c["assert_top_line_says_planned_and_revised"] = ("finished on 15 January 2030 at 09:05 UTC" in c["top"] and
                                                    "Revised by" in c["top"] and "at 14:20 UTC: after you sent" in c["top"])
    bad = copy(g)
    bad["planner"]["planned_at"] = "14:20 UTC on 15 January 2030, as a revision after you sent version 1 back"
    c["words_in_planned_at"] = G.check(bad, CATALOGUE)["refusals"]
    c["assert_words_in_planned_at_refused"] = any("planned_at must be an ISO time" in x and "planner.revised" in x
                                                  for x in c["words_in_planned_at"])
    return record(OUT / "r7-page", c, ledger=False)


GROUP7 = {"r7_verdict": s_r7_verdict, "r7_page": s_r7_page}

if __name__ == "__main__":
    tests = {**GROUP1, **GROUP2, **GROUP3, **GROUP4, **GROUP5, **GROUP6, **GROUP7}
    started_at, results = time.time(), {}
    for name, fn in tests.items():
        if ONLY and name not in ONLY:
            continue
        t = time.time()
        try:
            results[name] = bool(fn())
        except BaseException as exc:  # noqa: BLE001 - a scenario that crashes has failed; the suite goes on
            if isinstance(exc, KeyboardInterrupt):
                raise
            results[name] = False
            print(f"{name}: ok=False crashed: {str(exc)[-400:]!r}", flush=True)
        print(f"   ({name}: {time.time() - t:.0f} s)", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"summary{'-' + CORE.name if CORE != ROOT else ''}.json").write_text(json.dumps(results, indent=1))
    print(f"{sum(results.values())}/{len(results)} scenarios passed in {time.time() - started_at:.0f} s"
          + (f" (core: {CORE.name})" if CORE != ROOT else ""))
    sys.exit(0 if all(results.values()) else 1)
