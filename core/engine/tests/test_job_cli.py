"""`px job` end to end, through the adapter, against a made-up home (testhome.py) and the fake programs (fakes/bin first
on PATH). It costs nothing and starts no real agent.

    PYTHON -I -B core/engine/tests/test_job_cli.py [NAME ...]     (the engine's interpreter)

What it shows: the adapter hands `px job` to job.py, which hands itself to the interpreter the home's engine.json names;
the earlier verbs say what replaced them; a hand-written plan goes submit -> show -> answer -> go -> status ->
completed, with two Alpha pieces in parallel through Hermes and an inspection on Beta in an Orca terminal; a second job
is stopped while it runs; the driver is killed and `go` picks the job up again; the planning seat (`px job plan`) is
started in an Orca terminal and its plan lands at the checkpoint; from an installation, the planning seat and its re-plan
get workflow-plan bound inside that installation and recorded, while ordinary pieces, other held skills, a damaged or
faulted source, a moved `current` and a private overlay get nothing (the s_installed_* scenarios), and every call
the binding makes, faulted alone, refuses with no launch (s_installed_read_occurrence_sweep); the guide and the
contract name only verbs and routes that exist. Outputs go under PRAXIS_ENGINE_TEST_OUT (default <TMPDIR>/praxis-engine-tests), never in the tree.
"""
import hashlib, json, os, re, shutil, signal, subprocess, sys, time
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


# ---- the planning seat from an installation ---------------------------------------------------------------------
# A made-up installation of this tree, laid out as px install lays one out (code/, homeproc/ with the planner's settings,
# a composed skill under skills/, MANIFEST.json with the sha256 of every file), and `current` pointing at it. The
# planning seat runs on the claude-fable route against the fake programs; nothing real is reachable.
INST = OUT / "install"
SEAT_SKILL = "workflow-plan"
SOURCE = f"code/core/skills/{SEAT_SKILL}"
SETTINGS = f"homeproc/skills/{SEAT_SKILL}/data/settings.json"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def manifest(inst: Path) -> None:
    files = {p.relative_to(inst).as_posix(): sha(p.read_bytes()) for p in sorted(inst.rglob("*"))
             if p.is_file() and not p.is_symlink() and p.name != "MANIFEST.json"}
    (inst / "MANIFEST.json").write_text(json.dumps({"schema": 2, "id": inst.name, "core_commit": "c" * 40,
                                                    "home_commit": "h" * 40, "files": files}, indent=1, sort_keys=True))


