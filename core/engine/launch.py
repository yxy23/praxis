"""The seam for running one node. The three real routes (routes.py) plug in here; the driver does not change.

The driver hands a launcher one `task` (a plain dict) per execution:
  {"execution": unique id, "node", "purpose", "seat", "model", "route", "account", "skills",
   "suggested_tools": [...]   what the planner expects it to use; NEVER an allow-list (the agent uses all it has),
   "deliverable": {"name", "done"}, "choices": [...] (when its result picks a path), "item" (in a for-each branch),
   "round", "work": its folder, "output": the file it must write, "work_resolved": the folder as resolved at start,
   "records": the engine's own folder for this execution, beside "work" and never inside it,
   "inputs": {name: {"path": a staged read-only copy inside work/inputs, "sha256"}}   materials and earlier deliverables}
The agent's folder ("work") holds only its brief, its staged inputs, its deliverable and its result.json: everything
the launcher and its wrapper keep (launch, pid, stop, exit and attestation records, process lists, the program's
output) is in "records", which only the driver, the launcher and the wrapper write.
A launcher for a route has five methods:
  start(task) -> handle            begin the agent
  wait(handle, seconds) -> bool    True once the agent has ended
  collect(handle) -> dict          {"outcome": "ok" | "failed", "output": path, "model" and "account" as the agent
                                    reported them, and optionally "verdict", "choice", "more_needed", "items",
                                    "replan_request", "error", "ended_at" (when the agent ended)}
  stop(task) -> None               stop this execution's agent (deadline or the principal's stop). It must work from the task
                                    alone, even while start() has not yet returned.
  reconcile(task) -> (state, handle)   after the driver's process died with this execution unfinished:
                                    "running" or "finished" (with a handle to wait on and collect), "gone" (proved
                                    not running and left no result: the driver may launch a new attempt), or
                                    "unknown" (cannot tell: the driver never relaunches; the principal decides).
A launcher may also have left_words(task) -> str: what of the execution is still running, in words, so that a stop
that is not confirmed tells the principal why.
The driver runs start, wait and collect in one thread under the node's deadline, so the deadline covers the whole run.
Every call is guarded: an exception or a missed deadline becomes a recorded outcome, never a crash.
The convention, which the real routes follow too: stop(task) first writes stop.json (execution id, time) in the task's
records folder, then ends whatever is running; anything that starts an agent checks for stop.json immediately before and
immediately after starting it, and ends it at once if the file is there. No process or group is signalled unless it is
still the process recorded at spawn (its start time and its program, as ps shows them). After stop(task), the driver
confirms the stop by calling reconcile(task) again, in the same process, until it says "gone" or "finished"; an agent
it still reports "running" (or "unknown") is recorded as not stopped and the run halts for the principal.
"""
from __future__ import annotations

import json, os, signal, subprocess, sys, threading, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I leaves the script's own folder off the path
import home  # noqa: E402

# The three routes a graph may name, with the words the checkpoint page uses for each. Which model may run on which
# route and account is the catalogue's business (catalogue.json: models -> runs_on).
ROUTES = {
    "hermes-opus": "as a Hermes worker",
    "orca-openai": "as an Orca worker",
    "claude-fable": "in Claude Code, started from Orca",
}
# The accounts a graph may name are the home's own (engine.json accounts), each with the words the principal's page uses.
ACCOUNTS = {a: x.get("words") or f"on the {a} account" for a, x in home.accounts().items()}

# One launcher object per route, each with the five methods above (routes.py):
#   hermes-opus:  a Claude model as a Hermes agent, with that agent's full tools, on the account the home names for it.
#   orca-openai:  an OpenAI agent launched and watched through Orca.
#   claude-fable: Claude Code in an Orca terminal (the models the home names), on the account the home names for it;
#                 started directly only when Orca is not running, and said so.
# reconcile() is where "never twice" rests for real agents: the existing backend's rule applies (an execution with a
# launch record and no exit receipt is reconciled, never relaunched; a lost owner stays unknown).
# The launchers are routes.launchers() (routes.py beside this file), filled in by real() on first use, so that a run
# with --stand-in never imports them.
REAL = {"hermes-opus": None, "orca-openai": None, "claude-fable": None}

HERE = Path(__file__).resolve()


def real() -> dict:
    """The real launchers (routes.py), imported only when a run uses them."""
    if any(v is None for v in REAL.values()):
        sys.path.insert(0, str(HERE.parent))
        import routes  # noqa: E402 - lazily: the core does not need it under --stand-in
        REAL.update({k: v for k, v in routes.launchers().items() if REAL.get(k) is None})
    return REAL


