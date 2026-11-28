"""`px job` end to end, through the adapter, against a made-up home (testhome.py) and the fake programs (fakes/bin first
on PATH). It costs nothing and starts no real agent.

    PYTHON -I -B core/engine/tests/test_job_cli.py [NAME ...]     (the engine's interpreter)

What it shows: the adapter hands `px job` to job.py, which hands itself to the interpreter the home's engine.json names;
the earlier verbs say what replaced them; a hand-written plan goes submit -> show -> answer -> go -> status ->
completed, with two Alpha pieces in parallel through Hermes and an inspection on Beta in an Orca terminal; a second job
is stopped while it runs; the driver is killed and `go` picks the job up again; the planning seat (`px job plan`) is
started in an Orca terminal and its plan lands at the checkpoint; the guide and the contract name only verbs and routes
that exist. Outputs go under PRAXIS_ENGINE_TEST_OUT (default <TMPDIR>/praxis-engine-tests), never in the tree.
"""
import json, os, re, shutil, signal, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # core/engine
TREE = ROOT.parent.parent
FAKES = ROOT / "tests/fakes"
sys.path.insert(0, str(ROOT / "tests"))
import testhome  # noqa: E402

OUT = testhome.out_root() / "job-cli"
for old in (OUT, testhome.out_root() / "job-cli-home"):  # an earlier run's folders are moved aside, never deleted
    if old.exists() and __name__ == "__main__":
        (old.parent / "_archive").mkdir(parents=True, exist_ok=True)
        old.rename(old.parent / "_archive" / f"{old.name}-{time.time_ns()}")
HOME = testhome.make(testhome.out_root() / "job-cli-home")  # before any engine module is imported: they read the home
sys.path.insert(0, str(ROOT))
import home  # noqa: E402
import launch  # noqa: E402

ARGS = sys.argv[1:]
ONLY = set(ARGS)
ADAPTER = TREE / "adapters/praxis_cli.py"
SYSTEM_PY = shutil.which("python3") or sys.executable  # px runs with whatever python3 is, as its launcher starts it
                                                       # (-I -B); job.py hands itself on


def env() -> dict:
    return {**os.environ, "PATH": f"{FAKES / 'bin'}:{os.environ['PATH']}", "FAKE_DIR": str(OUT / "fake"),
            "CODEX_HOME": str(OUT / "fake/codex-home"), "PRAXIS_HOME": str(HOME)}


def px(*args, timeout=300) -> tuple:
    p = subprocess.run([SYSTEM_PY, "-I", "-B", str(ADAPTER), "job", *map(str, args)], capture_output=True, text=True,
                       timeout=timeout, env=env())
    return p.returncode, (p.stdout + p.stderr).strip()


def behave(b: dict) -> None:
    (OUT / "fake/behaviour.json").write_text(json.dumps(b, indent=1))


def wait_for(pred, seconds=60) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if pred():
            return True
        time.sleep(0.3)
    return pred()


def node(nid, route, purpose, **kw) -> dict:
    model, account, seat = {"hermes-opus": ("claude-alpha-1-0", "work", "researcher"),
                            "claude-fable": ("claude-beta-2-0", "personal", "inspector")}[route]
    return {"id": nid, "purpose": purpose, "seat": seat, "model": model, "route": route, "account": account,
            "skills": ["briefing"], "tools": ["files.read"], "reads": ["materials/question.md"],
            "deliverable": {"name": f"{nid}.md", "done": "a short note"}, "inspected_by": None,
            "not_inspected_because": "the inspection reads both notes together", "estimate_minutes": 1,
            "deadline_seconds": 120, **kw}


def plan(job: str, inspection_route: str = "claude-fable") -> dict:
    """Two Alpha notes in parallel through Hermes, then one inspection of both."""
    a = node("note_a", "hermes-opus", "Write a short note on the question")
    b = node("note_b", "hermes-opus", "Write a short note on the question, independently")
    for n in (a, b):
        n.update(inspected_by="inspect", not_inspected_because=None)
        n.pop("not_inspected_because")
    i = node("inspect", inspection_route, "Inspect both notes against the question", reads=["notes"])
    i.pop("not_inspected_because")
    i["not_inspected_because"] = "it is the inspection"
    i["deliverable"] = {"name": "inspection.md", "done": "a verdict on both notes, with reasons"}
    i["advisory"] = True  # its verdict is reported, not acted on: no loop, so a test (or a proof) cannot run longer
    if inspection_route == "hermes-opus":
        i["seat"] = "inspector"
    return {"job": job, "objective": "A made-up job: two short notes on a made-up question, and an inspection",
            "doorway": "coordinator",
            "planner": {"seat": "planner", "model": "claude-beta-2-0"},
            "plan_review": {"status": "not_available", "note": "a test plan; the principal is its reviewer"},
            "settings": {"ledger": "off", "deadline_seconds": 120, "failure_policy": {"notes": "stop"},
                         "allowance_exception": {"provider": "anthropic",
                                                 "reason": "this test uses one provider only, on purpose"}},
            "materials": {"materials/question.md": str(OUT / "question.md")},
            "start": "notes", "nodes": [a, b, i],
            "groups": [{"id": "notes", "purpose": "Two notes at the same time", "branches": ["note_a", "note_b"]}],
            "edges": [{"from": "notes", "to": "inspect"}], "loops": [], "delivers": ["note_a", "note_b", "inspect"],
            "unmet": []}


