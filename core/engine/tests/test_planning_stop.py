"""The principal's stop of the planning seat, at every moment: the engine's actual functions
(seat_outcome, settle_planning_stop, finalize, and the verbs that reach them), called in memory with a double for the
planning seat's launcher. Nothing real is started (the fake programs are first on PATH all the same) and no credential
file is named.

    PYTHON -I -B core/engine/tests/test_planning_stop.py [NAME ...]               (the engine's interpreter, with Burr)
    PYTHON -I -B core/engine/tests/test_planning_stop.py --core DIR [NAME ...]    against another copy of core/engine (one
                                                                            without the correction fails t1)
Outputs: PRAXIS_ENGINE_TEST_OUT/planning-stop/<core>/<test>.json.
"""
import contextlib, io, json, os, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARGS = sys.argv[1:]
CORE = Path(ARGS[ARGS.index("--core") + 1]).resolve() if "--core" in ARGS else HERE.parent
ONLY = {a for i, a in enumerate(ARGS) if a != "--core" and (i == 0 or ARGS[i - 1] != "--core")}
sys.path.insert(0, str(HERE))
import testhome  # noqa: E402

ROOT = testhome.out_root() / "planning-stop-home"
OUT = testhome.out_root() / "planning-stop" / ("live" if CORE == HERE.parent else CORE.parent.parent.name)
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
import job, plan as P  # noqa: E402,E401

SMALL = json.loads((CORE / "examples/research-small.json").read_text())
SMALL["settings"]["ledger"] = "off"
CAT = json.loads((CORE / "examples/catalogue.json").read_text())
REQ = "stop-request.json"
APPLIED = "stop-request.applied.json"


class Killed(BaseException):
    """A process killed at this point: nothing after it runs, and nothing catches it."""


# ---- the double ---------------------------------------------------------------------------------------------------
class Seat:
    """An in-memory launcher for the planning seat (an in-memory double, with a hook in collect). start admits it
    (launch.json) and it runs, unless `finished` (it has ended by itself, its exit receipt written); wait says done at
    once (`done`) or not; collect runs `on_collect` (another command acting meanwhile) and returns `result`; stop
    writes the seat's stop.json and ends it unless `stubborn`; reconcile says running while it runs, else finished."""

    def __init__(self, result=None, stubborn=False, done=True, output=None, finished=False):
        self.result, self.stubborn, self.done, self.output = result, stubborn, done, output
        self.finished, self.on_collect, self.on_stop = finished, None, None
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

    def end(self, task):
        """The seat's remaining process ends by itself."""
        self.alive[task["execution"]] = False

    def wait(self, h, seconds):
        self.calls.append(("wait", h["execution"]))
        if self.done or self.count("wait") > 400:  # never waits for ever: a test must not hang
            return True
        time.sleep(min(seconds, 0.05))
        return False

    def collect(self, h):
        self.calls.append(("collect", h["execution"]))
        task = h.get("task") or json.loads((Path(h["records"]).parent / "attempt.json").read_text())["task"]
        if self.on_collect:
            self.on_collect(task)
        return dict(self.result or {"outcome": "ok", "output": task["output"], "model": task["model"],
                                    "account": task["account"]})

    def stop(self, task):
        self.calls.append(("stop", task["execution"]))
        if self.on_stop:
            self.on_stop(task)
        (Path(task["records"]) / "stop.json").write_text(json.dumps({"execution": task["execution"]}))
        if not self.stubborn:
            self.alive[task["execution"]] = False

    def reconcile(self, task):
        e = task["execution"]
        self.calls.append(("reconcile", e))
        if e not in self.alive:
            return "gone", None
        return (("running" if self.alive[e] else "finished"),
                {"execution": e, "records": Path(task["records"]), "task": task})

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
        except Killed:
            code = "killed"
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
        quiet(job.plan, [str(request), "--id", name])
    run = H.jobs() / name
    return run, run / "planning/attempt-1"


