"""Eight failure paths of the engine (stops, exceptions, materials, identity), and the read-only gate the apply
procedure uses. Each is reproduced the same way: the engine's actual functions,
called in memory with doubles for the launchers, the process table and the programs. Nothing real is started (the
fake programs are first on PATH all the same), no credential file is named: the "protected" files are made-up files
in the made-up home.

    PYTHON -I -B core/engine/tests/test_failure_paths.py [NAME ...]               (the engine's interpreter, with Burr)
    PYTHON -I -B core/engine/tests/test_failure_paths.py --core DIR [NAME ...]    against another copy of core/engine (one
                                                                           without a correction fails its test)
Outputs: PRAXIS_ENGINE_TEST_OUT/failure-paths/<core>/<test>.json with what was asserted and observed.
"""
import builtins, contextlib, hashlib, io, json, os, shutil, sqlite3, subprocess, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARGS = sys.argv[1:]
CORE = Path(ARGS[ARGS.index("--core") + 1]).resolve() if "--core" in ARGS else HERE.parent
ONLY = {a for i, a in enumerate(ARGS) if a != "--core" and (i == 0 or ARGS[i - 1] != "--core")}
TREE = CORE.parent.parent
sys.path.insert(0, str(HERE))
import testhome  # noqa: E402

ROOT = testhome.out_root() / "failure-paths-home"
OUT = testhome.out_root() / "failure-paths" / ("live" if CORE == HERE.parent else CORE.parent.parent.name)
for old in (OUT, ROOT):  # an earlier run's folders are moved aside, never deleted
    if old.exists():
        (old.parent / "_archive").mkdir(parents=True, exist_ok=True)
        old.rename(old.parent / "_archive" / f"{old.name}-{time.time_ns()}")
OUT.mkdir(parents=True)
HOME = testhome.make(ROOT)
os.environ["PATH"] = f"{HERE / 'fakes/bin'}:{os.environ['PATH']}"  # nothing real can be reached by name
os.environ["FAKE_DIR"] = str(ROOT / "fake")
(ROOT / "fake").mkdir(exist_ok=True)
FAKE_SECRETS = ROOT / "made-up-user"  # stands for a user's home folder: its .hermes files are made up here
sys.path.insert(0, str(CORE))
import driver, launch, home as H, graph as G  # noqa: E402,E401
import job, plan as P, routes as R, catalogue as C  # noqa: E402,E401

EX = CORE / "examples"  # the examples of the core under test
SMALL = json.loads((EX / "research-small.json").read_text())
SMALL["settings"]["ledger"] = "off"
CAT = json.loads((EX / "catalogue.json").read_text())
REACHABLE = {**json.loads(json.dumps(CAT)), "built_at": "made up"}  # a "reachable fixture catalogue"
for _m in REACHABLE["models"].values():
    _m["reachable_now"] = True
    for _r in _m.get("runs_on", []):
        _r["reachable"] = True


# ---- doubles ------------------------------------------------------------------------------------------------------
class Double:
    """An in-memory launcher. Per execution: whether the program admitted it and whether it still runs.
    fail: "refuse" (start raises before anything is admitted), "start" (start admits the agent, then raises, as when
    Orca's answer is lost after it made the terminal), "wait" or "collect" (they raise while the agent runs).
    stubborn: a stop does not end it. unknown: reconcile cannot tell. finishes: start runs it to its end at once."""

    def __init__(self, fail=None, stubborn=False, unknown=False, finishes=False, output=None, extra=None):
        self.fail, self.stubborn, self.unknown, self.finishes = fail, stubborn, unknown, finishes
        self.output, self.extra = output, extra or {}
        self.calls, self.alive, self.lock = [], {}, threading.Lock()

    def note(self, what, e):
        with self.lock:
            self.calls.append((what, e))

    def count(self, what, e=None):
        return sum(1 for w, x in self.calls if w == what and (e is None or x == e))

    def start(self, task):
        e = task["execution"]
        self.note("start", e)
        rec = Path(task["records"])
        rec.mkdir(parents=True, exist_ok=True)
        if self.fail == "refuse":
            raise RuntimeError("refused before anything started")
        (rec / "launch.json").write_text(json.dumps({"execution": e}))
        self.alive[e] = True
        if self.finishes:
            Path(task["output"]).write_text(self.output if self.output is not None else "a deliverable\n")
            (rec / "exit.json").write_text(json.dumps({"execution": e}))
            self.alive[e] = False
        if self.fail == "start":
            raise RuntimeError("the program's answer was lost after it admitted the agent")
        return {"execution": e, "records": rec, "task": task}

    def wait(self, h, seconds):
        self.note("wait", h["execution"])
        if self.fail == "wait":
            raise RuntimeError("the wait failed while the agent ran")
        if self.fail == "collect" or not self.alive.get(h["execution"]):
            return True
        time.sleep(min(seconds, 0.02))
        return False

    def collect(self, h):
        self.note("collect", h["execution"])
        if self.fail == "collect":
            raise RuntimeError("the receipt could not be read")
        task = h.get("task") or json.loads((Path(h["records"]).parent / "attempt.json").read_text())["task"]
        return {"outcome": "ok", "output": task["output"], "model": task["model"], "account": task["account"],
                **({"verdict": "accept"} if task.get("inspection") else {}), **self.extra}

    def stop(self, task):
        self.note("stop", task["execution"])
        rec = Path(task["records"])
        rec.mkdir(parents=True, exist_ok=True)
        (rec / "stop.json").write_text(json.dumps({"execution": task["execution"]}))
        if not self.stubborn:
            self.alive[task["execution"]] = False

    def reconcile(self, task):
        e = task["execution"]
        self.note("reconcile", e)
        if self.unknown:
            return "unknown", None
        if e not in self.alive:
            return "gone", None
        return ("running" if self.alive[e] else "finished"), {"execution": e, "records": Path(task["records"]),
                                                              "task": task}

    def left_words(self, task):
        return "its made-up process" if self.alive.get(task["execution"]) else ""