class StandIn:
    """Made-up agents for tests. Behaviour per node comes from standin.json: {"<node id>": {"sleep": s,
    "fail": "raise" | "hang", "verdicts": [...], "choices": [...], "items": [...], "more_needed": true,
    "replan_request": "why", "model": "...", "account": "...", "process": true, "ignore_stop": true}}. A list of
    verdicts or choices is read by round. By default the agent is a thread that dies with the driver ("gone" on
    reconcile from a new process). With "process": true it is a detached process that outlives the driver and leaves
    launch.json, pid.json and an exit receipt (exit.json) in its folder, the same evidence a real route keeps, so
    reconcile can be exercised. "ignore_stop": a process agent that ignores the polite stop (SIGTERM) and stop.json.
    It follows the stop.json convention in the module docstring."""

    def __init__(self, config: Path):
        self.config = config
        self.stops: dict[str, threading.Event] = {}
        self.handles: dict[str, dict] = {}  # this process's thread agents, by execution, for reconcile

    def cfg(self, task: dict) -> dict:
        return json.loads(self.config.read_text()).get(task["node"], {}) if self.config.is_file() else {}

    def start(self, task: dict) -> dict:
        work, records = Path(task["work"]), Path(task["records"])
        records.mkdir(parents=True, exist_ok=True)
        (records / "task-received.json").write_text(json.dumps(task, indent=1, sort_keys=True))  # what it was given
        if _stop_asked(task):  # checked immediately before starting: the stop came first, so nothing starts
            return {"kind": "not_started"}
        if self.cfg(task).get("process"):
            (records / "launch.json").write_text(json.dumps({"execution": task["execution"], "started": time.time()}))
            with (records / "agent.out").open("wb") as out:
                child = subprocess.Popen([sys.executable, "-I", "-B", str(HERE), "agent", str(self.config),
                                          str(records / "task-received.json")], stdout=out, stderr=subprocess.STDOUT,
                                         stdin=subprocess.DEVNULL, start_new_session=True, cwd=work)  # outlives the driver
            (records / "pid.json").write_text(json.dumps({"pid": child.pid, "execution": task["execution"],
                                                          "identity": identity(child.pid)}))
            handle = {"kind": "process", "records": records, "child": child}
        else:
            stop = self.stops.setdefault(task["execution"], threading.Event())
            box: dict = {}
            thread = threading.Thread(target=lambda: box.update(result=agent(self.cfg(task), task, stop), t=time.time()),
                                      name=f"agent-{task['node']}", daemon=True)
            handle = self.handles[task["execution"]] = {"kind": "thread", "thread": thread, "box": box}
            thread.start()
        if _stop_asked(task):  # checked immediately after starting: end it at once
            self.end(task)
        return handle

    def wait(self, handle: dict, seconds: float) -> bool:
        if handle["kind"] == "not_started":
            return True
        if handle["kind"] == "thread":
            handle["thread"].join(max(0.0, seconds))
            return not handle["thread"].is_alive()
        end = time.monotonic() + max(0.0, seconds)
        while time.monotonic() < end:
            if (handle["records"] / "exit.json").is_file() or not _alive(handle):
                return True
            time.sleep(0.05)
        return (handle["records"] / "exit.json").is_file()

    def collect(self, handle: dict) -> dict:
        if handle["kind"] == "not_started":
            return {"outcome": "failed", "error": "not started: stop.json was already in its records"}
        if handle["kind"] == "thread":
            return {**handle["box"]["result"], "ended_at": handle["box"].get("t")}
        receipt = handle["records"] / "exit.json"
        if not receipt.is_file():
            return {"outcome": "failed", "error": "the agent ended without an exit receipt"}
        got = json.loads(receipt.read_text())
        return {**got["result"], "ended_at": got.get("t")}

    def stop(self, task: dict) -> None:
        Path(task["records"]).mkdir(parents=True, exist_ok=True)
        _write_whole(Path(task["records"]) / "stop.json", {"execution": task["execution"], "t": time.time()})
        lock_work(task)
        self.end(task)

    def end(self, task: dict) -> None:
        """End whatever of this execution is running: the thread agent's stop event, or SIGTERM to the process group
        (politely: an agent with ignore_stop keeps running, which is what the driver's confirmation must catch). The
        group is signalled only while its leader is still the process recorded at spawn."""
        self.stops.setdefault(task["execution"], threading.Event()).set()
        records = Path(task["records"])
        pid_file = records / "pid.json"
        if pid_file.is_file():
            pid = json.loads(pid_file.read_text())
            if pid["execution"] == task["execution"] and not (records / "exit.json").is_file() \
                    and pid.get("identity") and identity(pid["pid"]) == pid["identity"]:
                try:
                    os.killpg(pid["pid"], signal.SIGTERM)
                except ProcessLookupError:
                    pass

    def reconcile(self, task: dict):
        records = Path(task["records"])
        if (h := self.handles.get(task["execution"])) is not None:  # a thread agent of this driver process
            return ("running" if h["thread"].is_alive() else "finished"), h
        if not (records / "launch.json").is_file():
            return "gone", None  # never started here, or a thread agent that died with an earlier driver process
        handle = {"kind": "process", "records": records, "child": None}
        if (records / "pid.json").is_file() and _alive(handle):
            return "running", handle
        if (records / "exit.json").is_file():
            return "finished", handle
        return "unknown", None  # launched, no exit receipt, not running: never relaunched without the principal's word


