"""What the principal sees at the checkpoint: the graph as a D2 picture (rendered with d2 --layout dagre) and one
self-contained HTML page: how to answer, the picture with a legend, a time estimate, what the plan could not satisfy,
what a re-plan keeps and runs again, who judges each condition, what happens when a loop runs out or a branch fails,
which pieces nobody inspects and why, the seats, and the table of pieces.

Run as: .venv/bin/python -I -B picture.py GRAPH CATALOGUE OUT_DIR   (writes graph.d2, graph.svg, checkpoint.html)
"""
from __future__ import annotations

import html, json, math, re, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I leaves the script's own folder off the path
import graph as G  # noqa: E402
from launch import ACCOUNTS, ROUTES  # noqa: E402

import home  # noqa: E402

ENGINE = Path(__file__).resolve().parent
CMD = home.COMMAND  # the page's commands: px job answer|go|stop JOB (job.py runs the engine with its interpreter)
RULES = {"all": "every inspector accepts", "majority": "more than half of the inspectors accept",
         "any": "at least one inspector accepts"}


def wrap(text: str, width: int = 34) -> str:
    """A label on several short lines, so that boxes side by side stay narrow and the picture readable."""
    import textwrap
    return "\n".join(textwrap.fill(part, width, break_long_words=False) for part in str(text).split("\n"))


def q(text: str) -> str:
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def label(catalogue: dict, model: str) -> str:
    return catalogue["models"][model]["label"]


def model_words(node: dict, catalogue: dict) -> str:
    m = catalogue["models"][node["model"]]
    return (f"{m['label']} {ROUTES[node['route']]} {ACCOUNTS[node['account']]}"
            + ("" if m.get("attested") else " (this route is not yet attested)"))


def account_lines(g: dict) -> list:
    """How the account of each route this plan uses is established, so that the principal sees before approving which
    accounts are observed and which are the home's configured association (and whether this home accepts that)."""
    out = []
    for r in dict.fromkeys(n["route"] for n in g["nodes"]):
        cfg, acct = home.route(r), home.account_of(r)
        accepts = ("this home accepts that (engine.json: accept_configured_association)" if
                   cfg.get("accept_configured_association") is True else
                   "this home does not accept that, so such a run fails its account check")
        if r == "hermes-opus":
            labels = ", ".join(sorted(cfg.get("signins") or {})) or "any other sign-in"
            out.append(f"{r} ({acct}): observed when Hermes serves through its claude_code sign-in (the default Claude "
                       f"login, read before and after the run). Through {labels}, the account is the home's configured "
                       f"association of that sign-in, not an observed login; {accepts}.")
        elif r == "claude-fable":
            out.append(f"{r} ({acct}): observed: the Claude profile's login (email and organisation), read before and "
                       "after the run, must be the same both times and match this account's identity.")
        else:
            ident = (home.accounts().get(acct) or {}).get("identity") or {}
            out.append(f"{r} ({acct}): " + ("observed: Codex's session record must name the account id engine.json "
                                            "gives this account." if ident.get("account_id") else
                                            f"a configured association: engine.json names no account id for {acct}, "
                                            f"so Codex's record shows an OpenAI login but not which account it is; {accepts}."))
    return out


def when_words(iso: str) -> str:
    """An ISO time (the planner's planned_at) as the page says it: "on 15 January 2030 at 09:05 UTC"."""
    import datetime as dt
    try:
        t = dt.datetime.fromisoformat(iso).astimezone(dt.timezone.utc)
    except ValueError:
        return f"at {iso}"
    return f"on {t.day} {t:%B %Y} at {t:%H:%M} UTC"


def minutes(seconds) -> str:
    """A piece's time limit as the principal reads it: "30 minutes", "1 hour 30 minutes"."""
    m = round(float(seconds) / 60)
    h, m = divmod(m, 60)
    return " ".join(x for x in (f"{h} hour{'s' * (h != 1)}" if h else "", f"{m} minute{'s' * (m != 1)}" if m or not h else "") if x)


def rule_words(rule) -> str:
    return RULES.get(rule, f"at least {rule} inspectors accept")


def panel_name(gid: str) -> str:
    return f"the review panel '{gid}'"