class Submits:
    """P.submit's stand-in: counts its calls and writes what a submit leaves (the plan and its catalogue)."""

    def __init__(self, before=None):
        self.calls, self.before = [], before

    def __call__(self, g, path, run):
        self.calls.append(str(run))
        if self.before:
            self.before()
        run.mkdir(parents=True, exist_ok=True)
        (run / "catalogue.json").write_text(json.dumps(CAT))
        (run / "graph.json").write_text(json.dumps(SMALL))
        return {"ok": True, "words": f"Submitted: job {run.name}"}


class JobStops:
    """driver.stop's stand-in (the principal's stop of a job whose plan is at its checkpoint): its calls are counted."""

    def __init__(self):
        self.calls = []

    def __call__(self, run, launchers_, words):
        self.calls.append((str(run), words))
        return f"job {Path(run).name} is stopped (made up)"


def stopped_by_principal(a, run):
    """The required end of the principal's stop: closed as stopped by the principal, after its seat was seen to end; no plan at the checkpoint."""
    e = read(a / "ended.json") or {}
    return e.get("status") == "stopped" and "principal" in str(e.get("error")) and not (run / "graph.json").is_file() \
        and not job.planning_open(run)


def ends(c, key, a, run, sub, stops=None):
    c[f"{key}_ended"], c[f"{key}_status"] = read(a / "ended.json"), job.one_status(run)
    c[f"{key}_files"] = sorted(p.name for p in a.iterdir() if p.is_file())
    c[f"{key}_submits"] = list(sub.calls)
    if stops is not None:
        c[f"{key}_job_stops"] = list(stops.calls)


def principal_stop_now(run, c, key):
    """The principal's `px job stop ID WORDS`, run now in this process (the actual verb)."""
    c[f"{key}_principal_stop"] = quiet(job.stop, [run.name, "stop", "the", "planning"])


# ---- 1. the principal's stop applied and not confirmed; the seat ends later -----------------------------------------
def t1_principal_stop_survives():
    """An interleaving, with the actual functions: the finisher is collecting; the principal's stop is applied but the
    seat's end cannot yet be confirmed (not-stopped.json, the principal's request filed as applied); the seat's remaining process
    then ends and collection returns its earlier successful result; confirmation now succeeds. The attempt must close
    as stopped by the principal, and its plan must not be put at the checkpoint. Then the same with recovery: the finisher is
    killed after the principal's stop was applied, the seat ends later, and the attempt is recovered (by `go`, and by a new
    finisher)."""
    c = {}
    # a. the plain case
    d = Seat(output=json.dumps(SMALL))
    run, a = planning_job("ps-principal-case", d)
    sub = Submits()

    def meanwhile(task):  # the principal's stop, while the finisher is in collect: applied, not confirmed; then the seat ends
        d.stubborn = True
        principal_stop_now(run, c, "a")
        c["a_after_principal_stop"] = sorted(p.name for p in a.iterdir() if p.is_file())
        d.stubborn = False
        d.end(task)
    d.on_collect = meanwhile
    with patched(launch, "REAL", launchers(d)), patched(P, "submit", sub):
        c["a_finish"] = quiet(job.finish_plan, run, "attempt-1")
    ends(c, "a", a, run, sub)
    c["assert_a_reproduced_principal_stop_applied_unconfirmed"] = "not-stopped.json" in c["a_after_principal_stop"] and \
        APPLIED in c["a_after_principal_stop"] and "ended.json" not in c["a_after_principal_stop"]
    c["assert_a_not_submitted"] = not sub.calls and (c["a_ended"] or {}).get("status") != "submitted"
    c["assert_a_closed_as_stopped_by_principal"] = stopped_by_principal(a, run)
    c["assert_a_status_does_not_say_submitted"] = "submitted" not in c["a_status"]
    # b. recovery: the finisher is killed after the principal's stop was applied (unconfirmed); the seat then ends by itself
    for how in ("go", "new-finisher"):
        key = f"b_{how.replace('-', '_')}"
        d = Seat(output=json.dumps(SMALL))
        run, a = planning_job(f"ps-principal-case-recovered-by-{how}", d)
        sub = Submits()

        def killed(task, run=run, d=d, key=key):
            d.stubborn = True
            principal_stop_now(run, c, key)
            raise Killed()
        d.on_collect = killed
        with patched(launch, "REAL", launchers(d)), patched(P, "submit", sub):
            c[f"{key}_finish"] = quiet(job.finish_plan, run, "attempt-1")
            d.stubborn, d.on_collect = False, None
            d.alive[f"plan-{run.name}-a1"] = False  # the seat ends after its finisher was killed
            popen = []
            if how == "go":
                with patched(job.subprocess, "Popen", lambda *x, **k: popen.append(x) or Proc()):
                    c[f"{key}_go"] = quiet(job.go, [run.name])
                if popen:  # the finisher go started (a stand-in): it runs now
                    c[f"{key}_finisher_started_by_go"] = quiet(job.finish_plan, run, "attempt-1")
            else:
                c[f"{key}_new_finisher"] = quiet(job.finish_plan, run, "attempt-1")
        ends(c, key, a, run, sub)
        c[f"assert_{key}_not_submitted"] = not sub.calls
        c[f"assert_{key}_recovered_as_stopped_by_principal"] = stopped_by_principal(a, run)
    return record("t1_principal_stop_survives", c)


