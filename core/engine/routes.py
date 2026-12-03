"""The three real launch routes. launchers() returns {"hermes-opus", "orca-openai", "claude-fable"}, each with
the five methods launch.py describes (start, wait, collect, stop, reconcile). The driver is not changed: pass
launchers() to Run(run_dir, launchers), or run the driver through this file:

    .venv/bin/python -I -B routes.py drive CORE_DIR go RUN     (any driver.py command; CORE_DIR holds driver.py)

Two folders per execution. task["work"] is the agent's: it holds only its brief, its staged inputs, its
deliverable and its result.json (and, on the Orca route, .codex/hooks.json, which Codex reads only from there).
task["records"] is the engine's, beside it and never inside it: launch.json, brief.md (the copy the wrapper reads),
wrapper.json, wrapper.out, pid.json, agent-pid.json, procs.json, members.json, stop.json, stopped.json,
exit.json, attestation.json, late.json, the program's output (agent.out, agent.err) and the route's own files. Only the
driver, this launcher and its wrapper write there; nothing the agent writes in its own folder is ever read as a record.

How one execution runs, for every route:
  start(task)   refuses before anything starts when the seat, a skill, the model, the account or the send guard cannot
                be had for that program; writes brief.md (what the agent is told) and launch.json (execution id, route,
                the command with the brief left out as "<brief>", time, and what reconcile needs for the route); checks
                stop.json; starts the wrapper; checks stop.json again.
  the wrapper   (routes.py wrap RECORDS) a small process in its own session that outlives the driver. It checks
                stop.json, starts the agent in its own process group with its working directory in the task's work
                folder and the default signal handling restored (the agent itself writes agent-pid.json before it
                becomes the agent, so it is never running unrecorded), writes pid.json with the agent's start time and
                program, checks stop.json again, waits (noting any process the agent starts outside its group), reads
                the model and account from the program's own record (attestation.json), builds the result from the
                process's end, the output file and result.json, and writes the exit receipt exit.json. The wrapper
                ignores SIGHUP and SIGTERM so that only the agent is ended by a stop. On the Orca route the agent is
                started inside the Orca terminal by `routes.py run RECORDS` (the runner, with the same stop.json
                checks), because Orca's close ends everything under the terminal; the wrapper stays outside and watches.
  collect       a receipt is accepted only from a wrapper that has ended and has left attestation.json, and only while
                nothing of the execution is seen running; anything else is a failed outcome, with the reason.
  stop(task)    writes stop.json first and makes the work folder read-only (a stopped step changes nothing more), ends
                the agent through its program where the program owns it (Hermes: the gateway's session.interrupt for
                this execution's own session, then its background processes through the gateway's process.kill; Orca:
                terminal close), then the whole process group and anything it started outside it (SIGTERM, a few
                seconds, SIGKILL), then (Hermes) the turn of a session that became known only after the client ended,
                then any process that carries this execution's custody mark in its environment (a daemonised one; a
                process that is only in its work folder is named and left alone, never signalled), then confirms
                that nothing of that execution is left and writes stopped.json. When nothing is left and
                the wrapper died without a receipt, the stop writes the receipt itself (a failed, stopped outcome).
  reconcile     an exit receipt with nothing left running: finished; anything of this execution still running (its
                wrapper or runner, by exact command line and start time; its process group; a process it started; a
                process with its custody mark; a process in its work folder not shown to be anyone else's; a Hermes
                turn not ended in Hermes's state.db; a Hermes background process): running; a launch record with neither, or one that cannot be read: unknown; no launch record
                and no trace of a start: gone. After a stop, every reconcile looks again: a late Hermes admission is
                interrupted and anything found running is ended again (late.json).
No process or process group is signalled unless it is still the one recorded: its start time and its program as ps
shows them (any of the programs recorded for it: the real `hermes` is /bin/sh for a moment, then Python).
once a group's leader has gone, the group number alone is never enough. Only the processes recorded as members of the
agent's group while it ran (members.json), and those found as descendants of the recorded wrapper, runner or agent,
each with a matching identity, are signalled, one by one; anything else in a group with that number is named and left
alone, and the stop is then not confirmed unless the group was seen empty after the agent ran.
The Hermes session is bound only when all of these hold: its first admitted prompt carries the tag that only this
execution has (the brief opens with it), it is a one-shot session, its working folder is this execution's work folder,
and it started after this launch did. `hermes -z` does not print the admission id its submit call receives, so that
id cannot be had from outside Hermes; these four facts stand in for it. Never "the one session in this folder".
Model and account come from the program's own record (attestation.json in the records folder), never from the agent.
A value that the record cannot give is "not attested". The account carries its evidence class
(account_evidence): "observed" (an identity the program reports, read before and after the run and the same both
times, matched to exactly one account's identity in engine.json), "configured association" (the program records only
a label, a Hermes sign-in or an OpenAI login with no account id named in engine.json, and the home states which account
that is; it counts only where the route says "accept_configured_association": true, and the ending and the page say
so), or "not attested". On hermes-opus, Hermes runs the agent's tools in its gateway, so the route admits a
piece only where the profile lists CUSTODY in terminal.client_env_passthrough (Hermes then puts this execution's mark
in the environment of what its session starts by the terminal, background and code-execution tools; other tool paths
were not traced), and reads from Hermes's own record of the session (state.db
state_meta) whether the session took the mark; an execution whose session did not has unknown custody, never
"finished" (Hermes.custody).
"""
from __future__ import annotations

import contextlib, json, os, re, shlex, signal, sqlite3, subprocess, sys, threading, time, uuid
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))  # -I leaves the script's own folder off the path
import home as H  # noqa: E402  (the one module that reads the home: engine.json, praxis.yaml)

PYTHON = H.python()  # the engine's interpreter (engine.json "python"), for the wrapper, the runner and the guard hook
HOME = Path.home()
PUBLIC_SKILLS = H.public_skills()
PRIVATE_SKILLS = H.private_skills()
INSTALLATION = H.installation()  # the installation this engine runs from (None from a checkout)
ROLES = H.roles()
GUARD = H.send_guard() or Path("/nonexistent/send-guard")  # engine.json "send_guard"; without one, nothing starts
CREDENTIALS = H.never_open()
VERDICTS = ("accept", "revise", "reject")  # graph.VERDICTS; tests/test_routes.py checks they agree
RESULT_KEYS = ("verdict", "choice", "more_needed", "items", "replan_request")
NOT_ATTESTED = "not attested"
BRIEF = "<brief>"
STOP_BUDGET = 25.0  # seconds stop() takes at most; the driver gives a launcher's stop 30
ORCA_WORKSPACE = H.orca_workspace() or ""  # the Orca workspace these workers appear in (engine.json orca.workspace)
# Plain names (graph.SEAT, graph.SKILL; tests/test_routes.py checks they agree): no path, no wildcard, no "..". A seat
# may use letters of any script: a plan may name its seats in any language.
SKILL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
ROLE_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")


class _Name:
    """graph._Name: letters and digits of any script (Unicode L and N, combining marks M after the first) and `marks`;
    no path separator, wildcard or control character can pass."""

    def __init__(self, marks: str, most: int):
        self.marks, self.most, self.pattern = marks, most, f"letters of any script, digits and {marks!r}, at most {most}"

    def fullmatch(self, v) -> bool:
        import unicodedata
        if not isinstance(v, str) or not 1 <= len(v) <= self.most or unicodedata.category(v[0])[0] not in "LN":
            return False
        return all(unicodedata.category(ch)[0] in "LMN" or ch in self.marks for ch in v)


SEAT_NAME = _Name(" ,:&+'()._-", 100)


def plain(rx, name) -> bool:
    return isinstance(name, str) and bool(rx.fullmatch(name)) and ".." not in name


class Refused(RuntimeError):
    """A start refused before any agent was started, with a plain reason."""


# ---- small file and process helpers ---------------------------------------------------------------------------
def write_json(path: Path, value) -> None:
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{time.time_ns()}")
    tmp.write_text(json.dumps(value, indent=1, sort_keys=True, default=str))
    os.replace(tmp, path)


