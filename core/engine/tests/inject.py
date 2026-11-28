"""Fault injection for the tests: runs a core's driver.py with one fault. Works on an earlier copy given with --core and on
the current code alike, because both have Record.log and import the ledger as driver.ledger.

usage: inject.py CORE_DIR MODE driver-args...      MODE is one of:
  none                  run the driver unchanged
  die_after_log:N       die (os._exit 9) right after the Nth record event of this process is written
  die_before_log:N      die right before the Nth record event is written
  die_in_append:N       ledger on: die inside the ledger's Nth append, after its recovery receipt, before the line
  slow_start:S          every stand-in's start() blocks S seconds before the agent starts
  missing_output:NODE   NODE's collect() says ok with the task's own output path, but the file is gone
  foreign_output:NODE   NODE's collect() says ok with an output outside the task's folder
  symlink_output:NODE   NODE's deliverable is replaced by a symbolic link to a file outside its folder
  count                 run unchanged; write the number of fault points passed to $INJECT_COUNT_FILE
  die_at:N              die (os._exit 9) at the Nth fault point: just before and just after every durable step
                        (atomic write, os.replace, rename, record event, ledger append); the point's name goes to
                        $INJECT_COUNT_FILE
"""
import atexit, os, pathlib, sys, threading, time
from pathlib import Path

core, mode, args = Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3:]
sys.path.insert(0, str(core))
import driver  # noqa: E402
import launch  # noqa: E402

count, lock = [0], threading.Lock()


def nth(n: int) -> bool:
    with lock:
        count[0] += 1
        return count[0] == n


if mode.startswith(("die_after_log:", "die_before_log:")):
    n, before, orig = int(mode.split(":")[1]), mode.startswith("die_before"), driver.Record.log

    def log(self, *a, **k):
        if before and nth(n):
            os._exit(9)
        orig(self, *a, **k)
        if not before and nth(n):
            os._exit(9)
    driver.Record.log = log
elif mode.startswith("die_in_append:"):
    n, orig = int(mode.split(":")[1]), driver.ledger._append_unlocked

    def append(*a, **k):
        if nth(n):
            os._exit(9)
        return orig(*a, **k)
    driver.ledger._append_unlocked = append
elif mode.startswith("slow_start:"):
    s, Base = float(mode.split(":")[1]), launch.StandIn

    class Slow(Base):
        def start(self, *a, **k):
            time.sleep(s)
            return super().start(*a, **k)
    launch.stand_ins = lambda cfg: {r: Slow(cfg) for r in launch.ROUTES}
elif mode == "count" or mode.startswith("die_at:"):
    N, OUT = (int(mode.split(":")[1]) if mode.startswith("die_at:") else None), os.environ.get("INJECT_COUNT_FILE")

    def point(name: str) -> None:
        with lock:
            count[0] += 1
            hit = N is not None and count[0] == N
        if hit:
            if OUT:
                Path(OUT).write_text(name)
            os._exit(9)

    def wrap(owner, attr, label):
        orig = getattr(owner, attr)

        def fn(*a, **k):
            tag = f"{label}({Path(str(a[1] if label == 'Path.rename' else a[0])).name if a else ''})"
            if label == "Record.log":
                tag = f"log({a[1]}/{a[2]}/{a[3]})"
            point("before " + tag)
            out = orig(*a, **k)
            point("after " + tag)
            return out
        setattr(owner, attr, fn)
    wrap(driver.ledger, "_atomic_write", "atomic_write")
    wrap(driver.os, "replace", "os.replace")
    wrap(pathlib.Path, "rename", "Path.rename")
    wrap(driver.Record, "log", "Record.log")
    wrap(driver.ledger, "_append_unlocked", "ledger_append")
    if mode == "count" and OUT:
        atexit.register(lambda: Path(OUT).write_text(str(count[0])))
elif mode.startswith("symlink_output:"):
    target, Base = mode.split(":")[1], launch.StandIn

    class Linked(Base):
        def start(self, task, *a, **k):
            h = super().start(task, *a, **k)
            h["odd_task"] = task
            return h

        def collect(self, h):
            got = dict(super().collect(h))
            task = h.get("odd_task") or {}
            if task.get("node") == target and got.get("outcome") == "ok":
                out = Path(task["output"])
                out.unlink(missing_ok=True)
                os.symlink(str(core / "graph.py"), out)
            return got
    launch.stand_ins = lambda cfg: {r: Linked(cfg) for r in launch.ROUTES}
elif mode.startswith(("missing_output:", "foreign_output:")):
    kind, target, Base = mode.split(":")[0], mode.split(":")[1], launch.StandIn

    class Odd(Base):
        def start(self, task, *a, **k):
            h = super().start(task, *a, **k)
            h["odd_task"] = task
            return h

        def collect(self, h):
            got = dict(super().collect(h))
            task = h.get("odd_task") or {}
            if task.get("node") == target and got.get("outcome") == "ok":
                if kind == "missing_output":
                    Path(task["output"]).unlink(missing_ok=True)
                else:
                    got["output"] = str(core / "graph.py")
            return got
    launch.stand_ins = lambda cfg: {r: Odd(cfg) for r in launch.ROUTES}

code = driver.main(args)
sys.stdout.flush()
if mode == "count" and os.environ.get("INJECT_COUNT_FILE"):
    Path(os.environ["INJECT_COUNT_FILE"]).write_text(str(count[0]))
sys.exit(code)