def installed(name: str, seat: str = "planner") -> Path:
    inst = INST / "installs" / name
    if inst.is_dir():
        return inst.resolve()
    shutil.copytree(TREE, inst / "code", ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"))
    settings = json.loads((HOME / "skills/workflow-plan/data/settings.json").read_text())
    settings["planning_seat"]["role"] = seat
    (inst / SETTINGS).parent.mkdir(parents=True)
    (inst / SETTINGS).write_text(json.dumps(settings, indent=1))
    (inst / "skills/briefing").mkdir(parents=True)
    (inst / "skills/briefing/SKILL.md").write_text(f"---\nname: briefing\ndescription: Use when testing.\n---\n"
                                                   f"Installed skill `briefing`, installation `{name}`.\n")
    manifest(inst)
    return inst.resolve()


def point_current(name: str) -> None:
    link = INST / ".current-new"
    link.symlink_to(f"installs/{name}")
    os.replace(link, INST / "current")


def ipx(*args, timeout=300) -> tuple:
    """px job through the installed launcher's way in: <root>/current/code/adapters/praxis_cli.py."""
    p = subprocess.run([SYSTEM_PY, "-I", "-B", str(INST / "current/code/adapters/praxis_cli.py"), "job", *map(str, args)],
                       capture_output=True, text=True, timeout=timeout, env=env())
    return p.returncode, (p.stdout + p.stderr).strip()


def runs() -> list:
    f = OUT / "fake/runs.jsonl"
    return [json.loads(x) for x in f.read_text().splitlines()] if f.is_file() else []


def no_real_programs(c: dict) -> None:
    """Before anything starts: every agent program the routes call resolves to a fake."""
    c["programs"] = {p: shutil.which(p, path=env()["PATH"]) for p in ("claude", "codex", "hermes", "orca")}
    c["assert_only_fake_programs"] = all(v and Path(v).parent == FAKES / "bin" for v in c["programs"].values())
    if not c["assert_only_fake_programs"]:
        raise SystemExit(f"a real agent program is reachable: {c['programs']}")


def planning_request() -> Path:
    g = plan("seat-plan")
    planned = write_plan("planned-from-an-installation", g)
    behave({"planning": {"sleep": 1, "output_from": str(planned)}})
    request = OUT / "request.md"
    request.write_text("Two short notes on the made-up question, and an inspection.\n")
    return request


def attempt_of(job: str, n: int = 1) -> dict:
    a = home.jobs() / job / f"planning/attempt-{n}"
    read = lambda f: json.loads((a / f).read_text()) if (a / f).is_file() else None  # noqa: E731
    return {"task": (read("attempt.json") or {}).get("task") or {}, "ended": read("ended.json"),
            "launched": (a / "engine/launch.json").is_file(),
            "brief": (a / "engine/brief.md").read_text() if (a / "engine/brief.md").is_file() else ""}


def bound_as(c: dict, key: str, att: dict, inst: Path) -> None:
    """The attempt and its brief name the skill inside `inst`, file by file with the manifest's sha256."""
    b = att["task"].get("skill_binding") or {}
    files = {p.relative_to(inst / SOURCE).as_posix(): sha(p.read_bytes()) for p in (inst / SOURCE).rglob("*") if p.is_file()}
    c[f"{key}_binding"] = b
    c[f"assert_{key}_binding_recorded"] = (b.get("installation") == str(inst) and b.get("files") == files
                                           and "SKILL.md" in files and "references/graph-format.md" in files
                                           and b.get("settings", {}).get("path") == str(inst / SETTINGS)
                                           and b["settings"]["sha256"] == sha((inst / SETTINGS).read_bytes()))
    c[f"assert_{key}_brief_names_it"] = (f"read {inst / SOURCE}/SKILL.md as a file" in att["brief"]
                                         and files.get("SKILL.md", "-") in att["brief"] and str(inst / SETTINGS) in att["brief"])


def s_installed_plan_and_replan():
    """`px job plan` and `px job plan ID --again` from an installation: the seat starts, the skill is bound inside the
    installation and recorded, and each plan waits at its checkpoint."""
    c = {}
    no_real_programs(c)
    a = installed("a")
    point_current("a")
    request = planning_request()
    before = len(runs())
    rc, c["plan"] = ipx("plan", request, "--id", "seat-plan")
    c["assert_seat_started"] = rc == 0 and "is planning it" in c["plan"]
    c["assert_finished"] = wait_for(lambda: attempt_of("seat-plan")["ended"] is not None, 90)
    att = attempt_of("seat-plan")
    c["ended"] = att["ended"]
    c["assert_plan_at_checkpoint"] = (att["ended"] or {}).get("status") == "submitted" and \
        (home.jobs() / "seat-plan/checkpoints/v1/checkpoint.html").is_file()
    bound_as(c, "plan", att, a)
    rc, c["send_back"] = ipx("answer", "seat-plan", "v1", "send", "back", "add a closing summary")
    rc, c["again"] = ipx("plan", "seat-plan", "--again")
    c["assert_replan_started"] = rc == 0 and "is planning it" in c["again"]
    c["assert_replan_finished"] = wait_for(lambda: attempt_of("seat-plan", 2)["ended"] is not None, 90)
    att2 = attempt_of("seat-plan", 2)
    c["ended_again"] = att2["ended"]
    c["assert_replan_at_checkpoint"] = (att2["ended"] or {}).get("status") in ("submitted", "re-planned") and \
        (home.jobs() / "seat-plan/checkpoints/v2/checkpoint.html").is_file()
    bound_as(c, "replan", att2, a)
    c["assert_two_seat_runs_only"] = [r["execution"] for r in runs()[before:]] == ["plan-seat-plan-a1", "plan-seat-plan-a2"]
    rc, c["status"] = ipx("status", "seat-plan")
    c["assert_waits_and_no_work_started"] = "waiting" in c["status"] and not (home.jobs() / "seat-plan/go-1.pid").exists()
    return c


def one_piece(job: str, seat: str, skill: str) -> dict:
    g = plan(job)
    n = node("piece", "claude-fable", "One piece, to see whether it may start", seat=seat, skills=[skill])
    g.update(nodes=[n], groups=[], edges=[], start="piece", delivers=["piece"])
    g["settings"]["failure_policy"] = {}
    return g


def said_in_job(job: str, words: str) -> bool:
    return any(words in p.read_text(errors="replace") for p in (home.jobs() / job).rglob("*")
               if p.is_file() and p.suffix in (".json", ".jsonl", ".md", ".log"))


def s_installed_ordinary_pieces():
    """From the same installation, ordinary pieces of a job: the planning seat with workflow-plan, another seat with
    workflow-plan, and another held skill refuse before launch; a composed skill starts as before."""
    c = {}
    no_real_programs(c)
    a = installed("a")
    point_current("a")
    behave({"piece": {"sleep": 1}})
    cases = {"seat-and-skill": ("planner", SEAT_SKILL), "skill": ("writer", SEAT_SKILL),
             "other-held": ("inspector", "workflow-inspect"), "composed": ("writer", "briefing")}
    for key, (seat, skill) in cases.items():
        job = f"piece-{key}"
        before = len(runs())
        f = write_plan(job, one_piece(job, seat, skill))
        rc, said = ipx("submit", f, "--id", job)
        ipx("answer", job, "v1", "approve")
        rc, c[f"{key}_go"] = ipx("go", job, "--wait")
        started = [r["execution"] for r in runs()[before:]]
        briefs = list((home.jobs() / job / "work/piece").glob("*/attempt-*/engine/brief.md"))
        c[f"{key}_runs"] = started
        if key == "composed":
            c["assert_composed_piece_ran"] = c[f"{key}_go"].startswith("completed") and len(started) == 1 and \
                briefs and f"read {a}/skills/briefing/SKILL.md as a file" in briefs[0].read_text()
        else:
            c[f"assert_{key}_refused_before_launch"] = not started and not briefs and said_in_job(
                job, f"skill {skill} is not in the installation this engine runs from")
    return c


def damage_cases(a: Path) -> list:
    """(name, damage, undo) on installation `a`; each damage is undone after its case."""
    skill, ref, refs = a / SOURCE / "SKILL.md", a / SOURCE / "references/shapes.md", a / SOURCE / "references"
    aside = OUT / "aside"
    aside.mkdir(exist_ok=True)
    keep = {p: p.read_bytes() for p in (skill, ref, a / SETTINGS)}

    def restore():
        for p, data in keep.items():
            if p.is_symlink():
                p.unlink()
            p.chmod(0o644) if p.exists() else None
            p.write_bytes(data)
    out = [
        ("SKILL.md unreadable", lambda: skill.chmod(0), lambda: skill.chmod(0o644)),
        ("a reference changed after the manifest", lambda: ref.write_bytes(keep[ref] + b"\nadded later\n"), restore),
        ("a reference missing", lambda: ref.rename(aside / "shapes.md"), lambda: (aside / "shapes.md").rename(ref)),
        ("SKILL.md a link that leaves the installation, same text",
         lambda: ((aside / "SKILL.md").write_bytes(keep[skill]), skill.unlink(), skill.symlink_to(aside / "SKILL.md")), restore),
        ("references a link that leaves the installation, same files",
         lambda: (shutil.copytree(refs, aside / "refs"), refs.rename(aside / "refs.real"), refs.symlink_to(aside / "refs")),
         lambda: (refs.unlink(), (aside / "refs.real").rename(refs), shutil.rmtree(aside / "refs"))),
        ("a file in references the manifest does not list", lambda: (refs / "extra.md").write_text("extra\n"),
         lambda: (refs / "extra.md").unlink()),
        ("the settings changed after the manifest", lambda: (a / SETTINGS).write_bytes(keep[a / SETTINGS] + b"\n"), restore),
    ]
    return out


def s_installed_damaged_source():
    """A source file or reference unreadable, changed, missing or reached through a link that leaves the installation,
    the settings changed: the planning seat is refused, with no launch."""
    c = {}
    no_real_programs(c)
    a = installed("a")
    point_current("a")
    request = planning_request()
    for i, (name, damage, undo) in enumerate(damage_cases(a)):
        job = f"damaged-{i}"
        before = len(runs())
        damage()
        try:
            rc, said = ipx("plan", request, "--id", job)
        finally:
            undo()
        att = attempt_of(job)
        c[name] = said
        c[f"assert_refused: {name}"] = rc == 1 and (att["ended"] or {}).get("status") == "refused" and \
            not att["launched"] and len(runs()) == before and "nothing was started" in said
    c["assert_whole_again_after_the_cases"] = all(
        sha((a / r).read_bytes()) == h for r, h in json.loads((a / "MANIFEST.json").read_text())["files"].items())
    return c


def s_installed_private_overlay():
    """A private overlay for the skill in the home's part of the installation (installed with it, or put there later):
    refused with a message that says so, never left out silently."""
    c = {}
    no_real_programs(c)
    a = installed("a")
    point_current("a")
    request = planning_request()
    rules = a / f"homeproc/skills/{SEAT_SKILL}/rules.private.md"
    keep = (a / "MANIFEST.json").read_bytes()
    for key, remanifest in (("installed", True), ("added-later", False)):
        rules.write_text("# Private overlay\n\n## Seats\n\nA made-up private rule.\n")
        if remanifest:
            manifest(a)
        before = len(runs())
        try:
            rc, said = ipx("plan", request, "--id", f"overlay-{key}")
        finally:
            rules.unlink()
            (a / "MANIFEST.json").write_bytes(keep)
        att = attempt_of(f"overlay-{key}")
        c[key] = said
        c[f"assert_overlay_{key}_refused_and_named"] = rc == 1 and "private overlay" in said and \
            "rules.private.md" in said and not att["launched"] and len(runs()) == before
    return c


PROBE = r'''
import json, os, sys, time
from pathlib import Path
engine, root, other, request = sys.argv[1:5]
other = str((Path(root) / "installs" / other).resolve())
sys.path.insert(0, engine)                      # through `current`, as it is now
import home, job, launch, routes as R
spawned = []
def stand_in(self, task, rec):                  # the launch itself: counted, never started
    spawned.append(task["execution"])
    return {"records": rec, "child": None, "execution": task["execution"]}
for cls in (R.Route, R.Hermes, R.InOrca, R.Claude, R.Orca):
    cls.spawn = stand_in
job.start_finisher = lambda run, base: None
out = {"engine": str(R.INSTALLATION), "binding": hasattr(R, "bind_planning")}
def attempt(jid):
    before = len(spawned)
    rc = job.plan([request, "--id", jid])
    a = home.jobs() / jid / "planning/attempt-1"
    read = lambda f: json.loads((a / f).read_text()) if (a / f).is_file() else None
    return {"rc": rc, "launched": len(spawned) - before, "ended": read("ended.json"),
            "task": (read("attempt.json") or {}).get("task") or {},
            "brief": (a / "engine/brief.md").read_text() if (a / "engine/brief.md").is_file() else ""}
# current moves to another installation after this engine was loaded
link = Path(root) / ".current-new"; link.symlink_to(other); os.replace(link, Path(root) / "current")
moved = attempt("moved-" + str(time.time_ns()))
out["moved"] = {k: moved[k] for k in ("rc", "launched", "ended")}
out["moved"].update(seat=moved["task"].get("seat"), binding=moved["task"].get("skill_binding"),
                    settings=str(home.settings_file()), brief_names=[p for p in (str(R.INSTALLATION), other) if p in moved["brief"]])
# the read-fault sweep: each read the binding makes fails, then returns part of its answer
reads, fault = [], {"at": None, "how": None}
def counted(kind, real):
    def f(x):
        reads.append(kind)
        got = real(x)
        if len(reads) == fault["at"]:
            if fault["how"] == "fail":
                raise OSError(5, f"made-up read fault ({kind})")
            return got[:len(got) // 2] if kind == "file" else got[:-1]
        return got
    return f
if out["binding"]:
    R._read_file, R._listing = counted("file", R._read_file), counted("folder", R._listing)
reads.clear(); clean = attempt("sweep-clean-" + str(time.time_ns())); order = list(reads)
out["clean"] = {"rc": clean["rc"], "launched": clean["launched"], "reads": order, "ended": clean["ended"]}
cases = []
for at in range(1, len(order) + 1):
    for how in ("fail", "partial"):
        fault.update(at=at, how=how); reads.clear()
        r = attempt(f"sweep-{at}-{how}-{time.time_ns()}")
        cases.append({"at": at, "read": order[at - 1], "how": how, "rc": r["rc"], "launched": r["launched"],
                      "status": (r["ended"] or {}).get("status"), "error": (r["ended"] or {}).get("error", "")[:300]})
fault.update(at=None)
out["sweep"] = cases
out["totals"] = {"cases": len(cases), "refused": sum(x["status"] == "refused" for x in cases),
                 "launched": sum(x["launched"] for x in cases)}
# imitations: the bound attempt's task copied field for field (its binding included), and a driver-like task
copy = dict(clean["task"]); base = Path(copy["records"]).parent.parent / "copy"
copy.update(execution="copy-of-the-attempt", work=str(base / "work"), work_resolved=str(base / "work"),
            records=str(base / "engine"), output=str(base / "work/plan.json"))
(base / "work").mkdir(parents=True)
try:
    launch.real()[copy["route"]].start(copy); said = "started"
except R.Refused as e:
    said = str(e)
out["copy"] = {"said": said, "launched": spawned.count("copy-of-the-attempt")}
if out["binding"]:
    piece = dict(copy, node="piece", execution="a-piece")
    try:
        R.bind_planning(piece); said = "bound"
    except R.Refused as e:
        said = str(e)
    out["piece_asks_for_binding"] = said
print(json.dumps(out))
'''


def probe(c: dict) -> dict:
    p = subprocess.run([sys.executable, "-I", "-B", "-c", PROBE, str(INST / "current/code/core/engine"), str(INST), "b",
                        str(planning_request())], capture_output=True, text=True, timeout=600, env=env())
    c["probe_err"] = p.stderr[-2000:]
    return json.loads(p.stdout.strip().splitlines()[-1]) if p.returncode == 0 and p.stdout.strip() else {}


def s_installed_moved_current_and_read_faults():
    """In one engine process loaded from installation a: `current` moved to b afterwards changes nothing (a's skill and a's
    settings); a copy of the bound attempt's task, or a piece asking for the binding, gets none; and every read the
    binding makes, failed or answered in part, refuses with no launch."""
    c = {}
    no_real_programs(c)
    a = installed("a")
    b = installed("b", seat="coordinator")    # another installation, whose settings name another seat
    (b / SOURCE / "SKILL.md").write_text((b / SOURCE / "SKILL.md").read_text() + "\nInstallation b's own text.\n")
    manifest(b)
    point_current("a")
    out = probe(c)
    point_current("a")
    c["probe"] = out
    m = out.get("moved") or {}
    c["assert_moved_current_keeps_the_loaded_installation"] = (
        out.get("engine") == str(a) and (m.get("ended") or {}).get("status") is None and m.get("launched") == 1
        and (m.get("binding") or {}).get("installation") == str(a) and m.get("seat") == "planner"
        and m.get("settings") == str(a / SETTINGS) and m.get("brief_names") == [str(a)])
    t = out.get("totals") or {}
    c["sweep_totals"] = t
    c["assert_clean_attempt_launches_once"] = (out.get("clean") or {}).get("launched") == 1
    order = (out.get("clean") or {}).get("reads") or []
    c["assert_every_faulted_read_refused"] = len(order) >= 9 and t.get("cases") == 2 * len(order) and \
        t.get("refused") == t.get("cases") and t.get("launched") == 0
    c["assert_copy_of_the_attempt_refused"] = "is not in the installation this engine runs from" in (out.get("copy") or {}).get("said", "") \
        and (out.get("copy") or {}).get("launched") == 0
    c["assert_piece_cannot_ask_for_the_binding"] = "only the engine's planning attempt" in out.get("piece_asks_for_binding", "")
    return c


REVIEW_PROBE = r'''
import json, os, shutil, sys
from pathlib import Path
engine, root, request = sys.argv[1:4]
sys.path.insert(0, engine)
import home, job, routes as R
spawned = []
def stand_in(self, task, rec):                  # the launch itself: counted, never started
    spawned.append(task["execution"])
    return {"records": rec, "child": None, "execution": task["execution"]}
for cls in (R.Route, R.Hermes, R.InOrca, R.Claude, R.Orca):
    cls.spawn = stand_in
job.start_finisher = lambda *a: None
INST = R.INSTALLATION
def attempt(name):
    before = len(spawned)
    rc = job.plan([request, "--id", name])
    base = home.jobs() / name / "planning/attempt-1"
    return {"rc": rc, "launches": len(spawned) - before, "launch_record": (base / "engine/launch.json").exists(),
            "ended": json.loads((base / "ended.json").read_text()) if (base / "ended.json").is_file() else None}
out = {"clean": attempt("review-clean")}
# 1. a private overlay, and the one listing of the home's folder for the skill answering without it (data still shown)
overlay = INST / R.PLANNING_HOME / "rules.private.md"
overlay.write_text("A private rule that the planner must use.\n")
out["visible_overlay"] = attempt("review-visible-overlay")
real_listdir = os.listdir
def omit_overlay(path="."):
    names = real_listdir(path)
    return [n for n in names if n != "rules.private.md"] if "rules.private.md" in names and "data" in names else names
os.listdir = omit_overlay
try:
    out["omitted_overlay"] = attempt("review-omitted-overlay")
finally:
    os.listdir = real_listdir
out["omitted_overlay"]["overlay_exists"] = overlay.is_file()
overlay.unlink()
# 2. the references folder swapped for a link to identical files outside the installation, just before the open of
# its last reference (however that open names it: a full path, or a name under an open folder)
refs = INST / R.PLANNING_SOURCE / "references"
external, kept = Path(root) / "outside-references", Path(root) / "references-kept"
shutil.rmtree(external, ignore_errors=True)
shutil.copytree(refs, external)
real_open, swapped = os.open, []
def swap_parent(path, flags, *args, **kw):
    if not swapped and os.path.basename(os.fspath(path)) == "shapes.md":
        refs.rename(kept)
        refs.symlink_to(external, target_is_directory=True)
        swapped.append(True)
    return real_open(path, flags, *args, **kw)
os.open = swap_parent
try:
    out["parent_changed_before_open"] = attempt("review-parent-changed")
    out["parent_changed_before_open"]["source_now_outside"] = (refs / "shapes.md").resolve() == external / "shapes.md"
finally:
    os.open = real_open
    if refs.is_symlink():
        refs.unlink()
    if kept.exists():
        kept.rename(refs)
# the same link present before inspection
refs.rename(kept); refs.symlink_to(external, target_is_directory=True)
try:
    out["visible_link"] = attempt("review-visible-link")
finally:
    refs.unlink(); kept.rename(refs)
print(json.dumps(out))
'''


def s_installed_review_reproductions():
    """The reviewer's two reproductions on PR 12, kept as controls: (1) the references folder swapped for a link to
    identical files outside the installation just before its last reference is opened; (2) a private overlay present
    while the one listing of the home's folder for the skill omits it and still shows data/. Each must refuse with no
    launch; beside them the clean attempt launches once and the visible overlay and visible link refuse."""
    c = {}
    no_real_programs(c)
    installed("a")
    point_current("a")
    p = subprocess.run([sys.executable, "-I", "-B", "-c", REVIEW_PROBE, str(INST / "current/code/core/engine"), str(OUT),
                        str(planning_request())], capture_output=True, text=True, timeout=600, env=env())
    c["probe_err"] = p.stderr[-2000:]
    out = json.loads(p.stdout.strip().splitlines()[-1]) if p.returncode == 0 and p.stdout.strip() else {}
    c["probe"] = out
    refused = lambda r: r.get("rc") == 1 and r.get("launches") == 0 and not r.get("launch_record")  # noqa: E731
    c["assert_clean_launches_once"] = (out.get("clean") or {}).get("launches") == 1
    c["assert_visible_overlay_refused"] = refused(out.get("visible_overlay") or {})
    c["assert_visible_link_refused"] = refused(out.get("visible_link") or {})
    c["assert_omitted_overlay_refused"] = refused(out.get("omitted_overlay") or {}) and \
        (out.get("omitted_overlay") or {}).get("overlay_exists") is True
    c["assert_parent_changed_before_open_refused"] = refused(out.get("parent_changed_before_open") or {})
    return c


OCC_PROBE = r'''
import errno, json, os, shutil, signal, sys, time
from pathlib import Path
engine, root, request = sys.argv[1:4]
signal.alarm(900)                               # a read that blocks ends the run, as a failure
sys.path.insert(0, engine)
import home, job, routes as R
spawned = []
def stand_in(self, task, rec):                  # the launch itself: counted, never started
    spawned.append(task["execution"])
    return {"records": rec, "child": None, "execution": task["execution"]}
for cls in (R.Route, R.Hermes, R.InOrca, R.Claude, R.Orca):
    cls.spawn = stand_in
job.start_finisher = lambda *a: None
INST, ROOT = R.INSTALLATION, Path(root) / "occurrences"
ROOT.mkdir(exist_ok=True)
CALLS = ("open", "read", "stat", "lstat", "fstat", "listdir", "scandir")
real = {k: getattr(os, k) for k in CALLS}
ops, fdpath, fault, undo, blocked, got_bytes = [], {}, {"at": None, "how": None}, [], [], {}
seq = iter(range(10 ** 6))

def aside(p):                                   # moved, never deleted
    to = ROOT / f"moved-{next(seq)}"
    os.rename(p, to)
    return to

def unwrapped(f):                                # the harness's own calls are not the binding's
    def g(*a):
        now = {k: getattr(os, k) for k in CALLS}
        for k in CALLS:
            setattr(os, k, real[k])
        try:
            return f(*a)
        finally:
            for k in CALLS:
                setattr(os, k, now[k])
    return g

@unwrapped
def place(p, how):
    """Swap the object at p for a link to a copy outside the installation, a FIFO, or another object (a copy)."""
    folder = os.path.isdir(p) and not os.path.islink(p)
    copy = ROOT / f"copy-{next(seq)}"
    if folder:
        shutil.copytree(p, copy, symlinks=True)
    else:
        shutil.copy2(p, copy)
    kept = aside(p)
    if how == "link":
        os.symlink(copy, p, target_is_directory=folder)
    elif how == "fifo":
        os.mkfifo(p)
    else:
        os.rename(copy, p)
    undo.append((p, kept))

def restore():
    while undo:
        p, kept = undo.pop()
        aside(p)
        os.rename(kept, p)

def hit(kind, label):
    ops.append((kind, label))
    return fault["how"] if len(ops) == fault["at"] else None

def part(st):                                   # a stat that answers in part: its kind and nothing else
    return os.stat_result((st.st_mode,) + (0,) * 9)

def path_of(path, dir_fd):
    return os.fspath(path) if dir_fd is None else os.path.join(fdpath[dir_fd], os.fspath(path))

def w_open(path, flags, mode=0o777, *, dir_fd=None):
    where = path_of(path, dir_fd)
    how = hit("open", where)
    if how == "fail":
        raise OSError(errno.EIO, "made-up open fault")
    if how in ("link", "fifo", "other"):
        place(where, how)
    if how == "parent-link":
        place(os.path.dirname(where), "link")
    if how == "fifo" and not flags & os.O_NONBLOCK:
        blocked.append(where)                   # the double: a real open would wait here for a writer
        raise OSError(errno.EINTR, "this open would have blocked on a FIFO")
    fd = real["open"](path, flags, mode, dir_fd=dir_fd)
    fdpath[fd] = where
    return fd

def w_read(fd, n):
    how = hit("read", fdpath.get(fd, fd))
    if how == "fail":
        raise OSError(errno.EIO, "made-up read fault")
    got = real["read"](fd, n)
    got_bytes[len(ops)] = len(got)
    return got[:len(got) // 2] if how == "part" else got

def stat_like(kind):
    def f(x, *a, **kw):
        how = hit(kind, fdpath.get(x, x) if isinstance(x, int) else path_of(x, kw.get("dir_fd")))
        if how == "fail":
            raise OSError(errno.EIO, f"made-up {kind} fault")
        st = real[kind](x, *a, **kw)
        return part(st) if how == "part" else st
    return f

def w_listdir(x="."):
    how = hit("listdir", fdpath.get(x, x) if isinstance(x, int) else os.fspath(x))
    if how == "fail":
        raise OSError(errno.EIO, "made-up listing fault")
    names = real["listdir"](x)
    if how == "part":
        return names[:len(names) // 2]
    if how and how.startswith("missing:"):
        return [n for n in names if n != how[8:]]
    return names

def w_scandir(*a, **kw):
    hit("scandir", str(a))
    return real["scandir"](*a, **kw)

wrapped = {"open": w_open, "read": w_read, "stat": stat_like("stat"), "lstat": stat_like("lstat"),
           "fstat": stat_like("fstat"), "listdir": w_listdir, "scandir": w_scandir}
real_bind = R.bind_planning
def bind(task):                                 # every call the binding makes passes through the wrappers
    for k, f in wrapped.items():
        setattr(os, k, f)
    try:
        return real_bind(task)
    finally:
        for k in CALLS:
            setattr(os, k, real[k])
        restore()
R.bind_planning = bind

def attempt(name):
    before, ops[:], blocked[:] = len(spawned), [], []
    jid = f"{name}-{time.time_ns()}"
    rc = job.plan([request, "--id", jid])
    base = home.jobs() / jid / "planning/attempt-1"
    ended = json.loads((base / "ended.json").read_text()) if (base / "ended.json").is_file() else {}
    return {"rc": rc, "launched": len(spawned) - before, "status": ended.get("status"), "blocked": list(blocked),
            "launch_record": (base / "engine/launch.json").exists(), "error": (ended.get("error") or "")[-240:]}

def identities():
    out = {}
    for p in [INST, *INST.rglob("*")]:
        st = os.lstat(p)
        out[str(p)] = (st.st_dev, st.st_ino, st.st_mode)
    return out

def faults(kind, label, names, n):
    if kind == "read" and n == 0:              # the read that finds the end: half of nothing is the whole answer
        return ["fail"]
    if kind == "open":
        return ["fail", "link", "fifo", "other"] + (["parent-link"] if label != str(INST) else [])
    if kind == "listdir":
        return ["fail", "part"] + [f"missing:{n}" for n in names]
    return ["fail", "part"]

def sweep(setting):
    """Number the clean run's calls, then fault each alone in every way that applies to it."""
    real_listdir, names_of = real["listdir"], {}
    got_bytes.clear()
    clean = attempt(f"occ-{setting}-clean")
    order, sizes = list(ops), dict(got_bytes)
    for i, (kind, label) in enumerate(order, 1):
        if kind == "listdir":
            names_of[i] = sorted(real_listdir(label))
    cases = []
    for i, (kind, label) in enumerate(order, 1):
        for how in faults(kind, label, names_of.get(i, []), sizes.get(i)):
            fault.update(at=i, how=how)
            r = attempt(f"occ-{setting}-{i}-" + "".join(ch if ch.isalnum() else "-" for ch in how.lower()))
            fault.update(at=None, how=None)
            same = len(ops) >= i and ops[i - 1] == (kind, label)
            cases.append({"n": i, "call": kind, "of": label.replace(str(INST), "<inst>"), "fault": how, **r,
                          "reached": same})
    return clean, order, cases

before = identities()
out = {}
for setting, change, back in (
        ("clean", None, None),
        ("overlay", lambda: (INST / R.PLANNING_HOME / "rules.private.md").write_text("A private rule.\n"),
         lambda: aside(INST / R.PLANNING_HOME / "rules.private.md")),
        ("extra-source-file", lambda: (INST / R.PLANNING_SOURCE / "references/extra.md").write_text("Extra.\n"),
         lambda: aside(INST / R.PLANNING_SOURCE / "references/extra.md"))):
    if change:
        change()
    try:
        clean, order, cases = sweep(setting)
    finally:
        if back:
            back()
    out[setting] = {"clean": clean, "calls": [f"{i}. {k} {l.replace(str(INST), '<inst>')}" for i, (k, l) in
                                              enumerate(order, 1)], "cases": cases}
out["installation_unchanged"] = identities() == before
print(json.dumps(out))
'''


def s_installed_read_occurrence_sweep():
    """Every open, read, stat, lstat, fstat and listing the binding makes, numbered from a clean attempt and faulted
    alone: failed; answered in part (a stat with its kind only, a read with half its bytes, half a listing); a listing
    with one name missing, each in turn (with a private overlay present, and with an unlisted source file present, as
    well as clean); an open with its object swapped just before it for a link to a copy outside the installation, a
    FIFO, or another object, or with its folder swapped for such a link. Every case must refuse with no launch, no
    launch record and no blocked open; the installation must be left as it was."""
    c = {}
    no_real_programs(c)
    installed("a")
    point_current("a")
    p = subprocess.run([sys.executable, "-I", "-B", "-c", OCC_PROBE, str(INST / "current/code/core/engine"), str(OUT),
                        str(planning_request())], capture_output=True, text=True, timeout=1200, env=env())
    c["probe_err"] = p.stderr[-2000:]
    out = json.loads(p.stdout.strip().splitlines()[-1]) if p.returncode == 0 and p.stdout.strip() else {}
    c["probe"] = out
    c["assert_clean_attempt_launches_once"] = (out.get("clean") or {}).get("clean", {}).get("launched") == 1
    totals = {}
    for setting in ("clean", "overlay", "extra-source-file"):
        cases = (out.get(setting) or {}).get("cases") or []
        bad = [x for x in cases if not (x["rc"] == 1 and x["status"] == "refused" and x["launched"] == 0
                                        and not x["launch_record"] and not x["blocked"])]
        calls = (out.get(setting) or {}).get("calls") or []
        kinds = {}
        for x in calls:
            kinds[x.split()[1]] = kinds.get(x.split()[1], 0) + 1
        totals[setting] = {"calls": len(calls), "by_call": kinds, "cases": len(cases),
                           "refused": len(cases) - len(bad), "launched": sum(x["launched"] for x in cases),
                           "blocked": sum(bool(x["blocked"]) for x in cases)}
        c[f"assert_{setting}_every_case_refused"] = bool(cases) and not bad
        c[f"{setting}_not_refused"] = bad
    c["assert_overlay_and_extra_file_alone_refuse"] = all(
        (out.get(s) or {}).get("clean", {}).get("status") == "refused" for s in ("overlay", "extra-source-file"))
    c["assert_installation_left_as_it_was"] = out.get("installation_unchanged") is True
    c["totals"] = totals
    print("read-occurrence sweep: " + "; ".join(
        f"{s}: {t['calls']} calls {t['by_call']}, {t['cases']} cases, {t['refused']} refused, {t['launched']} launched, "
        f"{t['blocked']} blocked" for s, t in totals.items()))
    return c


def s_docs():
    """The guide, the contract and the tool interface name only verbs and routes that exist."""
    c = {}
    import job
    verbs = {"plan", "check", "dry-run", "show", "submit", "replan", "answer", "go", "stop", "status", "retry",
             "catalogue", "resume", "unresolved", "take", *job.REPLACED}  # take: the workflow command, routed by the adapter  # unresolved
    for f in ("WORKFLOWS.md", "core/contracts/engine.md", "core/tools/job/TOOL.md"):
        text = (TREE / f).read_text()
        used = set(re.findall(r"(?:^|`)px job ([a-z-]+)", text, re.M))  # commands: in code, or at the start of a line
        c[f] = sorted(used)
        c[f"assert_{f}_verbs_exist"] = used <= verbs and used
    text = (TREE / "core/contracts/engine.md").read_text()
    c["assert_contract_names_each_route"] = all(f"`{r}`" in text for r in launch.ROUTES)
    return c


SCENARIOS = [s_verbs, s_submit_answer_go, s_stop, s_restart, s_plan_seat, s_installed_plan_and_replan,
             s_installed_ordinary_pieces, s_installed_damaged_source, s_installed_private_overlay,
             s_installed_moved_current_and_read_faults, s_installed_review_reproductions,
             s_installed_read_occurrence_sweep, s_docs]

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