def d2(g: dict, catalogue: dict) -> str:
    s = G.Shape(g)
    path = lambda i: f"{s.group_of[i]}.{i}" if i in s.group_of else i  # D2's path to a node inside a group
    delivered = set(g.get("delivers") or [])
    # A delivered piece says so in its own box (the files are listed under the picture), instead of one arrow
    # per file into a single oval, which spread a plan with many deliveries across thousands of pixels.
    box = lambda n: q(wrap(f"{n['purpose']}\n{n['seat']} · {label(catalogue, n['model'])}"
                           + (f"\n→ delivered to you: {n['deliverable']['name']}" if n["id"] in delivered else "")))
    lines = ["direction: down", "classes: {loop: {style: {stroke-dash: 4; stroke: \"#b58900\"}}}"]
    for n in g["nodes"]:
        if n["id"] not in s.group_of:
            lines.append(f"{n['id']}: {box(n)}")
    for gid, x in s.groups.items():
        policy = g["settings"]["failure_policy"][gid]
        if "for_each" in x:
            fe = x["for_each"]
            title = f"For each {fe['item']} that {fe['from']} finds (at most {fe['max_items']}): {x['purpose']}"
        elif "accept_rule" in x:
            title = f"Review panel: {x['purpose']} (accepts when {rule_words(x['accept_rule'])})"
        else:
            title = f"{x['purpose']} (in parallel; if a branch fails: {policy})"
        lines.append(f"{gid}: {q(wrap(title, 60))} {{")
        lines += [f"  {b}: {box(s.nodes[b])}" for b in s.members(gid)]
        lanes = s.lanes[gid] if gid in s.lanes else []
        if len(lanes) > 4 and all(len(l) == 1 for l in lanes):  # many pieces side by side are stacked in rows
            lines.append(f"  grid-columns: {math.ceil(len(lanes) / math.ceil(len(lanes) / 4))}")
            lines.append("  grid-gap: 24")
        lines.append("}")
    loops = {(l["from"], l["to"]): l for l in g.get("loops") or []}
    conditional = {e["from"] for e in s.edges if e.get("when")}
    for e in s.edges:
        text = G.edge_words(e) if e.get("when") else ("otherwise" if e["from"] in conditional else "")
        loop = loops.get((e["from"], e["to"]))
        if loop:
            text += f", at most {loop['max_rounds']} rounds"
        lines.append(f"{path(e['from'])} -> {path(e['to'])}" + (f": {q(wrap(text, 28))}" if text else "") + (" {class: loop}" if loop else ""))
    for gid, t in s.if_none.items():
        lines.append(f"{gid} -> {path(t)}: {q('if none are found')}")
    for d in g.get("delivers") or []:
        lines.append(f"{path(d)}.style.double-border: true")
    return "\n".join(lines) + "\n"


def render(text: str, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "graph.d2").write_text(text)
    d2 = home.d2()
    if not d2:
        raise RuntimeError("no d2 program to draw the picture: name it in the home's engine.json (\"d2\") or put it on PATH")
    subprocess.run([d2, "--layout", "dagre", str(folder / "graph.d2"), str(folder / "graph.svg")],
                   check=True, capture_output=True, text=True)
    return folder / "graph.svg"


def estimate(g: dict) -> tuple[float, float]:
    """Minutes of agent work along the longest path: low if every condition takes the shorter way and every loop runs
    once; high if every place runs as often as the loops allow (G.most_runs, and G.lane_runs inside a branch). A
    for-each counts its most items."""
    s = G.Shape(g)
    est = lambda i: s.nodes[i]["estimate_minutes"]
    inside = G.lane_runs(g)

    def weight(p, high=False):
        if p not in s.groups:
            return est(p)
        lanes = max(sum(est(n) * (inside.get(n, 1) if high else 1) for n in lane) for lane in s.lanes[p])
        fe = s.groups[p].get("for_each")
        return lanes * (math.ceil(fe["max_items"] / fe.get("at_once", fe["max_items"])) if fe else 1)

    fwd, times = s.succ(s.main, forward=True), G.most_runs(g)  # the driver's own round rule
    longest = lambda p, w: w(p) + max((longest(n, w) for n in fwd.get(p, [])), default=0)
    return longest(g["start"], weight), longest(g["start"], lambda p: weight(p, True) * times[p])