# ---- 2. the principal's stop at each moment, and a crash between its record and its application ------------------------------
def t2_moments():
    c = {}
    # a. before the seat has output: applied and confirmed at once
    d = Seat(done=False)
    run, a = planning_job("ps-before-output", d)
    sub = Submits()
    with patched(launch, "REAL", launchers(d)), patched(P, "submit", sub):
        principal_stop_now(run, c, "a")
        c["a_finish"] = quiet(job.finish_plan, run, "attempt-1")
    ends(c, "a", a, run, sub)
    c["assert_a_before_output_stopped_by_principal"] = stopped_by_principal(a, run) and not sub.calls
    # b. before output, not confirmed at first; the seat ends (with no plan) and its finisher closes it
    d = Seat(done=False, stubborn=True)
    run, a = planning_job("ps-before-output-unconfirmed", d)
    sub = Submits()
    with patched(launch, "REAL", launchers(d)), patched(P, "submit", sub):
        principal_stop_now(run, c, "b")
        d.stubborn, d.done = False, True
        d.end(json.loads((a / "attempt.json").read_text())["task"])
        c["b_finish"] = quiet(job.finish_plan, run, "attempt-1")
    ends(c, "b", a, run, sub)
    c["assert_b_before_output_unconfirmed_then_ended_is_stopped_by_principal"] = stopped_by_principal(a, run) and not sub.calls
    # c. after output and before finalisation: the seat has ended with its plan; its finisher has not finalised yet
    d = Seat(output=json.dumps(SMALL), finished=True)
    run, a = planning_job("ps-after-output", d)
    sub = Submits()
    with patched(launch, "REAL", launchers(d)), patched(P, "submit", sub):
        principal_stop_now(run, c, "c")
        c["c_finish"] = quiet(job.finish_plan, run, "attempt-1")
    ends(c, "c", a, run, sub)
    c["assert_c_after_output_before_finalisation_stopped_by_principal"] = stopped_by_principal(a, run) and not sub.calls
    # d. during finalisation, the finalisation first: it holds the lock and puts the plan at its checkpoint; the principal's stop
    #    waits its turn, and is then the job's stop
    d = Seat(output=json.dumps(SMALL), finished=True)
    run, a = planning_job("ps-during-finalisation-it-first", d)
    in_submit, stop_written = threading.Event(), threading.Event()
    sub, stops, res = Submits(before=lambda: (in_submit.set(), stop_written.wait(60))), JobStops(), {}
    buf = io.StringIO()
    with patched(launch, "REAL", launchers(d)), patched(P, "submit", sub), patched(driver, "stop", stops), \
            contextlib.redirect_stdout(buf):
        fin = threading.Thread(target=lambda: res.__setitem__("finish", job.finish_plan(run, "attempt-1")))
        fin.start()
        in_submit.wait(60)
        stopper = threading.Thread(target=lambda: res.__setitem__("stop", job.stop([run.name, "stop", "it"])))
        stopper.start()
        until = time.time() + 30
        while not (a / REQ).is_file() and time.time() < until:
            time.sleep(0.05)
        stop_written.set()
        fin.join(120)
        stopper.join(120)
    c["d_said"] = buf.getvalue()[-1500:]
    ends(c, "d", a, run, sub, stops)
    c["assert_d_finalisation_first_then_principal_stop_is_the_jobs_stop"] = \
        (c["d_ended"] or {}).get("status") == "submitted" and len(sub.calls) == 1 and len(stops.calls) == 1 and \
        (a / APPLIED).is_file() and not (a / REQ).is_file()
    # e. during finalisation, the principal's stop first: it holds the lock; the finisher's finalisation waits, then finds it
    d = Seat(output=json.dumps(SMALL), finished=True)
    run, a = planning_job("ps-during-finalisation-principal-first", d)
    entered, release = threading.Event(), threading.Event()
    d.on_stop = lambda task: (entered.set(), release.wait(60))
    sub, res, buf = Submits(), {}, io.StringIO()
    with patched(launch, "REAL", launchers(d)), patched(P, "submit", sub), contextlib.redirect_stdout(buf):
        stopper = threading.Thread(target=lambda: res.__setitem__("stop", job.stop([run.name, "stop", "it"])))
        stopper.start()
        entered.wait(60)
        fin = threading.Thread(target=lambda: res.__setitem__("finish", job.finish_plan(run, "attempt-1")))
        fin.start()
        until = time.time() + 30
        while not (a / "finisher.json").is_file() and time.time() < until:
            time.sleep(0.05)
        time.sleep(1.0)  # the finisher has collected and waits for .finalize.lock
        release.set()
        stopper.join(120)
        fin.join(120)
    c["e_said"] = buf.getvalue()[-1500:]
    ends(c, "e", a, run, sub)
    c["assert_e_principal_stop_first_is_stopped_by_principal"] = stopped_by_principal(a, run) and not sub.calls
    # f. a crash between the principal's stop being recorded and applied (the principal's command killed before it had the lock); the
    #    finisher, still waiting for the seat, applies it
    d = Seat(done=False)
    run, a = planning_job("ps-crash-recorded-finisher-waits", d)
    sub = Submits()

    def killed_at_the_lock(path, wait):
        raise Killed()
    with patched(launch, "REAL", launchers(d)), patched(P, "submit", sub):
        with patched(job, "holding", killed_at_the_lock):
            principal_stop_now(run, c, "f")
        c["f_recorded"] = (a / REQ).is_file()
        c["f_finish"] = quiet(job.finish_plan, run, "attempt-1")
    ends(c, "f", a, run, sub)
    c["assert_f_crash_recorded_then_finisher_applies_it"] = c["f_recorded"] and stopped_by_principal(a, run) and not sub.calls
    # g. the same crash after the seat ended with its plan and its finisher was lost: `go` recovers
    d = Seat(output=json.dumps(SMALL), finished=True)
    run, a = planning_job("ps-crash-recorded-go", d)
    sub = Submits()
    with patched(launch, "REAL", launchers(d)), patched(P, "submit", sub):
        with patched(job, "holding", killed_at_the_lock):
            principal_stop_now(run, c, "g")
        popen = []
        with patched(job.subprocess, "Popen", lambda *x, **k: popen.append(x) or Proc()):
            c["g_go"] = quiet(job.go, [run.name])
        if popen:
            c["g_finisher_started_by_go"] = quiet(job.finish_plan, run, "attempt-1")
    ends(c, "g", a, run, sub)
    c["assert_g_crash_recorded_then_go_recovers_as_stopped_by_principal"] = stopped_by_principal(a, run) and not sub.calls
    # h. a crash inside its application, after not-stopped.json and before the request was filed; the seat then ends
    d = Seat(done=False, stubborn=True, output=json.dumps(SMALL))
    run, a = planning_job("ps-crash-inside-application", d)
    sub, real_write, seen = Submits(), job.write, []

    def write(path, value):
        if Path(path).name == REQ:
            seen.append(1)
            if len(seen) == 2:  # the first is the principal's command's record; the second is its application's
                raise Killed()
        real_write(path, value)
    with patched(launch, "REAL", launchers(d)), patched(P, "submit", sub):
        with patched(job, "write", write):
            principal_stop_now(run, c, "h")
        c["h_left"] = sorted(p.name for p in a.iterdir() if p.is_file())
        d.stubborn, d.done = False, True
        d.end(json.loads((a / "attempt.json").read_text())["task"])
        with patched(job.subprocess, "Popen", lambda *x, **k: Proc()):
            c["h_go"] = quiet(job.go, [run.name])
        if job.planning_open(run):
            c["h_new_finisher"] = quiet(job.finish_plan, run, "attempt-1")
    ends(c, "h", a, run, sub)
    c["assert_h_crash_inside_application_recovered_as_stopped_by_principal"] = REQ in c["h_left"] and \
        "not-stopped.json" in c["h_left"] and stopped_by_principal(a, run) and not sub.calls
    # i. a crash during finalisation after the plan was put at its checkpoint; the principal's stop then: the job is stopped too
    d = Seat(output=json.dumps(SMALL), finished=True)
    run, a = planning_job("ps-crash-during-finalisation", d)
    stops = JobStops()

    def submit_then_killed(g, path, r):
        Submits()(g, path, r)
        raise Killed()
    with patched(launch, "REAL", launchers(d)), patched(P, "submit", submit_then_killed), \
            patched(driver, "stop", stops):
        c["i_finish"] = quiet(job.finish_plan, run, "attempt-1")
        c["i_left"] = sorted(p.name for p in a.iterdir() if p.is_file())
        principal_stop_now(run, c, "i")
    c["i_ended"], c["i_job_stops"] = read(a / "ended.json"), stops.calls
    c["assert_i_plan_put_before_the_crash_then_principal_stop_stops_the_job"] = "finalizing.json" in c["i_left"] and \
        (c["i_ended"] or {}).get("status") == "stopped" and len(stops.calls) == 1
    return record("t2_moments", c)