def launchers(d):
    return {r: d for r in launch.ROUTES}


class Proc:
    """What a patched subprocess.Popen returns: a process that is still running."""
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


def bare(fn, *a, **k):
    """quiet() for a thread: stdout is not redirected (redirect_stdout is process-wide and threads would cross)."""
    try:
        return fn(*a, **k), ""
    except SystemExit as exc:
        return f"SystemExit: {exc}", ""


def run_folder(name, g=None):
    run = OUT / name
    (run / "materials").mkdir(parents=True)
    (run / "materials/question.md").write_text("A made-up question.\n")
    (run / "graph.json").write_text(json.dumps(g or SMALL, indent=1))
    (run / "catalogue.json").write_text(json.dumps(CAT, indent=1))
    return run


def node(g, nid):
    return next(n for n in g["nodes"] if n["id"] == nid)


def fake_attempt(run, nid, key=None, stopping=None):
    """An attempt the driver began and never closed (its process died): attempt.json, no ended.json."""
    n = node(SMALL, nid)
    key = key or hashlib.sha256(nid.encode()).hexdigest()
    folder = run / "work" / nid / key[:16] / "attempt-1"
    (folder / "work").mkdir(parents=True)
    (folder / "engine").mkdir()
    task = {"execution": f"{nid}-{key[:12]}-a1", "node": nid, "route": n["route"], "model": n["model"],
            "account": n["account"], "work": str(folder / "work"), "records": str(folder / "engine"),
            "output": str(folder / "work" / n["deliverable"]["name"])}
    (folder / "attempt.json").write_text(json.dumps({"task": task, "started": time.time()}))
    if stopping:
        (folder / "stopping.json").write_text(json.dumps({"why": stopping, "t": time.time()}))
    return folder, task


def key_of(r, nid, state, rnd=1):
    n = r.shape.nodes[nid]
    inputs = r.reads(n, state, None)
    return driver.sha({"node": {f: n.get(f) for f in driver.WORK_FIELDS},
                       "inputs": {k: v and v["sha256"] for k, v in inputs.items()}, "round": rnd, "item": None})


def record(name, c):
    failed = [k for k, v in c.items() if k.startswith("assert_") and not v]
    (OUT / f"{name}.json").write_text(json.dumps({**c, "failed": failed}, indent=1, default=str))
    print(f"{name}: ok={not failed}" + (f" failed={failed}" if failed else ""), flush=True)
    return not failed


# ---- 1. stop reaches every unfinished execution when no driver runs ------------------------------------------------
def t1_stop_after_driver_death():
    """The driver died while research_a and research_b ran in parallel; the principal says stop with no go before it. Every
    unfinished attempt is stopped and confirmed; one that cannot be confirmed stays open and the ending says so."""
    c = {}
    for label, d in (("ends", Double()), ("stubborn", Double(stubborn=True)), ("unknown", Double(unknown=True))):
        run = run_folder(f"t1-stop/{label}")
        r = driver.Run(run, launchers(d))
        r.rec.log("run", "start", "started")
        r.save("research", driver.fresh())
        fa, ta = fake_attempt(run, "research_a")
        fb, tb = fake_attempt(run, "research_b")
        for t in (ta, tb):
            if label != "unknown":
                d.alive[t["execution"]] = True
        out = driver.stop(run, launchers(d), "stop it")
        c[f"{label}_outcome"] = out
        c[f"{label}_calls"] = d.calls
        stopped = all(d.count("stop", t["execution"]) for t in (ta, tb))
        closed = [(f / "ended.json").is_file() for f in (fa, fb)]
        c[f"assert_{label}_stop_reaches_both_pieces"] = stopped
        if label == "ends":
            c["assert_ends_both_closed_after_a_confirmed_end"] = closed == [True, True] and \
                out.startswith(driver.STOPPED) and "may still be running" not in out
        else:
            c[f"assert_{label}_both_kept_open"] = closed == [False, False]
            c[f"assert_{label}_ending_says_they_may_still_run"] = all(
                f"the agent for {n} could not be stopped and may still be running" in out
                for n in ("research_a", "research_b"))
            again = driver.stop(run, launchers(d), "again")
            c[f"{label}_stop_again"] = again
            c[f"assert_{label}_later_stop_tries_again"] = d.count("stop", ta["execution"]) >= 2
    return record("t1_stop_after_driver_death", c)


def t1_unknown_while_stopping():
    """The driver died during a stop (stopping.json written); the next command's reconciliation says unknown. That is
    not a confirmed end: the attempt is stopped again where possible and stays open while it cannot be confirmed."""
    c = {}
    for label, d in (("unknown", Double(unknown=True)), ("then_ends", Double())):
        run = run_folder(f"t1-unknown/{label}")
        r = driver.Run(run, launchers(d))
        r.rec.log("run", "start", "started")
        state = driver.fresh()
        key = key_of(r, "research_a", state)
        folder, task = fake_attempt(run, "research_a", key, stopping="stopped")
        if label == "then_ends":
            d.alive[task["execution"]] = True  # running when looked at; the stop now ends it
        rec = r.run_node(r.shape.nodes["research_a"], state, 1)
        c[f"{label}_result"] = rec
        if label == "unknown":
            c["assert_unknown_is_not_recorded_as_ended"] = rec.get("stop_confirmed") != "ended" and \
                rec["status"] == "not_stopped" and not (folder / "ended.json").is_file()
            c["assert_unknown_stop_tried_again"] = d.count("stop", task["execution"]) >= 1
            c["halt"] = r.halt_for({"research_a": rec}, state)
            c["assert_unknown_halt_says_it_may_still_run"] = "may still be running" in c["halt"]
        else:
            c["assert_confirmed_end_is_stopped_and_closed"] = rec["status"] == "stopped" and \
                rec.get("stop_confirmed") == "ended" and (folder / "ended.json").is_file()
    return record("t1_unknown_while_stopping", c)