def checkpoint_page(g: dict, catalogue: dict, report: dict, folder: Path, version: str = "v1",
                    replan: dict | None = None, run: str = "RUN") -> Path:
    svg = re.sub(r"^<\?xml[^>]*>\s*", "", render(d2(g, catalogue), folder).read_text())
    e = lambda t: html.escape(str(t))
    s = G.Shape(g)
    nodes, groups = s.nodes, s.groups
    who = lambda i: f"{i} ({nodes[i]['seat']}, {label(catalogue, nodes[i]['model'])})"
    # A read that only a loop's back edge brings in comes from the previous round (absent in the first).
    fwd = s.succ(s.main, forward=True)
    earlier = lambda r, n: s.lane_of.get(r) == s.lane_of.get(n) and s.lane_of.get(r) is not None or s.pos(n) in G.reach(s.pos(r), fwd)
    inspectors = G.inspectors(s)  # the checker's own rule for who inspects what
    resume = f"To go on once the cause is fixed, run: {CMD} go {run}"

    rows = []
    for n in g["nodes"]:
        uses = [f"{e(x)} <span class='{'ok' if catalogue.get(k, {}).get(x) == 'verified' else 'no'}'>"
                f"{ {'verified': 'verified', None: 'not in the catalogue'}.get(catalogue.get(k, {}).get(x), 'not verified')}</span>"
                for k in ("skills", "tools") for x in n.get(k, [])]
        late = lambda r: "" if earlier(r, n["id"]) else " (from the previous round, if any)"
        reads = [f"{e(r)}: {e(nodes[r]['deliverable']['name'])}{late(r)}" if r in nodes else
                 f"{e(r)}: every branch's deliverable{late(r)}" if r in groups else f"material: {e(r)}"
                 for r in n.get("reads", [])]
        insp = n.get("inspected_by")
        if insp in groups:
            checked = f"{e(panel_name(insp))}, accepting when {rule_words(groups[insp]['accept_rule'])}"
        elif insp:
            same = catalogue["models"][nodes[insp]["model"]]["provider"] == catalogue["models"][n["model"]]["provider"]
            checked = (f"{e(insp)}: {e(nodes[insp]['seat'])}, {e(model_words(nodes[insp], catalogue))}"
                       + (" <b>(allowance exception: same provider)</b>" if same else ""))
        elif n["id"] in inspectors:
            checked = ("this is an inspection; <b>advisory</b>: its verdict is reported to you and not acted on"
                       if n.get("advisory") else "this is an inspection")
        else:
            checked = f"not inspected: {e(n.get('not_inspected_because', ''))}"
        where = f" (in {e(s.group_of[n['id']])})" if n["id"] in s.group_of else ""
        limit = n.get("deadline_seconds") or (g.get("settings") or {}).get("deadline_seconds") or G.DEFAULT_DEADLINE
        own = " (its own)" if n.get("deadline_seconds") else " (the plan's default)"
        rows.append(f"<tr><td><b>{e(n['id'])}</b>{where}<br>{e(n['purpose'])}</td>"
                    f"<td>{e(n['seat'])}</td><td>{e(model_words(n, catalogue))}</td><td>{'<br>'.join(uses) or 'none'}</td>"
                    f"<td>{'<br>'.join(reads) or 'nothing'}</td><td><b>{e(n['deliverable']['name'])}</b><br>Done when: "
                    f"{e(n['deliverable']['done'])}</td><td data-limit='{limit}'>{minutes(limit)}{own}</td>"
                    f"<td>{checked}</td></tr>")

    # -- who judges each condition, and what happens when a loop runs out or a branch fails -------------------------
    judges = []
    for ed in s.edges:
        if not ed.get("when"):
            continue
        src, w = ed["from"], ed["when"]
        if src in groups and "accept_rule" in groups[src]:
            by = (f"{panel_name(src)} ({', '.join(who(m) for m in s.members(src))}); it accepts when "
                  f"{rule_words(groups[src]['accept_rule'])}. Each inspector must give a verdict; "
                  + G.branch_loss(g, src)[1])
        elif src in groups:
            by = (f"each branch of {src} ({', '.join(who(m) for m in s.members(src))}) reports it; a branch that did "
                  "not finish also counts as more needed")
        else:
            by = {"choice": f"{who(src)} chooses one of {', '.join(nodes[src].get('choices', []))}",
                  "verdict": f"{who(src)} gives the verdict (accept, revise or reject)"}.get(w, f"{who(src)} reports it")
        judges.append(f"<li><b>{e(src)} → {e(ed['to'])}, {e(G.edge_words(ed))}</b>: judged by {e(by)}. "
                      "The engine only reads that answer.</li>")
    for p in G.inspections(s):  # an inspection whose verdict no condition reads is marked advisory, and said so
        x = groups.get(p) or nodes[p]
        if x.get("advisory"):
            what = panel_name(p) if p in groups else who(p)
            looked_at = ", ".join(G.looked_at(s, p)) or "the work"
            judges.append(f"<li data-advisory='{e(p)}'><b>{e(what)} is advisory</b>: it inspects {e(looked_at)}, and "
                          "its verdict is reported to you and not acted on: no step of the plan depends on it.</li>")
    judges.append("<li>Whatever the plan does with a verdict: if an inspection on the path the run takes did not "
                  "accept, the run ends \"ended without acceptance\" and names it, its verdict and where its report "
                  "is, first in the delivery report.</li>")
    runs_out, most = [], G.most_runs(g)  # the driver's own round rule (G.loop_rounds)
    for l in g.get("loops") or []:
        edge = next(x for x in s.edges if (x["from"], x["to"]) == (l["from"], l["to"]))
        what = G.loop_limit(g, l)  # the driver's own words for it (a loop inside a branch ends that branch)
        runs_out.append(f"<li><b>{e(l['id'])}</b>: {e(l['from'])} can send the work back to {e(l['to'])} at most "
                        f"{l['max_rounds'] - 1} times ({l['max_rounds']} rounds of {e(l['to'])}). If {e(l['from'])} still "
                        f"answers \"{e(G.edge_words(edge))}\" after that, the loop stops and {e(what)}."
                        + (f" More than ten rounds because: {e(l['reason'])}" if l.get("reason") else "") + "</li>")
    by_target = {}
    for l in g.get("loops") or []:
        by_target.setdefault(l["to"], []).append(l)
    for t, ls in by_target.items():
        if len(ls) > 1:
            runs_out.append(f"<li><b>{e(' and '.join(l['id'] for l in ls))} share {e(t)}</b>: each sends the work back "
                            f"to {e(t)}. Going back by one does not restart the other's count, so each limit holds for "
                            f"the whole run from the moment {e(t)} is first reached, and {e(t)} runs at most "
                            f"{most.get(s.pos(t), 1)} times in all (once, plus "
                            f"{' plus '.join(str(l['max_rounds'] - 1) + ' from ' + l['from'] for l in ls)}).</li>")
    for inner in g.get("loops") or []:
        for outer in g.get("loops") or []:
            if (inner["to"] != outer["to"] and inner["from"] in s.places and outer["from"] in s.places
                    and G.loop_body(s, inner) < G.loop_body(s, outer)):
                runs_out.append(f"<li><b>{e(inner['id'])} lies inside {e(outer['id'])}</b>: its count starts afresh "
                                f"each time {e(outer['id'])} goes round, so {e(inner['to'])} runs at most "
                                f"{most.get(s.pos(inner['to']), 1)} times in all.</li>")
    inside = {n: k * most.get(s.group_of[n], 1) for n, k in G.lane_runs(g).items() if k > 1}  # loops in a branch
    per = lambda n: (f" for each {groups[s.group_of[n]]['for_each']['item']}" if "for_each" in groups[s.group_of[n]]
                     else "")
    if any(v > 1 for v in most.values()) or inside:
        runs_out.append("<li>At most, in all: " + e(", ".join(
            [f"{p} {n} times" for p, n in sorted(most.items()) if n > 1]
            + [f"{n} {k} times{per(n)}" for n, k in sorted(inside.items())])) + ".</li>")
    failing = []
    for gid, x in groups.items():
        count = (f"one branch per {x['for_each']['item']} that {x['for_each']['from']} lists when it runs "
                 f"(at most {x['for_each']['max_items']}{', ' + str(x['for_each']['at_once']) + ' at a time' if x['for_each'].get('at_once') else ''})"
                 if "for_each" in x else f"{len(s.lanes[gid])} {'inspectors' if 'accept_rule' in x else 'branches'}")
        halts, words = G.branch_loss(g, gid)  # the driver's own rule
        lines = [f"{words}.", "If every branch fails, the run stops there and nothing after it runs."]
        if "for_each" in x:  # what the driver says for an empty list and for too many, word for word
            fe = x["for_each"]
            lines.append(f"If {fe['from']} lists no {fe['item']}s, the run says: \"{G.items_outcome(g, gid, [])[1]}\".")
            lines.append(f"If it lists more than {fe['max_items']}, the run says: "
                         f"\"{G.items_outcome(g, gid, [None] * (fe['max_items'] + 1))[1]}\", and waits for a new plan.")
        lines.append(f"Wherever the run stops and waits for you: {resume[0].lower() + resume[1:]}.")
        failing.append(f"<li><b>{e(gid)}</b> ({e(count)}): " + " ".join(e(l) for l in lines) + "</li>")
    unchecked = [f"<li><b>{e(i)}</b>: {e(nodes[i]['not_inspected_because'])}</li>" for i in G.uninspected(s)]
    seats = catalogue.get("seats", {})
    seat_lines = []
    for name in dict.fromkeys(n["seat"] for n in g["nodes"]):
        on = [n for n in g["nodes"] if n["seat"] == name]
        two = (f" Here {name} appears on {len({n['model'] for n in on})} models, as separate agents: "
               + ", ".join(f"{n['id']} on {label(catalogue, n['model'])}" for n in on) + "."
               if len({n["model"] for n in on}) > 1 else "")
        seat_lines.append(f"<li><b>{e(name)}</b>: {e(seats.get(name, 'A combination assembled for this job.') + two)}</li>")

    low, high = estimate(g)
    st = g.get("settings") or {}
    unmet = list(g.get("unmet") or []) + report["notes"]
    exc = st.get("allowance_exception")
    settings = [f"Record: {'hash ledger (every step verifiable)' if st.get('ledger') == 'on' else 'ordinary run record, no hash ledger'}",
                f"Each piece has {st.get('deadline_seconds', G.DEFAULT_DEADLINE) / 60:g} minutes unless its row says otherwise",
                (f"Allowance exception for {e(exc['provider'])}: {e(exc['reason'])}" if exc else
                 "Allowance exception: none; every inspection is on a different provider from the work")]
    p, r = g["planner"], g["plan_review"]
    planned = (f"Planned by {p['seat']} on {label(catalogue, p['model'])} ({p['model']}), "  # who and when
               + (f"finished {when_words(p['planned_at'])}." if isinstance(p.get("planned_at"), str) else
                  "at a time the plan does not say."))
    for x in p.get("revised") or []:  # each revision, from its own fields, never from planned_at
        planned += (f" Revised by {x['seat']} on {label(catalogue, x['model'])} ({x['model']}) "
                    f"{when_words(x['revised_at'])}" + (f": {x['why'].rstrip('.')}." if x.get("why") else "."))
    plan = (f"Planned by {e(p['seat'])} on {e(label(catalogue, p['model']))}. "
            + (f"Reviewed before you by {e(label(catalogue, r['model']))}, which {e(r['note'].rstrip('.'))}." if r["status"] == "reviewed"
               else f"Not reviewed by the other frontier model ({e(r['note'])}), so you are its reviewer."))
    kept = ""
    if replan:
        def li(xs):
            counts = {}
            for x in xs:
                counts[x] = counts.get(x, 0) + 1
            return e(", ".join(f"{x} ({n} rounds)" if n > 1 else x for x, n in counts.items()) or "nothing")
        kept = (f"<h2>After the re-plan</h2><ul><li data-replan='keep'>Kept, not run again: {li(replan['keep'])}</li>"
                f"<li data-replan='run'>Runs again first: {li(replan['run'])}</li>"
                f"<li data-replan='maybe'>May run after that, depending on what those produce: {li(replan['then_maybe'])}</li>"
                f"<li data-replan='dropped'>No longer in the plan: {li(replan.get('dropped', []))}</li></ul>"
                "<p>Worked out with the same rule the engine uses to reuse finished work. Your earlier approval does "
                "not carry over.</p>")
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Checkpoint {e(version)}: {e(g['objective'])}</title>
<style>body{{font:15px/1.45 -apple-system,Helvetica,sans-serif;max-width:1200px;margin:2em auto;padding:0 1em;color:#222}}
table{{border-collapse:collapse;width:100%;font-size:13px}}th,td{{border:1px solid #ccc;padding:6px;vertical-align:top;text-align:left}}
th{{background:#f3f3f3}}.ok{{color:#176f2c}}.no{{color:#a33}}.pic svg{{max-width:100%;height:auto}}pre{{font-size:12px;white-space:pre-wrap}}
.answer{{background:#f6f8fa;border:1px solid #ccd;padding:.6em 1em}}</style>
</head><body>
<h1>Checkpoint {e(version)}: {e(g['objective'])}</h1>
<p id="planned"><b>{e(planned)}</b></p>
<p>Job <b>{e(g['job'])}</b>, returned to {e(g.get('doorway', 'the doorway that started it'))}. This is the one checkpoint:
the breakdown below, before any piece of work starts. Nothing has been sent. {plan}</p>
<div class="answer" id="answer"><b>Your answer.</b> Today there is one way to answer: run one of these commands. They
run the engine in {e(ENGINE)}, the one that will run this plan, with its own interpreter.
<br><code>{e(CMD)} answer {e(run)} {e(version)} approve</code>
<br><code>{e(CMD)} answer {e(run)} {e(version)} send back</code> followed by your comments in words
<br><code>{e(CMD)} answer {e(run)} {e(version)} stop</code>
<br>After an approval the work starts with <code>{e(CMD)} go {e(run)}</code>. To stop the run at any time after you
approve it, while it runs too: <code>{e(CMD)} stop {e(run)}</code> (once you have approved, <code>answer {e(run)}
{e(version)} stop</code> does exactly the same). Answering through a
doorway comes later. You do not edit the graph, and you never type a hash: the record binds your answer to exactly
this version. An answer for any other version is refused and set aside. If the plan changes, it comes back as a new
version, and this answer no longer counts.</div>
<div class="pic">{svg}</div>
<p id="delivered"><b>Delivered to you at the end:</b></p><ul>{''.join(f"<li>{e(nodes[d]['deliverable']['name'])}, from {e(d)}</li>" for d in g.get('delivers') or []) or '<li>Nothing.</li>'}</ul>
<p id="legend"><b>How to read the picture.</b> A solid arrow: then. An arrow with words: only if that condition holds
(who judges it is below). A gold dashed arrow: a review loop going back, with its round limit. A box with a double
border, its last line "delivered to you": its deliverable comes to you at the end (listed under the picture). A box holding several pieces: they run at the same time and all finish before anything after the box
starts; a "for each" box makes one copy of its pieces per item found at run time; a review panel box holds inspectors
who decide together.</p>
<p><b>Time estimate:</b> about {low:g} minutes of agent work if every review accepts the first time, up to {high:g}
minutes if every loop uses all its rounds (parallel branches count once; the longer path at each condition).</p>
<h2>What the plan could not satisfy, and warnings</h2><ul>{''.join(f'<li>{e(u)}</li>' for u in unmet) or '<li>Nothing.</li>'}</ul>
{kept}
<h2>Who judges each condition</h2><ul>{''.join(judges) or '<li>There are no conditions.</li>'}</ul>
<h2>When a review loop runs out</h2><ul>{''.join(runs_out) or '<li>There are no loops.</li>'}</ul>
<h2>If a branch fails</h2><ul>{''.join(failing) or '<li>There are no parallel groups.</li>'}</ul>
<h2>Pieces nobody inspects, and why</h2><ul>{''.join(unchecked) or '<li>None: every piece is inspected.</li>'}</ul>
<h2>Seats in this plan</h2><ul>{''.join(seat_lines)}</ul>
<h2>Settings</h2><ul>{''.join(f'<li>{x}</li>' for x in settings)}</ul>
<h2>How each account is established</h2><ul id="accounts">{''.join(f'<li>{e(x)}</li>' for x in account_lines(g))}</ul>
<h2>The pieces of work</h2>
<table><tr><th>Piece of work</th><th>Seat or bundle</th><th>Model and account</th><th>Skills and tools</th><th>Reads</th>
<th>Deliverable</th><th>Time limit</th><th>Checked by</th></tr>
{''.join(rows)}</table>
<p class="answer">Your answer, once more: <code>{e(CMD)} answer {e(run)} {e(version)} approve</code>,
<code>{e(CMD)} answer {e(run)} {e(version)} send back</code> with your comments, or
<code>{e(CMD)} answer {e(run)} {e(version)} stop</code>. Once approved, it is stopped with
<code>{e(CMD)} stop {e(run)}</code>.</p>
<details><summary>The graph as the planner wrote it</summary><pre>{e(json.dumps(g, indent=1, ensure_ascii=False))}</pre></details>
</body></html>
"""
    (folder / "checkpoint.html").write_text(page, encoding="utf-8")
    return folder / "checkpoint.html"


if __name__ == "__main__":
    g, cat = (json.loads(Path(p).read_text()) for p in sys.argv[1:3])
    report = G.check(g, cat)
    if not report["ok"]:
        sys.exit("refused: " + "; ".join(report["refusals"]))
    print(checkpoint_page(g, cat, report, Path(sys.argv[3])))
