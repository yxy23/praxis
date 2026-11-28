"""The plan format (a graph), the named conditions a graph may choose from, and the checker.

A graph is one JSON document that a planner writes and a person can read:
{
  "job", "objective", "doorway": the seat that receives the checkpoint,
  "planner": {"seat": "<the planning seat>", "model": "<catalogue model>", "planned_at": "<ISO time>" (optional: the page
              says near its top which model planned it and when),
              "revised": [{"seat", "model", "revised_at": "<ISO time>", "why": "words"}] (optional: each
              revision, oldest first; the page's top line says who revised it, on which model, when and why)},
  "plan_review": {"status": "reviewed" | "not_available", "model": "<the other frontier model, when reviewed>",
                  "note": "what the review found, or why there was none"},
  "settings": {"ledger": "on" | "off" (default off), "deadline_seconds": n (default 1800),
               "failure_policy": {"<group id>": "continue" | "stop"},
               "allowance_exception": null or {"provider": "<the provider that does both work and inspection>",
                                               "reason": "the exception in words"}},
  "start": "<node or group id>",
  "nodes": [{"id", "purpose", "seat" (a seat, a bundle or a new combination), "model", "route", "account",
             "skills": [...], "tools": [...] (expected, never an allow-list), "reads": [...],
             "deliverable": {"name", "done"}, "inspected_by": "<node or panel id>" or null,
             "not_inspected_because": "words, when nobody inspects it", "choices": [...] (when its result picks a
             path), "estimate_minutes": n, "deadline_seconds": n (optional),
             "advisory": true (optional: only on an inspection whose verdict no condition reads)}],
  "groups": [{"id", "purpose", "branches": ["<node id>" or ["<node id>", ...] (a lane: a short sequence)],
              "accept_rule": "all" | "majority" | "any" | n   (a review panel: its branches are inspectors),
              "advisory": true (optional: a review panel whose acceptance no condition reads)}
           | {"id", "purpose", "for_each": {"from": "<node id>", "item": "paper", "max_items": n, "at_once": n,
                                          "if_none": "<place id>" or "deliver" (optional: what an empty list does)},
              "branch": "<node id>" or ["<node id>", ...]}],   one branch per item the `from` node lists at run time
  "edges": [{"from", "to", "when": "<condition name>", "is": "<outcome>" (for a condition with named outcomes)}],
            no "when" means otherwise, listed last; an edge between two nodes of one lane runs inside that branch
  "loops": [{"id", "from", "to", "max_rounds": n, "reason": "words (needed above 10 rounds)"}],
  "delivers": ["<node id>", ...], "unmet": ["what the planner could not satisfy, in words"]
}
`route` is one of launch.ROUTES and `account` one of launch.ACCOUNTS; the catalogue says which model may run on which
route and account. A read that names a node or group is its deliverable (every member's, for a group; every item's,
for a for-each); any other read is a material file, relative to the run folder. A group runs its branches at the same
time and joins before its outgoing edges. Edges from one place are tried in the order listed. A loop's back edge is
taken only while the loop has run fewer than max_rounds rounds (loop_rounds: its own back edge adds a round; arriving
at its target by another loop's back edge leaves its count alone; any other arrival, from outside its body, starts it
afresh at 1). So a nested loop with its own target counts afresh in each round of the loop around it, and loops that
share a target each keep their limit for the whole stay (most_runs says how often each place can run at most).
Two loops with different targets must either nest or stay apart: loops whose rounds overlap without one lying inside
the other (crossing) are refused, because their rounds cannot be counted. A loop must go back along a path the plan
runs forward (its `from` lies on a forward path from its `to`, or is its `to`): a loop whose round passes through
nothing (two nodes that each declare a loop to the other) is refused, because it would be counted as running once.
Seats, skills and deliverables are plain names (no path separator, no wildcard, no control character, no "..");
seats and deliverables may use letters of any script; a deadline is at most a day.
A node whose verdict a condition or a review panel reads must give one; without it, its result fails. In a review
panel, an inspector that fails, runs out of time or gives no verdict is not a rejection: the panel halts (branch_loss).
An inspection (a node another node names in inspected_by, or a review panel) whose verdict no condition reads is
refused unless the plan marks it "advisory": true; an advisory inspection's verdict is reported, not acted on.
a node whose verdict a condition reads must be declared an inspection (named in inspected_by, or a panel member);
otherwise the checker refuses it and says how to fix it. Whatever the plan does with a verdict, a run in which an
inspection on the path taken did not accept ends "ended without acceptance", naming each such inspection, its verdict
and its report (unaccepted), first in the ending and in delivery.md, and so does a run whose empty list ends it.
Only an inspection's verdict decides acceptance. A piece that is not an inspection is told in its brief not to
give a verdict; one that gives one anyway has it kept in the record and reported under its own heading ("said by a
piece that is not an inspection"), after the true ending, never as the ending (said_apart).
When a loop runs out inside a branch, only that branch ends; the run goes on (loop_limit, which the page quotes).
A for-each whose list is empty goes to `if_none`, or ends the run saying there was nothing to do ("deliver"); with
no `if_none` it halts, and the checker warns (items_outcome). There is no checkpoint node: the whole graph is the one
checkpoint, shown before anything runs and again after any re-plan.

Run as: .venv/bin/python -I -B graph.py GRAPH CATALOGUE   (prints the checker's report)
"""
from __future__ import annotations

import json, math, re, sys, unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I leaves the script's own folder off the path
from launch import ACCOUNTS, ROUTES  # noqa: E402

ID = re.compile(r"[a-z][a-z0-9_]{0,40}")
VERDICTS = ["accept", "revise", "reject"]
DEFAULT_DEADLINE = 1800
MAX_DEADLINE = 86400  # a day: a longer deadline is refused as absurd
# Names that reach the file system: a seat (a role, or a plainly named new combination), a skill, a deliverable.
# No path separators, no wildcards, no control characters, no "..", nothing absolute. Seats and deliverables may use
# letters and digits of any script (a plan may name its seats in any language); skills are the skill tree's ASCII names.
SKILL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
SEAT_MARKS, FILE_MARKS = " ,:&+'()._-", " ._-"  # the only marks besides letters, digits and combining marks


