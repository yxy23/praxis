"""The workflow engine's public lifecycle: `px job VERB ...` hands its arguments here unchanged.

    px job plan REQUEST.md [--id ID] [--model MODEL]   the planning seat plans the job (a Claude Code seat starts in an Orca
                                                       terminal the principal can see); when it finishes, its plan is checked and
                                                       put at its checkpoint, waiting for the principal's answer
    px job plan ID --again                             after the principal sent a plan back: the planning seat re-plans with the principal's
                                                       comments, and the new version waits for the principal's answer
    px job check PLAN.json                             the engine's checker and the planner's rules, every problem said
    px job dry-run PLAN.json                           what would run first, in parallel and after; the estimate
    px job show PLAN.json | ID                         the page the principal would see for a draft, or a job's latest page
    px job submit PLAN.json [--id ID]                  a new job from a plan written by hand or by a planner, at its
                                                       checkpoint; nothing starts
    px job replan ID PLAN.json                         a new version of a job's plan, shown to the principal again
    px job answer ID vN approve | vN send back WORDS | vN stop
                                                       (--evidence FILE: only the room doorway, extensions/orca/room.py,
                                                       which carries the principal's own message typed in a room they
                                                       made; the file is the record of that message)
    px job go ID [--wait]                              start or go on with the work (in the background, unless --wait)
    px job stop ID [WORDS]                             the principal's stop: the planning seat, or the running work
    px job status [ID]                                 where a job stands (every job, without an ID)
    px job waiting [--json]                            read only: every job waiting at a checkpoint for the principal's
                                                       answer, with the version waiting
    px job retry ID NODE                               start again a piece whose agent was lost or could not be stopped
    px job retry ID planning                           close a planning attempt whose seat could not be stopped or
                                                       whose fate is unknown (stopped again first), on the principal's word
    px job unresolved [--json]                         read only: every execution in this home that is running or not
                                                       yet accounted for (all jobs, all attempts, planning seats, and
                                                       the earlier engine's jobs); exit 0 when there is none, 1 when
                                                       there is any (the apply procedure's gate)
    px job catalogue [WORDS] [--kind KIND] [--read NAME] [--rebuild]

A job is a folder under {state}/jobs/ in the home; ID is its name (a full path to a run folder works too).
The earlier engine's verbs: `resume ID` is `go ID`; `start`, `hold` and `release` are replaced, and say by what.
Run only with the engine's interpreter, as -I -B (px job does this; the home's engine.json names the interpreter).

The planning seat's lifecycle is journaled in planning/attempt-<n>/: attempt.json (begun, before the start),
the seat's own records in engine/, .finisher.lock (held by the one finisher for as long as it lives, so that a lost
finisher shows as a free lock), finalizing.json (its plan is being put at the checkpoint), and the end: ended.json, or,
while the seat cannot be shown to have ended, not-stopped.json or unknown.json (the attempt stays open and blocks
another until it has ended or the principal says `retry ID planning`). `go` starts a lost finisher again; the seat itself is
never started twice. .finalize.lock makes the principal's stop and the finalisation take turns.
A collected result (ok or failed) closes the attempt only once the seat is confirmed ended, as for any piece.
Nothing terminal is written without .finalize.lock: the principal's stop is written down first (stop-request.json) and applied by
whoever holds the lock (the principal's stop command, or the finisher, which also looks for it between its waits); while it
cannot be applied it is said to be pending, and the apply gate counts it. Once applied it is filed as
stop-request.applied.json.
The principal's stop is the principal's record, pending or applied (principal_stop), kept beside the attempt; the engine's own stop of the
seat writes only the seat's stop.json and is never taken for the principal's. Every path that writes the attempt's ending consults
the principal's record first, under .finalize.lock (principal_word_first): a seat that ends after the principal's stop, even one applied while its
end could not be confirmed, ends "stopped by the principal", and its plan is never put at the checkpoint.
"""
from __future__ import annotations

import contextlib, fcntl, json, os, re, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import home  # noqa: E402

REPLACED = {
    "start": "`px job start` is replaced: `px job plan REQUEST.md` has the planning seat plan the job, or `px job "
             "submit PLAN.json` puts a plan you already have at its checkpoint",
    "hold": "`px job hold` is replaced: `px job stop ID` stops a job (the planning seat, or the running work); a job "
            "waiting at its checkpoint does nothing until it is approved",
    "release": "`px job release` is replaced: a job goes on with `px job answer ID vN approve` and then `px job go ID`",
}
JOB_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,79}")
STOP_REQUEST = "stop-request.json"  # the principal's stop of the planning seat, written down before it is applied
STOP_APPLIED = "stop-request.applied.json"  # the same record once applied, kept as the principal's


def say(text: str, code: int = 0) -> int:
    print(text)
    return code


def folder(name: str, must_exist: bool = True) -> Path:
    """A job's folder: an ID under {state}/jobs, or a path to a run folder."""
    p = Path(name).expanduser()
    if p.is_absolute() or "/" in name:
        p = p.resolve()
    elif JOB_ID.fullmatch(name):
        p = home.jobs() / name
    else:
        raise SystemExit(f"{name!r} is neither a job id (lower-case letters, digits, - and _) nor a run folder")
    if must_exist and not p.is_dir():
        raise SystemExit(f"no job {name}: no folder {p}")
    return p


def ref(run: Path) -> str:
    """How the commands name this job: its ID when it is one of the home's jobs, else its full path."""
    return run.name if run.parent == home.jobs().resolve() or run.parent == home.jobs() else str(run)


def new_id(text: str) -> str:
    base = re.sub(r"[^a-z0-9_-]+", "-", text.lower()).strip("-")[:50] or "job"
    return f"{base}-{time.strftime('%Y%m%d-%H%M%S')}"


def load_plan(path: str) -> tuple[dict, Path]:
    p = Path(path).expanduser().resolve()
    try:
        return json.loads(p.read_text(encoding="utf-8")), p
    except (OSError, ValueError) as exc:
        raise SystemExit(f"the plan cannot be read: {exc}")


def driver_main(args: list) -> int:
    import driver
    return driver.main(args)


def run_driver(args: list) -> str:
    p = subprocess.run([home.python(), "-I", "-B", str(HERE / "driver.py"), *args], capture_output=True, text=True)
    return (p.stdout + p.stderr).strip()