# ---- 2. an exception after admission does not close a live attempt --------------------------------------------------
def t2_exception_after_admission():
    c = {}
    for fail in ("start", "wait", "collect"):
        for stubborn in (False, True):
            label = f"{fail}{'_stubborn' if stubborn else ''}"
            d = Double(fail=fail, stubborn=stubborn)
            run = run_folder(f"t2/{label}")
            r = driver.Run(run, launchers(d))
            r.rec.log("run", "start", "started")
            state = driver.fresh()
            rec = r.run_node(r.shape.nodes["research_a"], state, 1)
            attempt = next((run / "work/research_a").glob("*/attempt-1"))
            e = json.loads((attempt / "attempt.json").read_text())["task"]["execution"]
            c[f"{label}_result"] = rec
            c[f"assert_{label}_reconciled_and_stopped"] = d.count("reconcile", e) >= 1 and d.count("stop", e) >= 1
            if stubborn:
                c[f"assert_{label}_kept_open"] = rec["status"] == "not_stopped" and not (attempt / "ended.json").is_file()
                again = r.run_node(r.shape.nodes["research_a"], state, 1)
                c[f"{label}_next_go"] = again
                c[f"assert_{label}_no_second_launch"] = d.count("start") == 1 and again["status"] == "not_stopped"
            else:
                c[f"assert_{label}_closed_only_after_a_confirmed_end"] = rec["status"] == "failed" and \
                    rec.get("stop_confirmed") == "ended" and (attempt / "ended.json").is_file()
    d = Double(fail="refuse")  # nothing admitted: a plain failure, and a later go may start it
    run = run_folder("t2/refused")
    r = driver.Run(run, launchers(d))
    r.rec.log("run", "start", "started")
    rec = r.run_node(r.shape.nodes["research_a"], driver.fresh(), 1)
    c["refused_result"] = rec
    c["assert_refused_before_admission_is_a_failure"] = rec["status"] == "failed" and d.count("stop") == 0
    return record("t2_exception_after_admission", c)


def t2_planning_start_exception():
    """job.py: the planning seat's start raised after the program admitted it."""
    c = {}
    request = OUT / "t2-request.md"
    request.write_text("A made-up request.\n")
    for label, d in (("ends", Double(fail="start")), ("stubborn", Double(fail="start", stubborn=True))):
        popen = []
        with patched(launch, "REAL", launchers(d)), patched(job.subprocess, "Popen", lambda *a, **k: popen.append(a) or Proc()):
            code, said = quiet(job.plan, [str(request), "--id", f"fp-plan-raise-{label}"])
        run = H.jobs() / f"fp-plan-raise-{label}"
        a = run / "planning/attempt-1"
        e = json.loads((a / "attempt.json").read_text())["task"]["execution"]
        ended = json.loads((a / "ended.json").read_text()) if (a / "ended.json").is_file() else None
        c[f"{label}_said"], c[f"{label}_ended"] = said, ended
        c[f"assert_{label}_reconciled_and_stopped"] = d.count("reconcile", e) >= 1 and d.count("stop", e) >= 1
        if label == "ends":
            c["assert_ends_closed_as_failed_not_as_never_started"] = (ended or {}).get("status") == "failed"
        else:
            c["assert_stubborn_kept_open"] = ended is None and job.planning_open(run) == "attempt-1"
            c["status"] = job.one_status(run)
            c["assert_stubborn_status_says_it_may_still_run"] = "may still be running" in c["status"]
    return record("t2_planning_start_exception", c)


# ---- 3. folder membership is not authority to kill -------------------------------------------------------------------
def t3_unrelated_daemon():
    """A mocked process table: 501 is the agent's daemonised descendant (it carries the execution's custody token in
    its environment), 502 an unrelated helper that daemonised in the same folder (cwd there, OLDPWD naming it). Only
    501 may be signalled; 502 is named and left alone."""
    c = {}
    base = OUT / "t3"
    work, rec = base / "attempt-1/work", base / "attempt-1/engine"
    work.mkdir(parents=True)
    rec.mkdir()
    token = "custody-token-of-this-execution"
    t0 = time.time() - 30
    task = {"execution": "x-a1", "work": str(work), "work_resolved": str(work.resolve()), "records": str(rec)}
    launch_rec = {"execution": "x-a1", "started": t0, "custody": token, "task": task}
    (rec / "launch.json").write_text(json.dumps(launch_rec))
    later = time.strftime("%a %b %d %H:%M:%S %Y", time.localtime(t0 + 5))
    outputs = {
        "lsof": f"p501\nfcwd\nn{work}\np502\nfcwd\nn{work}\n",
        "pid=,tty=,command=": "  501 ??       python3 made-up-agent-daemon\n  502 ??       python3 made-up-unrelated-helper\n",
        "pid=,command=": (f"  501 python3 made-up-agent-daemon PRAXIS_ENGINE_CUSTODY={token} PWD={work}\n"
                          f"  502 python3 made-up-unrelated-helper OLDPWD={work} PWD={work}\n"),
    }

    def fake_run(argv, timeout=60, env=None, cwd=None):
        text = next((v for k, v in outputs.items() if k in " ".join(map(str, argv))), "")
        return subprocess.CompletedProcess(argv, 0, text, "")

    rows = [(501, 1, 501, later), (502, 1, 502, later)]
    signalled = []

    def fake_end_pids(listed, grace=4.0, groups=False):
        got = listed()
        signalled.extend(sorted(got))
        return f"{len(got)} ended on SIGTERM" if got else "none"

    with patched(R, "run", fake_run), patched(R, "processes", lambda: rows), \
            patched(R, "kernel_identity", lambda p: f"{later} python3" if p in (501, 502) else None), \
            patched(R, "end_pids", fake_end_pids):
        said = R.Claude().end_found(task, launch_rec)
        left = R.Route.left_running(R.Claude(), rec, launch_rec)
    c["said"], c["signalled"], c["left"] = said, signalled, left
    c["assert_owned_descendant_signalled"] = 501 in signalled
    c["assert_unrelated_daemon_left_alone"] = 502 not in signalled
    c["assert_unrelated_named_by_pid_and_command"] = "502" in json.dumps([said, left]) and \
        "made-up-unrelated-helper" in json.dumps([said, left])
    return record("t3_unrelated_daemon", c)


