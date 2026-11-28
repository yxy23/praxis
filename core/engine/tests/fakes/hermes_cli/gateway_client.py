"""A fake of Hermes's gateway client for tests. session.interrupt ends the fake gateway turn of that session (SIGUSR1,
which the fake records as a turn ended by interrupt), unless its node is told to ignore interrupts. As the real gateway
does, it refuses an interrupt for a generation other than the session's current one (stale_generation). Every call is
appended to HERMES_HOME/gateway-calls.jsonl, so a test can see which sessions were interrupted and whether
session.resume was called."""
import contextlib, json, os, signal, sqlite3, time
from pathlib import Path


class Client:
    async def rpc(self, method, **params):
        home = Path(os.environ["HERMES_HOME"])
        with (home / "gateway-calls.jsonl").open("a") as fh:
            fh.write(json.dumps({"method": method, "params": params, "t": time.time()}) + "\n")
        con = sqlite3.connect(home / "state.db", timeout=30)
        try:
            row = con.execute("select runtime_generation from sessions where id = ?", (params.get("session_id"),)).fetchone()
        except sqlite3.Error:
            row = (1,)
        gen = (row[0] if row and row[0] is not None else 1) if row else None
        if method == "session.resume":
            return {"execution_generation": gen or 0}
        if method == "session.interrupt":
            if gen is None:
                raise RuntimeError("not_found")
            if params.get("execution_generation") != gen:
                raise RuntimeError("stale_generation")
            pid = int((home / "sessions" / f"{params['session_id']}.pid").read_text())
            try:
                os.kill(pid, signal.SIGUSR1)
            except ProcessLookupError:
                return {"status": "not_running"}
            return {"status": "interrupted"}
        if method in ("process.list", "process.kill"):  # the session's background processes
            reg = home / "processes.json"
            rows = json.loads(reg.read_text()) if reg.is_file() else []
            sid = params.get("session_id")
            mine = [r for r in rows if r.get("parent_session_id") == sid]
            if not (home / "sessions" / f"{sid}.pid").is_file():
                raise RuntimeError("4001 session not found")
            if method == "process.list":
                return {"processes": [{"session_id": r["session_id"], "pid": r["pid"], "status": "running"} for r in mine]}
            for r in mine:
                if r["session_id"] == params.get("process_id"):
                    try:
                        os.kill(r["pid"], signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    return {"status": "killed", "session_id": r["session_id"]}
            raise RuntimeError("4044 no such process")
        raise RuntimeError(f"fake gateway: {method}")


@contextlib.asynccontextmanager
async def connect_gateway():
    yield Client()