# ---- the planning seat -----------------------------------------------------------------------------------------
def plan_task(run: Path, request: Path | None, model: str, again: bool) -> dict:
    """The planning seat's one execution, on the route its model runs on, started as any piece of work is."""
    import plan as P
    s = home.settings().get("planning_seat") or {}
    seat = s.get("role") or s.get("seat") or "planner"
    route = next((r for r, models in P.route_models().items() if model in models), None)
    if route is None:
        raise SystemExit(f"no route runs {model}; the planning models are {', '.join(s.get('models') or []) or 'not set'}")
    n = len(list((run / "planning").glob("attempt-*"))) + 1
    base = run / "planning" / f"attempt-{n}"
    work, records = base / "work", base / "engine"
    (work / "inputs").mkdir(parents=True)
    records.mkdir()
    inputs = {}

    def give(name: str, text: bytes, as_file: str) -> None:
        copy = work / "inputs" / as_file
        copy.write_bytes(text)
        inputs[name] = {"path": str(copy), "sha256": P.sha_file(copy)}

    if request is not None:
        give("the principal's request", request.read_bytes(), request.name)
    if again:
        give("the plan the principal sent back", (run / "graph.json").read_bytes(), "sent-back-graph.json")
        said = [json.loads(d.read_text()) for d in sorted((run / "decisions").glob("*.json"))] if (run / "decisions").is_dir() else []
        comments = [x.get("comments") for x in said if x.get("decision") == "send_back" and x.get("comments")]
        give("the principal's comments", ("\n\n".join(comments or ["(no comments were recorded)"]) + "\n").encode(), "principal-comments.md")
    cmd = f"{home.python()} -I -B {HERE / 'job.py'}"
    purpose = ("Plan this job as the planning seat, following the workflow-plan skill exactly. "
               + ("Re-plan it after the principal's send back: read the plan the principal sent back and the principal's comments, and change what they "
                  "ask for. " if again else "Read the principal's request and every material it points at. ")
               + f"Write the plan (a graph) to your deliverable path. Check it with `{cmd} check <that file>` and fix "
               f"it until the check is clean; read `{cmd} dry-run <that file>` and `{cmd} show <that file>`. The "
               f"catalogue is `{cmd} catalogue`. Do not submit it: the engine puts it at its checkpoint for job "
               f"{ref(run)} when you finish. Start no piece of work.")
    return {"execution": f"plan-{run.name}-a{n}", "node": "planning", "purpose": purpose, "seat": seat, "model": model,
            "route": route, "account": home.account_of(route), "skills": ["workflow-plan"],
            "suggested_tools": ["workflow.plan"], "inputs": inputs, "inspection": False,
            "deliverable": {"name": "plan.json", "done": "a plan that the check passes, with its unmet list"},
            "choices": None, "item": None, "round": 1, "work": str(work), "work_resolved": str(work.resolve()),
            "records": str(records), "output": str(work / "plan.json"), "again": again}


def planning_open(run: Path) -> str:
    """The planning attempt that has not ended, or ""."""
    for a in sorted((run / "planning").glob("attempt-*")):
        if (a / "attempt.json").is_file() and not (a / "ended.json").is_file():
            return a.name
    return ""


def lock_held(path: Path) -> bool:
    """Whether a process holds the lock file `path` now. Read only: a missing file is not held, and nothing is
    created (the file is opened read-only, tried, and let go at once)."""
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return False
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    else:
        fcntl.flock(fd, fcntl.LOCK_UN)
        return False
    finally:
        os.close(fd)


@contextlib.contextmanager
def holding(path: Path, wait: float):
    """Hold the lock file `path` (made if missing), waiting up to `wait` seconds; yields whether it is held."""
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
    got, until = False, time.time() + wait
    try:
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                got = True
                break
            except BlockingIOError:
                if time.time() >= until:
                    break
                time.sleep(0.1)
        yield got
    finally:
        if got:
            fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def write(path: Path, value: dict) -> None:
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(value, indent=1, ensure_ascii=False, default=str))
    os.replace(tmp, path)


def confirm(launcher, task: dict, seconds: float = 5.0) -> str:
    """After a stop: "ended" once the launcher shows it gone or finished, else what it still says."""
    until = time.time() + seconds
    while True:
        try:
            found = launcher.reconcile(task)[0]
        except Exception:  # noqa: BLE001 - a reconcile that fails cannot confirm anything
            found = "unknown"
        if found in ("gone", "finished"):
            return "ended"
        if time.time() >= until:
            return "still running" if found == "running" else "in an unknown state"
        time.sleep(0.1)


def left_words(launcher, task: dict) -> str:
    try:
        words = getattr(launcher, "left_words", lambda t: "")(task)
    except Exception:  # noqa: BLE001
        words = ""
    return words if isinstance(words, str) else ""


def stop_seat(base: Path, task: dict, launcher, why: str) -> dict | None:
    """Stop the planning seat and confirm it: a dict (its failed outcome) when it is seen to end; None when it is
    not, and then not-stopped.json says so and the attempt stays open."""
    try:
        launcher.stop(task)
    except Exception:  # noqa: BLE001 - the confirmation below tells
        pass
    state = confirm(launcher, task)
    if state == "ended":
        return {"outcome": "failed", "error": f"{why}; the planning seat was stopped and has ended"}
    write(base / "not-stopped.json", {"why": why, "stop_confirmed": state, "still_running": left_words(launcher, task),
                                      "t": time.time()})
    return None


def start_finisher(run: Path, base: Path) -> None:
    """The finisher, detached: it waits for the seat, then puts its plan at the checkpoint (finish_plan)."""
    with (base / "finish.log").open("ab") as out:
        subprocess.Popen([home.python(), "-I", "-B", str(HERE / "job.py"), "_finish-plan", str(run), base.name],
                         stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)