def _letters(v: str, marks: str, most: int) -> bool:
    """Letters and digits of any script (Unicode L and N, with combining marks M after the first), and `marks`."""
    if not 1 <= len(v) <= most or unicodedata.category(v[0])[0] not in "LN":
        return False
    return all(unicodedata.category(ch)[0] in "LMN" or ch in marks for ch in v)


class _Name:
    """A plain-name rule with the regex's fullmatch interface, so callers stay as they were."""

    def __init__(self, marks: str, most: int):
        self.marks, self.most, self.pattern = marks, most, f"letters of any script, digits and {marks!r}, at most {most}"

    def fullmatch(self, v) -> bool:
        return isinstance(v, str) and _letters(v, self.marks, self.most)


SEAT, FILE = _Name(SEAT_MARKS, 100), _Name(FILE_MARKS, 100)


def plain(rx, v) -> bool:
    return isinstance(v, str) and bool(rx.fullmatch(v)) and ".." not in v


# ---- named conditions: functions we write; a graph picks one by name and never supplies an expression ---------
# state["groups"][gid] = {"lanes": {lane: status}, "results": [result ids], "accept_rule": rule or None}
def _more_needed(s, src) -> bool:
    if src in s["groups"]:  # a group: some branch asked for more, or did not finish
        g = s["groups"][src]
        return any(st != "ok" for st in g["lanes"].values()) or any(s["results"][r].get("more_needed") for r in g["results"])
    return bool((s["results"].get(src) or {}).get("more_needed"))


def _accepted(s, src) -> bool:
    if src in s["groups"]:  # a review panel accepts by its stated rule; a branch that failed does not accept
        g, rule = s["groups"][src], s["groups"][src].get("accept_rule")
        n = len(g["lanes"])
        yes = sum((s["results"].get(r) or {}).get("status") == "ok" and s["results"][r].get("verdict") == "accept"
                  for r in g["results"])
        return {"all": yes == n, "majority": 2 * yes > n, "any": yes >= 1}.get(rule, isinstance(rule, int) and yes >= rule)
    return (s["results"].get(src) or {}).get("verdict") == "accept"


CONDITIONS = {  # name: (function, words, outcomes): outcomes None is yes/no; "node" means the node's own `choices`
    "more_needed": (_more_needed, "if more is needed", None),
    "accepted": (_accepted, "if accepted", None),
    "not_accepted": (lambda s, src: not _accepted(s, src), "if not accepted", None),
    "verdict": (lambda s, src: (s["results"].get(src) or {}).get("verdict"), "if the verdict is", VERDICTS),
    "choice": (lambda s, src: (s["results"].get(src) or {}).get("choice"), "if it chooses", "node"),
}


def holds(edge: dict, state, src: str) -> bool:
    fn, _, outcomes = CONDITIONS[edge["when"]]
    return fn(state, src) == edge["is"] if outcomes else bool(fn(state, src))


def _outcomes(name: str, node: dict) -> list:
    outcomes = CONDITIONS[name][2]
    return (node.get("choices") or []) if outcomes == "node" else outcomes or []


def edge_words(edge: dict) -> str:
    _, words, outcomes = CONDITIONS[edge["when"]]
    return f"{words} '{edge['is']}'" if outcomes else words


# ---- the shape of a graph: places, lanes and what belongs where ------------------------------------------------
def as_lane(branch) -> list:
    return list(branch) if isinstance(branch, list) else [branch]


class Shape:
    def __init__(self, g: dict):
        self.nodes = {n.get("id"): n for n in g.get("nodes") or [] if isinstance(n, dict)}
        self.groups = {x.get("id"): x for x in g.get("groups") or [] if isinstance(x, dict)}
        self.lanes = {gid: [as_lane(x.get("branch"))] if "for_each" in x else [as_lane(b) for b in x.get("branches") or []]
                      for gid, x in self.groups.items()}
        self.group_of, self.lane_of = {}, {}
        for gid, lanes in self.lanes.items():
            for i, lane in enumerate(lanes):
                for nid in lane:
                    if isinstance(nid, str):
                        self.lane_of.setdefault(nid, (gid, i))
                        self.group_of.setdefault(nid, gid)
        self.places = {self.pos(i) for i in self.nodes} | set(self.groups)
        self.if_none = {gid: x["for_each"]["if_none"] for gid, x in self.groups.items()  # an empty list's own path
                        if isinstance(x.get("for_each"), dict) and x["for_each"].get("if_none") not in (None, "deliver")}
        self.edges = [e for e in g.get("edges") or [] if isinstance(e, dict)]
        self.main = [e for e in self.edges if e.get("from") in self.places and e.get("to") in self.places]
        self.inner = [e for e in self.edges if e not in self.main]
        self.back = {(l.get("from"), l.get("to")) for l in g.get("loops") or [] if isinstance(l, dict)}

    def pos(self, i):
        return self.group_of.get(i, i)

    def members(self, gid) -> list:
        return [n for lane in self.lanes[gid] for n in lane]

    def succ(self, edges, forward=False) -> dict:
        out = {}
        for e in edges:
            if not (forward and (e["from"], e["to"]) in self.back):
                out.setdefault(e["from"], []).append(e["to"])
        if edges is self.main:  # an empty list's path is a way on from its group too
            for gid, t in self.if_none.items():
                out.setdefault(gid, []).append(t)
        return out

    def before(self, a: str, b: str) -> bool:
        """Does a come before b: within one lane along its edges, otherwise along the graph's edges."""
        if self.lane_of.get(a) and self.lane_of.get(a) == self.lane_of.get(b):
            return b in reach(a, self.succ(self.inner))
        return self.pos(a) != self.pos(b) and self.pos(b) in reach(self.pos(a), self.succ(self.main))


def reach(start, succ) -> set:
    """Every place reachable from `start` by one edge or more."""
    seen, todo = set(), list(succ.get(start, []))
    while todo:
        p = todo.pop()
        if p not in seen:
            seen.add(p)
            todo += succ.get(p, [])
    return seen