# ---- 4. every material is validated before any is copied -------------------------------------------------------------
def material_plan(materials, reads=("materials/q.md",)):
    g = json.loads(json.dumps(SMALL))
    g["materials"] = materials
    for n in g["nodes"]:
        n["reads"] = [reads[0] if x == "materials/question.md" else x for x in n["reads"]]
    return g


class Opened:
    """Every file opened, read or copied while it is active (builtins.open, io.open, os.open, Path reads, shutil)."""

    def __init__(self):
        self.paths = []

    def __enter__(self):
        self.saved = (builtins.open, io.open, os.open, shutil.copyfile, shutil.copy, Path.read_bytes, Path.read_text)
        seen = self.paths
        o_open, o_io, o_os, o_cf, o_cp, o_rb, o_rt = self.saved

        def b_open(f, *a, **k):
            seen.append(str(f))
            return o_open(f, *a, **k)

        def i_open(f, *a, **k):
            seen.append(str(f))
            return o_io(f, *a, **k)

        def s_open(f, *a, **k):
            seen.append(str(f))
            return o_os(f, *a, **k)

        def cf(src, dst, *a, **k):
            seen.append(str(src))
            return o_cf(src, dst, *a, **k)

        def cp(src, dst, *a, **k):
            seen.append(str(src))
            return o_cp(src, dst, *a, **k)

        def rb(p):
            seen.append(str(p))
            return o_rb(p)

        def rt(p, *a, **k):
            seen.append(str(p))
            return o_rt(p, *a, **k)
        builtins.open, io.open, os.open, shutil.copyfile, shutil.copy, Path.read_bytes, Path.read_text = \
            b_open, i_open, s_open, cf, cp, rb, rt
        return self

    def __exit__(self, *exc):
        builtins.open, io.open, os.open, shutil.copyfile, shutil.copy, Path.read_bytes, Path.read_text = self.saved

    def touched(self, *paths):
        names = {str(p) for p in paths} | {os.path.realpath(p) for p in paths}
        return [p for p in self.paths if p in names or os.path.realpath(p) in names]


def t4_materials():
    c = {}
    (FAKE_SECRETS / ".hermes").mkdir(parents=True)
    secret = FAKE_SECRETS / ".hermes/auth.json"
    secret.write_text('{"made_up": "not a credential"}\n')
    listed = FAKE_SECRETS / "private/keys.txt"  # named in the home's never_open
    listed.parent.mkdir()
    listed.write_text("made up\n")
    ok = OUT / "t4-ok.md"
    ok.write_text("An ordinary material.\n")
    alias = OUT / "t4-alias.md"
    alias.symlink_to(secret)
    hard = OUT / "t4-hard.md"
    os.link(listed, hard)
    fifo = OUT / "t4-fifo"
    os.mkfifo(fifo)
    cfg = json.loads((HOME / "engine.json").read_text())
    cfg["never_open"] = [str(FAKE_SECRETS / ".hermes/auth.json"), str(FAKE_SECRETS / "private/**")]
    (HOME / "engine.json").write_text(json.dumps(cfg, indent=1))
    cases = {
        "unused_protected": {"materials/q.md": str(ok), "materials/unused.md": str(secret)},
        "alias_symlink": {"materials/q.md": str(ok), "materials/a.md": str(alias)},
        "alias_hard_link": {"materials/q.md": str(ok), "materials/h.md": str(hard)},
        "home_never_open": {"materials/q.md": str(ok), "materials/k.md": str(listed)},
        "into_engine_records": {"materials/q.md": str(ok), "state.json": str(ok)},
        "into_engine_records_by_dots": {"materials/q.md": str(ok), "materials/../record.jsonl": str(ok)},
        "duplicate_destination": {"materials/q.md": str(ok), "materials/Q.md": str(ok)},
        "not_a_regular_file": {"materials/q.md": str(ok), "materials/f": str(fifo)},
    }
    with patched(C, "build", lambda: REACHABLE):
        for label, mats in cases.items():
            g = material_plan(mats)
            plan_file = OUT / f"t4-{label}.json"
            plan_file.write_text(json.dumps(g))
            run = H.jobs() / f"fp-t4-{label}"
            with Opened() as o:
                r = P.full_check(g, REACHABLE)
                try:
                    s = P.submit(g, plan_file, run)
                except Exception as exc:  # noqa: BLE001 - recorded: a crash is not a refusal
                    s = {"ok": "crashed", "words": repr(exc)}
            c[f"{label}_submit"] = s.get("words", "")[:300]
            sources = [Path(v) for v in mats.values()]
            c[f"{label}_refusals"] = r["planner_refusals"] + r["engine_refusals"]
            c[f"assert_{label}_refused"] = not r["ok"] and s["ok"] is False
            c[f"{label}_opened"] = o.touched(*sources)
            c[f"assert_{label}_no_source_read"] = not o.touched(*sources)
            c[f"assert_{label}_nothing_copied"] = not (run / "materials").exists() and not (run / "state.json").exists() \
                and not (run.parent / "record.jsonl").exists()
        g = material_plan({"materials/q.md": str(ok)})
        plan_file = OUT / "t4-clean.json"
        plan_file.write_text(json.dumps(g))
        r = P.full_check(g, REACHABLE)
        c["clean_refusals"] = r["planner_refusals"]
        c["assert_a_clean_material_map_passes"] = r["ok"]
    # the driver: an absolute read of a protected file is neither hashed nor copied
    g = json.loads(json.dumps(SMALL))
    node(g, "research_a")["reads"] = [str(secret)]
    run = run_folder("t4-driver", g)
    r = driver.Run(run, launchers(Double(finishes=True)))
    r.rec.log("run", "start", "started")
    with Opened() as o:
        rec = r.run_node(r.shape.nodes["research_a"], driver.fresh(), 1)
    c["driver_result"] = rec
    c["assert_driver_never_reads_a_protected_input"] = not o.touched(secret) and rec["status"] == "failed"
    return record("t4_materials", c)