def plan(args: list) -> int:
    import launch
    again = "--again" in args
    args = [a for a in args if a != "--again"]
    opt = lambda k: args[args.index(k) + 1] if k in args and args.index(k) + 1 < len(args) else None
    model = opt("--model") or ((home.settings().get("planning_seat") or {}).get("models") or [None])[0]
    if not model:
        return say(f"no planning model: name one with --model, or give the planning seat its models in {home.settings_file()}", 1)
    words = [a for i, a in enumerate(args) if not a.startswith("--") and (i == 0 or args[i - 1] not in ("--id", "--model"))]
    if not words:
        return say("usage: px job plan REQUEST.md [--id ID] [--model MODEL] | px job plan ID --again", 2)
    if again:
        run = folder(words[0])
        saved = json.loads((run / "state.json").read_text()) if (run / "state.json").is_file() else {}
        if not (saved.get("state") or {}).get("sent_back"):
            return say(f"job {ref(run)} is not waiting for a new plan; --again is for a plan the principal sent back", 1)
        request = None
    else:
        request = Path(words[0]).expanduser().resolve()
        if not request.is_file():
            return say(f"no request file {request}", 1)
        run = folder(opt("--id") or new_id(request.stem), must_exist=False)
        if run.exists():
            return say(f"job {run.name} exists already: choose another --id", 1)
        run.mkdir(parents=True)
    if busy := planning_open(run):
        return say(f"the planning seat is already working on job {ref(run)} ({busy})", 1)
    task = plan_task(run, request, model, again)
    base = Path(task["records"]).parent
    refused = None
    if home.installation() is not None:  # the planning seat's own skill, bound inside this engine's installation
        import routes
        try:
            routes.bind_planning(task)  # recorded in the task, so in attempt.json, launch.json and the brief
        except routes.Refused as exc:
            refused = exc
    (base / "attempt.json").write_text(json.dumps({"task": task, "started": time.time()}, indent=1, ensure_ascii=False))
    launcher = launch.real()[task["route"]]
    try:
        if refused is not None:
            raise refused
        launcher.start(task)
    except Exception as exc:  # noqa: BLE001
        # An exception is not proof that nothing started (the program may have admitted the seat before it
        # raised). Only a launcher that shows it gone makes it a refusal; anything else is stopped and confirmed.
        try:
            found = launcher.reconcile(task)[0]
        except Exception:  # noqa: BLE001
            found = "unknown"
        if found == "gone":
            out, words = {"status": "refused", "error": str(exc), "t": time.time()}, f"the planning seat was not started: {exc}"
        else:
            got = stop_seat(base, task, launcher, f"its start raised ({exc}) after the program may have admitted it "
                                                   f"(its launcher reported it {found})")
            if got is None:
                return say(f"job {ref(run)}: {planning_words(run)}", 1)
            out = {"status": "failed", "error": got["error"], "t": time.time()}
            words = f"the planning seat of job {ref(run)} failed: {got['error']}"
        with holding(base / ".finalize.lock", 600.0) as mine:  # as every ending, under the lock, the principal's stop first
            if not mine:  # the finisher writes the ending under the lock when it can
                start_finisher(run, base)
                return say(f"job {ref(run)}: {planning_words(run)}", 1)
            if principal_word_first(run, base, task, f"its start raised ({exc}); it was seen to end"):
                return say(f"job {ref(run)}: {planning_words(run)}", 1)
            write(base / "ended.json", out)
        return say(words, 1)
    start_finisher(run, base)
    launched = json.loads((Path(task["records"]) / "launch.json").read_text()) \
        if (Path(task["records"]) / "launch.json").is_file() else {}
    term = (launched.get("orca") or {}).get("terminal")
    how = f"in Orca terminal {term}" if term else "started directly" + (
        f" ({launched['launch_note']})" if launched.get("launch_note") else "")
    return say(f"job {ref(run)}: the planning seat ({task['seat']}, {model}) is planning it, {how}. When it finishes, "
               f"its plan is checked and put at its checkpoint. See: px job status {ref(run)}")


def finish_plan(run: Path, attempt: str) -> int:
    """Detached, after `plan` (or started again by `go` when it was lost): wait for the planning seat, then check its
    plan and put it at its checkpoint (submit, or a re-plan after a send back). It holds .finisher.lock for as
    long as it lives (one finisher at a time; a lost one shows as a free lock); it never starts the seat, only
    reconciles it; and its every outcome is written: ended.json, or not-stopped.json / unknown.json while the seat
    cannot be shown to have ended."""
    import launch
    base = run / "planning" / attempt
    with holding(base / ".finisher.lock", 5.0) as mine:
        if not mine:
            print(f"another finisher holds {base}")
            return 0
        if (base / "ended.json").is_file():
            if (base / STOP_REQUEST).is_file():  # a stop of the principal's that is still pending after the end
                finalize(run, base, {}, {})
            return 0
        write(base / "finisher.json", {"pid": os.getpid(), "t": time.time()})
        task = json.loads((base / "attempt.json").read_text())["task"]
        launcher = launch.real()[task["route"]]
        got = seat_outcome(base, task, launcher)
        if got is not None:
            finalize(run, base, task, got)
    return 0


def seat_outcome(base: Path, task: dict, launcher) -> dict | None:
    """What the planning seat came to, from its launcher: reconciled first (gone: it never started; unknown: kept
    open as unknown.json), then waited on and collected. A wait or collection that raises is not an end: the seat is
    stopped and confirmed. None when the attempt stays open.
    Whatever collect returns (ok, or failed: a route's collect fails while the seat's wrapper still runs),
    the seat must then be seen to have ended, as the driver requires of every piece; if it is not, it is stopped and
    confirmed, and while that cannot be confirmed the attempt stays open (not-stopped.json) and blocks another start.
    Between waits, the principal's stop (stop-request.json) is taken up: the outcome then says so, and finalize applies it."""
    try:
        found, handle = launcher.reconcile(task)
    except Exception as exc:  # noqa: BLE001
        found, handle = "unknown", None
        write(base / "unknown.json", {"why": f"its launcher could not reconcile it ({exc!r})", "t": time.time()})
        return None
    if found == "gone":
        return {"outcome": "failed", "error": "nothing of the planning seat was found: it never started"}
    if found == "unknown":
        write(base / "unknown.json", {"why": "launched, no exit receipt, nothing of it running", "t": time.time()})
        return None
    handle = handle or {"records": Path(task["records"]), "child": None, "execution": task["execution"]}
    try:
        while not launcher.wait(handle, 5):
            if (base / STOP_REQUEST).is_file():
                return {"outcome": "failed", "error": "stopped by the principal", "principal_stop": True}
        got = launcher.collect(handle)
    except Exception as exc:  # noqa: BLE001
        return stop_seat(base, task, launcher, f"its wait or collection failed ({exc!r})")
    if confirm(launcher, task) == "ended":
        return got
    return stop_seat(base, task, launcher, f"it reported a result ({got.get('outcome')}) while something of it was "
                                           "still running, so the result is not accepted")


