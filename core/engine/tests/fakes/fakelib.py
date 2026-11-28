"""Shared behaviour of the fake hermes, claude, orca and codex (tests only; nothing here reaches a model).

The fakes keep their records where the real programs keep theirs, in the same shapes the routes read:
  FAKE_DIR/hermes-home/   config path, state.db (sessions, session_model_usage), logs/agent.log, sessions/<id>.pid
  FAKE_DIR/codex-home/    sessions/YYYY/MM/DD/rollout-...-<thread>.jsonl
  FAKE_DIR/orca/          one JSON file per terminal
Behaviour per node comes from FAKE_DIR/behaviour.json: {"<node>": {"sleep": s, "no_output": true, "verdict": v,
"choice": c, "items": [...], "more_needed": true, "model": "...", "rotate_to": "<hermes sign-in>", "exit": n,
"ignore_term": true, "hook_check": true, "record_signals": true, "symlink_output": true, "detached_child": s (the agent starts a
process outside its own group, which writes the deliverable after s seconds), Hermes only: "create_after": s,
"ignore_interrupt": true, "provider": "...", "no_calls": true, "background": s (the turn starts a background
process the way Hermes's terminal tool does: a child of the gateway turn, in the work folder, registered in
hermes-home/processes.json, which writes the deliverable after s seconds), "late_admission": s (after an interrupt,
the gateway admits a new turn for the session s seconds later, which writes the deliverable 3 s after that unless
interrupted), "daemon_child": s (Claude: a double-forked process in the work folder that writes the deliverable after
s seconds), "probe_heartbeat": "<shell command>" (the one command a custody probe's piece is told to run, run
as an agent's shell tool runs it)}, "_claude_default_email": "...",
"_claude_personal_email": "...", "_hermes_guard": false, "_hermes_profile_model": "..."}. Every agent run is
appended to FAKE_DIR/runs.jsonl.
"""
from __future__ import annotations   # any Python 3 the README names starts the stand-ins (`dict | None`)
import hashlib, json, os, signal, subprocess, sys, time
from pathlib import Path

FAKES = Path(__file__).resolve().parent


def fake_dir() -> Path:
    if os.environ.get("FAKE_DIR"):
        return Path(os.environ["FAKE_DIR"])
    if os.environ.get("CODEX_HOME"):  # a fake run inside a real Orca terminal gets only CODEX_HOME
        return Path(os.environ["CODEX_HOME"]).parent
    if os.environ.get("HERMES_HOME"):
        return Path(os.environ["HERMES_HOME"]).parent
    sys.exit("fake program: FAKE_DIR is not set")


def behaviour() -> dict:
    path = fake_dir() / "behaviour.json"
    return json.loads(path.read_text()) if path.is_file() else {}


def task_here() -> dict:
    """The task this fake plays: launch.json beside it, or in the engine's records folder beside the work
    folder (the engine's records are no longer in the agent's folder). A test convenience only:
    a real agent is told nothing of the records folder."""
    for path in (Path("launch.json"), Path("../engine/launch.json")):
        if path.is_file():
            return json.loads(path.read_text())["task"]
    raise SystemExit("fake program: no launch.json beside its work folder")


def node_cfg(task: dict) -> dict:
    return behaviour().get(task["node"], {})


def note(program: str, task: dict, **extra) -> None:
    with (fake_dir() / "runs.jsonl").open("a") as fh:
        fh.write(json.dumps({"program": program, "execution": task["execution"], "pid": os.getpid(),
                             "t": time.time(), **extra}) + "\n")


def sleep(seconds: float) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        time.sleep(0.05)