# ---- 5. the planning seat's lifecycle is journaled and recoverable ---------------------------------------------------
def planning_job(name, d, popen_dies=False):
    """`px job plan` with a double for the seat. popen_dies: the process dies right after the seat was admitted, before
    its finisher started (simulated by the finisher's Popen raising)."""
    request = OUT / f"{name}-request.md"
    request.write_text("A made-up request.\n")
    started = []

    def popen(*a, **k):
        if popen_dies:
            raise SystemExit("killed between admission and the finisher's start")
        started.append(a[0])
        return Proc()
    with patched(launch, "REAL", launchers(d)), patched(job.subprocess, "Popen", popen):
        code, said = quiet(job.plan, [str(request), "--id", name])
    return H.jobs() / name, said, started


def fake_submit(g, path, run):
    run.mkdir(parents=True, exist_ok=True)
    (run / "catalogue.json").write_text(json.dumps(CAT))
    (run / "graph.json").write_text(json.dumps(SMALL))
    return {"ok": True, "words": f"Submitted: job {run.name}"}


def t5_planning_lifecycle():
    c = {}
    plan_text = json.dumps(SMALL)
    # a: killed between admission and the finisher's start; then recovered by go, never started twice
    d = Double(finishes=True, output=plan_text)
    run, said, _ = planning_job("fp-plan-a", d, popen_dies=True)
    c["a_said"], c["a_status_before"] = said, job.one_status(run)
    c["assert_a_status_does_not_say_working"] = "is working" not in c["a_status_before"]
    popen = []
    with patched(launch, "REAL", launchers(d)), patched(job.subprocess, "Popen", lambda *a, **k: popen.append(a[0]) or Proc()), \
            patched(job.time, "sleep", lambda s: None):
        c["a_go"] = quiet(job.go, ["fp-plan-a"])
    c["a_go_started"] = [list(map(str, p)) for p in popen]
    c["assert_a_go_starts_the_finisher_not_the_seat"] = any("_finish-plan" in p for p in c["a_go_started"]) \
        and not any("driver.py" in " ".join(p) for p in c["a_go_started"])
    with patched(launch, "REAL", launchers(d)), patched(P, "submit", fake_submit):
        quiet(job.finish_plan, run, "attempt-1")
    ended = json.loads((run / "planning/attempt-1/ended.json").read_text()) if (run / "planning/attempt-1/ended.json").is_file() else {}
    c["a_ended"] = ended
    c["assert_a_recovered_once"] = ended.get("status") == "submitted" and d.count("start") == 1
    # b: the finisher died while the seat ran; the seat has ended since (its exit receipt is there)
    d = Double(finishes=True, output=plan_text)
    run, said, _ = planning_job("fp-plan-b", d)
    c["b_status"] = job.one_status(run)
    c["assert_b_status_does_not_say_working_after_the_seat_ended"] = "is working" not in c["b_status"] and \
        "finish" in c["b_status"]
    with patched(launch, "REAL", launchers(d)), patched(P, "submit", fake_submit):
        quiet(job.finish_plan, run, "attempt-1")
    ended = json.loads((run / "planning/attempt-1/ended.json").read_text()) if (run / "planning/attempt-1/ended.json").is_file() else {}
    c["assert_b_recovered_once"] = ended.get("status") == "submitted" and d.count("start") == 1
    # c: malformed planner output: a bounded, recorded failure
    d = Double(finishes=True, output="{ this is not a plan")
    run, said, _ = planning_job("fp-plan-c", d)
    with patched(launch, "REAL", launchers(d)):
        c["c_finish"] = quiet(job.finish_plan, run, "attempt-1")
    a = run / "planning/attempt-1"
    ended = json.loads((a / "ended.json").read_text()) if (a / "ended.json").is_file() else {}
    c["c_ended"], c["c_status"] = ended, job.one_status(run)
    c["assert_c_malformed_output_is_a_recorded_failure"] = ended.get("status") == "failed" and \
        not job.planning_open(run) and "is working" not in c["c_status"]
    # d: the principal's stop races the finalisation: the job never ends up waiting for an approval after the principal's stop
    d = Double(finishes=True, output=plan_text)
    run, said, _ = planning_job("fp-plan-d", d)
    entered, release = threading.Event(), threading.Event()

    def slow_submit(g, path, r):
        entered.set()
        release.wait(20)
        return fake_submit(g, path, r)
    stop_out = {}
    with patched(launch, "REAL", launchers(d)), patched(P, "submit", slow_submit):
        fin = threading.Thread(target=lambda: bare(job.finish_plan, run, "attempt-1"))
        fin.start()
        entered.wait(20)
        stopper = threading.Thread(target=lambda: stop_out.update(r=bare(job.stop, ["fp-plan-d"])))
        stopper.start()
        time.sleep(1.0)
        c["d_stop_waited_for_finalisation"] = stopper.is_alive()
        release.set()
        fin.join(30)
        stopper.join(60)
    c["d_stop"] = stop_out.get("r")
    saved = json.loads((run / "state.json").read_text()) if (run / "state.json").is_file() else {}
    ended = json.loads((run / "planning/attempt-1/ended.json").read_text()) if (run / "planning/attempt-1/ended.json").is_file() else {}
    c["d_ended"], c["d_state"] = ended, saved
    stopped_before = ended.get("status") == "stopped" and not (run / "graph.json").is_file()
    stopped_after = saved.get("next", "x") is None and driver.principal_stop((saved.get("state") or {}).get("outcome", ""))
    c["assert_d_principal_stop_holds"] = stopped_before or stopped_after
    return record("t5_planning_lifecycle", c)