def finalize(run: Path, base: Path, task: dict, got: dict) -> None:
    """Put the plan at its checkpoint, or record why not: always ended.json, under .finalize.lock (the principal's stop takes the
    same lock, so a stop and a finalisation never cross). Any failure here (a plan that cannot be read, a submit that
    raises) is a recorded, bounded failure, and only while the lock is held. If it cannot be had, nothing is
    finalised and nothing terminal is written: the attempt stays open, its finisher ends, and `px job go` starts the
    finisher again. The principal's stop written down meanwhile is applied first (settle_planning_stop)."""
    import plan as P
    with holding(base / ".finalize.lock", 3600.0) as mine:
        if not mine:
            print(f"{base}: the finalisation lock could not be had within an hour, so nothing was finalised; "
                  f"`px job go {ref(run)}` finishes it", flush=True)
            return
        if got.get("principal_stop"):  # the principal's stop seen before the seat was seen to end: applied now (again, if the principal's stop
            settle_planning_stop(run, base)  # command applied it meanwhile and its end could not be confirmed)
            return
        if principal_word_first(run, base, task, f"it ended after the principal's stop (it came to: {got.get('outcome')}"
                                           + (f", {got['error']}" if got.get("error") else "") + ")"):
            return  # the principal's stop (pending, or applied while the seat could not be confirmed ended) decides
        out = {"status": got.get("outcome"), "error": got.get("error"), "model": got.get("model"),
               "account": got.get("account"), "launch_note": got.get("launch_note"), "t": time.time()}
        # The seat's stop.json is no longer read as the principal's stop: the engine's own stop of the seat (stop_seat)
        # writes it too. The principal's stop is the principal's written record (pending or applied), consulted above.
        if got.get("outcome") != "ok":
            out["status"] = "failed"
        elif (got.get("model"), got.get("account")) != (task["model"], task["account"]):
            out.update(status="failed", error=f"the record attests {got.get('model')} on {got.get('account')}, not "
                                              f"{task['model']} on {task['account']}")
        else:
            try:
                g, path = load_plan(task["output"])
                earlier = (base / "finalizing.json").is_file()  # an earlier finisher died while putting it there
                write(base / "finalizing.json", {"plan": str(path), "plan_sha256": P.sha_file(path), "t": time.time()})
                if task.get("again"):
                    done = earlier and (run / "graph.json").is_file() and \
                        json.loads((run / "graph.json").read_text()) == g
                    out["said"] = show_new_version(run, "re-planned" if done else
                                                   run_driver(["replan", str(run), str(path)]))
                    out["status"] = "re-planned" if out["said"].startswith("waiting at checkpoint") else "refused"
                elif earlier and (run / "graph.json").is_file():  # submitted before: its checkpoint is shown now
                    out["said"] = run_driver(["go", str(run)])
                    out["status"] = "submitted" if out["said"].startswith("waiting at checkpoint") else "refused"
                else:
                    r = P.submit(g, path, run)
                    out.update(status="submitted" if r["ok"] else "refused", said=r["words"])
            except (Exception, SystemExit) as exc:  # noqa: BLE001 - load_plan says a bad plan with SystemExit
                out.update(status="failed", error=f"its plan could not be checked and put at its checkpoint: {exc}")
        write(base / "ended.json", out)
        if out["status"] not in ("submitted", "re-planned"):  # a plan not made is told once (with a notifier only)
            import notice
            notice.tell(run, f"planning-{base.name}", "planning",
                        f"the plan was not made ({out['status']}): {out.get('error') or out.get('said') or 'no words'}. "
                        f"Records: {base}.")


def principal_stop(base: Path) -> dict | None:
    """The principal's stop of this planning attempt, as the principal gave it (who, when, the principal's words): pending (stop-request.json)
    or applied (stop-request.applied.json). None when the principal gave none. A record that cannot be read is still the principal's stop."""
    for name in (STOP_REQUEST, STOP_APPLIED):
        f = base / name
        if f.is_file():
            try:
                return json.loads(f.read_text() or "{}")
            except ValueError:
                return {"by": "the principal", "unreadable": str(f)}
    return None


def principal_word_first(run: Path, base: Path, task: dict, seat: str) -> bool:
    """By whoever holds .finalize.lock, before it writes any other ending of a planning attempt whose seat has
    been seen to end: the principal's stop decides. An ending already written, or the principal's stop still pending, is settled; the principal's stop
    already applied (while the seat's end could not be confirmed) closes the attempt as stopped by the principal. True when it
    decided; False when the principal gave no stop and nothing has ended it."""
    if (base / "ended.json").is_file() or (base / STOP_REQUEST).is_file():
        settle_planning_stop(run, base)
        return True
    asked = principal_stop(base)
    if asked is None:
        return False
    close_as_stopped(run, base, task, asked, seat)
    return True


def plan_put(run: Path, base: Path, task: dict) -> bool:
    """Whether a finalisation of this attempt that did not finish (finalizing.json, no ending) had already put its plan
    at the checkpoint. When that cannot be told, it is taken as put, so that the principal's stop stops the job too."""
    if not (base / "finalizing.json").is_file() or not (run / "graph.json").is_file():
        return False
    if not task.get("again"):  # a new job has no plan but the one its planning attempt put there
        return True
    try:
        plan_file = json.loads((base / "finalizing.json").read_text())["plan"]
        return json.loads((run / "graph.json").read_text()) == json.loads(Path(plan_file).read_text())
    except (OSError, ValueError, KeyError, TypeError):
        return True


def stop_the_job(run: Path, words: str) -> str:
    """The principal's stop of a job whose plan is at its checkpoint: the driver's stop."""
    import driver, launch
    try:
        launchers = launch.real()
    except ImportError:
        launchers = launch.REAL
    return driver.stop(run, launchers, words)