def _cycle(succ) -> list:
    state, path = {}, []

    def visit(p):
        state[p] = "open"; path.append(p)
        for q in succ.get(p, []):
            if state.get(q) == "open":
                return path[path.index(q):] + [q]
            if q not in state and (found := visit(q)):
                return found
        state[p] = "done"; path.pop()
        return []

    for p in list(succ):
        if p not in state and (found := visit(p)):
            return found
    return []


def _number(v, positive=True) -> bool:
    return type(v) in (int, float) and (v > 0 if positive else v >= 0)


def _deadline_ok(v) -> bool:
    return _number(v) and math.isfinite(v) and v <= MAX_DEADLINE


def _words(v, n=5) -> bool:
    return isinstance(v, str) and len(v.split()) >= n


def deadline(g: dict, node: dict):
    return node.get("deadline_seconds", (g.get("settings") or {}).get("deadline_seconds", DEFAULT_DEADLINE))


def runs_on(catalogue: dict, model: str) -> list:
    return [(r.get("route"), r.get("account")) for r in (catalogue.get("models", {}).get(model) or {}).get("runs_on", [])]


# ---- rules the driver acts on and the page states: one function each, used by both ----------------------------
def loop_rounds(g: dict, counts: dict, last: str, p: str) -> dict:
    """Each loop's round count on arriving at place p from place `last`. A loop's own back edge adds a round.
    Arriving at its target by another loop's back edge leaves its count as it is. Any other arrival at its target
    comes from outside its body (the checker refuses an unbounded cycle) and starts it afresh at 1."""
    out, loops = dict(counts), g.get("loops") or []
    returns = {(l["from"], l["to"]) for l in loops}
    for l in loops:
        if l["to"] == p:
            if last == l["from"]:
                out[l["id"]] = out.get(l["id"], 0) + 1
            elif (last, p) in returns:
                out.setdefault(l["id"], 1)
            else:
                out[l["id"]] = 1
    return out


def loop_body(s: Shape, loop: dict) -> set:
    """The places one round of a loop passes through: from its target, forward, to the place that sends it back
    (for a loop inside a branch, the nodes of that branch it passes through)."""
    fwd, pred = s.succ(s.main if loop["from"] in s.places else s.inner, forward=True), {}
    for a, bs in fwd.items():
        for b in bs:
            pred.setdefault(b, []).append(a)
    return (reach(loop["to"], fwd) | {loop["to"]}) & (reach(loop["from"], pred) | {loop["from"]})


def empty_loop(g: dict, loop: dict) -> bool:
    """A loop whose round passes through nothing the plan runs forward: its `from` does not lie on a forward path
    from its `to` (two nodes that each declare a loop to the other). most_runs would count its places once, so the
    checker refuses it."""
    s = Shape(g)
    if loop["from"] == loop["to"]:
        return False
    fwd = s.succ(s.main if loop["from"] in s.places else s.inner, forward=True)
    return loop["from"] not in reach(loop["to"], fwd)


def crossing(g: dict) -> list:
    """Pairs of loops with different targets whose bodies overlap without one lying inside the other. Their rounds
    cannot be counted exactly by most_runs (each restarts the other's count), so the checker refuses them."""
    s, out = Shape(g), []
    loops = [l for l in g.get("loops") or [] if isinstance(l, dict) and isinstance(l.get("from"), str)
             and isinstance(l.get("to"), str) and (l["from"], l["to"]) in {(e["from"], e["to"]) for e in s.edges}]
    bodies = [(l, loop_body(s, l)) for l in loops]
    for i, (a, ba) in enumerate(bodies):
        for b, bb in bodies[i + 1:]:
            if a["to"] != b["to"] and ba & bb and not (ba <= bb or bb <= ba):
                out.append((a, b, sorted(ba & bb)))
    return out


def _runs(s: Shape, loops: list, names) -> dict:
    """The loop-round rule over one scope: loops that share a target add up, nested loops multiply."""
    times, by_target = {p: 1 for p in names}, {}
    for l in loops:
        by_target.setdefault(l["to"], []).append(l)
    for group in by_target.values():
        bodies = [(l, loop_body(s, l)) for l in group]
        for p in times:
            times[p] *= 1 + sum(l["max_rounds"] - 1 for l, body in bodies if p in body)
    return times


def most_runs(g: dict) -> dict:
    """How many times each place can run at most, under loop_rounds. Loops that share a target add up (each keeps its
    own limit, so the target runs at most 1 + the sum of their max_rounds - 1); a loop inside another loop with a
    different target multiplies (it starts afresh in each round around it). Crossing loops are refused (crossing)."""
    s = Shape(g)
    return _runs(s, [l for l in g.get("loops") or [] if l["from"] in s.places], s.places)


def lane_runs(g: dict) -> dict:
    """How many times each node inside a branch can run at most, each time its branch (or item) runs: the same rule
    for loops inside a branch. A node's total is this times its group's most_runs."""
    s = Shape(g)
    return _runs(s, [l for l in g.get("loops") or [] if l["from"] not in s.places and l["from"] in s.lane_of],
                 list(s.lane_of))


def must_give_verdict(s: Shape, nid: str) -> bool:
    """A node must give a verdict when a review panel counts it or a condition on its own edge reads it."""
    panel = s.group_of.get(nid)
    return (panel is not None and "accept_rule" in s.groups[panel]) or any(
        e["from"] == nid and e.get("when") in ("accepted", "not_accepted", "verdict") for e in s.edges)