# ---- 3. the controls: the engine's own stop is not the principal's; an ordinary completion is submitted ----------------------
def t3_controls():
    c = {}
    # a. a deadline: the seat's wrapper stopped it (its stop.json is in the seat's records) and its result is failed
    d = Seat(result={"outcome": "failed", "error": "the planning seat ran past its deadline and was stopped"},
             finished=True)
    run, a = planning_job("ps-control-deadline", d)
    task = json.loads((a / "attempt.json").read_text())["task"]
    (Path(task["records"]) / "stop.json").write_text(json.dumps({"execution": task["execution"], "why": "deadline"}))
    sub = Submits()
    with patched(launch, "REAL", launchers(d)), patched(P, "submit", sub):
        c["a_finish"] = quiet(job.finish_plan, run, "attempt-1")
    ends(c, "a", a, run, sub)
    c["assert_a_deadline_is_failed_not_principal_stop"] = (c["a_ended"] or {}).get("status") == "failed" and \
        "principal" not in json.dumps(c["a_ended"]) and not sub.calls
    # b. a failed confirmation: a result while the seat still runs; the engine stops it and sees it end
    d = Seat(output=json.dumps(SMALL), done=True)
    run, a = planning_job("ps-control-failed-confirmation", d)
    sub = Submits()
    with patched(launch, "REAL", launchers(d)), patched(P, "submit", sub):
        c["b_finish"] = quiet(job.finish_plan, run, "attempt-1")
    ends(c, "b", a, run, sub)
    c["assert_b_engine_stop_is_failed_not_principal_stop"] = (c["b_ended"] or {}).get("status") == "failed" and \
        "principal" not in json.dumps(c["b_ended"]) and d.count("stop") >= 1 and not sub.calls
    # c. an ordinary completion: the seat ends with its plan; it is submitted
    d = Seat(output=json.dumps(SMALL), finished=True)
    run, a = planning_job("ps-control-ordinary", d)
    sub = Submits()
    with patched(launch, "REAL", launchers(d)), patched(P, "submit", sub):
        c["c_finish"] = quiet(job.finish_plan, run, "attempt-1")
    ends(c, "c", a, run, sub)
    c["assert_c_ordinary_completion_submitted"] = (c["c_ended"] or {}).get("status") == "submitted" and \
        len(sub.calls) == 1 and d.count("stop") == 0
    return record("t3_controls", c)


TESTS = [t1_principal_stop_survives, t2_moments, t3_controls]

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