# ---- 6. Orca down is not an inconclusive health check -------------------------------------------------------------
def t6_orca_state():
    c = {}
    answers = {
        "up": {"ok": True, "result": {"app": {"running": True}, "runtime": {"state": "ready", "reachable": True}}},
        "down": {"ok": True, "result": {"app": {"running": False}, "runtime": {"state": "stopped", "reachable": False}}},
        "app_running_runtime_unreachable": {"ok": True, "result": {"app": {"running": True},
                                                                     "runtime": {"state": "starting", "reachable": False}}},
        "malformed": "<html>not json</html>",
        "no_result": {"ok": False, "error": {"message": "permission denied"}},
        "timeout": subprocess.TimeoutExpired(["orca"], 30),
        "access_error": PermissionError("not permitted"),
        "no_program": FileNotFoundError("orca"),
    }
    for label, answer in answers.items():
        asked = []

        def fake_run(argv, *a, **k):
            asked.append(argv)
            if isinstance(answer, BaseException):
                raise answer
            return subprocess.CompletedProcess(argv, 0, answer if isinstance(answer, str) else json.dumps(answer), "")
        rec = OUT / f"t6-{label}"
        rec.mkdir()
        (rec / "launch.json").write_text(json.dumps({"execution": f"t6-{label}"}))
        task = {"execution": f"t6-{label}", "work": str(rec.parent), "records": str(rec)}
        how = []
        cl = R.Claude()
        cl.spawn_in_orca = lambda t, r: how.append("orca") or {}
        with patched(R.subprocess, "run", fake_run), patched(R.Route, "spawn", lambda self, t, r: how.append("direct") or {}), \
                patched(R.time, "sleep", lambda s: None):
            try:
                cl.spawn(task, rec)
                refused = ""
            except Exception as exc:  # noqa: BLE001
                refused = repr(exc)
        c[f"{label}_how"], c[f"{label}_refused"], c[f"{label}_asked"] = how, refused, len(asked)
        if label == "up":
            c["assert_up_starts_in_orca"] = how == ["orca"]
        elif label == "down":
            c["assert_down_starts_directly"] = how == ["direct"]
        else:
            c[f"assert_{label}_launches_nothing"] = how == [] and bool(refused)
            c[f"assert_{label}_asked_again_first"] = len(asked) >= 2
            c[f"assert_{label}_leaves_a_receipt"] = (rec / "exit.json").is_file()
    return record("t6_orca_state", c)


# ---- 7. the public examples depend only on what the public core holds ------------------------------------------------
def tracked_public_skills():
    p = subprocess.run(["git", "-C", str(TREE), "ls-files", "core/skills", "extensions"], capture_output=True, text=True)
    files = [TREE / f for f in p.stdout.split()] if p.returncode == 0 else sorted(TREE.glob("core/skills/**/SKILL.md"))
    out = set()
    for f in files:
        if f.name == "SKILL.md" and f.is_file() and "\nscope: public" in f.read_text():
            out.add(f.parent.name)
    return out


def t7_examples():
    c = {}
    public = tracked_public_skills()
    found = {n for n, x in C.read_skills({})[1].items() if "public" in x.get("where", [])}
    used = {}
    for f in sorted(EX.glob("*.json")):
        if f.name == "catalogue.json":
            continue
        for n in json.loads(f.read_text())["nodes"]:
            for s in n.get("skills") or []:
                used.setdefault(s, []).append(f"{f.name}:{n['id']}")
    claimed = {s for s, st in CAT["skills"].items() if st == "verified"}
    c["used"], c["claimed_verified"], c["public_tracked"], c["public_discovered"] = used, sorted(claimed), sorted(public), sorted(found)
    c["assert_every_example_skill_is_tracked_public"] = set(used) <= public
    c["assert_every_example_skill_is_found_by_public_discovery"] = set(used) <= found
    c["assert_stand_in_catalogue_claims_only_public_skills"] = claimed <= public
    status = C.read_skills({})[0]
    c["held"] = {s: status.get(s) for s in used if str(status.get(s, "")).startswith("held")}
    c["assert_no_example_skill_is_held_from_discovery"] = not c["held"]
    c["assert_no_grounded_citations"] = "grounded-citations" not in json.dumps([used, sorted(claimed)])
    return record("t7_examples", c)