def loop_limit(g: dict, loop: dict) -> str:
    """What happens when a loop has used all its rounds and its `from` still answers its condition: the next edge from
    `from` is tried, as the driver's transitions do; with none, the run ends there (a loop between places), or only
    that branch ends there and the run goes on (a loop inside a branch: run_lane ends that branch, and its group
    joins as usual). The driver says these words when a loop runs out (finish); the page quotes them."""
    s = Shape(g)
    edge = next(x for x in s.edges if (x["from"], x["to"]) == (loop["from"], loop["to"]))
    others = [x["to"] for x in s.edges if x["from"] == loop["from"] and x is not edge]
    gid = s.group_of.get(loop["from"])
    if loop["from"] in s.places:
        if others:
            return f"the run goes on from {loop['from']} to {', '.join(others)}"
        names = ", ".join(s.nodes[d]["deliverable"]["name"] for d in g.get("delivers") or [] if d in s.nodes)
        return (f"the run ends there, and you receive {names} as they stand, with the inspection report saying the "
                "work was not accepted")
    fe = s.groups[gid].get("for_each") if gid in s.groups else None
    which = f"that {fe['item']}'s branch of {gid}" if fe else f"that branch of {gid}"
    if others:
        return f"{which} goes on from {loop['from']} to {', '.join(others)}"
    return (f"only {which} ends there, with its work as it stands; the run does not end: "
            + (f"the other {fe['item']}s' branches go on, and " if fe else "the other branches go on, and ")
            + f"the run goes on after {gid} as the plan says")


def item_words(fe: dict, item) -> str:
    """A for-each item named as itself (the submission), never by its position in the list."""
    return f"{fe['item']} {item if isinstance(item, (str, int, float)) else json.dumps(item, sort_keys=True)[:80]}"


def items_outcome(g: dict, gid: str, items) -> tuple:
    """What a for-each does with the list its `from` node gave: (kind, words). kind is "run", "halt", "go" (to
    if_none) or "deliver" (end the run: nothing to do). The driver acts on it; the page quotes the words."""
    fe = Shape(g).groups[gid]["for_each"]
    if not isinstance(items, list) or not items:
        target = fe.get("if_none")
        none = f"{fe['from']} listed no {fe['item']}s for {gid}"
        if target == "deliver":
            return "deliver", f"nothing to do: {none}, so the run ends there, as the plan says"
        if target:
            return "go", f"{none}, so the run goes on to {target}, as the plan says"
        return "halt", (f"failed: {none}, and the plan has no path for an empty list; it stops there, and only a "
                        "re-plan gets past it")
    if len(items) > fe["max_items"]:
        return "halt", (f"re-plan needed: {fe['from']} found {len(items)} {fe['item']}s, and the plan allows at most "
                        f"{fe['max_items']}")
    return "run", ""


def branch_loss(g: dict, gid: str, lost: str = "") -> tuple:
    """When some branches of group gid fail, run out of time or (in a review panel) give no verdict, and others
    finish: (halts, words). The driver acts on `halts` and says the words with the lost branches named; the page
    says the words with lost="" (a group that loses every branch always halts)."""
    s = Shape(g)
    x, policy = s.groups[gid], ((g.get("settings") or {}).get("failure_policy") or {}).get(gid)
    if "accept_rule" in x:
        return True, (f"halted: the review panel '{gid}' lost {lost}. A lost inspector is not a rejection, so the "
                      "panel does not decide without it; the inspections that finished are kept" if lost else
                      "if an inspector fails, runs out of time or gives no verdict, that is not a rejection: the "
                      "panel does not decide without it, so the run stops there and waits for you (the inspections "
                      "that finished are kept; the failure policy does not apply to a review panel)")
    if policy == "stop":
        return True, (f"stopped: in {gid}, {lost}" if lost else
                      "if a branch fails or runs out of time, the run stops there and waits for you; finished "
                      "branches are kept")
    readers = sorted({n["id"] for n in g["nodes"] for r in n.get("reads", [])
                      if (r == gid or s.group_of.get(r) == gid) and s.group_of.get(n["id"]) != gid})
    return False, ("" if lost else
                   f"if a branch fails or runs out of time, the others go on without it, so {', '.join(readers) or 'what follows'}"
                   " may then rest on fewer than the planned branches, as few as one; the run then ends \"completed "
                   "with losses\" and names each lost branch")


def inspectors(s: Shape) -> dict:
    """Who inspects what: {inspector node: [nodes it inspects]}. Every review panel member is an inspector."""
    out = {l[0]: [] for gid, x in s.groups.items() if "accept_rule" in x for l in s.lanes[gid] if l}
    for nid, n in s.nodes.items():
        for m in inspected_by(s, nid):
            out.setdefault(m, []).append(nid)
    return out


def inspected_by(s: Shape, nid: str) -> list:
    """The nodes that inspect nid: every member of the panel it names, or the one node it names."""
    insp = s.nodes[nid].get("inspected_by")
    if insp is None:
        return []
    return [l[0] for l in s.lanes[insp] if l] if insp in s.groups and "accept_rule" in s.groups[insp] else [insp]


def uninspected(s: Shape) -> list:
    """Nodes nobody inspects (and which inspect nothing themselves)."""
    insp = inspectors(s)
    return [nid for nid, n in s.nodes.items() if n.get("inspected_by") is None and nid not in insp]


READS_VERDICT = ("accepted", "not_accepted", "verdict")


def verdict_read(s: Shape, place: str) -> bool:
    """Does a condition on an edge from this node or review panel read its verdict (or acceptance)?"""
    return any(e["from"] == place and e.get("when") in READS_VERDICT for e in s.edges)


def inspections(s: Shape) -> list:
    """The inspections the plan names: review panels (by group id), and nodes another node names in inspected_by
    that are not panel members. Each must have its verdict read by a condition, or be marked advisory."""
    panels = [gid for gid, x in s.groups.items() if "accept_rule" in x]
    named = sorted({n.get("inspected_by") for n in s.nodes.values()} & set(s.nodes))
    return panels + [m for m in named if s.group_of.get(m) not in panels]


def looked_at(s: Shape, p: str) -> list:
    """The nodes an inspection looks at: those that name it in inspected_by (for a review panel, those that name the
    panel or one of its members)."""
    names = {p} | (set(s.members(p)) if p in s.groups and "accept_rule" in s.groups[p] else set())
    return sorted(i for i, n in s.nodes.items() if n.get("inspected_by") in names)


def judges(s: Shape) -> list:
    """Every place whose verdict counts at the end: the inspections, and any node whose verdict a condition reads."""
    out = inspections(s)
    return out + sorted(nid for nid in s.nodes if nid not in out and s.group_of.get(nid) not in out
                        and verdict_read(s, nid))