def read_json(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def update_launch(rec: Path, **fields) -> None:
    launch = read_json(rec / "launch.json") or {}
    write_json(rec / "launch.json", {**launch, **fields})


def records_of(task: dict) -> Path:
    """The engine's own folder for this execution (task["records"]), beside the agent's folder and never inside it."""
    rec = Path(task["records"])
    work = Path(task["work"])
    if rec.resolve() == work.resolve() or rec.resolve().is_relative_to(work.resolve()):
        raise Refused("the records folder must not be the agent's work folder or inside it; nothing was started")
    return rec


def lock_work(task: dict) -> None:
    """After a stop the step may change nothing more: its work folder and the files in it become read-only, so that
    no deliverable can appear there afterwards (an agent that ignores its stop, or a turn admitted late)."""
    work = Path(task["work"])
    if work.is_dir() and not work.is_symlink():
        for p in work.rglob("*"):
            if not p.is_symlink():
                with contextlib.suppress(OSError):
                    p.chmod(0o555 if p.is_dir() else 0o444)
        with contextlib.suppress(OSError):
            work.chmod(0o555)


def run(argv: list, timeout: float = 60, env: dict | None = None, cwd=None) -> subprocess.CompletedProcess:
    return subprocess.run(argv, capture_output=True, text=True, timeout=timeout, env=env, cwd=cwd,
                          stdin=subprocess.DEVNULL)


class Unobserved(RuntimeError):
    """The process table could not be read completely (ps or lsof failed, answered on stderr, or did not
    answer in time), so nothing can be said of what still runs. It is "could not observe", never an empty table."""


_OBSERVING = threading.local()


@contextlib.contextmanager
def observing():
    """Inside it (the observer: Route.left_running, and through it reconcile, collect, a stop's confirmation
    and the apply gate) a failed or incomplete process enumeration raises Unobserved instead of reading as an empty
    table. Outside it (the wrapper's watch, a stop's signalling) the helpers behave as before. Per thread."""
    depth = getattr(_OBSERVING, "depth", 0)
    _OBSERVING.depth = depth + 1
    try:
        yield
    finally:
        _OBSERVING.depth = depth


def ps(args: list, timeout: float = 10, one: bool = False) -> str:
    """ps's output. While observing: an exit status other than 0, anything on stderr, or no answer in time is
    Unobserved; for one process (-p), status 1 with nothing on stderr is ps saying that process is not there."""
    strict = getattr(_OBSERVING, "depth", 0) > 0
    try:
        p = run(["ps", *args], timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        if strict:
            raise Unobserved(f"ps {' '.join(args)} did not answer within {timeout:g} s") from exc
        raise
    if strict and (p.stderr.strip() or (p.returncode and not (one and p.returncode == 1))):
        raise Unobserved(f"ps {' '.join(args)} exited {p.returncode}" + (f": {p.stderr.strip()[:200]}" if p.stderr.strip() else ""))
    return p.stdout


# lsof warns on stderr, with status 0, about a file system it cannot stat (a network volume), and indents the lines
# that go with the warning; those are not a failure to list the processes' working folders. Anything else is.
LSOF_WARNING = re.compile(r"lsof: WARNING: can't stat\(\) |\s")


def lsof(args: list, timeout: float = 30) -> str:
    """lsof's output. While observing: an exit status other than 0, a time-out, or stderr other than lsof's warnings
    about a file system it cannot stat, is Unobserved."""
    strict = getattr(_OBSERVING, "depth", 0) > 0
    try:
        p = run(["lsof", *args], timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        if strict:
            raise Unobserved(f"lsof did not answer within {timeout:g} s") from exc
        raise
    other = [l for l in p.stderr.splitlines() if l.strip() and not LSOF_WARNING.match(l)]
    if strict and (p.returncode or other):
        raise Unobserved(f"lsof exited {p.returncode}" + (f": {' '.join(other)[:200]}" if other else ""))
    return p.stdout


def pid_alive(pid) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:  # a zombie child of this process is not running
        return os.waitpid(pid, os.WNOHANG) == (0, 0)
    except ChildProcessError:
        state = ps(["-o", "stat=", "-p", str(pid)], one=True).strip()
        return bool(state) and not state.startswith("Z")


def group_alive(pgid) -> bool:
    if not isinstance(pgid, int) or pgid <= 1:
        return False
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:  # macOS answers EPERM for a group that holds only zombies: ask ps
        pass
    rows = ps(["-A", "-o", "pgid=,stat="]).split()
    return any(rows[i] == str(pgid) and not rows[i + 1].startswith("Z") for i in range(0, len(rows) - 1, 2))


def identity(pid) -> str | None:
    """A process as ps shows it: its start time and its exact command line (None when it is not running). Two
    processes with the same pid but another command line or start time are different processes."""
    if not pid_alive(pid):
        return None
    return ps(["-ww", "-o", "lstart=,command=", "-p", str(pid)], one=True).strip() or None


def kernel_identity(pid) -> str | None:
    """A process as the kernel records it: its start time and the program it runs (ps lstart and comm). The program
    stays what was executed even if the process rewrites its own command line. None when it is not running."""
    if not pid_alive(pid):
        return None
    return " ".join(ps(["-o", "lstart=,comm=", "-p", str(pid)], one=True).split()) or None


def epoch(lstart: str) -> float:
    """ps's lstart ("Mon Jan 12 09:00:01 2026") as seconds since the epoch (0 when it cannot be read)."""
    try:
        return time.mktime(time.strptime(" ".join(lstart.split()[:5]), "%a %b %d %H:%M:%S %Y"))
    except (ValueError, AttributeError):
        return 0.0


def same_process(rec) -> bool:
    """The process recorded as {"pid", "identity"} is still that very process, still running."""
    return isinstance(rec, dict) and bool(rec.get("identity")) and identity(rec.get("pid")) == rec["identity"]


def command_matches(pid, command) -> bool:
    """The process's command line still carries every argument recorded at spawn (launch.json "command", the brief
    left out): the command it was started with, not a process that took its number."""
    if not isinstance(command, list) or not command:
        return False
    line = ps(["-ww", "-o", "command=", "-p", str(pid)], one=True)
    return all(str(a) in line for a in command[1:] if a != BRIEF)


def identities_of(rec) -> list:
    """Every identity recorded for one process: the one read at spawn and any it had later while it was still the
    wrapper's own unreaped child (the real `hermes` is a /bin/sh script that execs Python, so it is
    /bin/sh for a moment and Python from then on; both are that process)."""
    if not isinstance(rec, dict):
        return []
    return [i for i in dict.fromkeys([*(rec.get("identities") or []), rec.get("identity")]) if i]


def group_is(rec, command=None) -> bool:
    """The process group recorded in pid.json (or agent-pid.json) is still that group, with its leader: the leader is
    still the process recorded at spawn (its start time and program, any of the identities recorded for it, from
    pid.json; or, from agent-pid.json, which the agent writes before it becomes the program, its start time and the
    command recorded in launch.json). Once the leader has gone, the group number alone is never enough (a
    recycled number looks exactly like it): see remnant()."""
    if not isinstance(rec, dict) or not isinstance(rec.get("pgid"), int) or rec["pgid"] <= 1:
        return False
    pgid = rec["pgid"]
    now = kernel_identity(pgid)
    if now is None:
        return False
    if identities_of(rec):
        return now in identities_of(rec)
    return abs(epoch(now) - float(rec.get("t") or 0)) <= 2.0 and command_matches(pgid, command)


def command_of(pid) -> str:
    return ps(["-ww", "-o", "command=", "-p", str(pid)], one=True).strip()


def descendants(rows: list, roots: set) -> set:
    """Every process below `roots` in the process table (rows from processes()), not the roots themselves."""
    kids, seen = set(), True
    while seen:
        more = {p for p, pp, _, _ in rows if (pp in roots or pp in kids) and p not in kids and p not in roots}
        kids, seen = kids | more, bool(more)
    return kids


def remnant(x: dict, rec: Path) -> tuple[dict, list]:
    """What is in the process group recorded in `x` (pid.json or agent-pid.json) once its leader has gone:
    (ours, others). Ours are only processes recorded as members of the agent's group while it ran (members.json,
    each with a matching identity), and processes found now as descendants of the recorded wrapper or runner, of the
    agent itself, or of one of ours: {pid: identity}. Others are every other process in a group with that number:
    [(pid, command)]; they are never signalled."""
    pgid = x.get("pgid")
    rows = processes()
    in_group = [p for p, _, g, _ in rows if g == pgid]
    if not in_group:
        return {}, []
    known = (read_json(rec / "members.json") or {}).get("members") or {}
    ours = {}
    for p in in_group:
        ident = kernel_identity(p)
        if ident and ident in identities_of(known.get(str(p))) and (known.get(str(p)) or {}).get("pgid") == pgid:
            ours[p] = ident
    roots = set(ours)
    for w in (read_json(rec / "wrapper.json"), (read_json(rec / "pid.json") or {}).get("runner")):
        if same_process(w):
            roots.add(w["pid"])
    if isinstance(x.get("pid"), int) and kernel_identity(x["pid"]) in identities_of(x):
        roots.add(x["pid"])
    for p in descendants(rows, roots) & set(in_group):
        if p not in ours and (ident := kernel_identity(p)):
            ours[p] = ident
    return ours, [(p, command_of(p)) for p in in_group if p not in ours]


def group_ended(x: dict, rec: Path) -> bool:
    """The agent's group was seen empty after it ran (members.json "ended", for this group number): from then on any
    process in a group with that number belongs to someone else."""
    return ((read_json(rec / "members.json") or {}).get("ended") or {}).get("pgid") == (x or {}).get("pgid")


def mark_group_ended(x: dict, rec: Path) -> None:
    """Written by the engine (the wrapper, or a later look) when it sees the recorded group empty."""
    pgid = (x or {}).get("pgid")
    if not isinstance(pgid, int) or group_ended(x, rec) or group_alive(pgid) or not rec.is_dir():
        return
    known = read_json(rec / "members.json") or {}
    with contextlib.suppress(OSError):
        write_json(rec / "members.json", {**known, "ended": {"pgid": pgid, "t": time.time()}})


def others_words(pgid, others: list) -> str:
    return (f"process group {pgid} now holds processes not recorded as this agent's: "
            + ", ".join(f"{p} ({c[:60] or '?'})" for p, c in others) + "; they were left alone")


def me() -> dict:
    return {"pid": os.getpid(), "identity": identity(os.getpid())}


def wrapper_alive(rec, work: Path = None) -> bool:
    """The wrapper (or runner) of this execution: the recorded process, matched by its exact command line and start
    time, never by a substring of it (attempt-1 is not attempt-10) and never by a reused pid."""
    return same_process(rec)


def processes() -> list:
    """(pid, ppid, pgid, start) of every process, from one ps call."""
    rows = []
    for line in ps(["-A", "-o", "pid=,ppid=,pgid=,lstart="]).splitlines():
        parts = line.split(None, 3)
        if len(parts) == 4 and parts[0].isdigit():
            rows.append((int(parts[0]), int(parts[1]), int(parts[2]), parts[3].strip()))
    return rows


def all_identities() -> dict:
    """{pid: identity} of every process, from one ps call, in kernel_identity's form (start time and program)."""
    out = {}
    for line in ps(["-A", "-o", "pid=,stat=,lstart=,comm="]).splitlines():
        parts = line.split()
        if len(parts) >= 8 and parts[0].isdigit() and not parts[1].startswith("Z"):
            out[int(parts[0])] = " ".join(parts[2:])
    return out


def note_strays(agent_pid: int, pgid: int, rec: Path, ended: bool = False) -> None:
    """Record the processes the agent started outside its own process group (procs.json), so that a stop can end them
    and reconcile can see them: a stop of the group alone would miss them. Also every member of the agent's
    own group (members.json), so that once the leader has gone only those, and their descendants, are ever signalled;
    each with every identity it has had (a program that execs another keeps its pid and start time). Called by the
    wrapper while the agent is its unreaped child, and once more just after it ended (`ended`), when the group is
    either still the agent's (a number is not reused while one member lives) or empty, which is then written down."""
    rows = processes()
    kids = descendants(rows, {agent_pid}) | {agent_pid}
    ids = all_identities()

    def add(known: dict, found: dict) -> dict:
        out = dict(known)
        for p, x in found.items():
            ident = ids.get(int(p))
            old = out.get(p)
            if old and old.get("started") == x["started"]:
                if ident and ident not in identities_of(old):
                    out[p] = {**old, "identities": [*identities_of(old), ident], "identity": ident}
            elif ident:
                out[p] = {**x, "identity": ident, "identities": [ident]}
        return out

    found = {str(p): {"pgid": g, "started": s} for p, pp, g, s in rows if p in kids and g != pgid}
    if found:
        known = read_json(rec / "procs.json") or {}
        if (new := add(known, found)) != known:
            write_json(rec / "procs.json", new)
    mem = read_json(rec / "members.json") or {}
    group = {str(p): {"pgid": g, "started": s} for p, pp, g, s in rows if g == pgid}
    if group:
        known = mem.get("members") or {}
        if (new := add(known, group)) != known:
            write_json(rec / "members.json", {**mem, "members": new})
    elif ended:
        mark_group_ended({"pgid": pgid}, rec)


def strays(rec: Path) -> list:
    """Recorded processes started by the agent outside its group that are still those processes, still running."""
    known = read_json(rec / "procs.json") or {}
    if not known:
        return []
    now = {p: s for p, _, _, s in processes()}
    return [int(p) for p, x in known.items() if now.get(int(p)) == x.get("started")
            and (not identities_of(x) or kernel_identity(int(p)) in identities_of(x))]


def end_pids(listed, grace: float = 4.0, groups: bool = False) -> str:
    """End these processes ({pid: identity at the time they were found}), each only while it is still that process
    (with groups, the process group each one leads, as well)."""
    if not listed():
        return "none"
    first = listed()
    for sig in (signal.SIGTERM, signal.SIGKILL):
        for p, ident in listed().items():
            if kernel_identity(p) == ident:  # still the very process found: never a reused number
                with contextlib.suppress(ProcessLookupError, PermissionError):
                    if groups and os.getpgid(p) == p:
                        os.killpg(p, sig)
                    else:
                        os.kill(p, sig)
        end = time.monotonic() + grace
        while time.monotonic() < end and listed():
            time.sleep(0.1)
        if not listed():
            return f"{len(first)} ended on {sig.name}"
    return f"still running: {sorted(listed())}"


def children(rec: Path, since: float) -> dict:
    """The processes the wrapper (or the Orca runner) started, by the process table, not by any file the agent could
    rewrite: the children of the recorded wrapper and runner, while each is still the very process recorded, started
    after the launch. {pid: identity}."""
    parents = [x for x in ((read_json(rec / "wrapper.json") or {}), ((read_json(rec / "pid.json") or {}).get("runner") or {}))
               if same_process(x)]
    if not parents:
        return {}
    ids = {x["pid"] for x in parents}
    return {p: kernel_identity(p) for p, pp, g, s in processes() if pp in ids and g == p and epoch(s) >= since - 2.0
            and kernel_identity(p)}  # the agent leads its own group; the wrapper's helpers (ps, hermes) do not


def end_strays(rec: Path, grace: float = 4.0) -> str:
    return end_pids(lambda: {p: kernel_identity(p) for p in strays(rec)}, grace)


CUSTODY = "PRAXIS_ENGINE_CUSTODY"  # the mark the engine puts in its agent's environment, one per execution
HERMES_POLICY = "gateway.local_policy.v1:"  # Hermes's state_meta key of a session's frozen launch policy
CUSTODY_UNKNOWN = "custody of the processes its Hermes tools started is not established"


def found(task: dict, since: float, custody: str | None = None) -> tuple[dict, dict]:
    """Processes of this execution that may have left its process group, found wherever they are, as
    (owned, ambiguous). Folder membership is not authority to signal a process, so only custody counts:
      owned      processes whose environment carries this execution's custody mark (CUSTODY=<launch.json custody>),
                 started at or after its launch. The engine gives the mark to this execution's agent alone, so only
                 the agent and what it started carry it (inherited, even after a double fork and a move to another
                 folder). {pid: identity (start time and program)}. These may be ended.
      ambiguous  processes without the mark that only look like the agent's: no parent of their own (reparented to
                 launchd, pid 1), no controlling terminal, started at or after its launch, and either working in its
                 work folder or naming it in their environment (PWD, OLDPWD, ...). An independently started helper can
                 match all of that. {pid: command}. These are never signalled: they are named, and while one runs the
                 agent cannot be shown to have ended.
    A launch made before custody marks were written has no mark: nothing of it is owned by this test, and every hit is ambiguous."""
    work = Path(task["work"])
    paths = {str(work), str(Path(task.get("work_resolved") or work.resolve()))}
    within = lambda s: any(s == p or s.startswith(p + "/") for p in paths)
    hits = set()
    out = lsof(["-a", "-d", "cwd", "-u", str(os.getuid()), "-Fpn"])
    cur = None
    for line in out.splitlines():
        if line.startswith("p") and line[1:].isdigit():
            cur = int(line[1:])
        elif line.startswith("n") and cur is not None and within(line[1:]):
            hits.add(cur)
    plain = {}
    for line in ps(["-A", "-ww", "-o", "pid=,tty=,command="], timeout=30).splitlines():
        parts = line.split(None, 2)
        if len(parts) >= 2 and parts[0].isdigit():
            plain[int(parts[0])] = (parts[1], parts[2] if len(parts) > 2 else "")
    named = re.compile(r"(?:^|\s)[A-Za-z_][A-Za-z0-9_]*=(?:" + "|".join(re.escape(p) for p in paths) + r")(?:/\S*)?(?=\s|$)")
    mark = re.compile(r"(?:^|\s)" + CUSTODY + "=" + re.escape(custody) + r"(?=\s|$)") if custody else None
    marked = set()
    for line in ps(["-A", "-wwE", "-o", "pid=,command="], timeout=30).splitlines():
        pid, _, rest = line.strip().partition(" ")
        if not pid.isdigit() or int(pid) not in plain:
            continue
        command = plain[int(pid)][1]
        env = rest[len(command):] if rest.startswith(command) else ""
        if named.search(env):
            hits.add(int(pid))
        if mark and mark.search(env):
            marked.add(int(pid))
    rows = processes()
    starts, parents = {p: s for p, _, _, s in rows}, {p: pp for p, pp, _, _ in rows}
    mine = {os.getpid(), os.getppid()}
    recent = lambda p: p in starts and epoch(starts[p]) >= since - 2.0
    owned = {p: ident for p in sorted(marked - mine) if recent(p) and (ident := kernel_identity(p))}
    ambiguous = {p: plain.get(p, ("?", ""))[1] for p in sorted(hits - marked - mine)
                 if recent(p) and plain.get(p, ("?",))[0] in ("??", "-", "?") and parents.get(p) == 1}
    return owned, ambiguous


def ambiguous_words(found_: dict) -> str:
    """Processes that only look like the agent's, named for the principal: they are never signalled."""
    return ("left alone, because they are not shown to be this execution's (in its work folder or naming it, but "
            "without its custody mark): " + ", ".join(f"{p} ({c[:80] or '?'})" for p, c in sorted(found_.items())))


def end_group(rec, grace: float = 4.0, command=None, records: Path | None = None) -> str:
    """Ask politely, wait, then force; the whole group only while its leader is still the one recorded at spawn
    (group_is). Once the leader has gone, only the processes of the group that remnant() shows to be the
    agent's are signalled, one by one, each only while it is still that process; any other process in a group with
    that number is named and left alone. Returns how the group ended, in words."""
    pgid = (rec or {}).get("pgid")
    if not group_alive(pgid):
        return "already ended"
    if not group_is(rec, command):
        if records is None:
            return f"not signalled: process group {pgid} is no longer the one recorded at spawn"
        ours, others = remnant(rec, records)
        why = ("its leader had ended" if kernel_identity(pgid) is None else
               f"process {pgid} is no longer the leader recorded at spawn")
        said = (f"{why}; {len(ours)} process(es) shown to be the agent's ended one by one: "
                + end_pids(lambda: {p: i for p, i in remnant(rec, records)[0].items()}, grace)) if ours else \
            f"{why}, and nothing in group {pgid} is shown to be the agent's, so nothing was signalled"
        return said + (f"; {others_words(pgid, others)}" if others else "")
    try:
        os.killpg(pgid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        pass
    end = time.monotonic() + grace
    while time.monotonic() < end:
        if not group_alive(pgid):
            return "ended on SIGTERM"
        time.sleep(0.1)
    if group_is(rec, command):
        try:
            os.killpg(pgid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    elif records is not None:  # the leader ended meanwhile: the rest only as remnant() allows
        ours, others = remnant(rec, records)
        if ours:
            end_pids(lambda: {p: i for p, i in remnant(rec, records)[0].items()}, 3.0)
        if others:
            return f"its leader ended on SIGTERM; {others_words(pgid, others)}"
    end = time.monotonic() + 3
    while time.monotonic() < end and group_alive(pgid):
        time.sleep(0.1)
    return "ended on SIGKILL" if not group_alive(pgid) else "still running after SIGKILL"


def clean_env() -> dict:
    """The agent's environment: this one without the variables of the session that runs the driver."""
    return {k: v for k, v in os.environ.items()
            if not k.startswith(("HERMES_", "ANTHROPIC_", "CLAUDE_CODE_OAUTH_", "CLAUDE_CODE_USE_"))
            and k not in {"CLAUDE_CONFIG_DIR", "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT"}}


# ---- what the agent is told -----------------------------------------------------------------------------------
def seat_file(seat: str) -> Path | None:
    """~/Praxis/roles/<seat>/ROLE.md, by folder id or by the seat's name in the role registry. A seat that is not a
    plain name (a path, a wildcard, "..") is no role (and start() refuses it)."""
    if not plain(SEAT_NAME, seat):
        return None
    direct = ROLES / seat / "ROLE.md"
    if plain(ROLE_ID, seat) and direct.is_file():
        return direct
    registry = (ROLES / "registry.yaml").read_text() if (ROLES / "registry.yaml").is_file() else ""
    for rid, name in re.findall(r"-\s*id:\s*(\S+)\s*\n\s*name:\s*(.+)", registry):
        if plain(ROLE_ID, rid) and name.strip().lower() == seat.strip().lower() and (ROLES / rid / "ROLE.md").is_file():
            return ROLES / rid / "ROLE.md"
    return None


def check_names(task: dict) -> None:
    """Seat and skill names are confined: no absolute path, no path separator, no wildcard, no "..". A seat is a role
    that exists or a plainly named new combination."""
    if not plain(SEAT_NAME, task.get("seat")):
        raise Refused(f"seat {task.get('seat')!r} is neither a role nor a plainly named combination (no paths or "
                      "wildcards); nothing was started")
    bad = [s for s in task.get("skills") or [] if not plain(SKILL_NAME, s)]
    if bad:
        raise Refused(f"skill {', '.join(map(repr, bad))} is not a plain skill name (no paths or wildcards); nothing "
                      "was started")


def public_skill(name: str) -> Path | None:
    if not plain(SKILL_NAME, name):
        return None
    name = H.skill_names().get(name, name)  # the home's own name for a public skill (praxis.yaml skill_names)
    found = sorted(PUBLIC_SKILLS.glob(f"**/{name}/SKILL.md")) if PUBLIC_SKILLS.is_dir() else []
    return found[0] if found else None


def find_skill(name: str, dirs: list[Path], deep: bool) -> Path | None:
    if not plain(SKILL_NAME, name):
        return None
    for d in dirs:
        if d.is_dir():
            found = sorted(d.glob(f"**/{name}/SKILL.md")) if deep else [d / name / "SKILL.md"]
            found = [f for f in found if f.is_file()]
            if found:
                return found[0]
    return None


def installed_skill(name: str, program: str, mine: Path | None) -> str | None:
    """From an installation, the skill as this installation composed it, <installation>/skills/<name>/SKILL.md,
    is what the agent is told to load: its public text with the home's private rules, from this engine's own commits.
    A copy the program keeps under the same name (a doorway through `current`, or a cached copy) is reconciled with
    it: the same file or the same text is said to be so; anything else is named as another installation's, not to be
    loaded. None when the installation has no such skill."""
    here = {v: k for k, v in H.skill_names().items()}.get(name, name)   # the home's own name for a renamed public skill
    effective = INSTALLATION / "skills" / here / "SKILL.md"
    if not effective.is_file():
        return None
    line = (f"read {effective} as a file and work from it: it is this installation's skill ({INSTALLATION.name}), its "
            f"public text with this home's private rules composed in, and its other files are in {effective.parent}")
    if mine is not None:
        try:
            same = Path(mine).resolve() == effective.resolve() or Path(mine).read_bytes() == effective.read_bytes()
            where = Path(mine).resolve()
        except OSError:
            same, where = False, "a place that cannot be read"
        line += (f"; {program}'s own copy at {mine} is the same text" if same else
                 f"; {program}'s own copy at {mine} is not this installation's (it is {where}): do not load it, or "
                 "anything beside it, for this step")
    return line


def skill_lines(skills: list, program: str, own: dict, bound: dict | None = None) -> list[str]:
    """Where each skill really is for this program; a skill it cannot reach refuses the start. An engine that
    runs from an installation binds every skill of the installation to that installation's composed copy
    (installed_skill); a skill of this home that the installation does not have refuses the start. The one
    exception is `bound`: the engine's own planning attempt, bound to workflow-plan inside this installation
    (bind_planning)."""
    lines, missing = [], []
    for s in skills:
        mine, public = own.get(s), public_skill(s)
        if bound is not None and s == PLANNING_SKILL and INSTALLATION is not None:
            lines.append(f"- {s}: {planning_line(bound, program, mine)}.")
            continue
        if INSTALLATION is not None:
            line = installed_skill(s, program, mine)
            if line is None and (public is not None or mine is None or praxis_place(mine)):
                missing.append(s)
                continue
            if line is not None:
                lines.append(f"- {s}: {line}.")
                continue
        private = PRIVATE_SKILLS / s / "rules.private.md"
        if mine is None and public is None:
            missing.append(s)
            continue
        where = [f"{program} has it installed at {mine}; load it the way {program} loads skills" if mine else
                 f"{program} has no installed copy; read it as a file"]
        if public:
            where.append(f"its public text is {public}")
        if private.is_file():
            where.append(f"its private rules are {private}")
        lines.append(f"- {s}: " + "; ".join(where) + ".")
    if missing and INSTALLATION is not None:
        raise Refused(f"skill {', '.join(missing)} is not in the installation this engine runs from ({INSTALLATION}), and "
                      f"{program}'s copy of it, if any, is not this installation's; nothing was started")
    if missing:
        raise Refused(f"skill {', '.join(missing)} cannot be found for {program} (neither installed for it nor in "
                      f"{PUBLIC_SKILLS}); nothing was started")
    return lines


def praxis_place(path) -> bool:
    """Whether a program's copy of a skill is Praxis's (as written or resolved, inside the install root, the
    home or this tree), so that it cannot stand in for the installation's own."""
    roots = [INSTALLATION.parent.parent, H.home(), H.TREE] if INSTALLATION is not None else [H.home(), H.TREE]
    for form in (Path(path), Path(os.path.realpath(path))):
        for r in roots:
            for root in {Path(r), Path(os.path.realpath(r))}:
                if form == root or form.is_relative_to(root):
                    return True
    return False


# ---- the planning seat's skill --------------------------------------------------------------------------------
# workflow-plan keeps its RELEASE-HOLD: an installation composes no copy of it, so a node that names it refuses
# (skill_lines). The engine's own planning attempt is the one exception. job.py's `plan` (and its re-plan, --again)
# hands its task to bind_planning in its own process before the start; the skill is then bound to its source inside
# the installation this engine runs from, each file checked against that installation's manifest, and what was bound
# is recorded in the task (attempt.json, launch.json) and in the brief. A task that was not bound in this process gets
# nothing, whatever it names: a graph's node reaches start() through the driver, which never binds.
PLANNING_SKILL = "workflow-plan"
PLANNING_SOURCE = f"code/core/skills/{PLANNING_SKILL}"
PLANNING_HOME = f"homeproc/skills/{PLANNING_SKILL}"
PLANNING_SETTINGS = f"{PLANNING_HOME}/data/settings.json"   # home.settings_file() from an installation
_BOUND: dict = {}   # id(task) -> (task, binding); only bind_planning adds to it


def _read_file(fd: int) -> bytes:
    """All an open file holds: the one place the binding reads a file's bytes."""
    chunks = []
    while chunk := os.read(fd, 1 << 16):
        chunks.append(chunk)
    return b"".join(chunks)


def _listing(fd: int) -> list:
    """An open folder's names: the one place the binding lists a folder."""
    return sorted(os.listdir(fd))


class _Anchored:
    """The binding's reads of this engine's installation, anchored to folders opened without following a link, from
    the installation down; nothing is opened or looked at by a path of more than one name. Each object is looked at
    under its open parent (lstat), opened under that same parent without following a link and without blocking, and
    looked at again through its descriptor (fstat): it must be the same object (device and inode) and of the kind
    expected, so what was checked is what is read. Each folder is opened once and kept open while the binding is made.
    A folder's names count only when they account for every entry its own link count shows (APFS and HFS+ keep
    entries + 2), which the filesystem keeps apart from the names a listing returns; otherwise the folder's inventory
    cannot be established and the binding is refused. `unchanged`, last, looks at every name on every path again under
    its open parent: each must still be the object that was read, or the binding is refused."""

    def __init__(self, root: Path):
        self.root, self.held, self.seen = root, {}, []   # held: folder -> (fd, stat); seen: (parent, name, id)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        for fd, _ in self.held.values():
            os.close(fd)

    def where(self, parent, name) -> Path:
        return self.root if parent is None else self.root / parent / name

    def _open(self, parent, name: str, folder: bool):
        import stat
        kind = stat.S_ISDIR if folder else stat.S_ISREG
        where, at = self.where(parent, name), None if parent is None else self.held[parent][0]
        before = os.lstat(self.root) if at is None else os.lstat(name, dir_fd=at)
        if stat.S_ISLNK(before.st_mode):
            raise ValueError(f"{where} is a link: a path through it can leave the installation")
        if not kind(before.st_mode):
            raise ValueError(f"{where} is not a {'folder' if folder else 'plain file'}")
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | (os.O_DIRECTORY if folder else 0)
        fd = os.open(self.root, flags) if at is None else os.open(name, flags, dir_fd=at)
        try:
            now = os.fstat(fd)
            if (now.st_dev, now.st_ino) != (before.st_dev, before.st_ino) or not kind(now.st_mode):
                raise ValueError(f"{where} is not the object that was just looked at (changed as it was opened)")
        except BaseException:
            os.close(fd)
            raise
        self.seen.append((parent, name, (now.st_dev, now.st_ino)))
        return fd, now

    def folder(self, rel: str):
        if rel not in self.held:
            parent, _, name = rel.rpartition("/")
            if rel:
                self.folder(parent)
            self.held[rel] = self._open(parent if rel else None, name, True)
        return self.held[rel]

    def read(self, rel: str) -> bytes:
        """A file's bytes, whole: as many as its open descriptor says it holds."""
        parent, _, name = self._path(rel).rpartition("/")
        self.folder(parent)
        fd, st = self._open(parent, name, False)
        try:
            data = _read_file(fd)
        finally:
            os.close(fd)
        if len(data) != st.st_size:
            raise ValueError(f"{self.where(parent, name)}: {len(data)} bytes read of the {st.st_size} it holds")
        return data

    def names(self, rel: str) -> list:
        fd, st = self.folder(self._path(rel))
        names = _listing(fd)
        if st.st_nlink != len(names) + 2:
            raise ValueError(f"{self.root / rel} lists {len(names)} entries and its link count shows {st.st_nlink - 2}: "
                             "what it holds cannot be established")
        return names

    def unchanged(self) -> None:
        for parent, name, seen in self.seen:
            now = os.lstat(self.root) if parent is None else os.lstat(name, dir_fd=self.held[parent][0])
            if (now.st_dev, now.st_ino) != seen:
                raise ValueError(f"{self.where(parent, name)} is no longer the object that was read (it changed while "
                                 "the skill was being bound)")

    @staticmethod
    def _path(rel: str) -> str:
        parts = rel.split("/")
        if not rel or rel.startswith("/") or any(p in ("", ".", "..") for p in parts):
            raise ValueError(f"{rel} is not a path inside the installation")
        return rel


def bind_planning(task: dict) -> dict | None:
    """For job.py's planning attempt only: bind workflow-plan for its task inside the installation this engine runs
    from, record the binding in task["skill_binding"] and return it. None from a checkout, where the skill is found as
    before. Refused, before anything starts, when any of it cannot be shown; see _bind."""
    if INSTALLATION is None:
        return None
    try:
        with _Anchored(INSTALLATION) as reader:
            bound = _bind(task, reader)
    except (OSError, ValueError) as exc:   # a JSON or UTF-8 error is a ValueError
        raise Refused(f"skill {PLANNING_SKILL} cannot be bound for the planning seat inside the installation this engine "
                      f"runs from ({INSTALLATION}): {exc}; nothing was started") from None
    task["skill_binding"] = bound
    _BOUND[id(task)] = (task, bound)
    return bound


def _bind(task: dict, reader: _Anchored) -> dict:
    """The reads, through `reader`, in order: MANIFEST.json; the home's settings for the skill (pinned in homeproc/, as
    home.settings_file() reads them); the home's folder for the skill, where anything but data/ is a private overlay,
    refused because this binding does not compose it; each folder of the skill's source, which must hold exactly what
    the manifest lists; each of its files (SKILL.md, the references, the marker). Every file must be in the manifest
    with the same sha256, and every name on the way must still be what was read when the binding is accepted."""
    import hashlib
    sha = lambda data: hashlib.sha256(data).hexdigest()  # noqa: E731
    if task.get("node") != "planning" or task.get("skills") != [PLANNING_SKILL]:
        raise ValueError(f"only the engine's planning attempt, with {PLANNING_SKILL} as its one skill, is bound")
    raw = reader.read("MANIFEST.json")
    manifest = json.loads(raw.decode("utf-8"))
    files = manifest.get("files") if isinstance(manifest, dict) else None
    if not isinstance(files, dict) or manifest.get("id") != INSTALLATION.name:
        raise ValueError("its MANIFEST.json is not this installation's list of files")

    def checked(rel: str) -> bytes:
        if rel not in files:
            raise ValueError(f"{rel} is not in this installation's manifest")
        data = reader.read(rel)
        if sha(data) != files[rel]:
            raise ValueError(f"{rel} is not as this installation's manifest lists it (changed since it was installed, "
                             "or not read whole)")
        return data

    settings = checked(PLANNING_SETTINGS)
    value = json.loads(settings.decode("utf-8"))
    said = value.get("planning_seat") if isinstance(value, dict) else None
    if not isinstance(said or {}, dict):
        raise ValueError(f"{PLANNING_SETTINGS} is not a settings object with a planning_seat mapping")
    said = said or {}
    seat = said.get("role") or said.get("seat") or "planner"   # as job.py's plan_task names the seat
    if task.get("seat") != seat:
        raise ValueError(f"the planning seat this installation's settings name is {seat}, and this attempt is for "
                         f"{task.get('seat')}")
    overlay = {k[len(PLANNING_HOME) + 1:].split("/")[0] for k in files if k.startswith(PLANNING_HOME + "/")}
    names = reader.names(PLANNING_HOME)
    if "data" not in names:
        raise ValueError(f"{PLANNING_HOME} does not show data/, where its settings were just read")
    overlay = sorted((overlay | set(names)) - {"data"})
    if overlay:
        raise ValueError(f"the home has a private overlay for it in this installation ({', '.join(overlay)} in "
                         f"{PLANNING_HOME}), which this binding does not compose; it is refused, not left out. The overlay "
                         "reaches the seat once the skill is released and composed as any other")
    source = {k[len(PLANNING_SOURCE) + 1:]: v for k, v in files.items() if k.startswith(PLANNING_SOURCE + "/")}
    if "SKILL.md" not in source:
        raise ValueError(f"this installation's manifest lists no {PLANNING_SOURCE}/SKILL.md")
    folders = {""} | {"/".join(r.split("/")[:i]) for r in source for i in range(1, r.count("/") + 1)}
    for f in sorted(folders):
        listed = sorted({r[len(f) + 1 if f else 0:].split("/")[0] for r in source if not f or r.startswith(f + "/")})
        where = f"{PLANNING_SOURCE}/{f}".rstrip("/")
        held = reader.names(where)
        if held != listed:
            raise ValueError(f"{where} holds {held}, and this installation's manifest lists {listed}")
    bound = {r: sha(checked(f"{PLANNING_SOURCE}/{r}")) for r in sorted(source)}
    reader.unchanged()
    return {"skill": PLANNING_SKILL, "installation": str(INSTALLATION), "installation_id": INSTALLATION.name,
            "manifest_sha256": sha(raw), "folder": str(INSTALLATION / PLANNING_SOURCE), "files": bound,
            "settings": {"path": str(INSTALLATION / PLANNING_SETTINGS), "sha256": sha(settings)}, "seat": seat}


def planning_of(task: dict) -> dict | None:
    """The binding bind_planning made for this very task object, in this process; None for any other task."""
    got = _BOUND.get(id(task))
    return got[1] if got is not None and got[0] is task and task.get("skill_binding") == got[1] else None


def planning_line(bound: dict, program: str, mine) -> str:
    files = ", ".join(f"{r} sha256 {h}" for r, h in sorted(bound["files"].items()))
    line = (f"read {bound['folder']}/SKILL.md as a file and work from it, with its references in {bound['folder']}/references: "
            f"the skill's source inside this installation ({bound['installation_id']}), checked against its manifest for "
            f"this planning attempt ({files}). It is held from normal discovery; the engine binds it here for its own "
            f"planning seat only. The home's settings for it are {bound['settings']['path']} (sha256 "
            f"{bound['settings']['sha256']})")
    if mine is not None:
        line += f"; {program}'s own copy at {mine} is not this one: do not load it, or anything beside it, for this step"
    return line


def brief(task: dict, program: str, own_skills: dict, tag: str = "") -> str:
    work, role = task["work"], seat_file(task["seat"])
    seat = (f"Your seat is {task['seat']}. Read {role} and act as that seat." if role else
            f"Your seat is {task['seat']}, a combination with no role file: act as it describes.")
    inputs = [f"- {name}: {x['path']} (sha256 {x['sha256']})" for name, x in sorted(task.get("inputs", {}).items())]
    tools = ", ".join(task.get("suggested_tools") or []) or "none named"
    keys = ['"more_needed": true, if the work needs more before the next step can use it',
            '"items": a JSON list, if your deliverable is a list that later steps take one item at a time',
            '"replan_request": a sentence, if the plan itself cannot be carried out as written']
    # Only an inspection gives a verdict, and only an inspection's verdict decides acceptance. A task that
    # does not say (an older driver) is asked as before.
    if task.get("inspection", True):
        keys.insert(0, '"verdict": one of "accept", "revise", "reject": your verdict on the work you inspect')
    else:
        keys.append('no "verdict": this step is not an inspection, so it gives no verdict; if the work finds problems '
                    'in what it read, say so in the deliverable')
    if task.get("choices"):
        keys.insert(0, f'"choice": exactly one of {json.dumps(task["choices"])} (required)')
    item = f"\nThe item you work on: {task['item']}" if task.get("item") is not None else ""
    return "\n".join([
        # The tag comes first, so that it is in the program's record of the prompt even if that record is shortened.
        *([f"(Engine tag for this step, which binds it to this execution; ignore it: {tag})"] if tag else []),
        f"You are one step of a Praxis job for {H.principal_name()}. Work by yourself and finish this step.",
        seat, f"Purpose: {task['purpose']}{item}", f"Round: {task.get('round', 1)}",
        "Skills:", *(skill_lines(task.get("skills") or [], program, own_skills, planning_of(task)) or ["- none"]),
        f"Tools the planner expects you to use: {tools}. That is an expectation, not a limit: use all the tools you "
        "have that help get the work done.",
        "Inputs (read-only copies):", *(inputs or ["- none"]),
        f"Deliverable: {task['deliverable']['name']}. Done means: {task['deliverable']['done']}",
        f"Write the deliverable to exactly this path: {task['output']}",
        f"Then write {work}/result.json, a JSON object with only the keys that apply:", *[f"- {k}" for k in keys],
        "Bounds:",
        f"- Write only inside your work folder, {work}. Reading elsewhere is fine.",
        "- Send nothing to anyone: no email, message, post, upload, submission or calendar change.",
        "- Never open credential files: " + "; ".join(CREDENTIALS) + ".",
        *[f"- {b}" for b in H.brief_bounds()],
        "The engine reads your model and account from the program's own records, not from what you say.",
        "When the files are written, reply with one line naming them."]) + "\n"


# ---- the routes -----------------------------------------------------------------------------------------------
class Route:
    """One route. Holds no state that changes after construction: everything about an execution is in its folder."""
    name = program = ""

    def __init__(self, program: str | None = None):
        self.program = program or self.program

    def config(self) -> dict:  # what the wrapper needs to rebuild this route
        return {"program": self.program}

    # start ----------------------------------------------------------------------------------------------------
    def start(self, task: dict) -> dict:
        work, rec = Path(task["work"]), records_of(task)
        rec.mkdir(parents=True, exist_ok=True)
        if (rec / "stop.json").is_file():
            raise Refused("stopped before start; nothing was started")
        check_names(task)
        if probs := H.identity_problems():  # an overlapping identity would let a login prove two accounts
            raise Refused("; ".join(probs) + "; nothing was started")
        receipts, own = self.preflight(task)
        text = brief(task, self.label, own, self.tag(receipts))
        argv, env_set = self.command(task, receipts)
        (work / "brief.md").write_text(text)  # what the agent reads
        (rec / "brief.md").write_text(text)  # what the wrapper gives it: the agent's copy is never read back
        write_json(rec / "launch.json", {
            "execution": task["execution"], "route": self.name, "route_config": self.config(),
            "command": argv, "env_set": env_set, "started": time.time(), "task": task,
            "custody": uuid.uuid4().hex,  # put in the agent's environment (CUSTODY); found() goes by it
            "work_resolved": task.get("work_resolved") or str(work.resolve()), **receipts})
        if (rec / "stop.json").is_file():  # immediately before starting: a receipt, so reconcile says finished
            write_json(rec / "exit.json", {"execution": task["execution"], "exit_status": None, "t": time.time(),
                                           "by": "start", "result": {"outcome": "failed",
                                                                     "error": "stopped before the agent started"}})
            raise Refused("stopped before start; nothing was started")
        handle = self.spawn(task, rec)
        if (rec / "stop.json").is_file():  # immediately after starting
            self.stop(task)
        return handle

    def tag(self, receipts: dict) -> str:
        return ""

    def spawn(self, task: dict, rec: Path) -> dict:
        with (rec / "wrapper.out").open("ab") as out:
            child = subprocess.Popen([PYTHON, "-I", "-B", str(HERE), "wrap", str(rec)], cwd=rec, stdout=out,
                                     stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        if not (rec / "wrapper.json").is_file():  # at once, so no reconcile finds the wrapper unrecorded meanwhile
            write_json(rec / "wrapper.json", {"execution": task["execution"], "pid": child.pid,
                                              "identity": identity(child.pid), "t": time.time(), "by": "start"})
        return {"records": rec, "child": child, "execution": task["execution"]}

    # wait and collect -----------------------------------------------------------------------------------------
    def wait(self, handle: dict, seconds: float) -> bool:
        rec, end, last = handle["records"], time.monotonic() + max(0.0, seconds), 0.0
        while True:
            if (rec / "exit.json").is_file():
                return True
            if time.monotonic() - last > 1.0:
                last = time.monotonic()
                if not self.wrapper_running(handle):
                    time.sleep(0.2)  # the receipt is written just before the wrapper ends
                    return True
            if time.monotonic() >= end:
                return False
            time.sleep(0.1)

    def wrapper_running(self, handle: dict) -> bool:
        child = handle.get("child")
        if child is not None:
            return child.poll() is None
        return bool(self.left_running(handle["records"], read_json(handle["records"] / "launch.json") or {}))

    def collect(self, handle: dict) -> dict:
        """The receipt, only from a wrapper that has ended and left attestation.json, while nothing of the execution
        is seen running. A receipt in the agent's folder is never looked at."""
        rec = handle["records"]
        wrapper, child = read_json(rec / "wrapper.json"), handle.get("child")
        running = lambda: child.poll() is None if child is not None else wrapper_alive(read_json(rec / "wrapper.json") or wrapper)
        end = time.monotonic() + 10  # the wrapper ends right after its receipt
        while running() and time.monotonic() < end:
            time.sleep(0.1)
        if running():
            return {"outcome": "failed", "error": "an exit receipt is there but its wrapper is still running, so it is "
                                                  "not accepted"}
        receipt = read_json(rec / "exit.json")  # read only now: the receipt of a wrapper that has ended
        if not receipt:
            return {"outcome": "failed", "error": "the agent's wrapper ended without an exit receipt"}
        if receipt.get("execution") != handle["execution"]:
            return {"outcome": "failed", "error": "the exit receipt belongs to another execution"}
        result = receipt.get("result") or {}
        if result.get("outcome") == "ok" and not (rec / "attestation.json").is_file():
            return {"outcome": "failed", "error": "the receipt says ok but the wrapper left no attestation, so it is "
                                                  "not accepted"}
        launch = read_json(rec / "launch.json") or {}
        if result.get("outcome") == "ok" and (left := self.left_running(rec, launch)):
            return {"outcome": "failed", "error": "the receipt says ok but something of the agent is still running ("
                                                  + "; ".join(left) + "), so it is not accepted"}
        return result

    # stop and reconcile -----------------------------------------------------------------------------------------
    def stop(self, task: dict) -> None:
        rec = records_of(task)
        rec.mkdir(parents=True, exist_ok=True)
        if not (rec / "stop.json").is_file():
            write_json(rec / "stop.json", {"execution": task["execution"], "t": time.time()})
        lock_work(task)
        steps = {}
        try:
            self.end(task, rec, steps)
        except Exception as exc:  # noqa: BLE001 - recorded, and the confirmation below still runs
            steps["error"] = repr(exc)
        launch = read_json(rec / "launch.json") or {}
        left = self.left_running(rec, launch)
        wrapper = read_json(rec / "wrapper.json")
        if not left and launch and not (rec / "exit.json").is_file() and wrapper and not wrapper_alive(wrapper):
            # Nothing of it is left and its wrapper died without a receipt: the stop writes it (never twice).
            steps["receipt"] = "written by the stop: the wrapper had ended without one"
            write_json(rec / "exit.json", {"execution": task["execution"], "exit_status": None, "t": time.time(),
                                           "stopped": True, "by": "stop", "result": {
                                               "outcome": "failed", "error": "stopped; its wrapper had ended without "
                                               "a receipt, and nothing of it is left running"}})
        write_json(rec / "stopped.json", {"execution": task["execution"], "t": time.time(), "steps": steps,
                                          "confirmed_ended": not left, "still_running": left})

    def end(self, task: dict, rec: Path, steps: dict) -> None:
        """Within STOP_BUDGET seconds (the driver allows 30): the program, the process group and what it started
        outside it, the program again for what became known only now, anything of it found by its folder, the
        wrapper's receipt."""
        began = time.monotonic()
        launch = read_json(rec / "launch.json") or {}
        until = began + STOP_BUDGET
        steps["program"] = self.end_in_program(task, launch, until) if launch else "no launch record: nothing started"
        pid = self.agent_pid(rec)
        wrapper = read_json(rec / "wrapper.json")
        if pid is None and launch:  # the wrapper may be between its stop check and starting the agent: a moment
            end = time.monotonic() + 5
            while pid is None and not (rec / "exit.json").is_file() and time.monotonic() < end:
                time.sleep(0.1)
                pid, wrapper = self.agent_pid(rec), read_json(rec / "wrapper.json") or wrapper
                if pid is None and wrapper and not wrapper_alive(wrapper):
                    break  # the wrapper died before it started the agent: nothing will start
        if pid and pid.get("execution") == task["execution"]:
            steps["group"] = end_group(pid, command=launch.get("command"), records=rec)
        if launch:  # what the wrapper started, by the process table: a rewritten pid record cannot hide the agent
            since = float(launch.get("started") or 0)
            steps["wrapper_children"] = end_pids(lambda: children(rec, since), 4.0, groups=True)
        steps["started_outside_group"] = end_strays(rec)
        if launch:
            steps.update(self.after_group(task, launch, until))
            steps["found_by_folder"] = self.end_found(task, launch)
        wrapper = (read_json(rec / "wrapper.json") or {})
        end = began + STOP_BUDGET  # the wrapper reads the program's records, then writes its receipt
        while not (rec / "exit.json").is_file() and time.monotonic() < end and wrapper_alive(wrapper):
            time.sleep(0.1)

    def end_found(self, task: dict, launch: dict, tell: bool = True) -> str:
        """Anything of this execution still running wherever it is, ended: only what found() shows to be
        this execution's by its custody mark. A process that only sits in its folder is named (tell) and left alone.
        The wrapper and runner are left to end by themselves."""
        keep = {(read_json(records_of(task) / "wrapper.json") or {}).get("pid"),
                ((read_json(records_of(task) / "pid.json") or {}).get("runner") or {}).get("pid")}
        since, custody = float(launch.get("started") or 0), launch.get("custody")
        said = end_pids(lambda: {p: i for p, i in found(task, since, custody)[0].items() if p not in keep}, 3.0)
        other = {p: c for p, c in found(task, since, custody)[1].items() if p not in keep} if tell else {}
        return said + (f"; {ambiguous_words(other)}" if other else "")

    def after_group(self, task: dict, launch: dict, until: float) -> dict:
        return {}

    @staticmethod
    def agent_pid(rec: Path) -> dict | None:
        """The agent's pid and group: pid.json from the process that started it, or agent-pid.json, which the agent
        wrote itself before it became the agent (so a starter that died before pid.json leaves no blind spot)."""
        return read_json(rec / "pid.json") or read_json(rec / "agent-pid.json")

    def left_running(self, rec: Path, launch: dict, write: bool = True) -> list[str]:
        """What of this execution is still running, in words (empty when nothing is): the agent's process group,
        what it started outside it, anything found in its work folder, the process that started it (the Orca
        runner), the wrapper that writes the receipt, the program's own turn and background processes. The
        route's one observer, which the apply gate shares (observe). It writes nothing unless `write` (and then only
        members.json's note that the agent's group was seen empty). A process table that cannot be read completely
        is said, and counts as something still running: never as nothing."""
        with observing():
            try:
                return self._left(rec, launch, write)
            except Unobserved as exc:
                return [f"what of it still runs could not be observed ({exc}), so it is not shown to have ended"]

    def _left(self, rec: Path, launch: dict, write: bool) -> list[str]:
        left = []
        for x in (read_json(rec / "pid.json"), read_json(rec / "agent-pid.json")):
            if not x or not isinstance(x.get("pgid"), int):
                continue
            if not group_alive(x["pgid"]):
                if write:
                    mark_group_ended(x, rec)  # seen empty: any later process with that number is someone else's
                continue
            if group_is(x, (launch or {}).get("command")):
                said = f"process group {x['pgid']}"
            else:  # its leader has gone; only what is shown to be the agent's counts as the agent
                ours, others = remnant(x, rec)
                said = (f"processes of its process group {x['pgid']}, whose leader has ended: {sorted(ours)}" if ours
                        else "")
                if others and not group_ended(x, rec):
                    said = "; ".join(filter(None, [said, others_words(x["pgid"], others) + ", and they may be "
                                                   "processes the agent started that were never recorded, so the agent "
                                                   "cannot be shown to have ended"]))
            if said and not any(said.split(":")[0] in l for l in left):
                left.append(said)
        if strayed := strays(rec):
            left.append(f"processes it started outside its group: {strayed}")
        runner = (read_json(rec / "pid.json") or {}).get("runner")
        if wrapper_alive(runner):
            left.append(f"runner {runner['pid']}")
        wrapper = read_json(rec / "wrapper.json")
        if wrapper_alive(wrapper):
            left.append(f"wrapper {wrapper['pid']}")
        task = (launch or {}).get("task")
        if task:
            keep = {(wrapper or {}).get("pid"), (runner or {}).get("pid")}
            groups = {x.get("pgid") for x in (read_json(rec / "pid.json"), read_json(rec / "agent-pid.json")) if x}
            rows = {p: g for p, _, g, _ in processes()}
            owned, ambiguous = found(task, float(launch.get("started") or 0), launch.get("custody"))
            extra = [f"{p} ({ident.split()[-1]})" for p, ident in owned.items() if p not in keep and rows.get(p) not in groups]
            if extra:
                left.append("processes of this execution outside its group (they carry its custody mark): " + ", ".join(extra))
            other = {p: c for p, c in ambiguous.items() if p not in keep and rows.get(p) not in groups}
            if other:  # uncertainty is kept: the agent is not shown to have ended while these run
                left.append("processes in its work folder or naming it, " + ambiguous_words(other)
                            + "; while they run, the agent cannot be shown to have ended")
        return left + (self.program_running(rec, launch) if launch else [])

    def left_words(self, task: dict) -> str:
        """What of this execution is still running, for the principal (the driver adds it to a stop that is not confirmed)."""
        rec = records_of(task)
        return "; ".join(self.left_running(rec, read_json(rec / "launch.json") or {}))

    watches_after_stop = True  # the driver calls reconcile again for stopped executions at every later command

    def reconcile(self, task: dict):
        rec = records_of(task)
        launch = read_json(rec / "launch.json")
        handle = {"records": rec, "child": None, "execution": task["execution"]}
        if launch is not None and (rec / "stop.json").is_file():  # after the principal's stop nothing of it may run: look again,
            self.after_stop(task, launch, rec)                     # end what is found
        state, _ = self.observe(rec, write=True)
        return state, (handle if state in ("running", "finished") else None)

    def observe(self, rec: Path, write: bool = False) -> tuple[str, list]:
        """What reconcile concludes from this execution's records and the machine, and what still runs:
        ("gone" | "finished" | "running" | "unknown", [what runs, in words]). It starts, stops, signals and interrupts
        nothing (after_stop, which ends what it finds, is reconcile's own), and writes nothing unless `write`: the
        apply gate (job.py unresolved) calls it as it is, so that the gate sees what the route sees.
        No launch record and no trace of a start: gone. A launch record that cannot be read (half written or
        damaged) is never "gone": running if anything of it runs, else unknown. Otherwise: running while anything of
        it runs (or cannot be observed); finished with an exit receipt; unknown without one."""
        launch = read_json(rec / "launch.json")
        if launch is None:
            started = (rec / "launch.json").exists() or any((rec / f).exists() for f in (
                "wrapper.json", "pid.json", "agent-pid.json", "exit.json"))
            if not started:
                return "gone", []
            left = self.left_running(rec, {}, write)
            return ("running", left) if left else ("unknown", [])
        if left := self.left_running(rec, launch, write):
            return "running", left
        return ("finished" if (rec / "exit.json").is_file() else "unknown"), []

    def after_stop(self, task: dict, launch: dict, rec: Path) -> None:
        """At a reconcile after the stop: anything of it found running is ended again, and that is written down
        (late.json). Hermes adds a late admission of its prompt, which it interrupts."""
        wrapper = read_json(rec / "wrapper.json")
        if wrapper_alive(wrapper):
            return  # the stop is still being carried out by the stop itself and the wrapper
        said = {"found": self.end_found(task, launch, tell=False), **self.late(task, launch)}
        if any(v not in ("none", "", None) for v in said.values()):
            known = read_json(rec / "late.json") or []
            write_json(rec / "late.json", known + [{"t": time.time(), **said}])

    def late(self, task: dict, launch: dict) -> dict:
        return {}

    def late_words(self, x: dict) -> str:
        """One entry of late.json, in words for the principal (empty when there is nothing to tell)."""
        f = x.get("found")
        return f"a process of it was found running after your stop and was ended ({f})" if f not in (None, "", "none") else ""

    def late_news(self, task: dict) -> list:
        """What was found after the principal's stop and acted on (late.json), each entry in words with its time, so that
        the driver can tell the principal once: [{"t", "words"}]."""
        rec = records_of(task)
        return [{"t": x.get("t"), "words": w} for x in (read_json(rec / "late.json") or [])
                if isinstance(x, dict) and (w := self.late_words(x))]

    # per route --------------------------------------------------------------------------------------------------
    label = ""

    def preflight(self, task: dict) -> tuple[dict, dict]:
        raise NotImplementedError

    def command(self, task: dict, receipts: dict) -> tuple[list, dict]:
        raise NotImplementedError

    def end_in_program(self, task: dict, launch: dict, until: float = None) -> str:
        return "the agent runs only in its process group"

    def program_running(self, rec: Path, launch: dict) -> list[str]:
        return []

    # inside the wrapper -------------------------------------------------------------------------------------------
    def before(self, launch: dict) -> dict:
        return {}

    def during(self, launch: dict, rec: Path) -> None:
        pass

    def after(self, launch: dict, rec: Path, stopped: bool) -> dict:
        return {}

    def run_agent(self, launch: dict, rec: Path):
        return run_agent(launch, rec, "wrapper", lambda: self.during(launch, rec))

    def attest(self, launch: dict, rec: Path, before: dict, after: dict) -> dict:
        raise NotImplementedError


# ---- Hermes: a model the home names, as a Hermes agent, on its profile and account (engine.json routes.hermes-opus)
# Which of Hermes's Anthropic sign-ins stands behind which account. `claude_code` reads the default Claude Code login
# on this machine and follows it, so it is resolved at run time from `claude auth status` (the program's own record).
# Any other sign-in's account is the home's statement (engine.json routes.hermes-opus.signins: {label: {"account",
# "source"}}), because Hermes keeps no record of a sign-in's account that can be read without opening credentials.
def signin_accounts() -> dict:
    said = {label: (x.get("account", NOT_ATTESTED), x.get("source", "the home's statement (engine.json)"))
            for label, x in (H.route("hermes-opus").get("signins") or {}).items() if isinstance(x, dict)}
    return {**said, "claude_code": ("claude auth status", "the default Claude Code login, read before and after the run")}


def account_of_email(email, org=None) -> str:
    """The account a login proves, by the identity each account names in the home's engine.json (one
    account only; a login two accounts claim proves none)."""
    return H.account_of_login(email, org) or NOT_ATTESTED


def accepts_association(route: str) -> bool:
    """Whether the home accepts a configured association as the account of a run on this route (engine.json
    routes.<route>.accept_configured_association, true only when it says so)."""
    return H.route(route).get("accept_configured_association") is True


def association(route: str, account: str, label: str, source: str) -> tuple[str, str, str]:
    """(account, evidence class, note) for a configured association on `route`: the account only if the home
    accepts that class of evidence for the route, and then said in words for the ending and the receipt."""
    if not accepts_association(route):
        return NOT_ATTESTED, "not attested", (f"{label} is the {account} account only by the home's configured "
                                              f"association ({source}), and engine.json does not accept a configured "
                                              f"association on {route} (accept_configured_association)")
    return account, "configured association", (
        f"its account {account} is the home's configured association of {label} ({source}), accepted because "
        f"engine.json says so for {route} (accept_configured_association); it is not observed from a login record")


def login_key(login: dict | None):
    login = login or {}
    return (login.get("email"), login.get("orgId")) if login.get("email") else None


class Hermes(Route):
    name, program, label = "hermes-opus", "hermes", "Hermes"
    profile = H.route("hermes-opus").get("profile") or ""   # engine.json names it; there is no default

    def home(self) -> Path:
        if not self.profile:
            raise Refused("engine.json names no Hermes profile for this route (routes.hermes-opus.profile); "
                          "nothing was started")
        p = run([self.program, "-p", self.profile, "config", "path"], timeout=60)
        if p.returncode or not p.stdout.strip():
            raise Refused(f"Hermes profile {self.profile} cannot be read ({p.stderr.strip()[:200]}); nothing was started")
        return Path(p.stdout.strip().splitlines()[-1]).parent

    def claude_login(self) -> dict:
        """The default Claude Code login (the one Hermes's claude_code sign-in follows), as `claude auth status`
        reports it: {"email", "orgId"}."""
        login = _json_or(run(["claude", "auth", "status", "--json"], timeout=60, env=clean_env()).stdout) or {}
        return {k: login.get(k) for k in ("email", "orgId")} if login.get("loggedIn", True) else {}

    def serving(self, signin: dict) -> tuple[str, str, str]:
        """The account the sign-in Hermes would serve with stands for, before anything starts: (account,
        evidence class, words). claude_code: the default Claude login, observed now; another sign-in: the home's
        configured association (counted only where accepted); none current: not attested."""
        label = signin.get("current")
        if not label:
            return NOT_ATTESTED, "not attested", "Hermes shows no single current sign-in"
        account, source = signin_accounts().get(label, (NOT_ATTESTED, f"unknown sign-in {label}"))
        if account == "claude auth status":
            login = self.claude_login()
            return (account_of_email(login.get("email"), login.get("orgId")), "observed",
                    f"{label} follows the default Claude Code login, which reports {login.get('email') or 'no login'}")
        if account == NOT_ATTESTED:
            return NOT_ATTESTED, "not attested", source
        return association(self.name, account, f"Hermes sign-in {label}", source)

    def preflight(self, task: dict):
        if task["model"] not in H.models_of(self.name) or task["account"] != H.account_of(self.name):
            raise Refused(f"hermes-opus runs {' or '.join(H.models_of(self.name)) or 'no model (engine.json names none)'} "
                          f"on the {H.account_of(self.name)} account; the plan asks for "
                          f"{task['model']} on {task['account']}; nothing was started")
        # The identity that would serve is bound to the plan's account before the start, not only the
        # configuration: the current sign-in, and for claude_code the login it follows now.
        signin = self.signin()
        account, kind, words = self.serving(signin)
        if account != task["account"]:
            raise Refused(f"Hermes would serve this run with sign-in {signin.get('current') or '(none current)'}, "
                          f"which is {account if account != NOT_ATTESTED else 'not attested as any account'} ({kind}: "
                          f"{words}); the plan asks for the {task['account']} account; nothing was started")
        home = self.home()
        hooks = run([self.program, "-p", self.profile, "config", "get", "hooks"], timeout=60).stdout
        if str(GUARD) not in hooks or "fail_closed: true" not in hooks:
            raise Refused(f"the send guard {GUARD} is not in force (fail closed) in Hermes profile {self.profile}; "
                          "nothing was started")
        # Custody. Hermes runs the agent's tools in its gateway, which never has the client's environment;
        # only the names the profile lists in terminal.client_env_passthrough reach a session's tool processes
        # Without CUSTODY there, a process a tool leaves behind could not be found or
        # ended: the route is not qualified, and nothing is admitted.
        listed = self.passthrough()
        if not isinstance(listed, list) or CUSTODY not in listed:
            said = (", ".join(listed) or "nothing") if isinstance(listed, list) else f"what cannot be read: {listed}"
            raise Refused(f"hermes-opus is not qualified for custody: Hermes runs this agent's tools in its gateway, "
                          f"which does not have the agent's environment, so a process a tool left behind could not be "
                          f"found or ended. Hermes profile {self.profile} must list {CUSTODY} in "
                          f"terminal.client_env_passthrough (it lists {said}); nothing was started")
        extra = run([self.program, "-p", self.profile, "config", "get", "skills.external_dirs"], timeout=60).stdout
        dirs = [home / "skills"] + [Path(x) for x in re.findall(r"^\s*-\s*(/\S.*?)\s*$", extra, re.M)]
        own = {s: find_skill(s, dirs, deep=True) for s in task.get("skills") or []}
        return {"hermes": {"profile": self.profile, "profile_home": str(home), "session": None,
                           "tag": f"praxis-{uuid.uuid4().hex}",  # only this execution has it: it binds the session
                           "guard": "hooks.pre_tool_call no_send.py, fail_closed (profile config)",
                           "custody": {"via": "terminal.client_env_passthrough", "listed": listed}}}, own

    def passthrough(self):
        """The names the profile's sessions take from their client's environment into what the
        terminal, background and code-execution tools start
        (terminal.client_env_passthrough), as a list; anything else (a failed read, not a list) is returned in words."""
        p = run([self.program, "-p", self.profile, "config", "get", "terminal.client_env_passthrough", "--json"],
                timeout=60)
        got = _json_or(p.stdout.strip()) if p.returncode == 0 else None
        if isinstance(got, list) and all(isinstance(x, str) for x in got):
            return got
        return f"exit {p.returncode}: {(p.stdout.strip() or p.stderr.strip())[:200]}"

    def tag(self, receipts: dict) -> str:
        return receipts["hermes"]["tag"]

    def command(self, task: dict, receipts: dict):
        # The plan's model and its provider go to Hermes, so that Hermes refuses a model it cannot serve before any
        # paid call, and the run never falls back to the profile's default model.
        return [self.program, "-p", self.profile, "-z", BRIEF, "-m", task["model"], "--provider", "anthropic",
                "--usage-file", str(records_of(task) / "hermes-usage.json")], {}

    # Hermes's own records: state.db (sessions, session_admissions, session_model_usage), logs/agent.log (it rotates;
    # the rotated files are read too) and processes.json (its background processes), in the profile home.
    def db(self, launch: dict):
        return contextlib.closing(sqlite3.connect(f"file:{Path(launch['hermes']['profile_home']) / 'state.db'}?mode=ro",
                                                  uri=True, timeout=10))

    def log(self, launch: dict, session: str | None = None) -> list[str]:
        logs = Path(launch["hermes"]["profile_home"]) / "logs"
        files = sorted(logs.glob("agent.log.*"), key=lambda f: -int(f.suffix[1:]) if f.suffix[1:].isdigit() else 0)
        lines = [l for f in [*files, logs / "agent.log"] if f.is_file() for l in f.read_text(errors="replace").splitlines()]
        return [l for l in lines if session is None or f"[{session}]" in l]

    def session(self, launch: dict) -> str | None:
        """This execution's own session: a one-shot session whose working folder is this execution's work
        folder, which started after this launch did, and whose first admitted prompt carries this execution's tag.
        A conversation that quotes the tag elsewhere, earlier, or later in a session, never binds."""
        h = launch.get("hermes") or {}
        if h.get("session"):
            return h["session"]
        if not h.get("tag"):
            return None
        task = launch.get("task") or {}
        folders = sorted({task.get("work"), launch.get("work_resolved") or task.get("work_resolved")} - {None})
        try:
            with self.db(launch) as con:
                rows = con.execute(
                    "select a.target_session_id, s.cwd, s.started_at, s.source from session_admissions a "
                    "join sessions s on s.id = a.target_session_id where instr(a.payload_json, ?) > 0 "
                    "and a.seq = (select min(b.seq) from session_admissions b where b.target_session_id = a.target_session_id) "
                    "order by a.seq", (h["tag"],)).fetchall()
        except sqlite3.Error:
            return None
        for sid, cwd, started_at, source in rows:
            if cwd in folders and source == "oneshot" and (started_at or 0) >= float(launch.get("started") or 0) - 1.0:
                return sid
        return None

    def readable(self, launch: dict) -> bool:
        """Hermes's state.db can be read (or does not exist, so nothing was ever admitted there)."""
        if not (Path(launch["hermes"]["profile_home"]) / "state.db").exists():
            return True
        try:
            with self.db(launch) as con:
                con.execute("select 1 from session_admissions limit 1").fetchall()
            return True
        except sqlite3.Error:
            return False

    def turn_state(self, launch: dict, sid: str) -> str:
        """The session's turns as Hermes's state.db records them: "ended" when every admitted prompt is terminal,
        "running" while one is queued or started, "unknown" when Hermes itself lost track (or cannot be read)."""
        try:
            with self.db(launch) as con:
                states = [r[0] for r in con.execute("select status from session_admissions where target_session_id = ?",
                                                    (sid,)).fetchall()]
        except sqlite3.Error:
            return "unknown"
        if not states or "unknown" in states:
            return "unknown"
        return "ended" if all(s == "terminal" for s in states) else "running"

    def turn_ended(self, launch: dict, session: str) -> bool:
        return self.turn_state(launch, session) == "ended"

    def generation(self, launch: dict, sid: str):
        try:
            with self.db(launch) as con:
                row = con.execute("select runtime_generation from sessions where id = ?", (sid,)).fetchone()
        except sqlite3.Error:
            return None
        return row[0] if row else None

    def sessions_of(self, launch: dict, sid: str) -> list[str]:
        """The session and the sub-agent sessions it started (their background processes are its too)."""
        try:
            with self.db(launch) as con:
                kids = [r[0] for r in con.execute("select id from sessions where parent_session_id = ?", (sid,)).fetchall()]
        except sqlite3.Error:
            kids = []
        return [sid, *kids]

    def background(self, launch: dict, sid: str) -> list[dict]:
        """Hermes's background processes of this session (and its sub-agents), as Hermes's own checkpoint
        (processes.json in the profile home) records them, still running as recorded: same pid, started then."""
        sids = set(self.sessions_of(launch, sid))
        rows = read_json(Path(launch["hermes"]["profile_home"]) / "processes.json") or []
        mine = [r for r in rows if isinstance(r, dict) and (r.get("parent_session_id") in sids or r.get("owner_task_id") in sids
                                                             or any(str(r.get("session_key") or "").endswith(":" + s) for s in sids))]
        starts = {p: s for p, _, _, s in processes()}
        return [r for r in mine if isinstance(r.get("pid"), int) and r["pid"] in starts
                and abs(epoch(starts[r["pid"]]) - float(r.get("started_at") or 0)) <= 2.0]

    def gateway(self, launch: dict, calls: list, until: float = None) -> list:
        """Calls to the profile's gateway through Hermes's own client (its runtime command, the profile's home):
        [[method, params], ...] -> [answer or {"error": ...}, ...]. Never session.resume."""
        printed = run([self.program, "--print-runtime-command"], timeout=60).stdout
        cmd = _json_or(printed)
        if not isinstance(cmd, list) or "runpy.run_module(" not in str(cmd[-1]):
            return [{"error": "Hermes's runtime command could not be read"} for _ in calls]
        code = cmd[-1][:cmd[-1].rfind("runpy.run_module(")] + f"exec({HERMES_RPC!r})"
        env = {**clean_env(), "HERMES_HOME": launch["hermes"]["profile_home"]}
        left = (until - time.monotonic()) if until else 60.0
        if left < 2:
            return [{"error": "no time left in the stop's budget for a call to the gateway"} for _ in calls]
        try:
            p = run(cmd[:-1] + [code, json.dumps(calls)], timeout=max(2.0, left), env=env)
        except subprocess.TimeoutExpired:
            return [{"error": "the gateway did not answer within the stop's budget"} for _ in calls]
        got = _json_or(p.stdout.strip().splitlines()[-1] if p.stdout.strip() else "")
        return got if isinstance(got, list) and len(got) == len(calls) else \
            [{"error": f"exit {p.returncode} {p.stdout.strip()[-200:]} {p.stderr.strip()[-200:]}"} for _ in calls]

    def signin(self) -> dict:
        p = run([self.program, "-p", self.profile, "auth", "list", "anthropic"], timeout=60)
        rows = re.findall(r"#\d+\s+(\S+).*?(←)?\s*$", p.stdout, re.M)
        current = [label for label, mark in rows if mark]
        return {"current": current[0] if len(current) == 1 else None, "listed": [r[0] for r in rows],
                "exhausted": "exhausted" in p.stdout}

    def before(self, launch: dict) -> dict:
        """Before the agent starts: the sign-in pool, and the default Claude login that claude_code follows,
        so that the identity is compared before and after serving, not read once at the end."""
        signin = self.signin()
        return {"signin": signin, "t": time.time(),
                **({"claude_login": self.claude_login()} if "claude_code" in signin.get("listed", []) else {})}

    def after_login(self, launch: dict) -> dict:
        return {"claude_login": self.claude_login()}

    def bind(self, launch: dict, rec: Path, sid: str) -> None:
        launch["hermes"]["session"] = sid
        if (gen := self.generation(launch, sid)) is not None:
            launch["hermes"]["generation"] = gen  # kept, so that an interrupt can still be tried if state.db breaks
        update_launch(rec, hermes=launch["hermes"])

    def during(self, launch: dict, rec: Path) -> None:
        if not launch.get("hermes", {}).get("session") and (sid := self.session(launch)):
            self.bind(launch, rec, sid)
        elif (sid := launch.get("hermes", {}).get("session")) and \
                (gen := self.generation(launch, sid)) is not None and gen != launch["hermes"].get("generation"):
            launch["hermes"]["generation"] = gen
            update_launch(rec, hermes=launch["hermes"])

    def find_session(self, launch: dict, rec: Path, seconds: float) -> str | None:
        """The session, waiting up to `seconds` for it to become known (the gateway admits the prompt shortly after
        the client starts; once the client has ended, nothing new can be admitted by it)."""
        until = time.monotonic() + seconds
        while (sid := self.session(launch)) is None and time.monotonic() < until:
            time.sleep(0.5)
        if sid and not launch.get("hermes", {}).get("session"):
            self.bind(launch, rec, sid)
        return sid

    def after(self, launch: dict, rec: Path, stopped: bool) -> dict:
        """The client has ended. The agent's turn runs in the profile's gateway. After a stop, a turn that became
        known only now is interrupted now, with its background processes; otherwise its end is waited for, as
        state.db records it."""
        sid = self.find_session(launch, rec, 6 if stopped else 10)
        out = {}
        if stopped and sid and self.turn_state(launch, sid) != "ended":
            out["interrupt"] = self.interrupt(launch, sid)
        if stopped and sid:
            out["background"] = self.end_background(launch, sid)
        end = time.monotonic() + 8
        while sid and self.turn_state(launch, sid) == "running" and (not stopped or time.monotonic() < end):
            time.sleep(0.5)
        signin = self.signin()
        return {**out, "signin": signin, "t": time.time(),
                **(self.after_login(launch) if "claude_code" in signin.get("listed", []) else {}),
                "turn": self.turn_state(launch, sid) if sid else "no session", "turn_ended": bool(sid) and self.turn_ended(launch, sid)}

    def attest(self, launch: dict, rec: Path, before: dict, after: dict) -> dict:
        sid = self.session(launch)
        ev = {"session": sid, "tag": launch["hermes"].get("tag"), "profile": self.profile,
              "signin_before": before.get("signin"), "signin_after": after.get("signin"), "turn": after.get("turn")}
        if not sid:
            return {"model": NOT_ATTESTED, "account": NOT_ATTESTED, "evidence": {**ev, "why": "no Hermes session found"}}
        ev["custody"] = self.custody(launch, sid)[1]  # whether its tools carry this execution's mark
        try:
            with self.db(launch) as con:
                usage = con.execute("select model, billing_provider, task, api_call_count from session_model_usage "
                                    "where session_id = ?", (sid,)).fetchall()
                row = con.execute("select model, tool_call_count, tool_names, billing_provider, api_call_count "
                                  "from sessions where id = ?", (sid,)).fetchone()
        except sqlite3.Error as exc:
            usage, row = [], None
            ev["db_error"] = repr(exc)
        lines = self.log(launch, sid)
        calls = re.findall(r"API call #\d+: model=(\S+) provider=(\S+)", "\n".join(lines))
        main_usage = [u for u in usage if not u[2]]
        main = sorted({u[0] for u in main_usage} | {m for m, _ in calls})
        providers = sorted({u[1] for u in main_usage} | {p for _, p in calls} | ({row[3]} if row and row[3] else set()))
        n_calls = max([sum(u[3] or 0 for u in main_usage), (row[4] or 0) if row else 0, len(calls)])
        ev.update(models_in_usage=[list(u) for u in usage], models_in_log=sorted(set(calls)), providers=providers,
                  calls=n_calls, tools_used=re.findall(r"tool_executor: [Tt]ool (\S+) (?:completed|returned)", "\n".join(lines)),
                  session_tool_calls=row[1] if row else None)
        model = main[0] if len(main) == 1 else NOT_ATTESTED
        if providers != ["anthropic"] or n_calls < 1:  # the account is attested only from this session's own calls
            return {"model": model, "account": NOT_ATTESTED, "account_evidence": "not attested", "evidence": {**ev, "why": (
                f"Hermes's record of this session shows provider {', '.join(providers) or 'none'} and {n_calls} call(s); "
                "the account is attested only when it shows anthropic and at least one call")}}
        # Which sign-ins served: the pool's current sign-in before the run, each rotation this session's own log lines
        # record ("rotated to <sign-in>"), and the current one after. Rotations tagged with another session are that
        # session's; an untagged rotation while it ran, or a pool that changed without one here, leaves it unattested.
        accounts_of = signin_accounts()
        labels = (before.get("signin") or {}).get("listed") or list(accounts_of)
        pool = [l for l in self.log(launch) if "credential pool" in l and ("rotat" in l or "exhausted (status" in l)
                and any(label in l for label in labels)]
        mine = [l for l in pool if _tag(l) == sid]
        others = [l for l in pool if _tag(l) is None and before.get("t", 0) - 1 <= _log_time(l) <= after.get("t", 9e18) + 1]
        first, last = (before.get("signin") or {}).get("current"), (after.get("signin") or {}).get("current")
        moved = [m.group(1) for l in mine if (m := re.search(r"rotated to (\S+)", l))]
        ev["rotations"] = mine + others
        served = [first, *moved] if first else []
        if not served or others or served[-1] != last:
            ev["signin"] = NOT_ATTESTED
            return {"model": model, "account": NOT_ATTESTED, "account_evidence": "not attested", "evidence": {
                **ev, "why": "the sign-in that served the run cannot be told from Hermes's records (an untagged "
                             "rotation, or the pool changed while it ran)"}}
        ev["signin"] = served if len(served) > 1 else served[0]
        # Each sign-in's account with its evidence class. claude_code: the default Claude login read before
        # and after the run, the same both times (one read at the end could see a login replaced meanwhile). Any
        # other sign-in: the home's configured association, which counts only where engine.json accepts it.
        accounts, kinds, sources, notes = [], [], [], []
        for label in dict.fromkeys(served):
            account, source = accounts_of.get(label, (NOT_ATTESTED, f"unknown sign-in {label}"))
            if account == "claude auth status":
                a, b = login_key(before.get("claude_login")), login_key(after.get("claude_login"))
                ev["claude_login_before"], ev["claude_login_after"] = before.get("claude_login"), after.get("claude_login")
                if a is None or a != b:
                    account, kind = NOT_ATTESTED, "not attested"
                    source = (f"{label} follows the default Claude Code login, which was not read before the run"
                              if a is None else f"{label} follows the default Claude Code login, which changed while "
                              f"it ran ({a[0]} before, {b[0] if b else 'none'} after)")
                else:
                    account, kind = account_of_email(*a), "observed"
                    source = (f"{label} follows the default Claude Code login, which reported {a[0]} before and after "
                              f"the run (matched by {H.login_matches(H.accounts().get(account, {}).get('identity') or {}, *a) or 'no account'})")
            elif account == NOT_ATTESTED:
                kind = "not attested"
            else:
                account, kind, note = association(self.name, account, f"Hermes sign-in {label}", source)
                notes.append(note)
            accounts.append(account)
            kinds.append(kind)
            sources.append(f"{label}: {source}")
        account = accounts[0] if len(set(accounts)) == 1 else "mixed: " + ", ".join(dict.fromkeys(accounts))
        kind = ("not attested" if account == NOT_ATTESTED or "not attested" in kinds else
                "configured association" if "configured association" in kinds else "observed")
        ev["account_source"] = "; ".join(sources)
        return {"model": model, "account": account, "account_evidence": kind,
                **({"account_note": "; ".join(notes)} if kind == "configured association" else {}), "evidence": ev}

    def interrupt(self, launch: dict, sid: str, until: float = None) -> str:
        """The gateway's own session.interrupt for this session, by its current execution generation read from
        state.db. Never session.resume first: on a session that is not live, resume can start a continuation of a
        crash-interrupted turn (tui_gateway/session_auto_continue.py). When state.db cannot be read, the
        interrupt is still tried, with the generation last recorded for it and then the first few (a refusal for a
        wrong one changes nothing), and the reason given is that the record could not be read."""
        said, until = [], until or time.monotonic() + 60
        readable = self.readable(launch)
        if not readable:
            said.append("Hermes's record (state.db) could not be read, so its execution generation was not known; "
                        "the interrupt was tried all the same")
        tried = []
        for attempt in range(6):
            gen = self.generation(launch, sid) if readable else None
            if gen is None:
                known = (launch.get("hermes") or {}).get("generation")
                candidates = [g for g in dict.fromkeys([known, 1, 2, 3, 4, 5]) if isinstance(g, int) and g not in tried]
                if not candidates:
                    break
                gen = candidates[0]
            elif gen in tried and attempt:
                break
            tried.append(gen)
            answer = self.gateway(launch, [["session.interrupt", {"session_id": sid, "execution_generation": gen}]], until)[0]
            text = json.dumps(answer, default=str)[:300]
            said.append(f"generation {gen}: {text}")
            if "stale_generation" not in text or "budget" in text:
                break
        if readable:
            end = min(time.monotonic() + 6, until)
            while self.turn_state(launch, sid) == "running" and time.monotonic() < end:
                time.sleep(0.5)
        state = self.turn_state(launch, sid) if readable else "the record could not be read"
        return f"session.interrupt for {sid}: {'; '.join(said)}; its turn in state.db: {state}"

    def end_background(self, launch: dict, sid: str, until: float = None) -> str:
        """End the session's background processes (a process the agent started from its terminal tool is a child of
        the gateway, not of the client): through the gateway's process.kill for the session that owns each, as
        Hermes's process.list and processes.json know them. One still running as recorded is then ended directly,
        only while it is still that process (its start time as Hermes recorded it); one still left is reported."""
        said = []
        for s in self.sessions_of(launch, sid):
            listed = self.gateway(launch, [["process.list", {"session_id": s}]], until)[0]
            ids = {p.get("session_id") or p.get("id") for p in (listed or {}).get("processes", []) if isinstance(p, dict)
                   and str(p.get("status", "running")) in ("running", "started", "")} if isinstance(listed, dict) else set()
            ids |= {r.get("session_id") for r in self.background(launch, s)}
            ids.discard(None)
            if "error" in (listed or {}):
                said.append(f"process.list for {s}: {str(listed['error'])[:160]}")
            for pid_ in sorted(ids):
                answer = self.gateway(launch, [["process.kill", {"session_id": s, "process_id": pid_}]], until)[0]
                said.append(f"process.kill {pid_} of {s}: {json.dumps(answer, default=str)[:160]}")
        time.sleep(0.5) if said else None
        left = self.background(launch, sid)
        if left:
            targets = {r["pid"]: kernel_identity(r["pid"]) for r in left}
            said.append("ended directly, as Hermes could not: " + end_pids(
                lambda: {r["pid"]: targets.get(r["pid"]) for r in self.background(launch, sid)}, 3.0))
        return "; ".join(said) or "none"

    def end_in_program(self, task: dict, launch: dict, until: float = None) -> str:
        """Hermes -z is a client: the turn runs in the profile's gateway, and killing the client leaves it running.
        Interrupt it through the gateway, for this execution's own session only, then its background processes."""
        sid = self.session(launch)
        if not sid:
            if not self.readable(launch):
                return ("Hermes's record (state.db) could not be read, so this execution's session cannot be found and "
                        "was not interrupted")
            return "no session of this execution is known yet: the client is ended, then the session is looked for again"
        said = self.interrupt(launch, sid, until) if self.turn_state(launch, sid) != "ended" else f"turn of {sid} had ended"
        return f"{said}; background processes: {self.end_background(launch, sid, until)}"

    def after_group(self, task: dict, launch: dict, until: float) -> dict:
        """The client has ended, so it can admit nothing new: a session that became known only now (or a turn the
        first interrupt did not end) is interrupted now, and its background processes ended."""
        sid = self.find_session(launch, records_of(task), max(0.0, min(6.0, until - time.monotonic() - 4)))
        if sid and self.turn_state(launch, sid) != "ended":
            return {"program_again": self.interrupt(launch, sid, until),
                    "background_again": self.end_background(launch, sid, until)}
        if sid:
            return {"program_again": f"turn of {sid} ended", "background_again": self.end_background(launch, sid, until)}
        return {"program_again": "no session of this execution was admitted" if self.readable(launch) else
                "Hermes's record (state.db) could not be read: its session cannot be looked for"}

    def late(self, task: dict, launch: dict) -> dict:
        """A late admission after the stop (a prompt admitted after the stop, or a background process's completion
        notice, which Hermes admits as a new turn): interrupted at once, its background processes ended. What
        was found is written down for the principal (late_news), with whether the session became known only now."""
        sid = self.session(launch)
        if not sid:
            return {}
        out = {}
        if not (launch.get("hermes") or {}).get("session"):
            self.bind(launch, records_of(task), sid)  # admitted only after the stop: bound now, and interrupted
            out["bound_late"], out["turn_when_found"] = sid, self.turn_state(launch, sid)
        if self.turn_state(launch, sid) == "running":
            out["interrupt"] = self.interrupt(launch, sid)
        if self.background(launch, sid):
            out["background"] = self.end_background(launch, sid)
        if out:
            out.update(session=sid, turn_after=self.turn_state(launch, sid),
                       deliverable_appeared=Path(task["output"]).exists())
        return out

    def late_words(self, x: dict) -> str:
        sid, turn = x.get("session"), x.get("turn_after")
        said = []
        if x.get("bound_late"):
            said.append(f"Hermes admitted its prompt only after your stop had been confirmed (session {sid}); it was "
                        "found and bound to this step only now" + (
                            f", and interrupted: its turn in Hermes's record is now {turn}" if x.get("interrupt") else
                            f"; its turn had already {'ended' if x.get('turn_when_found') == 'ended' else 'stopped running'}"
                            f" by then ({x.get('turn_when_found')} in Hermes's record)"))
        elif x.get("interrupt"):
            said.append(f"Hermes admitted a new turn for its session {sid} after your stop; it was interrupted: its "
                        f"turn in Hermes's record is now {turn}")
        if x.get("background"):
            said.append(f"background processes of that session were ended ({str(x['background'])[:160]})")
        if said:
            said.append("a deliverable appeared and is not used: the step stays stopped" if x.get("deliverable_appeared")
                        else "no deliverable appeared: its work folder had been made read-only at the stop")
        found = super().late_words(x)
        return "; ".join(said + ([found] if found else []))

    def program_running(self, rec: Path, launch: dict) -> list[str]:
        sid = self.session(launch)
        if sid is None:  # none admitted with this execution's tag, unless Hermes's record cannot be read at all
            tagged = bool((launch.get("hermes") or {}).get("tag"))
            return ["a Hermes session of this execution may be running: Hermes's record (state.db) could not be read"] \
                if tagged and not self.readable(launch) else []
        left = []
        if not self.readable(launch):
            left.append(f"Hermes turn of session {sid}: Hermes's record (state.db) could not be read")
        elif (state := self.turn_state(launch, sid)) != "ended":
            left.append(f"Hermes turn of session {sid} ({state} in Hermes's state.db)")
        if bg := self.background(launch, sid):
            left.append("Hermes background processes of the session: " + ", ".join(
                f"{r['pid']} ({str(r.get('command'))[:40]})" for r in bg))
        carried, words = self.custody(launch, sid)
        if carried is not True:  # what its tools started cannot be found, so its end can never be shown
            left.append(f"{CUSTODY_UNKNOWN} ({words}); a process one of them left outside the agent's group cannot be "
                        "found or ended, so what became of them stays unknown")
        return left

    def custody(self, launch: dict, sid: str) -> tuple[bool | None, str]:
        """Whether the gateway took this execution's custody mark for its session, from Hermes's own record
        of the session's frozen launch policy (state.db state_meta, HERMES_POLICY + session id: the client environment
        the gateway froze at session.create and binds for the session's terminal, background and code-execution tools). True: it carries
        CUSTODY=<this execution's mark>, from a client the gateway placed on its host; False: the record says
        otherwise; None: it cannot be read. With the words for the principal."""
        mark = launch.get("custody")
        if not mark:
            return False, "its launch record has no custody mark"
        try:
            with self.db(launch) as con:
                row = con.execute("select value from state_meta where key = ?", (HERMES_POLICY + sid,)).fetchone()
        except sqlite3.Error as exc:
            return None, f"Hermes's record of session {sid}'s launch policy could not be read ({exc})"
        if row is None:
            return None, f"Hermes keeps no launch policy for session {sid}"
        try:
            policy = json.loads(row[0])["policy"]
            env = json.loads(policy["client_env_json"]) if policy.get("client_env_json") is not None else {}
        except (ValueError, TypeError, KeyError) as exc:
            return None, f"Hermes's record of session {sid}'s launch policy could not be read ({exc!r})"
        if policy.get("client_env_remote") is True:
            return False, f"the gateway did not place session {sid}'s client on its host, so it applies none of it"
        if not isinstance(env, dict) or env.get(CUSTODY) != mark:
            return False, f"session {sid}'s frozen client environment does not carry this execution's custody mark"
        return True, f"session {sid}'s frozen client environment carries this execution's custody mark"

    def observe(self, rec: Path, write: bool = False) -> tuple[str, list]:
        """As the route's observer, except that an execution of which nothing is seen running but whose
        tools' custody is not established is "unknown", never "finished": what they started cannot be looked for."""
        state, left = super().observe(rec, write)
        if state == "running" and left and all(x.startswith(CUSTODY_UNKNOWN) for x in left):
            return "unknown", left
        return state, left


HERMES_RPC = r"""
import asyncio, json, sys
from hermes_cli.gateway_client import connect_gateway
async def main(calls):
    out = []
    async with connect_gateway() as client:
        for method, params in calls:
            if method not in ("session.interrupt", "process.list", "process.kill"):
                out.append({"error": "not allowed"})
                continue
            try:
                out.append(await client.rpc(method, **params))
            except Exception as exc:
                out.append({"error": str(exc), "data": getattr(exc, "data", None)})
    print(json.dumps(out, default=str))
asyncio.run(main(json.loads(sys.argv[-1])))
"""


def _tag(line: str) -> str | None:
    """The session an agent.log line is tagged with ("... INFO [local-...] ..."), or None for an untagged line."""
    m = re.match(r"^\S+ \S+ [A-Z]+ \[([^\]\s]+)\] ", line)
    return m.group(1) if m else None


def _json_or(text):
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def _log_time(line: str) -> float:
    try:
        return time.mktime(time.strptime(line[:19], "%Y-%m-%d %H:%M:%S"))
    except ValueError:
        return 0.0


# ---- In an Orca terminal the principal can see: shared by the Orca route and the Claude route ---------------------------
ORCA_TRIES = 3  # how often an inconclusive `orca status` is asked before the start is refused


def orca_state(tries: int = ORCA_TRIES) -> tuple[str, str]:
    """Whether Orca can take a worker now, from `orca status --json`, in three states:
      ("up", "")      its answer says the app runs and its runtime is reachable;
      ("down", why)   its answer says the app is not running (app.running false): the only state that lets the
                      Claude route start directly;
      ("unknown", why) anything else: the app runs but its runtime does not answer, an answer that cannot be read or
                      lacks the app's state, a time-out, the program missing or refused. Asked again, a second apart,
                      up to `tries` times; still unknown, nothing is started."""
    why = ""
    for i in range(tries):
        if i:
            time.sleep(1.0)
        try:
            p = subprocess.run(["orca", "status", "--json"], capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired) as exc:
            why = f"the orca program could not be asked ({type(exc).__name__}: {str(exc)[:120]})"
            continue
        got = _json_or(p.stdout)
        res = got.get("result") if isinstance(got, dict) else None
        app = res.get("app") if isinstance(res, dict) else None
        runtime = res.get("runtime") if isinstance(res, dict) else None
        seen = json.dumps({"app": app, "runtime": {k: (runtime or {}).get(k) for k in ("state", "reachable")}
                           if isinstance(runtime, dict) else runtime})
        if not (isinstance(got, dict) and got.get("ok") is True and isinstance(app, dict)
                and isinstance(app.get("running"), bool)):
            why = "orca status gave no answer that says whether its app runs: " + ((p.stdout + p.stderr).strip()[:200] or "nothing")
            continue
        if app["running"] is False:
            return "down", f"Orca is not running (orca status: {seen})"
        if isinstance(runtime, dict) and runtime.get("reachable") is True:
            return "up", ""
        why = f"Orca's app runs but its runtime does not answer (orca status: {seen})"
    return "unknown", why


class InOrca(Route):
    """The agent runs in an Orca terminal the principal can see (Orca's close ends everything under it, TERM then KILL): the
    runner (`routes.py run RECORDS`) starts the agent there and writes pid.json; the wrapper that writes the receipt
    runs outside, detached, and watches. A launch without a terminal (the Claude route's direct start, only when Orca is
    not running) runs as any route does."""
    workspace = ORCA_WORKSPACE

    def orca(self, *args, timeout: float = 60) -> dict:
        p = run(["orca", *args, "--json"], timeout=timeout)
        return _json_or(p.stdout) or {"ok": False, "error": {"message": (p.stdout + p.stderr).strip()[-300:]}}

    def spawn_in_orca(self, task: dict, rec: Path) -> dict:
        work = Path(task["work"])
        # The Orca app starts the terminal's shell, so nothing of this process's environment reaches it: the home the
        # engine runs for is named on the line (the runner reads engine.json and praxis.yaml through home.py).
        line = (f"cd {shlex.quote(str(work))} && exec env PRAXIS_HOME={shlex.quote(str(H.home()))} {shlex.quote(PYTHON)} "
                f"-I -B {shlex.quote(str(HERE))} run {shlex.quote(str(rec))}")
        made = self.orca("terminal", "create", "--worktree", self.workspace, "--title", f"praxis {task['execution']}",
                         "--command", line)
        term = ((made.get("result") or {}).get("terminal") or {})
        if not made.get("ok") or not term.get("handle"):
            raise RuntimeError(f"Orca did not start the worker: {json.dumps(made)[:400]}")
        launch = read_json(rec / "launch.json")
        update_launch(rec, orca={**(launch.get("orca") or {}), "workspace": self.workspace, "terminal": term["handle"],
                                 "shell_pid": term.get("processId"), "worktree": term.get("worktreeId")})
        return Route.spawn(self, task, rec)

    def run_agent(self, launch: dict, rec: Path):
        """In the wrapper: the runner in the terminal starts the agent and writes pid.json; wait for it to end. Its
        exit status comes from agent-exit.json, which a runner closed through Orca never writes."""
        if not (launch.get("orca") or {}).get("terminal"):
            return Route.run_agent(self, launch, rec)
        began, last, shown = time.monotonic(), 0.0, True
        while not any((rec / f).is_file() for f in ("pid.json", "agent-pid.json", "agent-exit.json")):
            if time.monotonic() - last > 2:
                last, shown = time.monotonic(), bool(self.terminal_open(read_json(rec / "launch.json") or launch))
            if not shown and time.monotonic() - began > 10:
                return None  # the terminal is gone and the agent never started
            time.sleep(0.2)
        time.sleep(0.5)  # pid.json follows agent-pid.json at once
        pid = self.agent_pid(rec) or {}
        while group_alive(pid.get("pgid")) or wrapper_alive((read_json(rec / "pid.json") or {}).get("runner")):
            time.sleep(0.5)
        return (read_json(rec / "agent-exit.json") or {}).get("returncode")

    def terminal(self, launch: dict) -> dict:
        handle = (launch.get("orca") or {}).get("terminal")
        shown = self.orca("terminal", "show", "--terminal", handle) if handle else {}
        return ((shown.get("result") or {}).get("terminal") or {}) if shown.get("ok") else {}

    def terminal_open(self, launch: dict) -> str:
        t = self.terminal(launch)
        return t["handle"] if t.get("connected") and not t.get("orphaned") else ""

    def end_in_program(self, task: dict, launch: dict, until: float = None) -> str:
        handle = (launch.get("orca") or {}).get("terminal")
        if not handle:
            return "no Orca terminal recorded: only the process group is ended"
        closed = self.orca("terminal", "close", "--terminal", handle, "--tab")
        return f"Orca terminal {handle} closed through Orca: {json.dumps(closed.get('result') or closed.get('error'))[:300]}"

    def collect(self, handle: dict) -> dict:
        got = super().collect(handle)
        launch = read_json(handle["records"] / "launch.json") or {}
        if (launch.get("orca") or {}).get("terminal") and (t := self.terminal(launch)) and not t.get("orphaned"):
            self.end_in_program({}, launch)  # done: close the worker the principal can see (evidence stays)
        return got

    def program_running(self, rec: Path, launch: dict) -> list[str]:
        """The Orca terminal, while its shell runs and Orca shows it open. While its shell runs and Orca
        cannot say (no answer, or one that cannot be read), it is not shown closed, so it counts."""
        shell, handle = (launch.get("orca") or {}).get("shell_pid"), (launch.get("orca") or {}).get("terminal")
        if not shell or not handle or not pid_alive(shell):
            return []
        try:
            shown = self.orca("terminal", "show", "--terminal", handle)
        except (OSError, subprocess.SubprocessError) as exc:
            shown = {"ok": False, "error": {"message": repr(exc)}}
        if not shown.get("ok"):
            return [f"Orca terminal {handle}: its shell {shell} still runs and Orca could not say whether the terminal "
                    f"is open ({json.dumps(shown.get('error'))[:160]})"]
        t = (shown.get("result") or {}).get("terminal") or {}
        return [f"Orca terminal {handle}"] if t.get("connected") and not t.get("orphaned") else []


# ---- Claude: claude -p on the personal profile, Beta 2.0 by default, Alpha 1.0 when the plan says so ----------------
class Claude(InOrca):
    """The agent starts in an Orca terminal the principal
    can see, exactly as on the Orca route (the same receipts, stop and records; the model and account from Claude's
    own stream and login; the send guard through the settings file). Only when Orca is not running does it start
    directly, and the launch, the receipt and the run's ending say so (launch_note)."""
    name, program, label = "claude-fable", "claude", "Claude Code"
    models = property(lambda self: H.models_of(self.name))

    def __init__(self, program: str | None = None, workspace: str = ORCA_WORKSPACE):
        super().__init__(program)
        self.workspace = workspace

    def config(self) -> dict:
        return {"program": self.program, "workspace": self.workspace}

    def spawn(self, task: dict, rec: Path) -> dict:
        state, why = orca_state()
        if state == "down":  # only Orca's own word that it is not running allows the direct start
            update_launch(rec, launch_note=f"started directly, not from Orca, because {why}")
            return Route.spawn(self, task, rec)
        if state == "unknown":  # neither up nor down: nothing is started, and a receipt says so (reconcile: finished)
            said = (f"not started: whether Orca is running cannot be told ({why}); the Claude route starts directly "
                    "only when Orca says it is not running")
            write_json(rec / "exit.json", {"execution": task["execution"], "exit_status": None, "t": time.time(),
                                           "by": "start", "result": {"outcome": "failed", "error": said}})
            raise Refused(said + "; nothing was started")
        return self.spawn_in_orca(task, rec)

    def end_in_program(self, task: dict, launch: dict, until: float = None) -> str:
        if not (launch.get("orca") or {}).get("terminal"):  # started directly: it runs only in its process group
            return Route.end_in_program(self, task, launch, until)
        return super().end_in_program(task, launch, until)

    def pin(self) -> dict:
        """The Claude profile folder for this route (engine.json routes.claude-fable.config_dir) and its account."""
        return {"config_dir": H.route(self.name).get("config_dir"), "account": H.account_of(self.name)}

    def auth(self, config_dir: str) -> dict:
        p = run([self.program, "auth", "status", "--json"], timeout=60, env={**clean_env(), "CLAUDE_CONFIG_DIR": config_dir})
        data = _json_or(p.stdout) or {}
        return {k: data.get(k) for k in ("loggedIn", "authMethod", "email", "orgId", "orgName")}

    def preflight(self, task: dict):
        pin = self.pin()
        if task["model"] not in self.models or task["account"] != pin["account"]:
            raise Refused(f"claude-fable runs {' or '.join(self.models)} on the {pin['account']} account; the plan asks "
                          f"for {task['model']} on {task['account']}; nothing was started")
        if not pin.get("config_dir"):
            raise Refused(f"{H.config_file()} names no Claude profile (routes.claude-fable.config_dir); nothing was "
                          "started")
        auth = self.auth(pin["config_dir"])
        if not (auth.get("loggedIn") and account_of_email(auth.get("email"), auth.get("orgId")) == pin["account"]):
            raise Refused(f"the Claude profile {pin['config_dir']} is not signed in to the {pin['account']} account "
                          f"(it reports {auth.get('email') or 'no login'}); nothing was started")
        if not GUARD.is_file():
            raise Refused(f"the send guard {GUARD} is missing; nothing was started")
        dirs = [Path(pin["config_dir"]) / "skills", HOME / ".claude/skills"]
        own = {s: find_skill(s, dirs, deep=False) for s in task.get("skills") or []}
        return {"claude": {"config_dir": pin["config_dir"], "session_id": str(uuid.uuid4()), "auth_preflight": auth}}, own

    def command(self, task: dict, receipts: dict):
        settings = {"hooks": {"PreToolUse": [{"matcher": "*", "hooks": [
            {"type": "command", "command": f"{shlex.quote(PYTHON)} -I -B {shlex.quote(str(HERE))} guard", "timeout": 15}]}]},
            "permissions": {"deny": [f"{tool}({p})" for p in ("~/.hermes/.env", "~/.hermes/auth.json",
                                                              "~/.hermes/gateway-connections.json",
                                                              "~/.hermes/gateway-connection-tokens.json",
                                                              "~/.config/praxis/**") for tool in ("Read", "Edit")]}}
        rec = records_of(task)
        rec.mkdir(parents=True, exist_ok=True)
        write_json(rec / "claude-settings.json", settings)  # in the records: the agent cannot rewrite its own guard
        return [self.program, "-p", BRIEF, "--model", task["model"], "--output-format", "stream-json", "--verbose",
                "--session-id", receipts["claude"]["session_id"], "--settings", str(rec / "claude-settings.json"),
                "--permission-mode", "bypassPermissions"], {"CLAUDE_CONFIG_DIR": receipts["claude"]["config_dir"]}

    def attest(self, launch: dict, rec: Path, before: dict, after: dict) -> dict:
        """The model from Claude's own stream: the root assistant turns and the result's modelUsage. The account from
        the profile's login before and after the run (the stream itself does not name the account)."""
        events = [e for e in (_json_or(l) for l in (rec / "agent.out").read_text(errors="replace").splitlines()) if isinstance(e, dict)] \
            if (rec / "agent.out").is_file() else []
        sid = launch["claude"]["session_id"]
        main = sorted({str((e.get("message") or {}).get("model")) for e in events if e.get("type") == "assistant"
                       and e.get("parent_tool_use_id") is None})
        results = [e for e in events if e.get("type") == "result"]
        usage = sorted((results[-1].get("modelUsage") or {}) if results else {})
        init = [e for e in events if e.get("type") == "system" and e.get("subtype") == "init"]
        ev = {"session_id": sid, "session_in_stream": sorted({e.get("session_id") for e in init + results}),
              "main_models": main, "model_usage": usage, "result": {k: results[-1].get(k) for k in ("subtype", "is_error")} if results else None,
              "auth_before": launch["claude"]["auth_preflight"], "auth_after": self.auth(launch["claude"]["config_dir"]),
              "tools_used": sorted({c.get("name") for e in events if e.get("type") == "assistant"
                                    for c in (e.get("message") or {}).get("content") or [] if isinstance(c, dict) and c.get("type") == "tool_use"})}
        same_session = ev["session_in_stream"] == [sid]
        model = main[0] if len(main) == 1 and main[0] in usage and same_session else NOT_ATTESTED
        a, b = ev["auth_before"], ev["auth_after"]
        same_login = (a.get("email"), a.get("orgId")) == (b.get("email"), b.get("orgId"))
        account = account_of_email(a.get("email"), a.get("orgId")) if same_login else NOT_ATTESTED
        ev["account_source"] = "the profile's login (claude auth status) before and after the run"
        return {"model": model, "account": account,
                "account_evidence": "observed" if account != NOT_ATTESTED else "not attested", "evidence": ev}


# ---- Orca: an OpenAI agent (Codex) in an Orca terminal the principal can see --------------------------------------------------
class Orca(InOrca):
    name, program, label = "orca-openai", "codex", "Codex"
    models = property(lambda self: H.models_of(self.name))

    def __init__(self, program: str | None = None, workspace: str = ORCA_WORKSPACE, codex_home: str | None = None):
        super().__init__(program)
        self.workspace = workspace
        self.codex_home = codex_home or os.environ.get("CODEX_HOME") or str(HOME / ".codex")

    def config(self) -> dict:
        return {"program": self.program, "workspace": self.workspace, "codex_home": self.codex_home}

    def preflight(self, task: dict):
        if task["model"] not in self.models or task["account"] != H.account_of(self.name):
            raise Refused(f"orca-openai runs {' or '.join(self.models)} on the {H.account_of(self.name)} account; the "
                          f"plan asks for {task['model']} on {task['account']}; nothing was started")
        if not GUARD.is_file():
            raise Refused(f"the send guard {GUARD} is missing; nothing was started")
        dirs = [Path(self.codex_home) / "skills", HOME / ".agents/skills"]
        own = {s: find_skill(s, dirs, deep=False) for s in task.get("skills") or []}
        return {"orca": {"workspace": self.workspace, "terminal": None}}, own

    def command(self, task: dict, receipts: dict):
        work = Path(task["work"])
        # The guard as a project hook for Codex (same PreToolUse form as Claude Code). Not yet seen in force with a
        # real Codex run.
        (work / ".codex").mkdir(exist_ok=True)
        write_json(work / ".codex/hooks.json", {"hooks": {"PreToolUse": [{"hooks": [
            {"type": "command", "command": f"{shlex.quote(PYTHON)} -I -B {shlex.quote(str(HERE))} guard", "timeout": 15}]}]}})
        return [self.program, "exec", "--json", "--skip-git-repo-check", "--dangerously-bypass-hook-trust", "-C", str(work),
                "-m", task["model"], BRIEF], {"CODEX_HOME": self.codex_home}

    def spawn(self, task: dict, rec: Path) -> dict:
        """Always in Orca: an OpenAI agent is an Orca worker, with no direct start."""
        return self.spawn_in_orca(task, rec)

    def attest(self, launch: dict, rec: Path, before: dict, after: dict) -> dict:
        """The model and account from Codex's own session record (turn_context.model, session_meta)."""
        events = [e for e in (_json_or(l) for l in (rec / "agent.out").read_text(errors="replace").splitlines()) if isinstance(e, dict)] \
            if (rec / "agent.out").is_file() else []
        threads = sorted({e.get("thread_id") for e in events if e.get("type") == "thread.started"})
        ev = {"threads": threads}
        found = sorted(Path(self.codex_home).glob(f"sessions/*/*/*/rollout-*-{threads[0]}.jsonl")) if len(threads) == 1 else []
        if len(found) != 1:
            return {"model": NOT_ATTESTED, "account": NOT_ATTESTED, "evidence": {**ev, "why": "no single Codex session record"}}
        text = found[0].read_text(errors="replace")
        (rec / "codex-session.jsonl").write_text(text)
        rows = [r for r in (_json_or(l) for l in text.splitlines()) if isinstance(r, dict)]
        meta = next((r.get("payload") or {} for r in rows if r.get("type") == "session_meta"), {})
        models = sorted({(r.get("payload") or {}).get("model") for r in rows if r.get("type") == "turn_context"})
        ev.update(session_record=str(found[0]), session_id=meta.get("id"), model_provider=meta.get("model_provider"),
                  account_id=meta.get("creator_account_id"), turn_models=models)
        model = models[0] if len(models) == 1 and meta.get("id") == threads[0] else NOT_ATTESTED
        # The account id Codex records is observed; which account it is, is observed only when engine.json
        # names that id for exactly one account; otherwise the route's account is a configured association.
        acct_id = meta.get("creator_account_id") if meta.get("model_provider") == "openai" else None
        named = [a for a, x in H.accounts().items() if isinstance(x, dict) and acct_id
                 and (x.get("identity") or {}).get("account_id") == acct_id]
        note = ""
        if not acct_id:
            account, kind = NOT_ATTESTED, "not attested"
        elif len(named) == 1:
            account, kind = named[0], "observed"
        else:
            account, kind, note = association(self.name, H.account_of(self.name), f"the OpenAI login {acct_id}",
                                              "engine.json names no account by that account id")
        ev["account_source"] = "Codex's session record: model_provider and creator_account_id"
        return {"model": model, "account": account, "account_evidence": kind,
                **({"account_note": note} if kind == "configured association" else {}), "evidence": ev}


ROUTE_CLASSES = {"hermes-opus": Hermes, "claude-fable": Claude, "orca-openai": Orca}


def launchers(**orca) -> dict:
    """The three real routes, by the names graphs use. `orca` passes Orca's settings (program, workspace,
    codex_home), so that a harmless stand-in can take Codex's place."""
    return {"hermes-opus": Hermes(), "orca-openai": Orca(**orca), "claude-fable": Claude()}


# ---- the wrapper: starts the agent, outlives the driver, writes the exit receipt -----------------------------------
def build_result(task: dict, rc, stopped: bool, attested: dict, launch: dict | None = None) -> dict:
    """The result from the program's end, the deliverable and result.json. The deliverable is checked against the work
    folder as resolved at start: a work folder that is now a symbolic link or another folder, a deliverable that
    is a link, resolves elsewhere, or has more than one hard link, is refused."""
    work, out = Path(task["work"]), Path(task["output"])
    resolved = Path((launch or {}).get("work_resolved") or task.get("work_resolved") or work.resolve())
    result = {"outcome": "ok", "output": task["output"], "model": attested["model"], "account": attested["account"],
              "attestation": "attestation.json (in the records folder)",
              **{k: attested[k] for k in ("account_evidence", "account_note") if attested.get(k)}}
    problems = ["stopped before it finished"] if stopped else []
    if rc is None:
        problems.append("the program ended without an exit status (it was ended from outside, or never started)")
    elif rc != 0:
        problems.append(f"the program ended with exit status {rc}")
    if work.is_symlink() or work.resolve() != resolved:
        problems.append(f"the work folder {work} is a symbolic link or no longer the folder it was at start ({resolved})")
    elif out.is_symlink():  # a link may point anywhere: the deliverable must be a file written in the work folder
        problems.append(f"the deliverable {out} is a symbolic link, not a file written in the work folder")
    elif not out.is_file():
        problems.append(f"no output file at {out}")
    elif out.resolve().parent != resolved:
        problems.append(f"the deliverable {out} resolves outside the work folder ({out.resolve()})")
    elif out.stat().st_nlink != 1:
        problems.append(f"the deliverable {out} has {out.stat().st_nlink} hard links: it is also a file elsewhere")
    said = read_json(work / "result.json") if (work / "result.json").is_file() and not (work / "result.json").is_symlink() else {}
    if not isinstance(said, dict):
        problems.append("result.json is not a JSON object")
        said = {}
    result.update({k: said[k] for k in RESULT_KEYS if k in said})
    if "verdict" in said and said["verdict"] not in VERDICTS:
        problems.append(f"verdict {said['verdict']!r} is not one of {list(VERDICTS)}")
    if task.get("choices") and said.get("choice") not in task["choices"]:
        problems.append(f"choice {said.get('choice')!r} is not one of {task['choices']}")
    if "items" in said and not isinstance(said["items"], list):
        problems.append("items is not a list")
    if "more_needed" in said and not isinstance(said["more_needed"], bool):
        problems.append("more_needed is not true or false")
    if problems:
        result.update(outcome="failed", error="; ".join(problems))
    return result


def run_agent(launch: dict, rec: Path, who: str, during=lambda: None):
    """Start the agent in its own process group, in its work folder, with the default signal handling restored (the
    wrapper ignores SIGTERM and SIGHUP, and an ignored signal is inherited: a polite stop must reach the agent). The
    agent writes agent-pid.json (in the records folder) itself before it becomes the agent; then pid.json with its
    start time and program; the stop.json checks; wait, noting any process it starts outside its group."""
    task = launch["task"]
    work = Path(task["work"])
    text = (rec / "brief.md").read_text()
    argv = [text if a == BRIEF else a for a in launch["command"]]
    env = {**clean_env(), **launch["env_set"], **({CUSTODY: launch["custody"]} if launch.get("custody") else {})}
    record = str(rec / "agent-pid.json")

    def become_agent():  # runs in the new process after setsid, before exec
        for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            signal.signal(sig, signal.SIG_DFL)
        data = json.dumps({"execution": task["execution"], "pid": os.getpid(), "pgid": os.getpgid(0),
                           "parent": os.getppid(), "t": time.time()}).encode()
        tmp = f"{record}.{os.getpid()}.tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
        os.write(fd, data)
        os.close(fd)
        os.replace(tmp, record)

    if (rec / "stop.json").is_file():  # immediately before starting
        return None
    with (rec / "agent.out").open("ab") as out, (rec / "agent.err").open("ab") as err:
        agent = subprocess.Popen(argv, cwd=work, stdin=subprocess.DEVNULL, stdout=out, stderr=err, env=env,
                                 start_new_session=True, preexec_fn=become_agent)
    pgid = os.getpgid(agent.pid) if agent.poll() is None else agent.pid
    ident = kernel_identity(agent.pid)
    write_json(rec / "pid.json", {"execution": task["execution"], "pid": agent.pid, "pgid": pgid,
                                  "identity": ident, "identities": [ident] if ident else [], "start": epoch(ident or ""),
                                  f"{who}_pid": os.getpid(), who: me(), "t": time.time()})
    if (rec / "stop.json").is_file():  # immediately after starting
        end_group(read_json(rec / "pid.json"), command=launch["command"], records=rec)
    last = 0.0
    while agent.poll() is None:
        during()
        if time.monotonic() - last > 1.0:
            last = time.monotonic()
            note_identity(agent.pid, rec)
            note_strays(agent.pid, pgid, rec)
        time.sleep(0.5)
    note_strays(agent.pid, pgid, rec, ended=True)  # what is left of its group now is its own, or nothing is
    during()
    return agent.returncode


def note_identity(pid: int, rec: Path) -> None:
    """The identity the agent has once it is running. The real `hermes` is a /bin/sh script that execs
    Python, so at spawn it is /bin/sh and a moment later Python. While the agent is this wrapper's unreaped child its
    pid cannot pass to another process, so any program it shows with the same start time is still the agent: added to
    pid.json's identities (the one at spawn is kept)."""
    now, rec_pid = kernel_identity(pid), read_json(rec / "pid.json") or {}
    known = identities_of(rec_pid)
    if now and now not in known and rec_pid.get("pid") == pid and (not known or epoch(now) == epoch(known[0])):
        write_json(rec / "pid.json", {**rec_pid, "identity": now, "identities": [*known, now]})


def wrap(rec: Path) -> None:
    """The wrapper: outlives the driver, starts the agent (or, on the Orca route, watches the runner that does) and
    writes the exit receipt, all in the records folder."""
    for sig in (signal.SIGHUP, signal.SIGTERM):  # a stop ends the agent's group; the wrapper stays to write the receipt
        signal.signal(sig, signal.SIG_IGN)
    launch = read_json(rec / "launch.json")
    task, route = launch["task"], ROUTE_CLASSES[launch["route"]](**launch["route_config"])
    write_json(rec / "wrapper.json", {"execution": task["execution"], **me(), "t": time.time()})
    print(f"Praxis {task['execution']}: {launch['route']} in {task['work']}", flush=True)
    if (rec / "stop.json").is_file():  # immediately before starting
        write_json(rec / "exit.json", {"execution": task["execution"], "exit_status": None, "t": time.time(),
                                       "result": {"outcome": "failed", "error": "stopped before the agent started"}})
        return
    before = route.before(launch)
    rc = route.run_agent(launch, rec)
    stopped = (rec / "stop.json").is_file()
    after = route.after(launch, rec, stopped)
    launch = read_json(rec / "launch.json")
    try:
        attested = route.attest(launch, rec, before, after)
    except Exception as exc:  # noqa: BLE001 - an unreadable record is not an attestation
        attested = {"model": NOT_ATTESTED, "account": NOT_ATTESTED, "evidence": {"error": repr(exc)}}
    write_json(rec / "attestation.json", attested)
    result = build_result(task, rc, stopped or (rec / "stop.json").is_file(), attested, launch)
    if launch.get("launch_note"):  # a Claude agent started directly because Orca was not running
        result["launch_note"] = launch["launch_note"]
    write_json(rec / "exit.json", {"execution": task["execution"], "exit_status": rc, "t": time.time(),
                                   "stopped": stopped, "result": result})
    print(f"Praxis {task['execution']}: ended, {result['outcome']}", flush=True)


def runner(rec: Path) -> None:
    """Inside the Orca terminal: start the agent there, so that the principal sees it and Orca can close it."""
    launch = read_json(rec / "launch.json")
    print(f"Praxis {launch['execution']}: {launch['route']} in {launch['task']['work']}\n"
          f"The agent's output is in {rec / 'agent.out'}.", flush=True)
    if (rec / "stop.json").is_file():  # immediately before starting
        write_json(rec / "agent-exit.json", {"returncode": None, "why": "stopped before the agent started"})
        return
    rc = run_agent(launch, rec, "runner")
    write_json(rec / "agent-exit.json", {"returncode": rc})
    print(f"Praxis {launch['execution']}: the agent ended with status {rc}", flush=True)


def guard() -> int:
    """The Praxis send guard (no_send.py, unchanged) as a Claude Code / Codex PreToolUse hook: its block becomes exit
    status 2 with the reason on stderr. Any failure to run it is a refusal."""
    payload = sys.stdin.read()
    try:
        p = subprocess.run([sys.executable, "-I", "-B", str(GUARD)], input=payload, capture_output=True, text=True, timeout=10)
        said = _json_or(p.stdout.strip()) if p.stdout.strip() else None
        if p.returncode == 0 and said is None:
            return 0
        message = (said or {}).get("message") or "Praxis guard could not check this tool call, so it is refused."
    except Exception:  # noqa: BLE001
        message = "Praxis guard could not run, so this tool call is refused."
    print(message, file=sys.stderr)
    return 2


def drive(core: str, args: list[str]) -> int:
    """driver.py with the real launchers, from any core folder, without editing launch.py. `--orca-program PATH` and
    `--codex-home DIR` put a harmless stand-in in Codex's place on the Orca route."""
    orca = {}
    for flag, key in (("--orca-program", "program"), ("--codex-home", "codex_home")):
        if flag in args:
            i = args.index(flag)
            orca[key] = args[i + 1]
            args = args[:i] + args[i + 2:]
    sys.path.insert(0, str(Path(core).resolve()))
    import driver  # noqa: E402
    driver.launch.REAL.update(launchers(**orca))
    return driver.main(args)


if __name__ == "__main__":
    if sys.argv[1:2] == ["wrap"]:
        wrap(Path(sys.argv[2]))
    elif sys.argv[1:2] == ["run"]:
        runner(Path(sys.argv[2]))
    elif sys.argv[1:2] == ["guard"]:
        sys.exit(guard())
    elif sys.argv[1:2] == ["drive"]:
        sys.exit(drive(sys.argv[2], sys.argv[3:]))
    else:
        sys.exit("routes.py wrap RECORDS | run RECORDS | guard | drive CORE_DIR COMMAND RUN [ARGS]")