def close_as_stopped(run: Path, base: Path, task: dict, asked: dict, seat: str) -> str:
    """The ending of a planning attempt the principal's stop reached, once its seat is seen to have ended: "stopped by the
    principal", with who gave it and when, whatever the seat came to (`seat`); its result is never put at the
    checkpoint. If a finalisation that did not finish had already put the plan there, the job is stopped first, as
    the principal's stop of a plan at its checkpoint is. The caller holds .finalize.lock."""
    said = f"the planning seat of job {ref(run)} is stopped"
    out = {"status": "stopped", "error": "stopped by the principal", "by": asked.get("by") or "the principal",
           "asked_t": asked.get("t"), "seat": seat}
    if plan_put(run, base, task):
        out["job_stopped"] = stop_the_job(run, str(asked.get("words") or ""))
        said += ("; a finalisation that did not finish had already put its plan at the checkpoint, so the job is "
                 f"stopped too: {out['job_stopped']}")
    write(base / "ended.json", {**out, "t": time.time()})
    return said


def settle_planning_stop(run: Path, base: Path) -> str | None:
    """The principal's stop of the planning seat, written down (stop-request.json), applied by whoever holds
    .finalize.lock (the caller): the principal's stop command, the finisher, or `go`. None when there is nothing to apply. Before
    the attempt has ended, the seat is stopped and confirmed: ended.json "stopped" (close_as_stopped), or
    not-stopped.json while that cannot be confirmed (the attempt stays open; the principal's record is kept, applied, and is
    applied again by the principal's next stop, by `go`, or by the finisher, and decides the ending whenever the seat is seen to
    end). After it has ended, a plan already put at its checkpoint is stopped as the job (the driver's stop); any
    other end needs nothing more. Then the request is filed as applied (stop-request.applied.json), with what was
    done."""
    import launch
    req = base / STOP_REQUEST
    pending, ended = req.is_file(), (base / "ended.json").is_file()
    if not pending and (ended or not (base / STOP_APPLIED).is_file()):
        return None
    asked = principal_stop(base) or {}
    if not ended:
        task = json.loads((base / "attempt.json").read_text())["task"]
        launcher = launch.real()[task["route"]]
        try:
            launcher.stop(task)
        except Exception:  # noqa: BLE001 - the confirmation tells
            pass
        state = confirm(launcher, task)
        if state == "ended":
            said = close_as_stopped(run, base, task, asked, "it was stopped on the principal's word and has ended")
        else:
            left = left_words(launcher, task)
            write(base / "not-stopped.json", {"why": "the principal's stop", "stop_confirmed": state, "still_running": left,
                                              "t": time.time()})
            said = (f"the planning seat of job {ref(run)} is stopped; it could not be confirmed ended (its launcher "
                    f"reports it {state}" + (f": {left}" if left else "") + "), and it may still be running. Your "
                    "stop is kept: whenever it is seen to end, it ends as stopped by you")
    else:
        ended = json.loads((base / "ended.json").read_text())
        if ended.get("status") in ("submitted", "re-planned") and (run / "graph.json").is_file():
            said = stop_the_job(run, str(asked.get("words") or ""))  # it ended while the principal's stop waited its turn
        else:
            said = (f"the planning of job {ref(run)} had already ended ({ended.get('status')}); your stop changes "
                    "nothing more")
    if pending:
        write(req, {**asked, "applied": said, "applied_t": time.time()})
        os.replace(req, base / STOP_APPLIED)
    else:  # the principal's stop, applied before and not confirmed, applied again
        write(base / STOP_APPLIED, {**asked, "applied_again": said, "applied_again_t": time.time()})
    return said


def settle_pending(run: Path) -> str | None:
    """A stop of the principal's written down for a planning attempt that has ended since, still waiting to be applied
    (its stop command could not have the lock, and the finisher ended): applied now, under the lock. None when there
    is none; words saying it is still pending when the lock cannot be had."""
    for a in sorted((run / "planning").glob("attempt-*")):
        if (a / STOP_REQUEST).is_file() and (a / "ended.json").is_file():
            with holding(a / ".finalize.lock", 5.0) as mine:
                said = settle_planning_stop(run, a) if mine else (
                    f"job {ref(run)}: your stop is written down and pending ({a / STOP_REQUEST}): the plan's "
                    "finalisation still holds its lock; nothing else is done until it is applied")
            if said:
                return said
    return None


def planning_words(run: Path) -> str:
    words = planning_state(run)
    attempts = sorted((run / "planning").glob("attempt-*"))
    if attempts and (attempts[-1] / STOP_REQUEST).is_file():
        words += (f". Your stop of it is written down and pending ({attempts[-1] / STOP_REQUEST}); it is applied as "
                  f"soon as the plan's finalisation lets go (by its finisher, or `px job go {ref(run)}`, or "
                  f"`px job stop {ref(run)}` again)")
    return words


def planning_state(run: Path) -> str:
    attempts = sorted((run / "planning").glob("attempt-*"))
    if not attempts:
        return ""
    a = attempts[-1]
    task = json.loads((a / "attempt.json").read_text())["task"] if (a / "attempt.json").is_file() else {}
    if (a / "ended.json").is_file():
        e = json.loads((a / "ended.json").read_text())
        return (f"planning ({a.name}, {task.get('model')}): {e.get('status')}"
                + (f": {e['error']}" if e.get("error") else "") + (f". {e['said']}" if e.get("said") else ""))
    # The journal decides what is said, never the absence of an ending alone
    job = ref(a.parent.parent)
    if (a / "not-stopped.json").is_file():
        x = json.loads((a / "not-stopped.json").read_text())
        return (f"planning ({a.name}): the planning seat could not be stopped and may still be running"
                + (f" ({x['still_running']})" if x.get("still_running") else "") + f"; {x.get('why', '')}. "
                f"`px job stop {job}` tries again; `px job retry {job} planning` closes it on your word")
    if (a / "unknown.json").is_file():
        return (f"planning ({a.name}): what became of the planning seat cannot be told (launched, no exit receipt, "
                f"nothing of it running). Nothing starts for it again unless you say so: px job retry {job} planning")
    ended = (a / "engine/exit.json").is_file()  # the seat's own exit receipt (its launcher writes it)
    if lock_held(a / ".finisher.lock"):
        if ended:
            return f"planning ({a.name}): the planning seat has ended; its plan is being checked and put at its checkpoint"
        launched = json.loads((a / "engine/launch.json").read_text()) if (a / "engine/launch.json").is_file() else {}
        term = (launched.get("orca") or {}).get("terminal")
        return (f"planning ({a.name}): the planning seat ({task.get('seat')}, {task.get('model')}) is working"
                + (f" in Orca terminal {term}" if term else ""))
    return (f"planning ({a.name}): the planning seat " + ("has ended" if ended else "was started and may still be working")
            + f", but its finisher is not running, so its plan has not been put at its checkpoint. `px job go {job}` "
            "finishes it (the seat is not started again)")