def unaccepted(g: dict, state) -> tuple:
    """(not_accepted, dissent) on the path taken, from the run's state: for each judge that ran (its latest result;
    each item's, inside a for-each), one entry {"who", "item", "verdict", "failed", "report", "panel"} when it did not
    accept. A review panel is one inspection: when it did not accept by its rule, each member that did not accept is
    named; when it accepted, a member that did not is listed as dissent (reported, not an ending without acceptance).
    A judge whose result failed did not accept either (verdict None)."""
    s, res, groups = Shape(g), state["results"], state["groups"]
    of = lambda rid: rid.split("[", 1)[0]
    item = lambda rid: ((groups.get(s.group_of.get(of(rid))) or {}).get("items") or {}).get(
        rid.split("[", 1)[1].rstrip("]")) if "[" in rid else None

    def entry(rid, panel=None):
        r = res.get(rid) or {}
        if r.get("status") == "ok" and r.get("verdict") == "accept":
            return None
        return {"who": of(rid), "item": item(rid), "verdict": r.get("verdict") if r.get("status") == "ok" else None,
                "failed": r.get("status") != "ok", "report": r.get("output"), "panel": panel}

    out, dissent = [], []
    for j in judges(s):
        if j in s.groups:
            if j not in groups:
                continue
            found = [x for x in (entry(rid, j) for rid in groups[j]["results"]) if x]
            (dissent if _accepted(state, j) else out).extend(found)
            continue
        gid = s.group_of.get(j)
        rids = [r for r in groups[gid]["results"] if of(r) == j] if gid in groups else [j] if j in res else []
        out += [x for x in (entry(r) for r in rids) if x]
    # Only an inspection's verdict decides acceptance. A verdict from a piece that is not an inspection is
    # kept in the record and reported apart (said_apart), after the ending, never as the ending.
    return out, dissent


def is_inspection(s: Shape, nid: str) -> bool:
    """Whether a node is an inspection in the plan (named in inspected_by, a review panel's member, or a node
    whose verdict a condition reads). Only an inspection is asked for a verdict, and only its verdict counts."""
    panels = {gid for gid, x in s.groups.items() if "accept_rule" in x}
    return nid in judges(s) or s.group_of.get(nid) in panels


def said_apart(g: dict, state) -> list:
    """Verdicts given by pieces that are not inspections, on the path taken (each one's latest result; each
    item's, inside a for-each): [{"who", "item", "verdict", "report"}]. Nothing in the plan acts on them; the ending
    reports them under their own heading, after the true ending."""
    s, res, groups = Shape(g), state["results"], state["groups"]
    of = lambda rid: rid.split("[", 1)[0]
    item = lambda rid: ((groups.get(s.group_of.get(of(rid))) or {}).get("items") or {}).get(
        rid.split("[", 1)[1].rstrip("]")) if "[" in rid else None
    out = []
    for nid in sorted(n for n in s.nodes if not is_inspection(s, n)):
        gid = s.group_of.get(nid)
        rids = [r for r in groups[gid]["results"] if of(r) == nid] if gid in groups else [nid] if nid in res else []
        for r in rids:
            x = res.get(r) or {}
            if x.get("status") == "ok" and x.get("verdict") is not None:
                out.append({"who": nid, "item": item(r), "verdict": x["verdict"], "report": x.get("output")})
    return out


def said_apart_words(entries: list) -> str:
    return "; ".join(f"{x['who']}" + (f" for {x['item']}" if x.get("item") else "") + f" wrote the verdict "
                     f"{x['verdict']} (its report: {x['report'] or 'none'})" for x in entries)


def unaccepted_words(g: dict, entries: list) -> str:
    """One inspection that did not accept, in words: who, its verdict, where its report is."""
    nodes = Shape(g).nodes
    said = []
    for x in entries:
        who = x["who"] + (f" for {x['item']}" if x.get("item") else "") + (f" (in the review panel {x['panel']})"
                                                                          if x.get("panel") else "")
        verdict = ("its run failed, so it gave no verdict" if x["failed"] else
                   f"its verdict: {x['verdict']}" if x["verdict"] else "it gave no verdict")
        advisory = " (an advisory inspection: its verdict is reported, not acted on)" if (
            nodes.get(x["who"], {}).get("advisory") or (Shape(g).groups.get(x.get("panel") or "", {}).get("advisory"))) else ""
        said.append(f"{who} did not accept ({verdict}, its report: {x['report'] or 'none'}){advisory}")
    return "; ".join(said)


def iso_time(v) -> bool:
    import datetime as dt
    try:
        return isinstance(v, str) and dt.datetime.fromisoformat(v) is not None
    except ValueError:
        return False