def write_plan(name: str, g: dict) -> Path:
    f = OUT / f"{name}.json"
    f.write_text(json.dumps(g, indent=1))
    return f


# ---- scenarios -----------------------------------------------------------------------------------------------
def s_verbs():
    c = {}
    rc, said = px("--help")
    c["assert_help_names_the_verbs"] = rc == 0 and all(f"px job {v}" in said for v in
                                                       ("plan", "show", "answer", "go", "stop", "status", "submit"))
    for v in ("start", "hold", "release"):
        rc, said = px(v, "x")
        c[f"assert_{v}_says_what_replaced_it"] = rc == 2 and "is replaced" in said
    rc, said = px("status")
    c["assert_status_without_jobs"] = rc == 0 and ("no jobs" in said or ":" in said)
    # the adapter ran job.py with python3; job.py handed itself to the interpreter the home names
    probe = subprocess.run([SYSTEM_PY, "-I", "-c", "import burr"], capture_output=True)
    c["system_python_has_burr"] = probe.returncode == 0
    c["assert_handed_to_the_home_interpreter"] = home.python() == sys.executable
    return c


def s_submit_answer_go():
    c = {}
    behave({"note_a": {"sleep": 1}, "note_b": {"sleep": 1}, "inspect": {"verdict": "accept"}})
    f = write_plan("job-a", plan("job-a"))
    rc, said = px("check", f)
    c["check"] = said
    c["assert_check_clean"] = rc == 0
    rc, said = px("submit", f, "--id", "job-a")
    c["submit"] = said
    c["assert_submitted_at_checkpoint"] = rc == 0 and "No agent was started" in said and "px job answer job-a v1 approve" in said
    rc, said = px("show", "job-a")
    c["assert_show_gives_the_page"] = said.endswith("checkpoint.html") and Path(said).is_file()
    page = Path(said).read_text() if Path(said).is_file() else ""
    c["assert_page_answers_by_px"] = "px job answer job-a v1 approve" in page and "px job stop job-a" in page
    c["assert_page_shows_time_limits"] = "2 min" in page or "120 s" in page or "time limit" in page.lower()
    rc, c["approve"] = px("answer", "job-a", "v1", "approve")
    c["assert_approved"] = rc == 0 and "approved" in c["approve"]
    rc, c["go"] = px("go", "job-a", "--wait")
    c["assert_completed"] = c["go"].startswith("completed")
    rc, c["status"] = px("status", "job-a")
    att = list((home.jobs() / "job-a/work/inspect").glob("*/attempt-1/engine/launch.json"))
    launched = json.loads(att[0].read_text()) if att else {}
    c["inspect_terminal"] = (launched.get("orca") or {}).get("terminal")
    c["assert_beta_inspection_in_orca"] = bool(c["inspect_terminal"])
    c["assert_delivery_written"] = (home.jobs() / "job-a/delivery.md").is_file()
    return c


def s_stop():
    c = {}
    behave({"note_a": {"sleep": 30}, "note_b": {"sleep": 30}, "inspect": {"verdict": "accept"}})
    f = write_plan("job-b", plan("job-b", inspection_route="hermes-opus"))
    rc, said = px("submit", f, "--id", "job-b")
    c["assert_submitted"] = rc == 0
    px("answer", "job-b", "v1", "approve")
    rc, c["go"] = px("go", "job-b")
    c["assert_go_in_background"] = rc == 0 and "goes on in the background" in c["go"]
    c["assert_pieces_started"] = wait_for(lambda: len(list((home.jobs() / "job-b/work").glob("note_*/*/attempt-1/engine/pid.json"))) == 2, 60)
    t0 = time.time()
    rc, c["stop"] = px("stop", "job-b")
    c["stop_seconds"] = round(time.time() - t0, 1)
    c["assert_stopped_by_the_principal"] = "stopped by the principal" in c["stop"]
    rc, c["status"] = px("status", "job-b")
    c["assert_status_says_stopped"] = "stopped by the principal" in c["status"]
    c["assert_inspection_never_started"] = not (home.jobs() / "job-b/work/inspect").exists()
    rc, c["go_again"] = px("go", "job-b", "--wait")
    c["assert_go_after_stop_changes_nothing"] = c["go_again"].startswith("stopped by the principal")
    return c