# ---- the verbs -------------------------------------------------------------------------------------------------
def one_status(run: Path) -> str:
    import notice
    untold = notice.untold(run)
    told = f" The room was not told of: {'; '.join(untold)}." if untold else ""  # a lost notice, visible
    planning = planning_words(run)
    if not (run / "state.json").is_file():
        return (planning or "nothing yet: no plan and no planning seat") + told
    import driver, launch
    said = driver.Run(run, launch.REAL).status()
    return said + (f" ({planning})" if planning_open(run) else "") + told


def waiting(args: list) -> int:
    """Read only: (job, version) for every job whose checkpoint waits for the principal's answer."""
    import driver, launch
    found = []
    for run in sorted(p for p in home.jobs().glob("*") if p.is_dir()) if home.jobs().is_dir() else []:
        if not ((run / "graph.json").is_file() and (run / "state.json").is_file()):
            continue
        r = driver.Run(run, launch.REAL)
        saved = r.load()
        if saved is None or saved["next"] is None or saved["state"]["sent_back"]:
            continue
        events = r.rec.events()
        cur = r.current(events)
        if cur is not None and not r.answered(cur, events):
            found.append({"job": run.name, "version": cur["version"]})
    if "--json" in args:
        print(json.dumps({"waiting": found}, indent=1))
    else:
        print("\n".join(f"{x['job']} {x['version']}" for x in found) or "no job is waiting for your answer")
    return 0


def status(args: list) -> int:
    if args:
        return say(one_status(folder(args[0])))
    runs = sorted(p for p in home.jobs().glob("*") if p.is_dir()) if home.jobs().is_dir() else []
    return say("\n".join(f"{p.name}: {one_status(p)}" for p in runs) or f"no jobs in {home.jobs()}")


def go(args: list) -> int:
    if not args:
        return say("usage: px job go ID [--wait]", 2)
    run = folder(args[0])
    if attempt := planning_open(run):  # the planning seat's job has no plan yet; its finisher may be lost
        base = run / "planning" / attempt
        if lock_held(base / ".finisher.lock"):
            return say(f"job {ref(run)}: {planning_words(run)}", 1)
        if principal_stop(base) is not None:  # the principal's stop is on record (pending, or applied and not confirmed): it
            with holding(base / ".finalize.lock", 5.0) as mine:  # is applied (again), never a finisher that submits
                said = settle_planning_stop(run, base) if mine else None
            return say(f"job {ref(run)}: your stop of its planning seat is on record, so it was applied: {said}" if said
                       else f"job {ref(run)}: {planning_words(run)}", 0 if not planning_open(run) else 1)
        if (base / "not-stopped.json").is_file() or (base / "unknown.json").is_file():
            return say(f"job {ref(run)}: {planning_words(run)}", 1)
        start_finisher(run, base)
        return say(f"job {ref(run)}: the planning seat's finisher was not running, so it is started again; it waits for "
                   f"the seat and puts its plan at its checkpoint. The seat itself is not started again. See: px job "
                   f"status {ref(run)}")
    if (said := settle_pending(run)) is not None:  # the principal's stop of the planning, still pending, comes first
        return say(said, 1)
    if "--wait" in args:
        return driver_main(["go", str(run)])
    n = len(list(run.glob("go-*.console.log"))) + 1
    log = run / f"go-{n}.console.log"
    with log.open("ab") as out:
        p = subprocess.Popen([home.python(), "-I", "-B", str(HERE / "driver.py"), "go", str(run)], stdout=out,
                             stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True, cwd=run)
    (run / f"go-{n}.pid").write_text(str(p.pid))
    time.sleep(3)
    if p.poll() is not None:
        return say(log.read_text(errors="replace").strip() or f"the go ended at once (status {p.returncode})")
    return say(f"job {ref(run)} goes on in the background (driver {p.pid}; its words go to {log}). "
               f"See: px job status {ref(run)}. Stop it: px job stop {ref(run)}")


def stop(args: list) -> int:
    if not args:
        return say("usage: px job stop ID [WORDS]", 2)
    run = folder(args[0])
    if attempt := planning_open(run):
        base = run / "planning" / attempt
        # The principal's stop and the finalisation take turns (.finalize.lock): a plan being put at its checkpoint is
        # finished first, and then the principal's stop is the job's stop; otherwise the seat is stopped before it can be.
        # It is written down first, and applied only by whoever holds the lock; without it, nothing terminal
        # is written and nothing is signalled: it is pending, and the finisher or the next go applies it.
        write(base / STOP_REQUEST, {"by": "the principal", "words": " ".join(args[1:]), "t": time.time()})
        with holding(base / ".finalize.lock", 600.0) as turn:
            said = settle_planning_stop(run, base) if turn else None
        if not turn:
            return say(f"your stop of job {ref(run)} is written down and pending ({base / STOP_REQUEST}): its plan was "
                       "still being put at its checkpoint after ten minutes, so it was not applied yet. It is applied "
                       f"as soon as that lets go (by its finisher, or `px job go {ref(run)}`). See: px job status "
                       f"{ref(run)}", 1)
        if said is None:  # applied meanwhile by the finisher, which held the lock
            said = (json.loads((base / "stop-request.applied.json").read_text()).get("applied")
                    if (base / "stop-request.applied.json").is_file() else "") or "your stop was applied"
        return say(said)
    if (said := settle_pending(run)) is not None:
        return say(said)
    if not (run / "graph.json").is_file():
        return say(f"job {ref(run)} has nothing running to stop")
    return driver_main(["stop", str(run), *args[1:]])