def _stop_asked(task: dict) -> bool:
    return (Path(task["records"]) / "stop.json").is_file()


def lock_work(task: dict) -> None:
    """After a stop the step may change nothing more: its work folder and the files in it become read-only, so that
    no deliverable can appear there afterwards (an agent that ignores its stop, or a turn admitted late)."""
    work = Path(task["work"])
    if work.is_dir() and not work.is_symlink():
        for p in work.iterdir():
            if p.is_file() and not p.is_symlink():
                p.chmod(0o444)
        work.chmod(0o555)


def _write_whole(path: Path, value: dict) -> None:
    """Write a small JSON file whole (temporary file, then rename), so a reader never sees half of it."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(value))
    os.replace(tmp, path)


def identity(pid) -> str | None:
    """A process as the kernel records it: its start time and the program it runs (ps lstart and comm; the program
    stays what was executed even if the process rewrites its own command line). None when it is not running."""
    if not isinstance(pid, int) or pid <= 0:
        return None
    out = subprocess.run(["ps", "-o", "lstart=,comm=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return " ".join(out.split()) or None


def _alive(handle: dict) -> bool:
    if handle.get("child") is not None:
        return handle["child"].poll() is None
    pid = json.loads((handle["records"] / "pid.json").read_text())
    if not pid.get("identity") or identity(pid["pid"]) != pid["identity"]:
        return False  # not running, or its number now belongs to another process
    try:  # a zombie of a dead parent is not running
        return os.waitpid(pid["pid"], os.WNOHANG) == (0, 0)
    except ChildProcessError:
        return True


def agent(cfg: dict, task: dict, stop: threading.Event | None = None) -> dict:
    """One stand-in agent's work: sleep, then write the deliverable and report."""
    stop = stop or threading.Event()
    try:
        if stop.wait(cfg.get("sleep", 0.05)):
            return {"outcome": "failed", "error": "stopped"}
        if cfg.get("fail") == "raise":
            raise RuntimeError(f"stand-in {task['node']} failed")
        if cfg.get("fail") == "hang" and stop.wait(3600):
            return {"outcome": "failed", "error": "stopped"}
        rnd = task["round"]
        pick = lambda xs: xs[min(rnd, len(xs)) - 1]
        result = {"outcome": "ok", "output": task["output"], "model": cfg.get("model", task["model"]),
                  "account": cfg.get("account", task["account"])}
        for key in ("verdicts", "choices"):
            if cfg.get(key):
                value = cfg[key].get(str(task.get("item")), cfg[key].get("*")) if isinstance(cfg[key], dict) else cfg[key]
                result[key[:-1]] = pick(value)
        for key in ("more_needed", "replan_request", "items"):
            if cfg.get(key):
                result[key] = cfg[key]
        inputs = {k: v["sha256"] for k, v in task["inputs"].items()}
        Path(task["output"]).write_text(f"{task['purpose']} (round {rnd}{', item ' + str(task['item']) if task.get('item') is not None else ''})\n"
                                        f"Read: {json.dumps(inputs, sort_keys=True)}\n"
                                        + "".join(f"{k.capitalize()}: {result[k]}\n" for k in ("verdict", "choice") if k in result))
        return result
    except Exception as exc:  # noqa: BLE001 - the stand-in reports its failure like a real agent would
        return {"outcome": "failed", "error": repr(exc)}


def stand_ins(config: Path) -> dict:
    """The same stand-in for every route (tests only)."""
    one = StandIn(config)
    return {route: one for route in ROUTES}


if __name__ == "__main__" and sys.argv[1:2] == ["agent"]:  # a detached stand-in agent process
    cfg_path, task_path = Path(sys.argv[2]), Path(sys.argv[3])
    task = json.loads(task_path.read_text())
    cfg = json.loads(cfg_path.read_text()).get(task["node"], {})
    stopped = threading.Event()
    if cfg.get("ignore_stop"):  # an agent that will not stop: it ignores SIGTERM and never looks at stop.json
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        result = agent(cfg, task, threading.Event())
    else:
        signal.signal(signal.SIGTERM, lambda *_: stopped.set())
        result = agent(cfg, task, stopped)
    (task_path.parent / "exit.json").write_text(json.dumps({"execution": task["execution"], "result": result,
                                                           "t": time.time()}))