# ---- 8. an observed identity is not a configured association ---------------------------------------------------------
def hermes_db(folder, sid, provider="anthropic"):
    folder.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(folder / "state.db")
    con.executescript("create table sessions (id text, model text, tool_call_count int, tool_names text, billing_provider"
                      " text, api_call_count int, parent_session_id text, runtime_generation int);"
                      "create table session_model_usage (session_id text, model text, billing_provider text, task text,"
                      " api_call_count int);")
    con.execute("insert into sessions values (?, 'claude-alpha-1-0', 0, '', ?, 2, null, 1)", (sid, provider))
    con.execute("insert into session_model_usage values (?, 'claude-alpha-1-0', ?, '', 2)", (sid, provider))
    con.commit()
    con.close()
    (folder / "logs").mkdir(exist_ok=True)
    (folder / "logs/agent.log").write_text("")


def t8_identity():
    c = {}
    # a: overlapping identities are found, never resolved by the first match
    overlapping = {"a": {"identity": {"email_domain": "example.org"}},
                   "b": {"identity": {"email": "someone@example.org", "orgId": "org-b"}}}
    with patched(H, "accounts", lambda: overlapping):
        c["overlap_login"] = H.account_of_login("someone@example.org", "org-b")
        c["overlap_problems"] = H.identity_problems() if hasattr(H, "identity_problems") else None
    c["assert_overlap_is_not_resolved_by_first_match"] = c["overlap_login"] is None
    c["assert_overlap_is_reported"] = bool(c["overlap_problems"])
    # b: a sign-in's account from the home's statement is a configured association, not an observation
    sid = "s-fp"
    prof = OUT / "t8-hermes"
    hermes_db(prof, sid)
    launch_rec = {"hermes": {"profile_home": str(prof), "tag": "t", "session": sid}, "task": {}, "started": 0}
    hm = R.Hermes()
    one = {"current": "anthropic-oauth-1", "listed": ["anthropic-oauth-1", "claude_code"]}
    att = hm.attest(launch_rec, prof, {"signin": one, "t": 0}, {"signin": one, "t": time.time() + 5})
    c["configured_attestation"] = att
    c["assert_configured_association_is_its_own_class"] = att.get("account_evidence") == "configured association"
    words = json.dumps(att)
    c["assert_configured_association_not_called_observed"] = "observed" not in str(att.get("account_evidence"))
    no_accept = {**H.route("hermes-opus"), "accept_configured_association": False}
    with patched(H, "route", lambda name, _r=H.route: no_accept if name == "hermes-opus" else _r(name)):
        att2 = hm.attest(launch_rec, prof, {"signin": one, "t": 0}, {"signin": one, "t": time.time() + 5})
    c["unaccepted_attestation"] = att2
    c["assert_unaccepted_association_is_not_an_account"] = att2.get("account") == R.NOT_ATTESTED
    # c: claude_code: the login is read before and after serving; a change leaves it unattested
    cc = {"current": "claude_code", "listed": ["anthropic-oauth-1", "claude_code"]}
    logins = iter([{"email": "principal@work.example", "orgId": "work-org"},
                   {"email": "principal@personal.example", "orgId": "personal-org"}] + [{}] * 5)

    def fake_run(argv, timeout=60, env=None, cwd=None):
        if argv[:3] == ["claude", "auth", "status"]:
            return subprocess.CompletedProcess(argv, 0, json.dumps({"loggedIn": True, **next(logins)}), "")
        if "auth" in argv and "list" in argv:
            return subprocess.CompletedProcess(argv, 0, "  #1  anthropic-oauth-1  oauth\n  #2  claude_code  oauth ←\n", "")
        return subprocess.CompletedProcess(argv, 0, "", "")
    with patched(R, "run", fake_run):
        before = hm.before(launch_rec)
        after = {"signin": cc, "t": time.time() + 5}
        if hasattr(hm, "after_login"):
            after.update(hm.after_login(launch_rec))
        att3 = hm.attest(launch_rec, prof, {**before, "signin": cc, "t": 0}, after)
    c["claude_code_before"], c["claude_code_attestation"] = before, att3
    c["assert_claude_code_login_read_before_serving"] = "claude_login" in before
    c["assert_changed_login_not_attested"] = att3.get("account") == R.NOT_ATTESTED
    # d: Hermes binds the serving sign-in to the plan's account before it starts
    login = {"email": "principal@personal.example", "orgId": "personal-org"}

    def run_pf(argv, timeout=60, env=None, cwd=None):
        if argv[:3] == ["claude", "auth", "status"]:
            return subprocess.CompletedProcess(argv, 0, json.dumps({"loggedIn": True, **login}), "")
        if "auth" in argv and "list" in argv:
            return subprocess.CompletedProcess(argv, 0, "  #1  anthropic-oauth-1  oauth\n  #2  claude_code  oauth ←\n", "")
        if "path" in argv:
            return subprocess.CompletedProcess(argv, 0, f"{prof}/config.yaml\n", "")
        if "hooks" in argv:
            return subprocess.CompletedProcess(argv, 0, f"{R.GUARD}\nfail_closed: true\n", "")
        return subprocess.CompletedProcess(argv, 0, "", "")
    task = {"model": "claude-alpha-1-0", "account": "work", "skills": []}
    with patched(R, "run", run_pf):
        try:
            hm.preflight(task)
            pf = "started"
        except R.Refused as exc:
            pf = str(exc)
    c["preflight"] = pf
    c["assert_preflight_refuses_a_serving_identity_of_another_account"] = pf != "started" and "personal" in pf
    # e: the ending says it, and the page and the contract name the class
    run = run_folder("t8-ending")
    d = Double(finishes=True, extra={"account_evidence": "configured association",
                                     "account_note": "its account work is the home's configured association of "
                                                     "Hermes sign-in anthropic-oauth-1 (engine.json), not observed"})
    r = driver.Run(run, launchers(d))
    r.locked(r.go)
    driver.Run(run, launchers(d)).locked(driver.Run(run, launchers(d)).answer, "v1", "approve", "")
    out = driver.Run(run, launchers(d)).locked(driver.Run(run, launchers(d)).go)
    c["ending"] = out
    c["assert_ending_names_the_configured_association"] = "configured association" in out
    page = (run / "checkpoints/v1/checkpoint.html").read_text()
    c["assert_page_names_the_configured_association"] = "configured association" in page
    contract = (TREE / "core/contracts/engine.md").read_text()
    c["assert_contract_names_the_class"] = "configured association" in contract
    c["assert_contract_no_longer_overclaims"] = "never from what the agent says. A piece whose record" not in contract
    return record("t8_identity", c)