def s_restart():
    c = {}
    behave({"note_a": {"sleep": 12}, "note_b": {"sleep": 12}, "inspect": {"verdict": "accept"}})
    f = write_plan("job-c", plan("job-c"))
    px("submit", f, "--id", "job-c")
    px("answer", "job-c", "v1", "approve")
    rc, c["go"] = px("go", "job-c")
    pid = int((home.jobs() / "job-c/go-1.pid").read_text())
    c["assert_pieces_started"] = wait_for(lambda: len(list((home.jobs() / "job-c/work").glob("note_*/*/attempt-1/engine/pid.json"))) == 2, 60)
    os.kill(pid, signal.SIGKILL)  # the driver dies (a crash, a restart of the machine); its agents go on
    time.sleep(1)
    rc, c["status_after_kill"] = px("status", "job-c")
    rc, c["go_again"] = px("go", "job-c", "--wait")
    c["assert_completed_after_restart"] = c["go_again"].startswith("completed")
    attempts = sorted(p.name for p in (home.jobs() / "job-c/work").glob("note_*/*/attempt-*"))
    c["attempts"] = attempts
    c["assert_no_piece_started_twice"] = attempts == ["attempt-1", "attempt-1"]
    return c


def s_plan_seat():
    c = {}
    g = plan("job-d")
    g["planner"] = {"seat": "planner", "model": "claude-beta-2-0"}
    planned = write_plan("planned-by-the-seat", g)
    behave({"planning": {"sleep": 1, "output_from": str(planned)}})
    request = OUT / "request.md"
    request.write_text("Two short notes on the made-up question, and an inspection.\n")
    rc, c["plan"] = px("plan", request, "--id", "job-d")
    c["assert_seat_in_orca"] = rc == 0 and "in Orca terminal" in c["plan"]
    c["assert_finished"] = wait_for(lambda: (home.jobs() / "job-d/planning/attempt-1/ended.json").is_file(), 90)
    ended = json.loads((home.jobs() / "job-d/planning/attempt-1/ended.json").read_text()) if c["assert_finished"] else {}
    c["ended"] = ended
    c["assert_plan_at_checkpoint"] = ended.get("status") == "submitted" and \
        (home.jobs() / "job-d/checkpoints/v1/checkpoint.html").is_file()
    rc, c["status"] = px("status", "job-d")
    c["assert_status_waits"] = "waiting" in c["status"] and "checkpoint v1" in c["status"]
    return c


def s_docs():
    """The guide, the contract and the tool interface name only verbs and routes that exist."""
    c = {}
    import job
    verbs = {"plan", "check", "dry-run", "show", "submit", "replan", "answer", "go", "stop", "status", "retry",
             "catalogue", "resume", "unresolved", *job.REPLACED}  # unresolved
    for f in ("WORKFLOWS.md", "core/contracts/engine.md", "core/tools/job/TOOL.md"):
        text = (TREE / f).read_text()
        used = set(re.findall(r"(?:^|`)px job ([a-z-]+)", text, re.M))  # commands: in code, or at the start of a line
        c[f] = sorted(used)
        c[f"assert_{f}_verbs_exist"] = used <= verbs and used
    text = (TREE / "core/contracts/engine.md").read_text()
    c["assert_contract_names_each_route"] = all(f"`{r}`" in text for r in launch.ROUTES)
    return c


SCENARIOS = [s_verbs, s_submit_answer_go, s_stop, s_restart, s_plan_seat, s_docs]

if __name__ == "__main__":
    (OUT / "fake/codex-home").mkdir(parents=True)
    (OUT / "question.md").write_text("Does a four-day week change how often teams meet? (a made-up question)\n")
    t0, passed, ran = time.time(), 0, 0
    for s in SCENARIOS:
        name = s.__name__[2:]
        if ONLY and name not in ONLY:
            continue
        ran += 1
        try:
            c = s()
        except Exception as exc:  # noqa: BLE001
            print(f"{name}: ERROR {exc!r}")
            continue
        failed = [k for k, v in c.items() if k.startswith("assert_") and not v]
        (OUT / f"{name}.json").write_text(json.dumps(c, indent=1, default=str))
        print(f"{name}: ok={not failed}" + (f" failed={failed}" if failed else ""))
        passed += not failed
    print(f"{passed}/{ran} passed in {time.time() - t0:.0f} s")
    sys.exit(0 if passed == ran else 1)