def answer(args: list) -> int:
    if len(args) < 3:
        return say("usage: px job answer ID vN approve | vN send back YOUR WORDS | vN stop", 2)
    return driver_main(["answer", str(folder(args[0])), *args[1:]])


def submit(args: list) -> int:
    import plan as P
    if not args:
        return say("usage: px job submit PLAN.json [--id ID]", 2)
    g, path = load_plan(args[0])
    run = folder(args[args.index("--id") + 1] if "--id" in args else new_id(str(g.get("job", "plan"))), must_exist=False)
    if (run / "graph.json").exists():
        return say(f"job {ref(run)} has a plan already: use `px job replan {ref(run)} PLAN.json`", 1)
    r = P.submit(g, path, run)
    return say(r["words"], 0 if r["ok"] else 1)


def show_new_version(run: Path, said: str) -> str:
    """After a re-plan, the new version is shown at once (a go at an unanswered checkpoint only shows the page and
    starts nothing), so that the principal can answer it."""
    return run_driver(["go", str(run)]) if said.startswith("re-planned") else said


def replan(args: list) -> int:
    if len(args) < 2:
        return say("usage: px job replan ID PLAN.json", 2)
    run = folder(args[0])
    said = show_new_version(run, run_driver(["replan", str(run), str(Path(args[1]).expanduser().resolve())]))
    return say(said, 0 if said.startswith("waiting at checkpoint") else 1)


def show(args: list) -> int:
    import plan as P
    if not args:
        return say("usage: px job show PLAN.json | ID", 2)
    p = Path(args[0]).expanduser()
    if p.is_file():
        return P.main(["show", str(p.resolve())])
    run = folder(args[0])
    pages = sorted((run / "checkpoints").glob("v*/checkpoint.html"), key=lambda x: int(x.parent.name[1:]))
    return say(str(pages[-1]) if pages else f"job {ref(run)} has no page yet")


def retry(args: list) -> int:
    if len(args) != 2:
        return say("usage: px job retry ID NODE | px job retry ID planning", 2)
    run = folder(args[0])
    if args[1] == "planning":  # the principal's word on a planning seat that could not be stopped or whose fate is unknown
        import launch
        attempt = planning_open(run)
        if not attempt:
            return say(f"refused: job {ref(run)} has no open planning attempt", 1)
        base = run / "planning" / attempt
        if lock_held(base / ".finisher.lock") and not ((base / "not-stopped.json").is_file() or (base / "unknown.json").is_file()):
            return say(f"refused: its finisher is waiting for the planning seat; stop it first (px job stop {ref(run)})", 1)
        task = json.loads((base / "attempt.json").read_text())["task"]
        launcher = launch.real()[task["route"]]
        try:
            launcher.stop(task)
        except Exception:  # noqa: BLE001
            pass
        state = confirm(launcher, task)
        write(base / "ended.json", {"status": "abandoned", "by": "the principal", "stopped_again": state, "t": time.time()})
        return say(f"the planning attempt {attempt} of job {ref(run)} is closed on your word; the seat was stopped again "
                   + ("and has ended" if state == "ended" else f"and its launcher reports it {state}"))
    return driver_main(["retry", str(run), args[1]])


# ---- the apply gate: anything running or not yet accounted for, read only ---------------------------
def receipts(rec: Path) -> list:
    """What an execution's records hold, in words: its launcher's and its session's receipts."""
    said = []
    launched = json.loads((rec / "launch.json").read_text()) if (rec / "launch.json").is_file() else None
    if launched is not None:
        said.append("launch record")
        if (launched.get("hermes") or {}).get("session"):
            said.append(f"Hermes session {launched['hermes']['session']}")
        if (launched.get("orca") or {}).get("terminal"):
            said.append(f"Orca terminal {launched['orca']['terminal']}")
    for f, words in (("exit.json", "exit receipt"), ("stop.json", "stop record"), ("stopped.json", "stop confirmation")):
        if (rec / f).is_file():
            said.append(words)
    stopped = json.loads((rec / "stopped.json").read_text()) if (rec / "stopped.json").is_file() else {}
    if stopped and not stopped.get("confirmed_ended", True):
        said.append(f"its stop was not confirmed: {stopped.get('still_running')}")
    return said or ["no launcher record"]


def observed(rec: Path, route: str | None) -> tuple[str, list]:
    """One execution as its route's own observer sees it (routes.Route.observe, read only: it starts, stops,
    signals, interrupts and writes nothing; reconcile's after_stop is not part of it): ("gone" | "finished" |
    "running" | "unknown", [what still runs, in words]). It covers what the route's reconcile covers: the wrapper and
    the Orca runner by exact identity, the agent's process group and what remains of it, the processes it started
    outside the group (procs.json), any process carrying this execution's custody mark wherever it is, processes in
    its work folder that are not shown to be anyone else's, a Hermes turn or background process, an Orca terminal. A
    process table that cannot be read completely is "could not be observed" and counts as running. It needs neither
    Burr nor engine.json (the gate sets home.READ_ONLY_GATE)."""
    import routes as R
    launch = R.read_json(rec / "launch.json") or {}
    cls = R.ROUTE_CLASSES.get(launch.get("route") or route or "", R.Route)
    return cls(**(launch.get("route_config") or {})).observe(rec, write=False)


