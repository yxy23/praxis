"""Compile a checked graph into Burr applications and drive it.

Run only with the engine's interpreter (one that has Burr) as: PYTHON -I -B driver.py COMMAND RUN_DIR [ARGS] [--stand-in]
(`px job` is the ordinary way: core/engine/job.py.)
  go RUN                       start or resume: show the checkpoint, read the principal's answer, run the graph as far as it goes
  answer RUN VERSION WORD [COMMENTS]   the principal's answer through any doorway: v2 approve | v2 send back ... | v2 stop;
                               taken only for the version recorded as shown and still waiting, otherwise refused
                               and moved to decisions/ at once, so it can never count later. `stop` when no
                               version is waiting (after the principal approved, during a go, after the end) is the principal's stop of the
                               run and does exactly what `stop RUN` does, with the same replies
  stop RUN [COMMENTS]          the principal's stop: reaches the running agents of a running driver (and waits until it has applied
                               or refused it), or ends the run now; after the run has ended it changes nothing, and
                               says so. It also stops again any agent that earlier could not be stopped. If another
                               command still holds the run after STOP_SETTLE seconds, it says the stop is written down
                               and not yet applied, and how to see what became of it (status)
  replan RUN NEW               a new graph replaces the rest; finished work it does not touch is kept; the principal is asked again.
                               A stop of the principal's that is waiting is applied instead, and the re-plan refused
  retry RUN NODE               the principal's word to start a node again whose agent was lost when the driver died ("unknown") or
                               could not be stopped: the earlier agent is stopped again first
  status RUN                   read only: where the run stands, and what became of the principal's latest stop
--stand-in runs every node with launch.StandIn (tests). Without it, the real launchers (routes.py, through
launch.real()) are used.

The principal's word is first written to the record (the decision entry), and applied from the record: a stop or send back that
was recorded is carried out by the next command whatever the moment of a kill (prepare rolls it forward). Once the run
has ended or been stopped, approve and send back are refused, with the reason, and nothing is recorded as approved.

A run folder starts with graph.json and catalogue.json. The driver adds state.json (the resume point; written as
state.pending.json, anchored in the record, then renamed, so a kill at any instant rolls forward or back),
checkpoints/v<N>/ (one folder per showing: picture, page, shown.json), decisions/ (the principal's answers, moved here once read),
results/<node>/<key>.json (write-once results; key = what changes the work), work/<node>/<key>/attempt-<n>/ (the
driver's attempt.json, stopping.json, ended.json or not-stopped.json; work/, the agent's folder: its brief, staged
inputs, deliverable and result.json; engine/, the launcher's and its wrapper's records, which the agent is never told
of), plans/ (replaced graphs, each with its replan.json), recovered/ (files set aside by recovery, never deleted),
delivery.md (at the end: what did not accept first, then what is delivered) and the record: trace/ (ledger on) or
record.jsonl (off).

A stopped or timed-out agent is confirmed ended through the launcher (reconcile); one that is not is recorded as
not stopped (not-stopped.json in its attempt folder, no ended.json) and nothing starts for it until it has ended or the principal
says retry. An execution the driver began to stop (stopping.json) is treated as stopped whatever its launcher returns
later, and it is closed only when its launcher confirms the end: "unknown" is stopped again, and while it
cannot be confirmed it stays open as not stopped. The principal's stop with no driver running reaches every unfinished
execution, not only those already recorded as not stopped; and a launch, wait or collection that raises is never
taken to mean that nothing started: the launcher reconciles, and anything it cannot show to be gone is stopped and
confirmed like a missed deadline (Run.unsure). A collected result is accepted only once the launcher no longer sees anything of the agent running. A group
that loses a branch under "continue" ends the run "completed with losses", naming each one. A run in which an
inspection on the path taken did not accept ends "ended without acceptance", naming each (graph.unaccepted).

Burr runs the nodes, conditions and loops: one application for the graph and one per branch of a group. A group is one
Burr action with its own small thread pool. No Burr persister, tracker, UI, extra or parallel module; no pickle;
conditions are our functions, chosen by name.
"""
from __future__ import annotations

import fcntl, hashlib, importlib.util, json, os, shutil, sys, threading, time, uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
_spec = importlib.util.spec_from_file_location("ledger", HERE / "ledger.py")  # the hash ledger, beside the engine
ledger = importlib.util.module_from_spec(_spec)  # the engine's hash ledger, imported unchanged
sys.modules["ledger"] = ledger
_spec.loader.exec_module(ledger)

from burr.core import ApplicationBuilder, State, default  # noqa: E402
from burr.core.action import Condition, action  # noqa: E402

import graph as G  # noqa: E402
import home  # noqa: E402
import launch  # noqa: E402
import notice  # noqa: E402
import picture  # noqa: E402

KEYS = ["results", "runs", "groups", "loops", "last", "halt", "outcome", "answered", "sent_back", "ran_out"]
# What changes the work, and so the key a finished result is filed under. Not: estimate, deadline, route, account
# (where it runs), inspected_by or not_inspected_because (who checks it), tools (what the planner expects it to use;
# the agent uses every tool it has, so a list of them does not change the work). Its inputs and round are added by
# run_node.
WORK_FIELDS = ("id", "purpose", "seat", "model", "skills", "reads", "deliverable", "choices")
STOP_WAIT, CONFIRM_WAIT = 30.0, 5.0  # seconds a launcher's stop() may take; seconds to see the agent ended after it
WORDS = {"approve": "approve", "send back": "send_back", "send_back": "send_back", "sendback": "send_back", "stop": "stop"}


STOPPED = "stopped by the principal"  # the start of every ending the principal's stop gives


def principal_stop(outcome: str) -> bool:
    """Whether an ending (or a halt) is the principal's stop. Any "stopped by ..." ending is: this engine writes STOPPED, and an
    older run folder may say it with a name."""
    return str(outcome).startswith("stopped by ")