# ---- the apply gate: one read-only command for "anything unresolved?" -------------------------------------------------
def snapshot(root):
    return {str(p): (p.stat().st_mtime_ns, p.stat().st_size) for p in sorted(root.rglob("*")) if not p.is_symlink()}


def t9_unresolved():
    c = {}
    jobs = H.jobs()
    for old in jobs.glob("*"):  # the other tests' jobs are moved aside: this one looks at a home of its own making
        (ROOT / "_moved-jobs").mkdir(exist_ok=True)
        old.rename(ROOT / "_moved-jobs" / old.name)
    code, said = quiet(job.main, ["unresolved"])
    c["empty"] = (code, said)
    c["assert_nothing_unresolved_in_an_empty_home"] = code == 0
    # an agent whose driver died: attempt.json, no ended.json, no driver holding the run
    run = jobs / "agent-driver-died"
    run.mkdir(parents=True)
    (run / "graph.json").write_text(json.dumps(SMALL))
    fa, _ = fake_attempt(run, "research_a")
    (fa / "engine/launch.json").write_text(json.dumps({"execution": "x"}))
    # a planning attempt whose finisher died: attempt.json, the seat's records, no ended.json, no finisher lock held
    pl = jobs / "planner-finisher-died" / "planning" / "attempt-1"
    (pl / "engine").mkdir(parents=True)
    (pl / "attempt.json").write_text(json.dumps({"task": {"execution": "plan-x-a1", "route": "claude-fable",
                                                          "records": str(pl / "engine")}, "started": time.time()}))
    # a finished job: every attempt closed
    done = jobs / "finished"
    fd, _ = fake_attempt(done, "research_b")
    (fd / "ended.json").write_text(json.dumps({"status": "ok"}))
    before = snapshot(ROOT)
    code, said = quiet(job.main, ["unresolved"])
    code_j, said_j = quiet(job.main, ["unresolved", "--json"])
    after = snapshot(ROOT)
    c["said"], c["code"], c["json"] = said, code, said_j
    c["assert_blocks"] = code == 1
    c["assert_names_the_agent_whose_driver_died"] = "agent-driver-died" in said and "research_a" in said
    c["assert_names_the_planning_attempt_whose_finisher_died"] = "planner-finisher-died" in said and "planning" in said
    c["assert_leaves_the_finished_job_out"] = "finished:" not in said and "finished/" not in said
    c["assert_read_only"] = before == after
    # the earlier engine's job folders count too, until accounted for
    for p in list(jobs.glob("*")):
        p.rename(ROOT / "_moved-jobs" / f"{p.name}-{time.time_ns()}")
    old = H.home() / "state/engine/jobs/an-earlier-job"
    old.mkdir(parents=True)
    (old / "run.json").write_text("{}")
    code, said = quiet(job.main, ["unresolved"])
    c["earlier"] = (code, said)
    c["assert_earlier_engine_job_blocks"] = code == 1 and "an-earlier-job" in said
    old.rename(ROOT / "_moved-jobs" / "an-earlier-job")
    # the gate as the apply procedure runs it: its own process, in a home whose engine.json is still the earlier
    # schema (before an apply, after an undo), with neither Burr nor engine.json needed
    v1 = ROOT / "v1-home"
    (v1 / "state").mkdir(parents=True)
    (v1 / "praxis.yaml").write_text(f"home: {v1}\nhandles:\n  state: {v1}/state\n")
    (v1 / "engine.json").write_text(json.dumps({"schema": "praxis-engine-config-v1"}))
    gate = lambda: subprocess.run([sys.executable, "-I", "-B", str(CORE / "job.py"), "unresolved"], capture_output=True,
                                  text=True, env={**os.environ, "PRAXIS_HOME": str(v1)}, timeout=60)
    p = gate()
    c["v1_empty"] = (p.returncode, p.stdout.strip(), p.stderr.strip()[-300:])
    c["assert_gate_runs_with_an_earlier_engine_json"] = p.returncode == 0 and "nothing unresolved" in p.stdout
    fake_attempt(v1 / "state/jobs/left-running", "research_b")
    p = gate()
    c["v1_open"] = (p.returncode, p.stdout.strip(), p.stderr.strip()[-300:])
    c["assert_gate_blocks_with_an_earlier_engine_json"] = p.returncode == 1 and "left-running" in p.stdout
    return record("t9_unresolved", c)


TESTS = [t1_stop_after_driver_death, t1_unknown_while_stopping, t2_exception_after_admission,
         t2_planning_start_exception, t3_unrelated_daemon, t4_materials, t5_planning_lifecycle, t6_orca_state,
         t7_examples, t8_identity, t9_unresolved]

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