def open_items(run: Path) -> list:
    """Every execution of one job that is running or not accounted for: (what, folder, why, receipts)."""
    items = []
    if lock_held(run / ".lock"):
        items.append(("the run", run, "a driver or another command holds it now", []))
    if (run / "stop-request.json").is_file():
        items.append(("the principal's stop", run / "stop-request.json", "written down and not yet applied", []))
    pieces = sorted((run / "work").glob("*/*/attempt-*")) if (run / "work").is_dir() else []
    seats = sorted((run / "planning").glob("attempt-*")) if (run / "planning").is_dir() else []
    for a in seats:
        if (a / STOP_REQUEST).is_file():
            items.append(("the principal's stop of the planning seat", a / STOP_REQUEST, "the principal's stop, written down and not yet "
                          "applied (its lock could not be had)", []))
    for a, what in [(a, f"piece {a.parent.parent.name}") for a in pieces] + [(a, "planning seat") for a in seats]:
        rec = a / "engine"
        if not ((a / "attempt.json").is_file() or (rec / "launch.json").is_file()):
            continue  # nothing was handed to a launcher
        task = (json.loads((a / "attempt.json").read_text()) if (a / "attempt.json").is_file() else {}).get("task") or {}
        try:
            state, alive = observed(rec, task.get("route"))
        except Exception as exc:  # noqa: BLE001 - what cannot be observed is not accounted for
            state, alive = "unknown", [f"its records could not be observed ({exc!r})"]
        if not (a / "ended.json").is_file():
            why = ("it could not be stopped (not-stopped.json)" if (a / "not-stopped.json").is_file() else
                   "what became of it cannot be told (unknown.json)" if (a / "unknown.json").is_file() else
                   "a stop of it was begun and not confirmed (stopping.json)" if (a / "stopping.json").is_file() else
                   ("its finisher is waiting for it" if lock_held(a / ".finisher.lock") else
                    "its finisher is not running") if what == "planning seat" else
                   "begun and not closed: its driver ended (or still runs) before it was accounted for")
            items.append((what, a, why, receipts(rec) + [f"still running: {x}" for x in alive]))
            continue
        ended = json.loads((a / "ended.json").read_text())
        if alive:
            items.append((what, a, "closed, but what its records name still runs: " + "; ".join(alive), receipts(rec)))
        elif ended.get("status") == "abandoned" and ended.get("stopped_again") != "ended" and \
                state not in ("finished", "gone"):  # closed on the principal's word while its stop was not confirmed
            items.append((what, a, f"closed on the principal's word (retry) while its stop was not confirmed (" + str(
                ended.get("stopped_again") or "no confirmation recorded") + f"), and its end is still not shown: its "
                f"records say {state} (launched, no exit receipt); it counts until its end is shown or a person has "
                "accounted for it", receipts(rec)))
    return items


def unresolved(args: list) -> int:
    """Read only: is any workflow or planning execution of this home running or not yet accounted for? It
    answers from the recorded attempts and their launcher and session receipts, never from the absence of a driver
    process (the engine's agents outlive their driver on purpose): every job under {state}/jobs (each piece's attempts
    and each planning attempt: begun and not closed, not stopped, unknown, a stop begun and not confirmed, or closed
    while a recorded process or Hermes turn still runs), a run held by a driver, a stop not yet applied; and every job
    folder of the earlier engine under {home}/state/engine/jobs, which this engine cannot read and so counts until it
    is accounted for under that engine. It writes nothing and starts nothing. Exit 0: none; 1: some (each named).
    Each execution is looked at through its route's own read-only observer (observed), so the gate sees
    what the route sees, including processes that left the agent's group and a process table that cannot be read
    (which blocks); an attempt closed on the principal's word (retry) while its stop was not confirmed counts until its end is
    shown; a stop of the planning seat written down and not yet applied counts too."""
    was, home.READ_ONLY_GATE = home.READ_ONLY_GATE, True  # no engine.json, also for routes' observer
    try:
        return gate(args)
    finally:
        home.READ_ONLY_GATE = was


def gate(args: list) -> int:
    as_json = "--json" in args
    found = []
    jobs = home.jobs()
    for run in sorted(p for p in jobs.glob("*") if p.is_dir()) if jobs.is_dir() else []:
        try:
            items = open_items(run)
        except Exception as exc:  # noqa: BLE001 - records that cannot be read are not accounted for
            items = [("its records", run, f"cannot be read ({exc!r}), so it is not accounted for", [])]
        found += [{"job": run.name, "what": w, "folder": str(f), "why": y, "receipts": r} for w, f, y, r in items]
    earlier = home.home() / "state/engine/jobs"
    for old in sorted(p for p in earlier.glob("*") if p.is_dir()) if earlier.is_dir() else []:
        found.append({"job": old.name, "what": "a job of the earlier engine", "folder": str(old), "receipts": [],
                      "why": "this engine cannot read its records; it counts until it is accounted for under the "
                             "engine that made it and moved out of this folder"})
    if as_json:
        print(json.dumps({"home": str(home.home()), "unresolved": found}, indent=1, ensure_ascii=False))
    elif not found:
        print(f"nothing unresolved: no workflow or planning execution of {home.home()} is running or unaccounted for")
    else:
        for x in found:
            print(f"{x['job']}: {x['what']} ({x['folder']}): {x['why']}" + (f" [{'; '.join(x['receipts'])}]" if x["receipts"] else ""))
        print(f"{len(found)} unresolved: resolve each under the engine that made it before an apply")
    return 1 if found else 0


def main(argv: list) -> int:
    if sys.flags.optimize or not sys.flags.isolated or not sys.dont_write_bytecode:
        sys.exit("run the engine with its interpreter as -I -B, unoptimized (px job does this)")
    if not argv or argv[0] in ("-h", "--help", "help"):
        return say(__doc__)
    verb, args = argv[0], argv[1:]
    if verb in REPLACED:
        return say(REPLACED[verb], 2)
    if verb == "unresolved":  # before anything reads engine.json: the apply gate runs whatever engine.json holds
        return unresolved(args)
    if verb == "_finish-plan":
        return finish_plan(Path(args[0]), args[1])
    import plan as P
    verbs = {"plan": plan, "status": status, "go": go, "resume": go, "stop": stop, "answer": answer,
             "submit": submit, "replan": replan, "show": show, "retry": retry, "unresolved": unresolved, "waiting": waiting,
             "check": lambda a: P.main(["check", *a]), "dry-run": lambda a: P.main(["dry-run", *a]),
             "catalogue": lambda a: P.main(["catalogue", *a])}
    if verb not in verbs:
        return say(__doc__, 2)
    return verbs[verb](args)


if __name__ == "__main__":
    # px job runs this with whatever interpreter px runs with; the engine runs with the one the home names (it has Burr).
    # `unresolved` needs neither Burr nor engine.json (the apply gate runs before an apply and after an undo).
    want = sys.executable if sys.argv[1:2] == ["unresolved"] else home.python()
    if os.path.abspath(want) != os.path.abspath(sys.executable) and os.environ.get("PRAXIS_ENGINE_HANDED") != "1":
        os.environ["PRAXIS_ENGINE_HANDED"] = "1"
        os.execv(want, [want, "-I", "-B", str(Path(__file__).resolve()), *sys.argv[1:]])
    sys.exit(main(sys.argv[1:]))