# ---- the checker ---------------------------------------------------------------------------------------------
def check(g: dict, catalogue: dict) -> dict:
    """{"ok", "refusals", "notes"}: refusals make the graph unrunnable; notes go on the checkpoint page."""
    refusals, notes = [], []
    no = refusals.append
    s = Shape(g)
    nodes, groups = s.nodes, s.groups
    ids = [n.get("id") for n in g.get("nodes") or []] + [x.get("id") for x in g.get("groups") or []]
    for i in ids:
        if not isinstance(i, str) or not ID.fullmatch(i) or ids.count(i) > 1:
            no(f"id {i!r} must be unique and lower_snake_case")
    for nid, n in nodes.items():
        for f in ("purpose", "seat", "model", "route", "account"):
            if not isinstance(n.get(f), str) or not n[f].strip():
                no(f"node {nid}: {f} is missing")
        d = n.get("deliverable")
        if not isinstance(d, dict) or not d.get("name") or not d.get("done"):
            no(f"node {nid}: the deliverable needs a name and a done rule")
        elif not plain(FILE, d["name"]):
            no(f"node {nid}: the deliverable's name {d['name']!r} must be a plain file name (no folders, no '..')")
        if isinstance(n.get("seat"), str) and n["seat"].strip() and not plain(SEAT, n["seat"]):
            no(f"node {nid}: seat {n['seat']!r} must be a role's name or a plainly named new combination (letters, "
               "digits and spaces; no path, no wildcard)")
        if not _number(n.get("estimate_minutes")):
            no(f"node {nid}: estimate_minutes must be a positive number")
        if "deadline_seconds" in n and not _deadline_ok(n["deadline_seconds"]):
            no(f"node {nid}: deadline_seconds must be a positive number of seconds, at most {MAX_DEADLINE} (a day)")
        for f in ("skills", "tools", "reads"):
            if not isinstance(n.get(f, []), list) or any(not isinstance(v, str) for v in n.get(f, [])):
                no(f"node {nid}: {f} must be a list of names")
        for x in n.get("skills", []) if isinstance(n.get("skills", []), list) else []:
            if isinstance(x, str) and not plain(SKILL, x):
                no(f"node {nid}: skill {x!r} must be a plain skill name (no path, no wildcard)")
        if "choices" in n and (not isinstance(n["choices"], list) or len(n["choices"]) < 2
                               or any(not isinstance(c, str) or not ID.fullmatch(c) for c in n["choices"])
                               or len(set(n["choices"])) != len(n["choices"])):
            no(f"node {nid}: choices must name two or more distinct outcomes")
    for e in g.get("edges") or []:
        if not isinstance(e, dict) or not all(isinstance(e.get(k), str) for k in ("from", "to")):
            no(f"edge {e!r} needs from and to")
    if refusals or not nodes:
        return {"ok": False, "refusals": refusals or ["the graph has no nodes"], "notes": notes}

    # -- settings, planner and plan review ----------------------------------------------------------------------
    settings = g.get("settings") or {}
    if settings.get("ledger", "off") not in ("on", "off"):
        no("settings.ledger must be on or off")
    if not _deadline_ok(settings.get("deadline_seconds", DEFAULT_DEADLINE)):
        no(f"settings.deadline_seconds must be a positive number of seconds, at most {MAX_DEADLINE} (a day)")
    models = catalogue.get("models", {})
    provider = lambda m: (models.get(m) or {}).get("provider")
    exc = settings.get("allowance_exception")
    if exc not in (None, "", {}) and (not isinstance(exc, dict) or provider_known(catalogue, exc.get("provider")) is False
                                      or not _words(exc.get("reason"))):
        no("settings.allowance_exception must name the provider it covers (one in the catalogue) and give the reason "
           "in words: {\"provider\": ..., \"reason\": ...}")
        exc = None
    exc_provider = exc.get("provider") if isinstance(exc, dict) else None
    planner, review = g.get("planner"), g.get("plan_review")
    if not isinstance(planner, dict) or not isinstance(planner.get("seat"), str) or planner.get("model") not in models:
        no("planner must give the planning seat and its model from the catalogue")
    else:  # planned_at is a time; who revised the plan, and when, goes in "revised"
        if "planned_at" in planner and not iso_time(planner["planned_at"]):
            no(f"planner.planned_at must be an ISO time such as 2030-01-15T09:05:00+00:00, not words "
               f"({str(planner['planned_at'])[:60]!r}); say who revised the plan, when and why in planner.revised: "
               "[{\"seat\", \"model\", \"revised_at\": <ISO time>, \"why\"}]")
        for x in planner.get("revised") or [] if isinstance(planner.get("revised") or [], list) else [None]:
            if not (isinstance(x, dict) and isinstance(x.get("seat"), str) and x.get("model") in models
                    and iso_time(x.get("revised_at")) and isinstance(x.get("why", ""), str)):
                no("planner.revised must be a list of {\"seat\", \"model\" (from the catalogue), \"revised_at\": "
                   "<ISO time>, \"why\": words}, one per revision, oldest first")
    if not isinstance(review, dict) or review.get("status") not in ("reviewed", "not_available") or not _words(review.get("note"), 2):
        no("plan_review must say reviewed or not_available, with a note")
    elif review["status"] == "reviewed":
        if review.get("model") not in models:
            no("plan_review: a reviewed plan names the reviewing model from the catalogue")
        elif isinstance(planner, dict) and provider(review["model"]) == provider(planner.get("model")):
            no("plan_review: the plan is reviewed by the other frontier model, on a different provider from the planner")

    # -- groups and lanes ---------------------------------------------------------------------------------------
    seen = {}
    for gid, x in groups.items():
        lanes = s.lanes[gid]
        if not lanes or any(not lane for lane in lanes):
            no(f"group {gid}: has no branches")
        for i, lane in enumerate(lanes):
            for nid in lane:
                if nid not in nodes:
                    no(f"group {gid}: branch member {nid!r} is not a node")
                elif nid in seen:
                    no(f"node {nid}: belongs to two branches")
                seen[nid] = (gid, i)
        if (settings.get("failure_policy") or {}).get(gid) not in ("continue", "stop"):
            no(f"group {gid}: settings.failure_policy must say continue or stop")
        if "for_each" in x:
            fe = x["for_each"] if isinstance(x["for_each"], dict) else {}
            if fe.get("from") not in nodes or fe.get("from") in s.group_of:
                no(f"group {gid}: for_each.from must name a node outside any group, whose result lists the items")
            elif not s.before(fe["from"], gid):
                no(f"group {gid}: for_each.from {fe['from']} does not come before it")
            if not isinstance(fe.get("item"), str) or type(fe.get("max_items")) is not int or not 1 <= fe["max_items"] <= 500:
                no(f"group {gid}: for_each needs an item name and max_items from 1 to 500")
            if "at_once" in fe and (type(fe["at_once"]) is not int or fe["at_once"] < 1):
                no(f"group {gid}: for_each.at_once must be a whole number of at least 1")
            if "accept_rule" in x:
                no(f"group {gid}: a for-each group cannot be a review panel")
            target = fe.get("if_none")
            if target is None and fe.get("from") in nodes and isinstance(fe.get("item"), str):
                notes.append(f"{gid} has no path for an empty list. If {fe['from']} lists no {fe['item']}s, the run "
                             f"says: \"{items_outcome(g, gid, [])[1]}\". Give for_each an if_none to say what should "
                             "happen instead.")
            elif target is not None and target != "deliver" and (target not in s.places or target == gid):
                no(f"group {gid}: for_each.if_none must name a place outside any group (not the group itself), or "
                   "say deliver")
        if "accept_rule" in x:
            rule = x["accept_rule"]
            if not (rule in ("all", "majority", "any") or (type(rule) is int and 1 <= rule <= len(lanes))):
                no(f"group {gid}: accept_rule must be all, majority, any, or a number of its inspectors")
            if any(len(lane) != 1 for lane in lanes) or len(lanes) < 2:
                no(f"group {gid}: a review panel has two or more inspectors, one node each")
            panel_models = [nodes[l[0]].get("model") for l in lanes if l and l[0] in nodes]
            if len(set(panel_models)) != len(panel_models):
                no(f"group {gid}: a review panel's inspectors run on different models")
    pos = s.pos
    places = s.places

    # -- edges, conditions and loops ----------------------------------------------------------------------------
    for e in s.edges:
        f, t, w = e["from"], e["to"], e.get("when")
        if e in s.inner and not (f in s.lane_of and s.lane_of.get(f) == s.lane_of.get(t)):
            no(f"edge {f} -> {t}: both ends must be places of the graph, or nodes of one branch")
            continue
        if w is None:
            if "is" in e:
                no(f"edge {f} -> {t}: 'is' needs a condition with named outcomes")
            continue
        if w not in CONDITIONS:
            no(f"edge {f} -> {t}: unknown condition {w!r} (choose from {sorted(CONDITIONS)})")
            continue
        outcomes = CONDITIONS[w][2]
        if outcomes == "node":
            outcomes = (nodes.get(f) or {}).get("choices")
            if not outcomes:
                no(f"edge {f} -> {t}: {w} needs a node that declares its choices")
                continue
        if outcomes is None and "is" in e:
            no(f"edge {f} -> {t}: {w} is yes or no; it takes no 'is'")
        elif outcomes is not None and e.get("is") not in outcomes:
            no(f"edge {f} -> {t}: {w} needs 'is', one of {outcomes}")
        if f in groups and w in ("accepted", "not_accepted") and "accept_rule" not in groups[f]:
            no(f"edge {f} -> {t}: group {f} is not a review panel, so it cannot accept (give it an accept_rule)")
        if f in groups and outcomes is not None:
            no(f"edge {f} -> {t}: a group has no single {w}; put the condition on a node")
    out = {}
    for e in s.edges:
        out.setdefault(e["from"], []).append(e)
    for f, es in out.items():
        if None in [e.get("when") for e in es][:-1]:
            no(f"{f}: its otherwise edge must be its last edge, and it may have only one")
    if g.get("start") not in places:
        no("start must name a node or group outside any group")
    for l in g.get("loops") or []:
        match = [e for e in s.edges if (e.get("from"), e.get("to")) == (l.get("from"), l.get("to"))]
        if len(match) != 1 or not match[0].get("when"):
            no(f"loop {l.get('id')}: must name exactly one edge, and that edge needs a condition")
        m = l.get("max_rounds")
        if type(m) is not int or not 1 <= m <= 100:
            no(f"loop {l.get('id')}: needs a round limit (max_rounds from 1 to 100)")
        elif m > 10 and not _words(l.get("reason")):
            no(f"loop {l.get('id')}: more than 10 rounds needs the plan's reason in words")
        if len(match) == 1 and type(m) is int and empty_loop(g, l):
            no(f"loop {l.get('id')}: going back from {l['from']} to {l['to']} passes through nothing the plan runs "
               f"forward ({l['from']} does not come after {l['to']}), so nobody could say how often they run. Declare a "
               "loop only on the edge that goes back, along a path the plan runs forward")
    main_succ, fwd = s.succ(s.main), s.succ(s.main, forward=True)
    if cycle := _cycle(fwd):
        no("a cycle with no bounded loop: " + " -> ".join(cycle))
    for a, b, shared in crossing(g):
        no(f"loops {a.get('id')} and {b.get('id')} cross: one round of each passes through {', '.join(shared)}, but "
           "neither lies inside the other, so going back by one restarts the other's count and nobody can say how often "
           "those pieces run. Nest one loop inside the other, or send both back to the same place")
    if g.get("start") in places:
        for p in sorted(places - reach(g["start"], main_succ) - {g["start"]}):
            no(f"{p} is unreachable from the start")
    inner_succ = s.succ(s.inner)
    if cycle := _cycle(s.succ(s.inner, forward=True)):
        no("a cycle inside a branch with no bounded loop: " + " -> ".join(cycle))
    for gid, lanes in s.lanes.items():
        for lane in lanes:
            if lane and lane[0] in nodes:
                for nid in lane[1:]:
                    if nid not in reach(lane[0], inner_succ):
                        no(f"node {nid}: unreachable from the start of its branch ({lane[0]})")
    delivers = g.get("delivers") or []
    for d in delivers:
        if d not in nodes:
            no(f"delivers names {d!r}, which is not a node")
    for p in sorted(places):  # a place where the run can stop must have something to deliver by then
        es = out.get(p, [])
        named = {e.get("when") for e in es}
        covered = (len(named) == 1 and None not in named and CONDITIONS.get(next(iter(named)), (0, 0, None))[2] is not None
                   and {e.get("is") for e in es} >= set(_outcomes(next(iter(named)), nodes.get(p) or {})))
        if not any(e.get("when") is None for e in es) and not covered:
            if not any(pos(d) == p or p in reach(pos(d), main_succ) for d in delivers if d in nodes):
                no(f"the run can end at {p} (no edge applies there), and nothing it delivers comes by then")

    # -- reads, deliveries and inspection -----------------------------------------------------------------------
    readers = {}
    for nid, n in nodes.items():
        for r in n.get("reads", []):
            if r in nodes or r in groups:
                if not s.before(r, nid):
                    no(f"node {nid}: reads {r}, which does not come before it")
                for x in s.members(r) if r in groups else [r]:
                    readers.setdefault(x, []).append(nid)
            elif ID.fullmatch(r):
                no(f"node {nid}: reads {r!r}, which is no node or group (name a material by its file)")
    for gid, x in groups.items():
        if "for_each" in x and isinstance(x["for_each"], dict):
            readers.setdefault(x["for_each"].get("from"), []).append(gid)
    for nid in nodes:
        if not readers.get(nid) and nid not in delivers:
            no(f"node {nid}: its deliverable is read by no node and delivered to no one")
    same_provider = []  # one allowance note per page, naming every pair, not one note per pair
    for nid, n in nodes.items():
        insp = n.get("inspected_by")
        if insp is None:
            continue
        members = inspected_by(s, nid)
        if insp == nid or nid in members:
            no(f"node {nid}: is inspected by the node that made it")
            continue
        if insp not in nodes and members == [insp]:
            no(f"node {nid}: inspected_by names {insp!r}, which is neither a node nor a review panel")
            continue
        for m in members:
            if nid not in nodes[m].get("reads", []) and pos(nid) not in nodes[m].get("reads", []):
                no(f"node {m}: inspects {nid} but does not read it")
            p = provider(n.get("model"))
            if p and p == provider(nodes[m].get("model")):
                if p == exc_provider:
                    if f"{m} inspects {nid}" not in same_provider:
                        same_provider.append(f"{m} inspects {nid}")
                else:
                    no(f"node {nid}: inspected by {m} on the same provider ({p}); that needs an allowance exception "
                       f"naming {p}")
    if same_provider:
        notes.append(f"Allowance exception: {'; '.join(same_provider)}, each on the same provider as the work it "
                     f"inspects ({exc_provider}), as a separate agent that did not make it. Stated reason: {exc['reason']}")
    for nid in uninspected(s):
        if not _words(nodes[nid].get("not_inspected_because"), 3):
            no(f"node {nid}: nobody inspects it; say why in not_inspected_because")
    looked = inspections(s)
    for p in looked:  # an inspection whose verdict nothing reads changes nothing, unless the plan says it is advisory
        x = groups.get(p) or nodes[p]
        what = f"the review panel {p}" if p in groups else f"node {p}"
        if "advisory" in x and x["advisory"] is not True:
            no(f"{what}: advisory must be true, or left out")
        elif x.get("advisory") is True and verdict_read(s, p):
            no(f"{what}: it is marked advisory, but a condition reads its verdict; an advisory verdict is only "
               "reported, so leave out advisory or the condition")
        elif not x.get("advisory") and not verdict_read(s, p):
            names = looked_at(s, p)
            no(f"{what} {'inspects ' + ', '.join(names) if names else 'is an inspection that no node names in inspected_by'}"
               f", but no condition reads its verdict, so a rejection would change nothing. Read it with a condition on "
               f"an edge from {p} (accepted, not_accepted or verdict), or mark it \"advisory\": true to have its verdict "
               "reported and not acted on")
    for p, x in [*nodes.items(), *groups.items()]:
        if "advisory" in x and p not in looked:
            no(f"{p}: only an inspection (a node another node names in inspected_by, or a review panel) can be advisory")
    members_of_panels = {m for gid, x in groups.items() if "accept_rule" in x for m in s.members(gid)}
    for nid in sorted(nodes):  # a verdict the plan reads comes only from a declared inspection
        if verdict_read(s, nid) and nid not in looked and nid not in members_of_panels:
            no(f"node {nid}: a condition on an edge from it reads its verdict, but it is not declared an inspection (no "
               f"node names it in inspected_by), so nobody can tell what it judges. Name {nid} in inspected_by on the "
               f"node whose work it judges (that node then needs no not_inspected_because), or, if it judges no piece "
               f"of the plan, give it choices and read its choice (\"when\": \"choice\") instead of a verdict")
    used = {provider(n.get("model")) for n in nodes.values()} - {None}
    if len(used) == 1 and exc_provider not in used:
        no(f"every piece runs on one provider ({used.pop()}); the flow is multi-model: use another provider, or state "
           "an allowance exception naming this one")

    # -- the catalogue: models on routes and accounts; skills must resolve; a missing tool is only a warning -------
    unverified, missing_tools = set(), []
    for nid, n in nodes.items():
        if n["route"] not in ROUTES:
            no(f"node {nid}: route {n['route']!r} must be one of {sorted(ROUTES)}")
        if n["account"] not in ACCOUNTS:
            no(f"node {nid}: account {n['account']!r} must be one of {sorted(ACCOUNTS)}")
        if n["model"] not in models:
            no(f"node {nid}: model {n['model']!r} is not in the catalogue")
        elif (n["route"], n["account"]) not in runs_on(catalogue, n["model"]):
            ways = ", ".join(f"{r} on {a}" for r, a in runs_on(catalogue, n["model"]))
            no(f"node {nid}: {n['model']} does not run {n['route']} on {n['account']} (it runs: {ways})")
        for x in n.get("skills", []):
            status = catalogue.get("skills", {}).get(x)
            if status is None:
                no(f"node {nid}: skill {x!r} cannot be resolved in the catalogue")
            elif status != "verified":
                unverified.add(f"skill {x}")
        for x in n.get("tools", []):
            status = catalogue.get("tools", {}).get(x)
            if status is None:
                missing_tools.append(f"Tool {x} (for {nid}) is not in the catalogue. This is a warning only: the "
                                     "agent uses every tool it has, and nothing limits it to the listed ones.")
            elif status != "verified":
                unverified.add(f"tool {x}")
        if _number(n.get("estimate_minutes")) and _number(deadline(g, n)) and n["estimate_minutes"] * 60 > deadline(g, n):
            no(f"node {nid}: its estimate ({n['estimate_minutes']} min) is longer than its deadline "
               f"({deadline(g, n) / 60:g} min)")
    notes += missing_tools + [f"Not verified yet: {x}" for x in sorted(unverified)]
    return {"ok": not refusals, "refusals": refusals, "notes": notes}


def provider_known(catalogue: dict, p) -> bool:
    return p in {m.get("provider") for m in catalogue.get("models", {}).values()}


if __name__ == "__main__":
    report = check(json.loads(Path(sys.argv[1]).read_text()), json.loads(Path(sys.argv[2]).read_text()))
    print(json.dumps(report, indent=1))
    sys.exit(0 if report["ok"] else 1)