def sha(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def fresh() -> dict:
    return {"results": {}, "runs": {}, "groups": {}, "loops": {}, "last": "", "halt": "", "outcome": "", "answered": [],
            "sent_back": "", "ran_out": {}}


def of(rid: str) -> str:
    """The node a result id belongs to: `read` for `read[3]`, the third item of a for-each branch."""
    return rid.split("[", 1)[0]


def attempt_folder(task: dict) -> Path:
    """The driver's own folder of one execution: the parent of the agent's folder and of the engine's records."""
    return Path(task["records"]).parent


class Record:
    """Every event of a run. Ledger on: the engine's hash ledger in trace/. Ledger off: plain JSON lines, no chain."""

    def __init__(self, run: Path, on: bool, title: str):
        self.run, self.on, self.title, self.lock = run, on, title, threading.Lock()

    def log(self, kind: str, step: str, lifecycle: str, body: str = "", decision: str = "", **contract) -> None:
        contract.update(thread=threading.current_thread().name, pid=os.getpid(), t=round(time.time(), 3))
        if self.on:  # ledger.log takes the ledger's file lock, so branch threads may call it at once
            ledger.log(self.run / "trace", run_id=self.run.name, title=self.title, kind=kind, step=step,
                       seat="engine", prompt=f"{kind} {step}", lifecycle=lifecycle, body=body,
                       decision_text=decision, contract=contract)
            return
        line = json.dumps({"kind": kind, "step": step, "lifecycle": lifecycle, "body": body, "contract": contract},
                          sort_keys=True, ensure_ascii=False) + "\n"
        with self.lock, (self.run / "record.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(line); fh.flush(); os.fsync(fh.fileno())

    def repair(self) -> str:
        """Finish or set aside a write a kill cut short. Ledger on: the ledger's own journaled recovery. Ledger off:
        a torn last line is moved to record.torn.txt (kept, not deleted). Anything else damaged is refused."""
        try:
            if self.on:
                ledger.recover(self.run / "trace")
                return "" if ledger.verify(self.run / "trace").ok else "the hash ledger does not verify"
            path = self.run / "record.jsonl"
            raw = path.read_bytes() if path.is_file() else b""
            if raw and not raw.endswith(b"\n"):
                cut = raw.rfind(b"\n") + 1
                with (self.run / "record.torn.txt").open("ab") as fh:
                    fh.write(raw[cut:] + b"\n"); fh.flush(); os.fsync(fh.fileno())
                with path.open("r+b") as fh:
                    fh.truncate(cut); fh.flush(); os.fsync(fh.fileno())
            self.events()
            return ""
        except (ledger.TraceError, ValueError) as exc:
            return f"the record cannot be read: {exc}"

    def events(self) -> list[dict]:
        """Both records read the same way: kind, step, lifecycle, body, contract, in the order written."""
        if not self.on:
            path = self.run / "record.jsonl"
            return [json.loads(l) for l in path.read_text().splitlines()] if path.is_file() else []
        rows = ledger._load_ledger_unlocked(ledger.ledger_path(self.run / "trace"))
        return [{"kind": r["entry_type"], "step": r["request_id"].split("-", 2)[2], "lifecycle": r["lifecycle"],
                 "body": (r["responses"] or [{}])[0].get("body", ""),
                 "contract": (r["responses"] or [{}])[0].get("contract", {})} for r in rows]


class Null:
    """The record of a dry run: nothing is written."""
    on = False

    def log(self, *a, **k) -> None:
        pass


class Lane:
    """One branch of a group as it runs in its thread: which group, which item, and how its results are named."""

    def __init__(self, gid: str, nodes: list, item=None, key: str = ""):
        self.gid, self.nodes, self.item, self.key = gid, nodes, item, key
        self.records, self.runs, self.ran_out = {}, {}, {}

    def rid(self, nid: str) -> str:
        return f"{nid}[{self.key}]" if self.item is not None else nid


class Run:
    def __init__(self, run_dir: Path, launchers: dict, dry: bool = False):
        self.dir = Path(run_dir).resolve()
        self.graph = json.loads((self.dir / "graph.json").read_text())
        self.catalogue = json.loads((self.dir / "catalogue.json").read_text())
        self.launchers = launchers  # route -> launcher (launch.py); routes.py supplies the real ones
        self.dry, self.reused, self.would = dry, [], []
        self.shape = G.Shape(self.graph)
        # The record keeps the mode it started with; a re-plan cannot switch it.
        on = (self.dir / "trace").is_dir() or (not (self.dir / "record.jsonl").is_file()
                                               and (self.graph.get("settings") or {}).get("ledger") == "on")
        self.rec = Null() if dry else Record(self.dir, on, str(self.graph.get("objective", ""))[:80])

    # ---- the resume point: our own JSON, anchored in the record; recovery after a kill anywhere -----------------
    def load(self) -> dict | None:
        path = self.dir / "state.json"
        return json.loads(path.read_text()) if path.is_file() else None

    def save(self, nxt: str | None, state: dict) -> None:
        if self.dry:
            return
        state = {k: v for k, v in dict(state).items() if not k.startswith("__")}  # Burr's own keys are not ours
        text = ledger._pretty({"next": nxt, "graph_sha256": sha(self.graph), "state": state})
        ledger._atomic_write(self.dir / "state.pending.json", text)
        self.rec.log("state", "resume", "saved", state_sha256=ledger._sha256_text(text))
        os.replace(self.dir / "state.pending.json", self.dir / "state.json")
        ledger._sync_directory(self.dir)

    def aside(self, path: Path) -> None:
        (self.dir / "recovered").mkdir(exist_ok=True)
        path.rename(self.dir / "recovered" / f"{time.time_ns()}-{path.name}")

    def prepare(self) -> str:
        """Recover from a kill at any point, then check the resume point. Returns a problem, or ""."""
        if problem := self.rec.repair():
            return problem
        events = self.rec.events()
        anchors = [e["contract"]["state_sha256"] for e in events if e["kind"] == "state"]
        pending = self.dir / "state.pending.json"
        if pending.is_file():  # killed inside save(): roll forward if the record holds it, else it never happened
            if anchors and anchors[-1] == ledger._sha256_file(pending):
                os.replace(pending, self.dir / "state.json")
                self.rec.log("run", "recover", "recovered", body="state.json rolled forward to its anchored resume point")
            else:
                self.aside(pending)
        pending = self.dir / "replan.pending.json"
        if pending.is_file():  # killed inside a re-plan: the same rule
            marks = [e["contract"].get("pending_sha256") for e in events if e["kind"] == "replan"
                     and e["lifecycle"] == "replanned"]
            if marks and marks[-1] == ledger._sha256_file(pending):
                self.apply_replan()
                self.rec.log("run", "recover", "recovered", body="the re-plan in the record was completed")
            else:
                self.aside(pending)
        anchors = [e["contract"]["state_sha256"] for e in self.rec.events() if e["kind"] == "state"]
        if not (self.dir / "state.json").is_file():
            return "state.json is missing after a saved resume point" if anchors else ""
        if not anchors or anchors[-1] != ledger._sha256_file(self.dir / "state.json"):
            return "state.json differs from the resume point in the record"
        if self.load()["graph_sha256"] != sha(self.graph):
            return "graph.json changed outside a re-plan"
        self.roll_forward()
        return ""

    # ---- the principal's word, applied from the record: a kill between recording it and saving the state loses nothing -------
    @staticmethod
    def since_replan(events: list) -> int:
        return max([i for i, e in enumerate(events) if e["kind"] == "replan" and e["lifecycle"] == "replanned"],
                   default=-1)

    def recorded_stop(self, events: list) -> dict | None:
        """The principal's stop of the run, recorded after the latest re-plan (a re-plan is refused once the principal has stopped a job)."""
        start = self.since_replan(events)
        return next((e for i, e in enumerate(events) if i > start and e["kind"] == "decision" and e["step"] == "run"
                     and e["lifecycle"] == "stop"), None)

    def roll_forward(self) -> None:
        """A stop or send back that is in the record but not yet in the resume point is carried out now."""
        saved = self.load()
        if saved is None or saved["next"] is None:
            return
        events = self.rec.events()
        if self.recorded_stop(events) is not None:
            self.apply_stop()
            return
        cur = self.current(events)
        if cur and (word := self.answered(cur, events)) in ("stop", "send_back"):
            self.apply_answer(word, cur, events)

    # ---- the checkpoint: each showing is a version, recorded; the principal's answer names the version -----------------------
    def current(self, events: list) -> dict | None:
        start = max([i for i, e in enumerate(events) if e["kind"] == "replan" and e["lifecycle"] == "replanned"],
                    default=-1)
        shows = [(i, e["contract"]) for i, e in enumerate(events) if i > start and e["kind"] == "checkpoint"
                 and e["lifecycle"] == "waiting" and e["contract"].get("graph_sha256") == sha(self.graph)]
        return {**shows[-1][1], "at": shows[-1][0]} if shows else None

    def show(self, report: dict, events: list) -> None:
        n = 1 + sum(e["kind"] == "checkpoint" and e["lifecycle"] == "waiting" for e in events)
        version, folder = f"v{n}", self.dir / "checkpoints" / f"v{n}"
        if folder.exists():  # made by a process killed before it recorded the showing
            self.aside(folder)
        if (self.dir / "decision.json").is_file():  # an answer older than this showing can never count for it
            self.refuse(self.dir / "decision.json", f"it arrived before {version} was shown", version)
        will = self.dry_run()
        replans = [e["contract"] for e in events if e["kind"] == "replan" and e["lifecycle"] == "replanned"]
        if replans:
            will["dropped"] = replans[-1].get("dropped", [])
        page = picture.checkpoint_page(self.graph, self.catalogue, report, folder, version=version,
                                       replan=will if replans else None, run=home.job_ref(self.dir))
        ledger._atomic_write(folder / "shown.json", ledger._pretty(
            {"version": version, "run": self.dir.name, "graph_sha256": sha(self.graph),
             "page_sha256": ledger._sha256_file(page), "report": report, "will": will}))
        self.rec.log("checkpoint", "decomposition", "waiting", version=version, graph_sha256=sha(self.graph),
                     page=str(page.relative_to(self.dir)), shown_sha256=ledger._sha256_file(folder / "shown.json"),
                     will_reuse=will["keep"], will_run=will["run"], then_maybe=will["then_maybe"])
        unmet = [str(u) for u in self.graph.get("unmet") or []]
        notice.tell(self.dir, f"checkpoint-{version}", "checkpoint",
                    f"plan {version} is waiting for your answer: {len(self.graph.get('nodes') or [])} pieces; unmet: "
                    f"{'; '.join(unmet) or 'none'}. Page: {page}.")

    def answered(self, cur: dict, events: list) -> str:
        """The principal's recorded word on the showing `cur` (approve, send_back or stop), or "" while it is still waiting."""
        return next((e["lifecycle"] for i, e in enumerate(events) if i > cur["at"] and e["kind"] == "decision"
                     and e["lifecycle"] in ("approve", "send_back", "stop")
                     and e["contract"].get("shown_sha256") == cur["shown_sha256"]), "")

    def file_decision(self, path: Path, label: str) -> None:
        """Move an answer file into decisions/, numbered (moved, never deleted)."""
        (self.dir / "decisions").mkdir(exist_ok=True)
        path.rename(self.dir / "decisions" / f"{len(list((self.dir / 'decisions').glob('*.json'))) + 1:02d}-{label}.json")

    def refuse(self, path: Path, why: str, version: str = "") -> str:
        """An answer that does not name the version waiting: recorded as refused and moved aside, so it never counts."""
        if self.load() is not None:
            self.rec.log("decision", "decomposition", "refused", body=path.read_bytes().decode(errors="replace"),
                         version=version, reason=why)
        self.file_decision(path, "refused")
        return f"refused: {why}. The answer was set aside and will not count later"

    def approval(self, report: dict) -> str:
        events = self.rec.events()
        if (cur := self.current(events)) is None:
            self.show(report, events)
            events = self.rec.events()
            cur = self.current(events)
        folder = self.dir / "checkpoints" / cur["version"]
        if ledger._sha256_file(folder / "shown.json") != cur["shown_sha256"]:
            return "refused: what was shown changed after it was recorded"
        if json.loads((folder / "shown.json").read_text())["page_sha256"] != ledger._sha256_file(folder / "checkpoint.html"):
            return "refused: the checkpoint page changed after it was made"
        word = self.answered(cur, events)  # the approval is the record's decision entry, nothing else
        out = ""
        if (self.dir / "decision.json").is_file():
            out = self.decide(self.dir / "decision.json", cur, events, word)
            if not out.startswith("refused"):
                return out
        if word == "approve":
            return "approved"
        if word in ("stop", "send_back"):  # recorded, so applied from the record (also after a kill before the save)
            return self.apply_answer(word, cur, self.rec.events())
        return out or f"waiting at checkpoint {cur['version']}"

    def apply_answer(self, word: str, cur: dict, events: list) -> str:
        """Carry out the principal's recorded stop or send back on the showing `cur`; idempotent, so it can be repeated."""
        e = next(e for i, e in enumerate(events) if i > cur["at"] and e["kind"] == "decision" and e["lifecycle"] == word
                 and e["contract"].get("shown_sha256") == cur["shown_sha256"])
        saved = self.load()
        if word == "send_back":  # the planner answers with a new graph through replan
            if not saved["state"]["sent_back"]:
                self.save(saved["next"], {**saved["state"], "sent_back": e["contract"].get("comments") or "(no comments)"})
            return "sent back with comments; waiting for a new graph"
        if saved["next"] is not None:
            self.save(None, {**saved["state"], "outcome": STOPPED + " at the checkpoint"})
        return STOPPED + " at the checkpoint"

    def decide(self, path: Path, cur: dict, events: list, word_before: str) -> str:
        raw = path.read_bytes()
        try:
            d = json.loads(raw)
        except ValueError:
            d = {}
        word, version, named = WORDS.get(str(d.get("decision", "")).strip().lower()), d.get("version"), d.get("sha256")
        comments = str(d.get("comments", ""))
        # An answer carried by the room doorway names its evidence (the principal's own message); a typed one has none
        came = {"via": "room", "evidence": d["evidence"]} if isinstance(d.get("evidence"), dict) else {}
        digest = hashlib.sha256(raw).hexdigest()
        if not any(i > cur["at"] and e["kind"] == "decision" and e["contract"].get("answer_sha256") == digest
                   for i, e in enumerate(events)):  # a kill after recording it must not record it twice
            names = (version or named) and version in (None, cur["version"]) and named in (None, cur["shown_sha256"])
            if word_before:
                return self.refuse(path, f"{cur['version']} was already answered ({word_before.replace('_', ' ')}); "
                                         "nothing is waiting for an answer", cur["version"])
            if word is None or not names:
                return self.refuse(path, f"the answer names {version or (named or '')[:12] or 'no version'}, but the "
                                         f"version waiting is {cur['version']}; answer with that version and approve, "
                                         "send back or stop", cur["version"])
            self.rec.log("decision", "decomposition", word, body=f"Decision: {word}\n{comments}".strip(),
                         decision=f"Decision: {word}\n", version=cur["version"], shown_sha256=cur["shown_sha256"],
                         answer_sha256=digest, comments=comments, **came)
        self.file_decision(path, f"{cur['version']}-{word}")
        if word == "approve":
            return "approved"
        return self.apply_answer(word, cur, self.rec.events())

    def answer(self, version: str, word: str, comments: str = "", evidence: dict | None = None) -> str:
        """The principal's answer through any doorway: the version label and a word. The hash stays underneath. It is taken only
        for the version recorded as shown and still waiting; any other answer is refused and moved aside at once.
        Once the run has ended or been stopped, approve and send back are refused with the reason (a stop of the principal's that
        is written down and not yet applied is applied first, as go would), and nothing is recorded as approved."""
        if problem := self.prepare():
            return f"refused: {problem}"
        said_stop = ""
        if self.load() is not None and self.stop_requested():
            said_stop = self.apply_stop()
        saved = self.load()
        kind = WORDS.get(str(word).strip().lower())
        if saved is not None and saved["next"] is None:
            outcome = saved["state"]["outcome"]
            if kind == "stop":
                return said_stop or self.apply_stop()
            text = json.dumps({"version": version, "decision": word, "comments": comments,
                               **({"evidence": evidence} if evidence else {})})
            ledger._atomic_write(self.dir / "decision.refused.json", text)
            why = (f"you stopped this run ({outcome}), so there is nothing left to approve or send back"
                   if principal_stop(outcome) else
                   f"the run has ended ({outcome}); approve and send back apply only to a version that is still "
                   "waiting")
            return self.refuse(self.dir / "decision.refused.json", why + "; nothing was recorded as approved",
                               version) + (f" (your stop was applied first: {said_stop})" if said_stop else "")
        events = self.rec.events() if saved is not None else []
        cur = self.current(events) if events else None
        why = ("nothing is waiting for an answer yet: no checkpoint has been shown (run go first)" if not events else
               "no version is waiting: the plan changed and its new version has not been shown yet (run go to see it)"
               if cur is None else f"{cur['version']} was already answered ({self.answered(cur, events).replace('_', ' ')}); "
               "nothing is waiting for an answer" if self.answered(cur, events) else
               f"the answer names {version}, but the version waiting is {cur['version']}"
               if version != cur["version"] else "")
        text = json.dumps({"version": version, "decision": word, "comments": comments,
                           **({"evidence": evidence} if evidence else {})})
        if why:
            ledger._atomic_write(self.dir / "decision.refused.json", text)
            return self.refuse(self.dir / "decision.refused.json", why, cur["version"] if cur else "")
        ledger._atomic_write(self.dir / "decision.json", text)
        out = self.approval(self.with_materials(G.check(self.graph, self.catalogue)))
        return f"approved {version}; the work starts at the next go" if out == "approved" else out

    # ---- the principal's stop, during the run or at any time -------------------------------------------------------------
    def answer_if_waiting(self, version: str, word: str, comments: str = "", evidence: dict | None = None) -> str:
        """`answer RUN vN stop` while a version waits is the principal's answer to that version (answer()); "" when
        nothing waits for an answer (approved, running, sent back, re-planned, ended), and the caller then treats it
        as `driver.py stop RUN`. Before any checkpoint has been shown it is refused as before."""
        if problem := self.prepare():
            return f"refused: {problem}"
        saved = self.load()
        if saved is None:
            return self.answer(version, word, comments, evidence)
        if saved["next"] is None:
            return ""
        events = self.rec.events()
        cur = self.current(events)
        if cur is not None and not self.answered(cur, events) and not saved["state"]["sent_back"]:
            return self.answer(version, word, comments, evidence)
        return ""

    def stop_requested(self) -> bool:
        return (self.dir / "stop-request.json").is_file()

    def apply_stop(self, outcome: str = STOPPED + " during the run") -> str:
        """The principal's stop: recorded first (the record is where it lives from then on), then the request file is filed,
        then any agent that earlier would not stop is stopped again, then the resume point. A stop recorded but
        not yet saved is finished by roll_forward. After the end it changes nothing; a stop given for a plan that
        a re-plan has since replaced is refused."""
        saved = self.load() or {"next": None, "state": fresh()}
        req = self.dir / "stop-request.json"
        asked = (json.loads(req.read_text()) if req.is_file() else {}) or {}
        comments, rid = str(asked.get("comments", "")), asked.get("id")
        events = self.rec.events() if self.load() is not None else []
        recorded = self.recorded_stop(events)
        said = ""
        if self.load() is not None and saved["next"] is None:  # the run had ended: a stop now changes nothing
            said = f"the run had already ended ({saved['state']['outcome']}); the stop changes nothing"
        elif recorded is None and asked.get("graph_sha256") not in (None, sha(self.graph)):
            said = "it was given for a plan that a re-plan has since replaced, so it is not applied to this one"
        if said and saved["next"] is None and self.load() is not None:
            # The run had ended, but an agent that earlier would not stop (or any execution still open) is stopped
            # again: the principal's stop reaches it.
            again = self.stop_again(self.open_attempts(), "the principal's stop after the end")
            stuck = self.still_words(again)
            if again:
                said = said.replace("the stop changes nothing", "the stop changes nothing in the run") + (
                    f", but {stuck}, though stopped again" if stuck else
                    ", but the agent that earlier would not stop was stopped again and has ended")
        if said:
            if req.is_file():
                self.rec.log("decision", "run", "refused", body=f"Decision: stop\n{comments}\n{said}".strip(),
                             request=rid, reason=said)
                self.file_decision(req, "stop-after-end" if saved["next"] is None else "stop-stale")
            return said
        if recorded is None:
            self.rec.log("decision", "run", "stop", body=f"Decision: stop\n{comments}".strip(), decision="Decision: stop\n",
                         comments=comments, request=rid)
        if req.is_file():
            self.file_decision(req, "stop")
        # Every execution begun and not ended, whether or not a driver ever marked it: after the driver's
        # death an ordinary unfinished attempt carries no not-stopped.json, and the principal's stop must reach it all the same.
        stuck = self.still_words(self.stop_again(self.open_attempts(), "the principal's stop"))
        outcome = outcome.split("; the agent for ")[0] + (f"; {stuck}" if stuck else "")
        self.save(None, {**saved["state"], "halt": "", "outcome": outcome})
        self.rec.log("run", "end", "stopped", body=outcome, request=rid)
        return outcome

    @staticmethod
    def still_words(again: dict) -> str:
        """The agents stop_again could not see end, each with what its launcher says is still running."""
        return "; ".join(f"the agent for {node} could not be stopped and may still be running" + (f" ({words})" if words else "")
                         for node, found, words in sorted(again.values()) if found != "ended")

    def settle_stop(self, rid: str) -> str:
        """What became of the principal's stop request `rid`: applied or refused now, or what the record says was done with it."""
        self.told = self.watch_stopped()
        if self.stop_requested():
            return self.with_told(self.apply_stop())
        return self.with_told(self.fate(rid) or (self.load() or {"state": fresh()})["state"]["outcome"] or "stop requested")

    def watch_stopped(self) -> list:
        """Every execution the driver stopped is looked at again, through its launcher's reconcile (which, for
        Hermes, interrupts a late admission of its prompt there and then). One seen running again is stopped again,
        and that is recorded with what its launcher still sees. What the launcher found and acted on after
        the stop (late_news: a prompt Hermes admitted only after the stop was confirmed, found and bound now) is
        recorded once and returned in words, so that the command the principal ran tells them."""
        told = []
        events = self.rec.events() if self.load() is not None else []
        for p in sorted((self.dir / "work").glob("*/*/attempt-*")) if (self.dir / "work").is_dir() else []:
            if not ((p / "stopping.json").is_file() and (p / "ended.json").is_file() and (p / "attempt.json").is_file()):
                continue
            task = json.loads((p / "attempt.json").read_text())["task"]
            launcher = self.launchers.get(task["route"])
            if launcher is None or not getattr(launcher, "watches_after_stop", False):
                continue
            got = self.guarded(launcher.reconcile, task)
            if isinstance(got, tuple) and got[0] == "running":
                self.guarded(launcher.stop, task)
                state = self.confirm(launcher, task, CONFIRM_WAIT)
                self.rec.log("late_activity", task["node"], state, execution=task["execution"],
                             attempt=str(p.relative_to(self.dir)), still_running=self.left(launcher, task),
                             body="seen running again after its stop (a late admission of its prompt, or a process it "
                                  "left); stopped again")
            news = self.guarded(getattr(launcher, "late_news", lambda t: []), task)
            known = {e["contract"].get("late_t") for e in events if e["kind"] == "late_news"
                     and e["contract"].get("execution") == task["execution"]}
            for x in news if isinstance(news, list) else []:
                if x.get("t") in known:
                    continue
                words = f"after your stop of {task['node']}: {x['words']}"
                self.rec.log("late_news", task["node"], "told", body=words, execution=task["execution"],
                             late_t=x.get("t"), attempt=str(p.relative_to(self.dir)))
                told.append(words)
        return told

    def fate(self, rid: str) -> str:
        """What the record says became of stop request `rid` ("" while nothing has been done with it)."""
        for e in reversed(self.rec.events() if self.load() is not None else []):
            if e["contract"].get("request") == rid and (e["kind"] == "run" or e["lifecycle"] == "refused"):
                return e["body"] if e["kind"] == "run" else e["contract"].get("reason", "")
        return ""

    def open_attempts(self, nid: str = "", stuck_only: bool = False) -> list:
        """Executions begun and not ended (with stuck_only, those recorded as not stopped). The principal's stop uses
        them all."""
        pattern = f"{nid}/*/attempt-*" if nid else "*/*/attempt-*"
        return sorted(p for p in (self.dir / "work").glob(pattern) if (p / "attempt.json").is_file()
                      and not (p / "ended.json").is_file() and (not stuck_only or (p / "not-stopped.json").is_file()))

    def stop_again(self, attempts: list, why: str) -> dict:
        """Stop these executions again through their launchers, at once, and confirm each: {execution: (node,
        found, what is still running)}. One that is seen to end is closed (ended.json); one that is not stays open
        and is said so, with what its launcher says is still running. stopping.json is written before the
        stop (a driver that dies during it leaves the mark), and one that is not seen to end is recorded as not
        stopped (not-stopped.json), so that the next command looks again before anything starts for it."""
        found = {}

        def unconfirmed(p: Path, task: dict, state: str, left: str) -> None:
            if not (p / "not-stopped.json").is_file():
                ledger._atomic_write(p / "not-stopped.json", ledger._pretty({
                    "status": "not_stopped", "stopped_for": "stopped", "stop_confirmed": state, "still_running": left,
                    "error": f"{why}: the agent could not be confirmed ended; its launcher reports it {state}"
                             + (f" ({left})" if left else "")}))

        def one(p: Path) -> None:
            task = json.loads((p / "attempt.json").read_text())["task"]
            launcher = self.launchers.get(task["route"])
            if not (p / "stopping.json").is_file():
                ledger._atomic_write(p / "stopping.json", json.dumps({"why": "stopped", "t": time.time(), "by": why}))
            if launcher is None:
                found[task["execution"]] = (task["node"], "in an unknown state (no launcher)", "")
                unconfirmed(p, task, "in an unknown state (no launcher)", "")
                return
            stopper = threading.Thread(target=lambda: self.guarded(launcher.stop, task), daemon=True)
            stopper.start()
            stopper.join(STOP_WAIT)
            state = self.confirm(launcher, task, CONFIRM_WAIT)
            found[task["execution"]] = (task["node"], state, self.left(launcher, task) if state != "ended" else "")
            self.rec.log("stop_again", task["node"], state, body=why, execution=task["execution"],
                         attempt=str(p.relative_to(self.dir)))
            if state == "ended":
                was = json.loads((p / "not-stopped.json").read_text()) if (p / "not-stopped.json").is_file() else {}
                status = was.get("stopped_for", "stopped")
                ledger._atomic_write(p / "ended.json", json.dumps({"status": "failed" if status == "launch_error" else status,
                                                                   "ended_later": True, "stopped_again": why}))
            else:
                unconfirmed(p, task, state, found[task["execution"]][2])

        threads = [threading.Thread(target=one, args=(p,), daemon=True) for p in attempts]
        for t in threads:
            t.start()
        for t in threads:
            t.join(STOP_WAIT + CONFIRM_WAIT + 10)
        return found

    # ---- go: check, checkpoint, then run ----------------------------------------------------------------------
    def with_materials(self, report: dict) -> dict:
        missing = sorted({r for n in self.graph["nodes"] for r in n.get("reads", [])
                          if r not in self.shape.nodes and r not in self.shape.groups and not self.material(r).is_file()})
        return {**report, "notes": report["notes"] + [f"Material not found: {m} (a piece that reads it will fail)"
                                                       for m in missing]}

    def material(self, name: str) -> Path:
        return Path(name) if Path(name).is_absolute() else self.dir / name

    def go(self) -> str:
        """One go. A stop request still in the run folder when it ends (given while this go held the lock) is settled
        here, applied to this run or refused, so it never waits to stop a later plan. Anything found after
        an earlier stop of the principal's (late_news) is said too, after the outcome."""
        self.told = []
        out = self.go_once()
        if self.stop_requested() and not out.startswith("refused"):
            ended = (self.load() or {"next": ""})["next"] is None
            said = self.apply_stop()
            out = out if ended else said
        return self.with_told(out)

    def with_told(self, out: str) -> str:
        told = getattr(self, "told", [])
        return out + "".join(f". Also, {w}" for w in told) if told else out

    def go_once(self) -> str:
        report = G.check(self.graph, self.catalogue)
        if not report["ok"]:
            self.rec.log("run", "check", "refused", body="\n".join(report["refusals"]))
            return "refused: " + "; ".join(report["refusals"])
        if problem := self.prepare():
            if not problem.startswith("the record cannot be read"):  # never write into a record that cannot be read
                self.rec.log("run", "resume", "refused", body=problem)
            return f"refused: {problem}"
        missing = sorted({n["route"] for n in self.graph["nodes"] if self.launchers.get(n["route"]) is None})
        if missing:
            return f"refused: no launcher for {', '.join(missing)}"
        self.told = self.watch_stopped()
        if self.load() is None:
            self.rec.log("run", "start", "started", graph_sha256=sha(self.graph), planner=self.graph.get("planner"),
                         plan_review=self.graph.get("plan_review"))
            self.save(self.graph["start"], fresh())
        saved = self.load()
        if saved["next"] is None:
            return saved["state"]["outcome"]
        if self.stop_requested():
            said = self.apply_stop()
            if self.load()["next"] is None:
                return said
            saved = self.load()  # a stop for a plan a re-plan replaced: refused, and the go goes on
        if saved["state"]["sent_back"]:
            return "sent back with comments; waiting for a new graph"
        answer = self.approval(self.with_materials(report))
        return answer if answer != "approved" else self.drive(self.load())

    def drive(self, saved: dict) -> str:
        self.rec.log("run", "go", "running", next=saved["next"])
        app = self.compile(sorted(self.shape.places), self.shape.main, {**saved["state"], "halt": ""}, saved["next"])
        how, state, at = self.walk(app)
        if how == "stop":
            return self.apply_stop()
        if how == "halt":  # the halted place is tried again on the next go; what finished in it is reused
            if principal_stop(state["halt"]):
                return self.apply_stop(state["halt"])
            self.save(at, state.get_all())
            self.rec.log("run", at, "halted", body=state["halt"])
            return state["halt"]
        return self.finish(state, nothing=state["groups"][at]["said"] if how == "nothing" else "")

    def walk(self, app) -> tuple:
        """Step the graph until it halts or ends: (how, state, place). The same loop for a go and for the dry run
        that writes the page, so the two cannot disagree. how: end, halt, nothing (an empty list ends the run) or
        stop (the principal's stop, seen between steps)."""
        while (nxt := app.get_next_action()) is not None:
            if not self.dry:
                self.save(nxt.name, app.state.get_all())
                if self.stop_requested():
                    return "stop", app.state, nxt.name
            ran, _, state = app.step()
            if state["halt"]:
                return "halt", state, ran.name
            if (state["groups"].get(ran.name) or {}).get("none") == "deliver":
                return "nothing", state, ran.name
        return "end", app.state, None

    def finish(self, state, nothing: str = "") -> str:
        notes, targets = [], []
        for l in self.graph.get("loops") or []:
            if n := state["ran_out"].get(l["id"]):
                edge = next(e for e in self.shape.edges if (e["from"], e["to"]) == (l["from"], l["to"]))
                notes.append(f"{l['id']} reached its limit of {l['max_rounds']} rounds ({G.edge_words(edge)})"
                             + (f", and {l['from']} asked for another round {n} times after that, refused each time"
                                if n > 1 else "") + f": {G.loop_limit(self.graph, l)}")
                targets += [l["to"]] if l["to"] not in targets else []
        notes += [f"{t} ran {sum(n for r, n in state['runs'].items() if of(r) == t)} times in all"  # every item's too
                  for t in targets]
        losses = [f"lost in {gid}: {', '.join(x['lost'])}" for gid, x in state["groups"].items() if x.get("lost")]
        ok = lambda d: [r for r, x in state["results"].items() if of(r) == d and x.get("status") == "ok"]
        delivered = {d: [state["results"][r]["output"] for r in ok(d)] for d in self.graph.get("delivers") or [] if ok(d)}
        missing = [d for d in self.graph.get("delivers") or [] if d not in delivered]
        # every inspection on the path taken that did not accept is named, wherever it sits in the graph
        not_ok, dissent = G.unaccepted(self.graph, state)
        notes += [f"the review panel {d['panel']} accepted by its rule, but {G.unaccepted_words(self.graph, [d])}"
                  for d in dissent]
        notes += [f"{r}: {x['late']}" for r, x in sorted(state["results"].items()) if x.get("late")]
        notes += [f"{r}: {x['launch_note']}" for r, x in sorted(state["results"].items()) if x.get("launch_note")]
        # An account that is the home's configured association, not an observed login, is said
        notes += [f"{r}: {x['account_note']}" for r, x in sorted(state["results"].items()) if x.get("account_note")]
        apart = G.said_apart(self.graph, state)  # kept, reported after the ending, never the ending
        refused = bool(not_ok)
        tail = losses + notes + ([f"not produced on the path taken: {', '.join(missing)}"] if missing else [])
        if nothing:  # the plan's own path for an empty list; an earlier non-acceptance is still said, first
            outcome = (f"ended without acceptance: {G.unaccepted_words(self.graph, not_ok)}; then {nothing}" if not_ok
                       else f"ended: {nothing}")
        elif not delivered:  # a run that delivers nothing never ends as completed; a non-acceptance is said first
            outcome = "; ".join(([f"ended without acceptance and without delivering anything: "
                                  f"{G.unaccepted_words(self.graph, not_ok)}; no edge applied after {state['last'] or 'the start'}"]
                                 if not_ok else
                                 [f"ended without delivering anything: no edge applied after {state['last'] or 'the start'}"])
                                + tail)
        elif refused:  # an inspection did not accept: never plain completed
            outcome = "; ".join([f"ended without acceptance: {G.unaccepted_words(self.graph, not_ok)}; you receive "
                                 "the work as it stands"] + tail)
        else:  # a run that lost a branch, lane or item never ends as plain completed
            outcome = "; ".join(["completed with losses: " + "; ".join(losses) if losses else "completed"] + notes
                                + ([f"not produced on the path taken: {', '.join(missing)}"] if missing else []))
        if apart:
            outcome += f"; said by a piece that is not an inspection (nothing acted on it): {G.said_apart_words(apart)}"
        self.save(None, {**state.get_all(), "outcome": outcome})
        self.delivery_report(outcome, not_ok, dissent, delivered, tail, apart)
        self.rec.log("run", "end", "completed" if delivered and not nothing and not refused else "ended",
                     body=json.dumps({"outcome": outcome, "delivered": delivered,
                                      **({"accepted": False, "not_accepted": not_ok} if not_ok else {}),
                                      **({"dissent": dissent} if dissent else {}),
                                      **({"said_by_pieces_that_are_not_inspections": apart} if apart else {})}))
        return outcome

    def delivery_report(self, outcome: str, not_ok: list, dissent: list, delivered: dict, tail: list,
                        apart: list = ()) -> None:
        """delivery.md in the run folder: what did not accept comes first, then what is delivered, then the rest."""
        lines = [f"# Delivery: {self.graph.get('objective', self.dir.name)}", "", outcome, ""]
        if not_ok:
            lines += ["## Not accepted", ""] + [f"- {G.unaccepted_words(self.graph, [x])}" for x in not_ok] + [""]
        lines += ["## Delivered", ""] + ([f"- {d}: {', '.join(paths)}" for d, paths in delivered.items()] or ["- nothing"])
        if dissent:
            lines += ["", "## Dissent in a panel that accepted", ""] + [f"- {G.unaccepted_words(self.graph, [x])}"
                                                                         for x in dissent]
        if apart:  # after the ending and the deliveries; not an inspection's verdict, so it decided nothing
            lines += ["", "## Said by a piece that is not an inspection", "",
                      "These pieces wrote a verdict although the plan does not make them inspections. Nothing in the "
                      "plan acted on it; read their reports for what they found.", ""] + [
                f"- {G.said_apart_words([x])}" for x in apart]
        if tail:
            lines += ["", "## Also", ""] + [f"- {t}" for t in tail]
        ledger._atomic_write(self.dir / "delivery.md", "\n".join(lines) + "\n")

    # ---- the compiler: one Burr action per place; the same compiler builds each branch's own application ---------
    def compile(self, places: list, edges: list, state: dict, entry: str, lane: Lane | None = None):
        def place_fn(state: State, p: str) -> State:  # Burr refuses bound methods: wrap them in plain functions
            return self.group_action(state, p) if p in self.shape.groups and lane is None else self.node_action(state, p, lane)

        actions = {p: action(reads=KEYS, writes=KEYS)(place_fn).bind(p=p) for p in places}
        loops = {(l["from"], l["to"]): l for l in self.graph.get("loops") or []}
        transitions = []
        for gid, target in (self.shape.if_none.items() if lane is None else []):  # an empty list's own path, first
            transitions.append((gid, target, Condition(["groups"], lambda s, gid=gid: (s["groups"].get(gid) or {})
                                                       .get("none") == "go", name="none_found")))
        for e in edges:
            cond = default
            if e.get("when"):  # a named condition; on a loop's back edge, only while this loop's rounds allow
                cond = Condition(["results", "runs", "groups", "loops"],
                                 lambda s, e=e, l=loops.get((e["from"], e["to"])):
                                 G.holds(e, s, e["from"]) and (l is None or s["loops"].get(l["id"], 0) < l["max_rounds"]),
                                 name=e["when"] + (f"={e['is']}" if "is" in e else ""))
            transitions.append((e["from"], e["to"], cond))
        return (ApplicationBuilder().with_actions(**actions).with_transitions(*transitions)
                .with_state(**state).with_entrypoint(entry).build())

    def leaving(self, p: str, state: dict, lane: Lane | None) -> dict:
        """Counted when a place ends: a loop whose back edge would be taken now, but whose rounds are used up."""
        ran_out = dict(state["ran_out"])
        loops = {(l["from"], l["to"]): l for l in self.graph.get("loops") or []}
        for e in (self.shape.inner if lane else self.shape.main):
            if e["from"] != p:
                continue
            l = loops.get((e["from"], e["to"]))
            if e.get("when") is None or G.holds(e, state, p):
                if l is not None and e.get("when") and state["loops"].get(l["id"], 0) >= l["max_rounds"]:
                    ran_out[l["id"]] = ran_out.get(l["id"], 0) + 1
                    continue  # used up: the next edge is tried, as the transitions do
                break
        return ran_out

    def entering(self, state, p: str) -> dict:
        return G.loop_rounds(self.graph, state["loops"], state["last"], p)

    def node_action(self, state, nid: str, lane: Lane | None = None):
        rnd = state["runs"].get(nid, 0) + 1
        rec = self.run_node(self.shape.nodes[nid], state, rnd, lane)
        halt = self.halt_for({nid: rec}, state, replans=lane is None)
        if lane is not None:
            lane.records[lane.rid(nid)] = rec
            if not halt:
                lane.runs[lane.rid(nid)] = rnd
        if halt:
            return state.update(results={**state["results"], nid: rec}, halt=halt)
        after = {"results": {**state["results"], nid: rec}, "groups": state["groups"], "loops": self.entering(state, nid)}
        return state.update(**after, runs={**state["runs"], nid: rnd}, last=nid, halt="",
                            ran_out=self.leaving(nid, {**after, "ran_out": state["ran_out"]}, lane))

    def group_action(self, state, gid: str):
        """Run the branches at once in our own thread pool, join, and let halt_for decide."""
        x, rnd = self.shape.groups[gid], state["runs"].get(gid, 0) + 1
        names = {}
        if "for_each" in x:  # one branch per item the `from` node listed at run time, inside the approved graph
            fe = x["for_each"]
            src = state["results"].get(fe["from"]) or {}
            items = src.get("items") if src.get("status") == "ok" else None
            kind, words = G.items_outcome(self.graph, gid, items)
            if kind == "halt":
                self.rec.log("node_end", gid, "halted", body=words)
                return state.update(halt=words)
            if kind != "run":  # an empty list, and the plan says what to do: go on to if_none, or end (deliver)
                self.rec.log("node_end", gid, "none_found", body=words, then=kind)
                groups = {**state["groups"], gid: {"lanes": {}, "results": [], "accept_rule": None, "none": kind,
                                                   "said": words}}
                return state.update(groups=groups, halt="", last=gid, runs={**state["runs"], gid: rnd},
                                    loops=self.entering(state, gid))
            lanes = [Lane(gid, self.shape.lanes[gid][0], item, str(i)) for i, item in enumerate(items)]
            names = {l.key: G.item_words(fe, l.item) for l in lanes}  # named by the item itself, never its index
            workers = fe.get("at_once", len(lanes))
        else:
            lanes = [Lane(gid, l) for l in self.shape.lanes[gid]]
            workers = len(lanes)
        self.rec.log("node_start", gid, "started", branches=[l.nodes[0] for l in lanes], items=len(lanes), round=rnd)
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix=f"branch-{gid}") as pool:
            futures = {(l.key or l.nodes[0]): (l, pool.submit(self.run_lane, l, state)) for l in lanes}
        statuses, records, runs, ran_out = {}, {}, {}, dict(state["ran_out"])
        for key, (l, f) in futures.items():
            try:
                statuses[key] = f.result()
            except Exception as exc:  # noqa: BLE001 - run_node catches its own failures; this is the last guard
                statuses[key] = "failed"
                l.records[l.rid(l.nodes[0])] = {"node": l.nodes[0], "status": "failed", "error": repr(exc)}
            records.update(l.records)
            runs.update(l.runs)
            for k, n in l.ran_out.items():
                ran_out[k] = ran_out.get(k, 0) + n
        self.rec.log("join", gid, "joined", body=json.dumps(statuses, sort_keys=True), statuses=statuses)
        lost = [f"{names.get(k, k)} {st}" for k, st in statuses.items() if st != "ok"]
        halt = self.halt_for(records, state, group=(gid, statuses, lost))
        policy = self.graph["settings"]["failure_policy"][gid]
        self.rec.log("node_end", gid, "halted" if halt else "completed", policy=policy, failed=lost)
        groups = {**state["groups"], gid: {"lanes": statuses, "results": sorted(records), "accept_rule": x.get("accept_rule"),
                                          "items": names, "lost": lost}}
        if halt:
            return state.update(results={**state["results"], **records}, groups=groups, halt=halt)
        after = {"results": {**state["results"], **records}, "groups": groups, "loops": self.entering(state, gid)}
        return state.update(**after, halt="", last=gid, runs={**state["runs"], gid: rnd, **runs},
                            ran_out=self.leaving(gid, {**after, "ran_out": ran_out}, None))

    def run_lane(self, lane: Lane, state) -> str:
        """One branch, in its own thread: a short sequence of nodes with its own conditions, as a Burr application."""
        local = {**{k: state[k] for k in KEYS}, "loops": {}, "last": "", "halt": "", "ran_out": {},
                 "results": {**state["results"], **{n: state["results"][lane.rid(n)] for n in lane.nodes
                                                    if lane.rid(n) in state["results"]}},
                 "runs": {n: state["runs"].get(lane.rid(n), 0) for n in lane.nodes}}
        edges = [e for e in self.shape.inner if e["from"] in lane.nodes]
        app = self.compile(lane.nodes, edges, local, lane.nodes[0], lane)
        while app.get_next_action() is not None:
            _, _, st = app.step()
            if st["halt"]:
                return next(r["status"] for r in lane.records.values() if r["status"] != "ok")
        lane.ran_out = dict(app.state["ran_out"])
        return "ok"

    def halt_for(self, recs: dict, state, replans: bool = True, group: tuple | None = None) -> str:
        """The one rule for when a place halts, for a node and for a group (group = (id, lane statuses, the lost
        lanes named)). In order: the principal's stop; an agent lost or not stopped; a failure (a group: every branch lost, or
        its branch_loss rule halts); a re-plan asked for."""
        has = lambda *xs: [i for i, r in recs.items() if r["status"] in xs]
        if self.dry and has("would_run"):
            return "would run"
        stuck = has("not_stopped")
        why = lambda i: f" ({recs[i]['still_running']})" if recs[i].get("still_running") else ""
        could_not = lambda ids: "; ".join(f"the agent for {i} could not be stopped and may still be running{why(i)}"
                                          for i in ids)
        if has("stopped") or any(recs[i].get("stopped_for") == "stopped" for i in stuck):
            return STOPPED + " during the run" + (f"; {could_not(stuck)}" if stuck else "")
        if lost := has("unknown"):
            return (f"unknown: the agent for {', '.join(lost)} was running when the driver stopped and cannot be "
                    f"reached; it is not started again unless you say so ({home.COMMAND} retry {home.job_ref(self.dir)} {of(lost[0])})")
        if stuck:
            after = {"timed_out": "after its deadline", "failed": "after it reported a result while still running",
                     "launch_error": "after its launch, wait or collection failed (the program may have admitted it)"}
            return (f"halted: the agent for {', '.join(stuck)} could not be stopped "
                    f"{after.get(recs[stuck[0]].get('stopped_for'), '')}".rstrip()
                    + f" and may still be running{why(stuck[0])}. Nothing runs for it again until it has ended (then "
                    f"run go again), or until you say so ({home.COMMAND} retry {home.job_ref(self.dir)} {of(stuck[0])})")
        failed = [f"{i} {r['status']} ({r.get('error', '')})" for i, r in recs.items() if r["status"] != "ok"]
        if failed and group is None:
            return "failed: " + "; ".join(failed)
        if failed:
            gid, lanes, names = group
            if len(names) == len(lanes):  # a group that lost every branch never goes on
                return f"failed: every branch of {gid} failed ({', '.join(names)})"
            halts, words = G.branch_loss(self.graph, gid, ", ".join(names))
            if halts:
                return words
        asks = [f"{i}: {r['replan_request']}" for i, r in recs.items()
                if replans and r["status"] == "ok" and r.get("replan_request") and r["key"] not in state["answered"]]
        return "re-plan requested by " + "; ".join(asks) if asks else ""

    # ---- one node: its inputs, its key, reuse, reconcile, and the launch seam -----------------------------------
    def reads(self, node: dict, state, lane: Lane | None) -> dict:
        """What a node reads: each deliverable it names and each material, by path and hash (None if missing)."""
        out = {}
        for r in node.get("reads", []):
            if r in self.shape.nodes or r in self.shape.groups:
                ids = self.shape.members(r) if r in self.shape.groups else [r]
                for i in ids:
                    gid = self.shape.group_of.get(i)
                    if lane is not None and i in lane.nodes:  # inside a branch: this branch's own result
                        rids = [i]
                    elif gid in state["groups"]:  # the group's latest run, not an older run's items
                        rids = [k for k in state["groups"][gid]["results"] if of(k) == i]
                    else:
                        rids = sorted(k for k in state["results"] if of(k) == i)
                    for k in rids:  # a piece that did not run on this path, or failed, is not handed over
                        res = state["results"].get(k) or {}
                        if res.get("status") == "ok":
                            out[k] = {"path": res["output"], "sha256": res["output_sha256"]}
            else:
                path = self.material(r)
                # A file no agent may open is never read, not even to hash it (home.protected)
                if why := home.protected(path):
                    out[f"material:{r}"] = {"path": str(path), "sha256": None, "refused": why}
                    continue
                out[f"material:{r}"] = {"path": str(path), "sha256": ledger._sha256_file(path) if path.is_file() else None}
        return out

    def stage(self, inputs: dict, work: Path) -> dict:
        """Hand the inputs over as files: read-only copies inside the agent's folder, each checked against its hash."""
        staged = {}
        for name, x in inputs.items():  # every input is checked before any is copied
            if x is not None and x.get("refused"):
                raise RuntimeError(f"input {name} is refused: {x['refused']}; nothing was copied")
            if x is None or x["sha256"] is None:
                raise RuntimeError(f"input {name} is missing")
        for name, x in inputs.items():
            src, rel = Path(x["path"]), Path(name[9:]) if name.startswith("material:") else None
            plain = rel is not None and not rel.is_absolute() and ".." not in rel.parts
            dest = work / "inputs" / (rel if plain else f"{name.replace(':', '-').replace('/', '_')}--{src.name}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
            os.chmod(dest, 0o444)
            if ledger._sha256_file(dest) != x["sha256"]:
                raise RuntimeError(f"input {name} changed after it was recorded")
            staged[name] = {"path": str(dest), "sha256": x["sha256"]}
        return staged

    def run_node(self, node: dict, state, rnd: int, lane: Lane | None = None) -> dict:
        """Run one node through its route's launcher. A finished result is filed under the hash of what changes the
        work (WORK_FIELDS), its inputs' hashes, its item and its round, and is rechecked before it is reused."""
        nid = node["id"]
        rid, where = (lane.rid(nid), "branch") if lane else (nid, "node")
        step = f"{lane.gid}.{rid}" if lane else nid
        item = lane.item if lane else None
        inputs = self.reads(node, state, lane)
        key = sha({"node": {f: node.get(f) for f in WORK_FIELDS}, "inputs": {k: v and v["sha256"] for k, v in inputs.items()},
                   "round": rnd, "item": item})
        done = self.dir / "results" / nid / f"{key}.json"
        if done.is_file():
            rec = json.loads(done.read_text())
            out = Path(rec["output"])
            if out.is_file() and ledger._sha256_file(out) == rec["output_sha256"]:
                self.reused.append(rid)
                self.rec.log(f"{where}_reused", step, "reused", key=key, output_sha256=rec["output_sha256"])
                return rec
            if not self.dry:  # the output changed since it was recorded: not reused, run again
                (done.parent / "stale").mkdir(exist_ok=True)
                done.rename(done.parent / "stale" / f"{key}-{time.time_ns()}.json")
                self.rec.log(f"{where}_reuse_refused", step, "stale", key=key, body=f"{out} changed since it was recorded")
        if self.dry:
            self.would.append(rid)
            return {"node": nid, "status": "would_run", "key": key}
        launcher, limit = self.launchers[node["route"]], G.deadline(self.graph, node)
        base = self.dir / "work" / nid / key[:16]
        attempts = sorted(base.glob("attempt-*"), key=lambda p: int(p.name.split("-")[1])) if base.is_dir() else []
        last, rec = attempts[-1] if attempts else None, None
        if last and (last / "attempt.json").is_file() and not (last / "ended.json").is_file():
            began = json.loads((last / "attempt.json").read_text())
            task, attempt = began["task"], len(attempts)
            if (last / "not-stopped.json").is_file():  # an agent that would not stop: has it ended since?
                stuck = json.loads((last / "not-stopped.json").read_text())
                found = self.confirm(launcher, task, 0)
                self.rec.log(f"{where}_reconcile", step, found, key=key, attempt=attempt, execution=task["execution"])
                if found != "ended":
                    rec = {**stuck, "stop_confirmed": found, "still_running": self.left(launcher, task)}
                    self.rec.log(f"{where}_end", step, "not_stopped", key=key, attempt=attempt, body=json.dumps(rec),
                                 stop_confirmed=found)
                    return {**rec, "node": nid, "key": key, "round": rnd, "attempt": attempt}
                ledger._atomic_write(last / "ended.json", json.dumps({"status": "failed" if stuck["stopped_for"] == "launch_error"
                                                                      else stuck["stopped_for"], "ended_later": True}))
            else:  # the driver died while this execution was running: the launcher reconciles it, never a blind relaunch
                stopping = json.loads((last / "stopping.json").read_text()) if (last / "stopping.json").is_file() else {}
                try:
                    found, handle = launcher.reconcile(task)
                except Exception as exc:  # noqa: BLE001
                    found, handle = "unknown", None
                    began["error"] = repr(exc)
                self.rec.log(f"{where}_reconcile", step, found, key=key, attempt=attempt, execution=task["execution"],
                             stopping=stopping.get("why"))
                if stopping:  # a stop was begun before the driver died: stopped, whatever the launcher returns now
                    # Only "gone" (proved not running, nothing left) confirms the end. "unknown" is not an
                    # end: it is stopped again and confirmed, and stays open as not stopped while it cannot be.
                    rec = ({"status": "failed" if stopping["why"] == "launch_error" else stopping["why"],
                            "stop_confirmed": "ended",
                            "error": f"stopped ({stopping['why']}) before the driver died; its launcher shows it gone"}
                           if found == "gone" else
                           self.execute(launcher, task, limit, began["started"], handle, stopped_for=stopping["why"]))
                elif found in ("running", "finished"):
                    rec = self.execute(launcher, task, limit, began["started"], handle)
                    ended_at = rec.get("ended_at") or time.time()
                    if rec["status"] == "ok" and ended_at > began["started"] + limit:
                        rec["late"] = (f"it finished {ended_at - began['started']:.0f} s after it started, past its "
                                       f"deadline of {limit:g} s, while no driver was running to stop it; its result "
                                       "is kept")
                elif found == "unknown":
                    rec = {"status": "unknown", "error": "launched, no exit receipt, not running"}
                    self.rec.log(f"{where}_end", step, "unknown", key=key, attempt=attempt, body=json.dumps(rec))
                    return {**rec, "node": nid, "key": key, "round": rnd, "attempt": attempt}
                else:
                    ledger._atomic_write(last / "ended.json", json.dumps({"status": "gone"}))
        if rec is None:
            attempt = len(attempts) + 1
            folder = base / f"attempt-{attempt}"
            work, records = folder / "work", folder / "engine"  # the agent's folder; the engine's own, beside it
            work.mkdir(parents=True)
            records.mkdir()
            task = {"execution": f"{rid}-{key[:12]}-a{attempt}", "node": nid, "round": rnd, "item": item,
                    "purpose": node["purpose"], "seat": node["seat"], "model": node["model"], "route": node["route"],
                    "account": node["account"], "skills": node.get("skills", []),
                    "suggested_tools": node.get("tools", []),  # what the planner expects; never an allow-list
                    "deliverable": node["deliverable"], "choices": node.get("choices"),
                    "inspection": G.is_inspection(self.shape, nid),  # only an inspection is asked for a verdict
                    "work": str(work),
                    "work_resolved": str(work.resolve()), "records": str(records),
                    "output": str(work / node["deliverable"]["name"]), "inputs": {}}
            started = time.time()
            self.rec.log(f"{where}_start", step, "started", key=key, round=rnd, attempt=attempt, seat=node["seat"],
                         model=node["model"], route=node["route"], account=node["account"], item=item)
            try:
                task["inputs"] = self.stage(inputs, work)
                ledger._atomic_write(folder / "attempt.json", ledger._pretty({"task": task, "started": started}))
                rec = self.execute(launcher, task, limit, started)
            except Exception as exc:  # noqa: BLE001 - a failed staging is a recorded outcome
                # Once attempt.json is written a launch may have happened, so nothing is assumed
                rec = (self.unsure(launcher, task, repr(exc)) if (folder / "attempt.json").is_file()
                       else {"status": "failed", "error": repr(exc)})
        if rec["status"] == "ok":
            try:  # inside the guard: a result that cannot be checked is a failed outcome, never a traceback
                rec = self.accept(node, rec, task)
            except Exception as exc:  # noqa: BLE001
                rec = {**rec, "status": "failed", "error": f"its result could not be checked: {exc!r}"}
        rec.update(node=nid, key=key, round=rnd, attempt=attempt, item=item)
        if rec["status"] == "ok":
            ledger._atomic_write(done, ledger._pretty(rec))
        if rec["status"] == "not_stopped":  # left open: the next go looks again before anything starts for it
            ledger._atomic_write(attempt_folder(task) / "not-stopped.json", ledger._pretty(rec))
        else:
            ledger._atomic_write(attempt_folder(task) / "ended.json", json.dumps({"status": rec["status"]}))
        self.rec.log(f"{where}_end", step, rec["status"], body=json.dumps(rec, sort_keys=True), key=key, attempt=attempt,
                     model_reported=rec.get("model"), account_reported=rec.get("account"), route=node["route"],
                     verdict=rec.get("verdict"), choice=rec.get("choice"), stop_confirmed=rec.get("stop_confirmed"))
        return rec

    def accept(self, node: dict, rec: dict, task: dict) -> dict:
        """What the agent reported must match the plan: the output file it was given, model, account, and any
        verdict, choice or list (a verdict is required where a condition or a review panel reads it). The deliverable
        is checked against the work folder as resolved at start: a folder that is now a symbolic link, a deliverable
        that is a link or resolves elsewhere, and a deliverable with more than one hard link are refused."""
        wrong = [f"{k} reported {rec.get(k)!r}, planned {node[k]!r}" for k in ("model", "account") if rec.get(k) != node[k]]
        out, work = Path(task["output"]), Path(task["work"])
        resolved = Path(task.get("work_resolved") or work.resolve())
        if rec.get("output") != task["output"]:
            wrong.append(f"it reported its deliverable at {rec.get('output')!r}, not at the file it was given "
                         f"({task['output']})")
        elif work.is_symlink() or work.resolve() != resolved:
            wrong.append(f"its work folder {work} is a symbolic link or no longer the folder it was given "
                         f"({resolved}), so its deliverable is not accepted")
        elif out.is_symlink():
            wrong.append(f"its deliverable {task['output']} is a symbolic link, not a file it wrote in its folder")
        elif not out.is_file():
            wrong.append(f"it reported success, but its deliverable {task['output']} does not exist")
        elif out.resolve().parent != resolved:
            wrong.append(f"its deliverable {task['output']} resolves outside its work folder ({out.resolve()})")
        elif out.stat().st_nlink != 1:
            wrong.append(f"its deliverable {task['output']} has {out.stat().st_nlink} hard links, so it is also a file "
                         "elsewhere, not only one it wrote in its folder")
        if rec.get("verdict") is None and G.must_give_verdict(self.shape, node["id"]):
            wrong.append("it gave no verdict (accept, revise or reject), and its place in the plan needs one")
        elif rec.get("verdict") is not None and rec["verdict"] not in G.VERDICTS:
            wrong.append(f"verdict {rec['verdict']!r} is not one of {G.VERDICTS}")
        if node.get("choices") and rec.get("choice") not in node["choices"]:
            wrong.append(f"choice {rec.get('choice')!r} is not one of {node['choices']}")
        if "items" in rec and not isinstance(rec["items"], list):
            wrong.append("items must be a list")
        if wrong:
            return {**rec, "status": "failed", "error": "; ".join(wrong)}
        return {**rec, "output_sha256": ledger._sha256_file(Path(rec["output"]))}

    def execute(self, launcher, task: dict, limit: float, started: float, handle=None, stopped_for: str = "") -> dict:
        """The seam. start, wait and collect run in one thread under one deadline that covers all three; a missed
        deadline or the principal's stop calls launcher.stop(task), which reaches the agent even before start() returns (it
        writes stop.json first: launch.py). The driver writes stopping.json in the attempt folder before it stops an
        execution, so that a restarted driver treats it as stopped whatever the launcher then returns (stopped_for).
        Then the stop is confirmed: an agent that is not seen to end is recorded as not stopped, never as simply timed
        out, with what its launcher says is still running. A collected result is accepted only if, at that moment,
        the launcher sees nothing of the agent still running; otherwise the agent is stopped and the result refused."""
        box, end = {}, started + limit

        def body():
            try:
                h = handle if handle is not None else launcher.start(task)  # the route's launcher
                if launcher.wait(h, max(0.0, end - time.time())):
                    box["got"] = launcher.collect(h)
            except Exception as exc:  # noqa: BLE001 - a failed launch or collection is a recorded outcome
                box["error"] = repr(exc)

        why = stopped_for
        if not why:
            thread = threading.Thread(target=body, name=f"run-{task['execution']}", daemon=True)
            thread.start()
            while thread.is_alive():
                thread.join(0.05)
                if thread.is_alive() and self.stop_requested():
                    why = "stopped"
                elif thread.is_alive() and time.time() >= end:
                    why = "timed_out"
                if why:
                    break
            if not why and "got" not in box and "error" not in box:
                why = "timed_out"
            if not why and "got" in box and self.confirm(launcher, task, CONFIRM_WAIT) != "ended":
                why = "still_running"  # a result while something of it still runs is never accepted
        if why:
            said = {"stopped": STOPPED, "still_running": "it reported a result while something of it "
                    "was still running, so the result is not accepted and it was stopped",
                    "launch_error": "its launch, wait or collection failed earlier (the program may have admitted it), "
                    "so it was stopped"}.get(why, f"no result within {limit:g} s (start, wait and collect together)")
            return self.halt_agent(launcher, task, why, said)
        if "error" in box:
            return self.unsure(launcher, task, box["error"])
        got = box["got"]
        return {**got, "status": "ok" if got.get("outcome") == "ok" else "failed"}

    def halt_agent(self, launcher, task: dict, why: str, said: str) -> dict:
        """Stop one execution and confirm it: stopping.json first (a driver that dies now leaves the mark), the
        launcher's stop (bounded), then its reconcile until it is seen to end. Confirmed: its status (failed for a
        result refused or a launch error). Not confirmed: not_stopped, with what its launcher says is left."""
        ledger._atomic_write(attempt_folder(task) / "stopping.json", json.dumps({"why": why if why != "still_running"
                                                                                 else "failed", "t": time.time()}))
        stopper = threading.Thread(target=lambda: self.guarded(launcher.stop, task), daemon=True,
                                   name=f"stop-{task['execution']}")
        stopper.start()
        stopper.join(STOP_WAIT)  # a stop that hangs must not hang the driver; the confirmation tells
        confirmed = self.confirm(launcher, task, CONFIRM_WAIT)
        status = "failed" if why in ("still_running", "failed", "launch_error") else why
        if confirmed == "ended":
            return {"status": status, "error": said, "stop_confirmed": "ended"}
        left = self.left(launcher, task)
        return {"status": "not_stopped", "stopped_for": "launch_error" if why == "launch_error" else status,
                "stop_confirmed": confirmed, "still_running": left,
                "error": f"{said}; the agent could not be stopped: after the stop, its launcher reports it "
                         f"{confirmed}" + (f" ({left})" if left else "")}

    def unsure(self, launcher, task: dict, error: str) -> dict:
        """A launch, wait or collection that raised. The program may have admitted the agent before the
        exception (Orca may make the terminal and lose its answer; a receipt may fail after admission), so nothing is
        assumed: the launcher reconciles. "gone" (nothing of it started, nothing left) is a plain failure, and a later
        go may start it. Anything else (running, finished, unknown) is stopped and confirmed like a missed deadline;
        one that cannot be confirmed stays open as not stopped, so that nothing starts for it until it has ended or
        the principal says retry."""
        got = self.guarded(launcher.reconcile, task)
        found = got[0] if isinstance(got, tuple) else "unknown"
        if found == "gone":
            return {"status": "failed", "error": error}
        return self.halt_agent(launcher, task, "launch_error",
                               f"{error}; its launcher then reported it {found}, so it was stopped")

    @staticmethod
    def guarded(fn, *args):
        try:
            return fn(*args)
        except Exception as exc:  # noqa: BLE001 - a launcher call that fails is reported, never a crash
            return exc

    def left(self, launcher, task: dict) -> str:
        """What the launcher says is still running of this execution, in words ("" when it cannot say)."""
        words = self.guarded(getattr(launcher, "left_words", lambda t: ""), task)
        return words if isinstance(words, str) else ""

    def confirm(self, launcher, task: dict, seconds: float) -> str:
        """After a stop: ask the launcher again (reconcile) until the agent is seen to have ended, for up to `seconds`.
        Returns "ended", "still running" or "in an unknown state"."""
        until = time.time() + seconds
        while True:
            got = self.guarded(launcher.reconcile, task)
            found = got[0] if isinstance(got, tuple) else "unknown"
            if found in ("gone", "finished"):
                return "ended"
            if time.time() >= until:
                return "still running" if found == "running" else "in an unknown state"
            time.sleep(0.1)

    # ---- re-plan: a new graph replaces the rest (journaled, so a kill inside it rolls forward or back) ----------
    def replan(self, new_path: str) -> str:
        if problem := self.prepare():
            return f"refused: {problem}"
        new = json.loads(Path(new_path).read_text())
        report = G.check(new, self.catalogue)
        if not report["ok"]:
            self.rec.log("replan", "graph", "refused", body="\n".join(report["refusals"]))
            return "refused: " + "; ".join(report["refusals"])
        if ((new.get("settings") or {}).get("ledger", "off") == "on") != self.rec.on:
            return "refused: a re-plan cannot switch the ledger on or off"
        st = (self.load() or {"state": fresh()})["state"]
        if self.stop_requested():  # the principal's stop, written down and not yet applied: applied as go would, and no re-plan
            return self.stop_before_replan()
        if principal_stop(st["outcome"]):
            return "refused: you stopped this job; a re-plan cannot start it again"
        answered = set(st["answered"]) | {r["key"] for r in st["results"].values()
                                          if r.get("status") == "ok" and r.get("replan_request")}
        ids = {n["id"] for n in new["nodes"]}
        dropped = sorted(r for r, x in st["results"].items() if x.get("status") == "ok" and of(r) not in ids)
        plans = self.dir / "plans"
        archive = f"plans/{len(list(plans.glob('*'))) + 1 if plans.is_dir() else 1:02d}-{sha(self.graph)[:12]}"
        if self.stop_requested():  # looked at again just before the re-plan is written down
            return self.stop_before_replan()
        pending = self.dir / "replan.pending.json"
        ledger._atomic_write(pending, ledger._pretty({"from": sha(self.graph), "to": sha(new), "old": self.graph, "graph": new,
                                                      "state": {**fresh(), "answered": sorted(answered)},
                                                      "archive": archive, "dropped": dropped}))
        self.rec.log("replan", "graph", "replanned", old_graph_sha256=sha(self.graph), new_graph_sha256=sha(new),
                     pending_sha256=ledger._sha256_file(pending), dropped=dropped)
        self.apply_replan()
        return "re-planned; waiting at checkpoint (the new version is shown at the next go)"

    def stop_before_replan(self) -> str:
        """A stop request found at re-plan: applied as go would apply it (the job stopped, an agent that earlier would
        not stop stopped again), and the re-plan refused."""
        said = self.apply_stop()
        self.rec.log("replan", "graph", "refused", body=f"a stop of the principal's was waiting: {said}")
        return (f"refused: a stop of yours was waiting, so it was applied first ({said}); the new plan was not taken")

    def apply_replan(self) -> None:
        """Idempotent: archive the old graph, install the new one, reset the resume point. An approval never carries
        over, because it belongs to a showing of the old graph."""
        p = json.loads((self.dir / "replan.pending.json").read_text())
        archive = self.dir / p["archive"]
        archive.mkdir(parents=True, exist_ok=True)
        if not (archive / "graph.json").is_file():
            ledger._atomic_write(archive / "graph.json", json.dumps(p["old"], indent=1, ensure_ascii=False) + "\n")
        if sha(json.loads((self.dir / "graph.json").read_text())) != p["to"]:
            ledger._atomic_write(self.dir / "graph.json", json.dumps(p["graph"], indent=1, ensure_ascii=False) + "\n")
        self.graph, self.shape = p["graph"], G.Shape(p["graph"])
        if (self.load() or {}).get("graph_sha256") != p["to"]:
            self.save(p["graph"]["start"], p["state"])  # finished results stay in results/
        os.replace(self.dir / "replan.pending.json", archive / "replan.json")

    # ---- what the next go will do: the driver itself, run dry with the same keys -----------------------------------
    def dry_run(self) -> dict:
        saved = self.load() or {"next": self.graph["start"], "state": fresh()}
        d = Run(self.dir, {}, dry=True)
        app = d.compile(sorted(d.shape.places), d.shape.main, {**saved["state"], "halt": ""},
                        saved["next"] or self.graph["start"])
        how, _, at = d.walk(app)
        halted = at if how == "halt" else None
        later = G.reach(halted, d.shape.succ(d.shape.main)) if halted else set()
        maybe = [n for n in d.shape.nodes if d.shape.pos(n) in later and n not in {of(r) for r in d.would}]
        return {"keep": d.reused, "run": d.would, "then_maybe": sorted(maybe), "dropped": []}

    # ---- the principal's word on a lost agent --------------------------------------------------------------------------------
    def retry(self, nid: str) -> str:
        if problem := self.prepare():
            return f"refused: {problem}"
        open_ = self.open_attempts(nid) if nid else []
        if not open_:
            return f"refused: {nid} has no unfinished execution"
        # Every earlier execution of it still open (one that would not stop, or one whose fate is unknown) is stopped
        # again before anything starts anew (not only those recorded as not stopped).
        again = self.stop_again(open_, "the principal's retry")
        for p in open_:
            if not (p / "ended.json").is_file():
                # What the stop again found is kept with the closing, so that the apply gate counts an
                # attempt closed while its stop was not confirmed until its end is shown (job.py open_items).
                e = json.loads((p / "attempt.json").read_text())["task"]["execution"]
                _, state, words = again.get(e, (None, "not stopped again", ""))
                ledger._atomic_write(p / "ended.json", json.dumps({"status": "abandoned", "by": "the principal",
                                                                   "stopped_again": state, "still_running": words}))
        still = sorted({found + (f" ({words})" if words else "") for _, found, words in again.values() if found != "ended"})
        self.rec.log("decision", nid, "retry", body=f"Decision: retry {nid}", decision=f"Decision: retry {nid}\n",
                     attempts=[str(p.relative_to(self.dir)) for p in open_], stopped_again=again)
        return f"{nid} will start again at the next go" + (
            f"; its earlier agent was stopped again, and its launcher reports it {', '.join(still)}" if still else
            "; its earlier agent was stopped again and has ended" if again else "")

    def locked(self, fn, *args) -> str:
        """Run one command under the run's lock. A stop of the principal's written down while the command ran (the stop command
        waits for the lock meanwhile) is settled before the lock is let go, applied or refused, and said."""
        with (self.dir / ".lock").open("a+") as lock:  # one driver per run at a time
            try:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return "busy: another driver holds this run"
            try:
                out = fn(*args)
                if self.stop_requested() and not self.dry and self.load() is not None \
                        and not out.startswith("refused: the record"):
                    out = f"{out}\nthen your stop, given while this command ran: {self.apply_stop()}"
                return out
            finally:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)

    def status(self) -> str:
        """Read only: where the run stands, and what became of the principal's latest stop."""
        saved = self.load()
        if saved is None:
            return f"not started: no checkpoint has been shown yet ({home.COMMAND} go {home.job_ref(self.dir)} shows it)"
        events = self.rec.events()
        holder = ""
        with (self.dir / ".lock").open("a+") as lock:
            try:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
            except BlockingIOError:
                holder = "; a command holds the run now (a go running its agents, or another of your commands)"
        st = saved["state"]
        if saved["next"] is None:
            where = f"ended: {st['outcome']}"
        elif st["sent_back"]:
            where = "sent back with your comments; waiting for a new graph"
        elif (cur := self.current(events)) is None:
            where = "the plan changed; its new version is shown at the next go"
        elif not (word := self.answered(cur, events)):
            where = f"waiting at checkpoint {cur['version']} for your answer"
        else:
            where = (f"you approved {cur['version']}" + (f"; it stopped at {saved['next']}: {st['halt']}" if st["halt"]
                                                          else "; it runs (or goes on) at the next go")
                     if word == "approve" else f"{cur['version']} answered: {word.replace('_', ' ')}")
        req = self.dir / "stop-request.json"
        if req.is_file():
            asked = json.loads(req.read_text() or "{}")
            stop_said = (f"your stop of {time.strftime('%H:%M:%S', time.localtime(asked.get('t', 0)))} is written down "
                         "and not yet applied: it is applied when the command holding the run lets go, or refused if "
                         "the run has ended first")
        else:
            stops = [e for e in events if (e["kind"] == "decision" and e["step"] == "run") or
                     (e["kind"] == "run" and e["lifecycle"] == "stopped")]
            last = stops[-1] if stops else None
            stop_said = ("you have given no stop" if last is None else
                         f"your latest stop was refused: {last['contract'].get('reason', '')}" if last["lifecycle"] == "refused"
                         else f"your latest stop was applied: {self.fate(last['contract'].get('request')) or st['outcome']}")
        return f"{where}{holder}. {stop_said[0].upper() + stop_said[1:]}."


STOP_SETTLE = float(os.environ.get("PRAXIS_STOP_SETTLE", "120"))  # seconds the principal's stop command waits for a running driver
# to apply or refuse it (the tests shorten it through PRAXIS_STOP_SETTLE)


def answer_stop(run_dir: Path, launchers: dict, version: str, word: str, comments: str, evidence: dict | None = None) -> str:
    """The principal's stop through the answer form (`answer RUN vN stop`). While a version waits for the principal's answer it is
    the principal's answer to that version, as before (stopped at the checkpoint; another version named is refused). At any
    other moment (after the principal approved, during a go, after a send back or a re-plan, after the end) it is the principal's stop of the
    run and does exactly what `driver.py stop RUN` does, with the same replies: never refused as already answered,
    and never "busy" with nothing written down."""
    r = Run(Path(run_dir).resolve(), launchers)
    out = r.locked(r.answer_if_waiting, version, word, comments, evidence)
    applied = "\nthen your stop, given while this command ran: "
    if out.startswith(applied):  # a stop of the principal's was already waiting, and the lock's holder (this) applied it
        return out[len(applied):]
    if not out or out.startswith("busy"):
        return stop(run_dir, launchers, comments)
    return out


def stop(run_dir: Path, launchers: dict, comments: str) -> str:
    """The principal's stop. It is written down at once (stop-request.json), then applied under the run's lock: by the running
    driver, which sees it and stops its agents (this command waits for that and reports it), or here when no driver
    runs. It never stays behind to stop a later plan: whichever command holds the run settles it before letting go.
    If after STOP_SETTLE seconds it is still not settled, the command says exactly that, and how to see the outcome."""
    run_dir = Path(run_dir).resolve()
    rid = uuid.uuid4().hex
    ledger._atomic_write(run_dir / "stop-request.json", json.dumps({
        "decision": "stop", "comments": comments, "t": time.time(), "id": rid,
        "graph_sha256": sha(json.loads((run_dir / "graph.json").read_text()))}))
    until = time.time() + STOP_SETTLE
    while True:
        r = Run(run_dir, launchers)
        out = r.locked(lambda: r.prepare() or r.settle_stop(rid))
        if not out.startswith("busy") or time.time() >= until:
            break
        time.sleep(0.2)
    if out.startswith("busy"):
        said = Run(run_dir, launchers).fate(rid)  # settled by the holder in the last moment?
        if said:
            return said
        return (f"written down, not yet applied: another command still holds the run; it will be applied when that "
                f"command lets go, or refused if the run has ended first. To see which: {home.COMMAND} status {home.job_ref(run_dir)} "
                f"(your stop is in {run_dir / 'stop-request.json'})")
    return out


# ---- audit: what the process did, for the tests ---------------------------------------------------------------
WATCH = {"subprocess.Popen", "os.fork", "os.forkpty", "os.posix_spawn", "os.system", "socket.connect",
         "pickle.find_class", "marshal.loads"}
AUDIT: list = []


def _audit(event, args):
    """The arguments are kept whole, however long a path is (the earlier 200-character cut lost the end of
    a long command, so a check of what was started failed on a longer folder name). Only the environment that
    subprocess.Popen and os.posix_spawn are given is left out, because it may hold keys: it is written as "<env>"."""
    if event in WATCH:
        if event == "subprocess.Popen" and len(args) == 4:
            args = (*args[:3], "<env>" if args[3] is not None else None)
        elif event == "os.posix_spawn" and len(args) == 3:
            args = (*args[:2], "<env>")
        AUDIT.append([event, repr(args)])


def main(argv: list[str]) -> int:
    if sys.flags.optimize or not sys.flags.isolated or not sys.dont_write_bytecode:
        sys.exit("run with the engine's interpreter as -I -B, unoptimized")
    args = [a for a in argv if a != "--stand-in"]
    evidence = None
    if "--evidence" in args:  # answer only: the room doorway's record of the principal's own message (a JSON object)
        i = len(args) - 2  # always the last two words, after the principal's own (which may hold anything)
        if args[0] != "answer" or args[i] != "--evidence":
            sys.exit("--evidence FILE goes with answer only, as its last two words")
        try:
            evidence = json.loads(Path(args[i + 1]).read_bytes())
        except (OSError, ValueError) as exc:
            sys.exit(f"the evidence cannot be read whole: {exc}")
        if not isinstance(evidence, dict) or not evidence:
            sys.exit("the evidence is not a JSON object")
        del args[i:i + 2]
    run = Path(args[1])
    if "--stand-in" in argv:
        launchers = launch.stand_ins(run / "standin.json")
    else:
        try:
            launchers = launch.real()  # routes.py, imported only now
        except ImportError:
            launchers = launch.REAL  # a core copy without routes.py: a graph is refused before anything runs
    if args[0] == "stop":
        print(stop(run, launchers, " ".join(args[2:])))
        told_end(run)
        return 0
    r = Run(run, launchers)
    if args[0] == "status":
        print(r.status())
        return 0
    if args[0] == "go":
        sys.addaudithook(_audit)
        out = r.locked(r.go)
        mods = sorted(m for m in sys.modules if m.split(".")[0] in {"pickle", "_pickle", "multiprocessing", "graphviz"}
                      or m.startswith(("burr.tracking", "burr.core.parallelism", "burr.integrations.persisters")))
        with (r.dir / "audit.jsonl").open("a") as fh:
            fh.write(json.dumps({"outcome": out, "watched_events": AUDIT, "modules_loaded": mods,
                                 "threads_alive_at_exit": [t.name for t in threading.enumerate()]}) + "\n")
    elif args[0] == "replan":
        out = r.locked(r.replan, args[2])
    elif args[0] == "answer":
        word = " ".join(args[3:5]) if args[3:5] == ["send", "back"] else args[3]
        comments = " ".join(args[5:] if args[3:5] == ["send", "back"] else args[4:])
        if WORDS.get(str(word).strip().lower()) == "stop" and evidence is not None:
            # A stop from a room (the doorway's evidence) answers only a version still waiting, decided under the run's
            # lock; it never becomes a stop of running work, which stays the principal's typed command.
            out = r.locked(r.answer_if_waiting, args[2], word, comments, evidence) or (
                f"refused: {args[2]} is not waiting for an answer, so a stop from a room does nothing; a stop of the "
                f"running work is typed: {home.COMMAND} stop {home.job_ref(run.resolve())}")
        elif WORDS.get(str(word).strip().lower()) == "stop":
            out = answer_stop(run, launchers, args[2], word, comments, evidence)
        else:
            out = r.locked(r.answer, args[2], word, comments, evidence)
    elif args[0] == "retry":
        out = r.locked(r.retry, args[2])
    else:
        sys.exit("commands: go RUN, answer RUN VERSION WORD [COMMENTS], stop RUN, replan RUN NEW_GRAPH, retry RUN NODE, "
                 "status RUN")
    print(out)
    told_end(run)
    return 0


def told_end(run: Path) -> None:
    """After any command: a run that has ended is told once (notice.tell: only when the home names a notifier)."""
    try:
        saved = json.loads((run / "state.json").read_text()) if (run / "state.json").is_file() else None
    except (OSError, ValueError):
        return
    if saved is None or saved.get("next") is not None or not (saved.get("state") or {}).get("outcome"):
        return
    where = (f"Delivery: {(run / 'delivery.md').resolve()}" if (run / "delivery.md").is_file()
             else f"Records: {run.resolve()}")
    notice.tell(run.resolve(), "end", "end", f"{saved['state']['outcome']}. {where}.")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