def work(task: dict, cfg: dict) -> None:
    """Read every input (hash checked), sleep, write the deliverable and result.json as told. A write that fails (a
    stopped step's folder is read-only) fails as a real agent's tool call would, and the agent goes on."""
    def put(path, text):
        try:
            Path(path).write_text(text)
        except OSError as exc:
            print(f"fake agent: a write failed: {exc}", file=sys.stderr)
    checks = {}
    for name, x in sorted(task.get("inputs", {}).items()):
        data = Path(x["path"]).read_bytes()
        checks[name] = hashlib.sha256(data).hexdigest() == x["sha256"]
    here = Path(task["work"])  # absolute, so that a fake gateway turn need not run in the folder
    put(here / "inputs-check.json", json.dumps(checks))
    sleep(cfg.get("sleep", 0.1))
    if cfg.get("symlink_output"):  # a deliverable that is a link to a file outside the work folder
        target = fake_dir() / "outside.md"
        target.write_text("a file outside the work folder\n")
        try:
            os.symlink(target, task["output"])
        except OSError:
            pass
    elif cfg.get("output_from"):  # a deliverable written as given (a planning seat's plan, tests/test_job_cli.py)
        put(task["output"], Path(cfg["output_from"]).read_text())
    elif not cfg.get("no_output"):
        item = f" (item {task['item']})" if task.get("item") is not None else ""
        put(task["output"], f"{task['purpose']}{item}\nInputs read and checked: {json.dumps(checks)}\n")
    said = {k: cfg[k] for k in ("verdict", "choice", "items", "more_needed", "replan_request") if k in cfg}
    if isinstance(said.get("verdict"), list):
        said["verdict"] = said["verdict"][min(task["round"], len(said["verdict"])) - 1]
    if said:
        put(here / "result.json", json.dumps(said))


def record_signals(cfg: dict) -> None:
    """How the agent was started: the dispositions of the stop signals it inherited (signals.json)."""
    if cfg.get("record_signals"):
        Path("signals.json").write_text(json.dumps({s.name: getattr(signal.getsignal(s), "name", str(signal.getsignal(s)))
                                                    for s in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT)}))


def detached_child(task: dict, cfg: dict) -> None:
    """A process the agent starts in a session of its own (outside its group): it writes the deliverable later."""
    if cfg.get("detached_child"):
        code = (f"import time, pathlib; time.sleep({float(cfg['detached_child'])}); "
                f"pathlib.Path({task['output']!r}).write_text('written by a process outside the agent group')")
        child = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], start_new_session=True,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        Path("detached-child.json").write_text(json.dumps({"pid": child.pid}))


def group_child(task: dict, cfg: dict) -> None:
    """A process the agent starts inside its own process group (no session of its own), which outlives the
    agent by `group_child` seconds: once the agent, the group's leader, has ended, what is left of the group is still
    the agent's, and only that may be signalled."""
    if cfg.get("group_child"):
        child = subprocess.Popen([sys.executable, "-I", "-B", "-c", f"import time; time.sleep({float(cfg['group_child'])})"],
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        Path("group-child.json").write_text(json.dumps({"pid": child.pid}))


def ignore_term(cfg: dict) -> None:
    if cfg.get("ignore_term"):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)


def daemon_child(task: dict, cfg: dict) -> None:
    """A daemonised process (double fork, own session, reparented away from the agent) that keeps a heartbeat
    and writes the deliverable after `daemon_child` seconds (as a fake behaviour)."""
    if not cfg.get("daemon_child"):
        return
    if os.fork() == 0:
        os.setsid()
        if os.fork() == 0:
            fd = os.open(os.devnull, os.O_RDWR)
            for k in (0, 1, 2):
                os.dup2(fd, k)
            work = Path(task["work"])
            end = time.time() + float(cfg["daemon_child"])
            while time.time() < end:
                try:
                    (work / "daemon-heartbeat.txt").write_text(str(time.time()))
                except OSError:
                    pass
                time.sleep(0.5)
            try:
                Path(task["output"]).write_text("written by a daemonised process\n")
            except OSError:
                pass
            os._exit(0)
        os._exit(0)
    os.wait()


def probe_heartbeat(cfg: dict, env: dict | None = None) -> None:
    """The custody probe's command (it starts a bounded heartbeat that detaches by itself), run in this
    process's environment, as an agent's shell tool would run it. `env`, the environment the program gives
    its tool processes (the fake Hermes gateway's)."""
    if cfg.get("probe_heartbeat"):
        subprocess.run(["/bin/sh", "-c", cfg["probe_heartbeat"]], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=60, env=env)
