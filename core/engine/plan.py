"""The planner's tools: five verbs, each answering in plain words (or JSON with --json, which carries the same words
under "words"). They are `px job catalogue | check | dry-run | show | submit` (job.py hands them here):

    catalogue [WORDS ...] [--kind bundles|skills|tools|models|routes|graphs] [--read NAME] [--rebuild] [--json]
    check   PLAN.json [--json]   the engine's checker and the planner's own rules; every problem stated
    dry-run PLAN.json [--json]   what runs first, in parallel and after; the estimate; most runs per piece
    show    PLAN.json [--json]   the checkpoint page the principal will see, rendered from the draft
    submit  PLAN.json [--id ID] [--json]   a new job under {state}/jobs/ in the home, at its checkpoint, waiting for the principal's
                                 answer, with the real launchers in place; it starts no agent (only the principal's approval and a go do)

A plan is the engine's graph (graph.py docstring), plus two optional keys the planner adds:
  "materials": {"materials/<file>": "<absolute path of the principal's file>"}   what a read of "materials/<file>" is; submit copies
                                                                    each file into the run folder, so the run reads a copy.
                Every entry is checked before any file is opened, used by a piece or not (material_problems):
                its name stays under materials/, so a copy never lands on the engine's own records; no two names are
                one file here; its file is a regular file with one name, and neither as written nor as resolved is it
                a file no agent may open (home.protected). One problem refuses the plan, and nothing is read or copied.
  "planner": {..., "planned_at": "<ISO time>"}   when the plan was made; the principal's page says it near the top. Submit adds the
                                                 time of submission when the plan does not say.
The planner's own rules, on top of the engine's checker (each a refusal unless it says note):
  - a piece whose model cannot run on its route and account now (not reachable when the catalogue was built);
  - a planner, or a plan reviewer, on a model that cannot run now; a plan marked not reviewed while the other frontier
    model (on another provider) can run;
  - a tool that is not in the catalogue, that is missing or parked, or whose effect is to send (nothing is sent without
    the principal); a seat that was retired (its role's old name);
  - an allowance exception while another provider can run;
  - a read of a material that is neither a node, nor a group, nor named in "materials" with a file that exists;
  - notes: a seat that is not a catalogue bundle (a new combination); a skill outside its bundle; the hash ledger on;
    a planner model that is not one of the principal's planning models; a plan of one piece.
The catalogue is generated from the home into {state}/engine/catalogue.json (catalogue.py build), never kept in the
tree; submit rebuilds it first, so reachability is checked again at the moment the plan goes to the principal.
"""
from __future__ import annotations

import datetime as dt, hashlib, json, os, re, shutil, stat, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = HERE  # the engine and the planner's tools share one folder
sys.path.insert(0, str(HERE))  # -I leaves this file's own folder off the path
import home  # noqa: E402
CATALOGUE = home.engine_state() / "catalogue.json"  # generated from the home at run time, never in the tree
RUNS, SCRATCH = home.jobs(), home.engine_state() / "scratch"
import graph as G  # noqa: E402
import launch  # noqa: E402
import picture  # noqa: E402

FORBIDDEN = home.FORBIDDEN_PARTS  # the list lives in home.py, beside the home's own never_open


def source_problem(src: str) -> str:
    """Why a file may not be handed to an agent, or "": not an absolute path, a file no agent may open (as written or
    as resolved), missing, not a regular file, or a file with more than one name (another of its names could be a
    protected one, and cannot be checked). Uses stat and readlink only: the file is never opened."""
    if not isinstance(src, str) or not src.startswith("/"):
        return "it must be an absolute path to a file"
    if why := home.protected(src):
        return f"no agent may open it: {why}"
    try:
        st = os.stat(src)
    except OSError:
        return "its file does not exist"
    if not stat.S_ISREG(st.st_mode):
        return "it is not a regular file"
    if st.st_nlink != 1:
        return (f"it has {st.st_nlink} hard links, so it is also a file under another name that cannot be checked; "
                "copy it to a file of its own")
    return ""


def material_problems(g: dict) -> list:
    """Every entry of "materials", used by a piece or not, before anything is opened or copied."""
    mats = g.get("materials")
    if mats is None:
        return []
    if not isinstance(mats, dict):
        return ['"materials" must be an object: {"materials/<file>": "<absolute path>"}']
    out, seen = [], {}
    for key, src in mats.items():
        parts = key.split("/") if isinstance(key, str) else []
        if not (len(parts) >= 2 and parts[0] == "materials" and all(x not in ("", ".", "..") for x in parts[1:])
                and not any(ord(ch) < 32 or ch == "\\" for ch in key)):
            out.append(f"materials: {key!r} must be a name under materials/, such as materials/<file>, with no '.', "
                       "'..' or empty part, so that its copy stays in the run's materials folder and never lands on "
                       "the engine's own records. Fix: rename it.")
            continue
        if key.lower() in seen:
            out.append(f"materials: {key!r} and {seen[key.lower()]!r} would be one file on this machine (names that "
                       "differ only in case). Fix: give each material its own name.")
            continue
        seen[key.lower()] = key
        if why := source_problem(src):
            out.append(f"materials: {key} is {src!r}: {why}. Every entry is copied, whether a piece reads it or not. "
                       "Fix: take it out, or name a file that may be read.")
    return out


def load_catalogue(rebuild: bool = False) -> dict:
    """The catalogue, built from the home now if there is none yet (or when asked)."""
    if rebuild or not CATALOGUE.is_file():
        import catalogue as C
        return C.build()
    return json.loads(CATALOGUE.read_text())


def route_models() -> dict:
    """Which models each route runs (the real launchers' own rule, as the catalogue records it)."""
    import catalogue as C
    return {r: list(x["models"]) for r, x in C.RUNS_ON.items()}


def sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ---- check --------------------------------------------------------------------------------------------------------
def permission(cat: dict, provider: str) -> dict:
    """The principal's standing permission for a provider, as the settings state it (catalogue standing.permissions)."""
    return ((cat.get("standing") or {}).get("permissions") or {}).get(provider) or {}


def covers(cat: dict, provider: str, use: str) -> bool:
    """Whether the principal's permission covers this use of a provider. The scope is in the settings, not here: a
    provider with no entry needs none; "permitted": false withholds every use; "not_for": [uses] withholds those.
    Uses named today: "plan_review"."""
    p = permission(cat, provider)
    return p.get("permitted", True) is not False and use not in (p.get("not_for") or [])


def planner_rules(g: dict, cat: dict, base: Path | None = None) -> tuple[list, list]:
    """The planner's own rules: (refusals, notes), each in plain words with what to do about it."""
    refusals, notes = [], []
    no = refusals.append
    models, tools, bundles = cat.get("models", {}), cat.get("tools", {}), cat.get("bundles", {})
    tool_details = cat.get("tool_details", {})
    retired = {old: name for name, b in bundles.items() for old in b.get("formerly", [])}
    by_role = {b["role"]: name for name, b in bundles.items()}
    shape = G.Shape(g)

    def reachable(model, route, account):
        for r in (models.get(model) or {}).get("runs_on", []):
            if (r.get("route"), r.get("account")) == (route, account):
                return r.get("reachable", False), r.get("why", "")
        return None, ""

    for n in g.get("nodes") or []:
        if not isinstance(n, dict):
            continue
        nid = n.get("id")
        ok, why = reachable(n.get("model"), n.get("route"), n.get("account"))
        if ok is False:
            no(f"node {nid}: {models[n['model']]['label']} {launch.ROUTES.get(n['route'], n['route'])} "
               f"{launch.ACCOUNTS.get(n['account'], n['account'])} cannot run now ({why}). Fix: give this piece a "
               "model that can run now, or take it out and say in unmet what it needed and why it is missing.")
        for t in n.get("tools") or []:
            st = tools.get(t)
            if st is None:
                no(f"node {nid}: tool {t!r} is not in the catalogue. Fix: name the tool by its interface name from "
                   "the catalogue (plan.py catalogue WORDS), or, if what the piece needs does not exist, leave it off "
                   "and say so in unmet.")
            elif st in ("missing", "parked"):
                no(f"node {nid}: tool {t} is {st} on this machine ({(tool_details.get(t) or {}).get('implementation', '')}). "
                   "Fix: take it off this piece and say in unmet what the piece lacks without it.")
            if (tool_details.get(t) or {}).get("effect") == "send":
                no(f"node {nid}: tool {t} sends. Nothing is sent without the principal, and no plan may change that. Fix: plan "
                   "a draft for the principal instead, and leave the sending to the principal.")
        seat = n.get("seat")
        if isinstance(seat, str):
            if seat in retired:
                no(f"node {nid}: seat {seat} was retired; the role is now {retired[seat]}. Fix: use {retired[seat]}.")
            elif seat in by_role:
                notes.append(f"node {nid}: seat {seat} is a role's id; its seat name is {by_role[seat]}.")
            elif seat not in bundles:
                notes.append(f"node {nid}: seat {seat!r} is not a catalogue bundle, so it is a new combination for "
                             "this job (its skills, tools and model are as this node says).")
            else:
                extra = [s for s in n.get("skills") or [] if s not in bundles[seat]["skills"]]
                if extra:
                    notes.append(f"node {nid}: {seat}'s bundle does not hold {', '.join(extra)}; this piece combines "
                                 "them with it for this job.")
        for s in n.get("skills") or []:
            if str(cat.get("skills", {}).get(s, "")).startswith("held"):
                notes.append(f"node {nid}: skill {s} is held (not released); the agent may not have it.")
            # Decided by what the skill declares, not by a guess at its text. A skill whose frontmatter needs
            # the parallel-agents capability has other agents do its work (core/contracts/skill.md); a piece is one
            # agent that works by itself and writes only in its work folder, so it could not carry that skill out.
            if "parallel-agents" in ((cat.get("skill_details") or {}).get(s) or {}).get("capabilities", []):
                no(f"node {nid}: skill {s} needs other agents (its frontmatter declares needs.capabilities: "
                   "parallel-agents), but a piece is one agent that works by itself. Fix: put the agents it needs in "
                   "the plan as pieces of their own (and their synthesis as a later piece), or give this piece a "
                   "bounded instruction in its purpose and no such skill.")
        for r in n.get("reads") or []:
            if not isinstance(r, str) or r in shape.nodes or r in shape.groups or G.ID.fullmatch(r):
                continue  # nodes, groups and id-like names are the engine checker's business
            if r.startswith("/"):  # an absolute read is read where it is: the same rule as a material
                if why := source_problem(r):
                    no(f"node {nid}: reads {r!r}: {why}. Fix: take it out, or name a file that may be read.")
            elif not (g.get("materials") or {}).get(r):
                no(f"node {nid}: reads {r!r}, but the plan does not say which file that is. Fix: add it to "
                   "\"materials\": {\"" + r + "\": \"<absolute path>\"}, or read an earlier piece by its id.")
            # a read named in "materials" is checked with every other entry, below (material_problems)
    # planner and plan review
    seat_cfg, frontier = cat.get("planning_seat") or {}, cat.get("frontier_models") or []
    p, rv = g.get("planner") or {}, g.get("plan_review") or {}
    pm = p.get("model")
    if pm in models and not models[pm].get("reachable_now"):
        no(f"planner: {models[pm]['label']} cannot run now ({models[pm].get('why')}), so it cannot have planned this.")
    if pm in models and pm not in seat_cfg.get("models", []):
        notes.append(f"planner: planned on {models[pm]['label']}, which is not one of the principal's planning models "
                     f"({', '.join(models[m]['label'] for m in seat_cfg.get('models', []) if m in models)}).")
    if rv.get("status") == "reviewed" and rv.get("model") in models and not models[rv["model"]].get("reachable_now"):
        no(f"plan_review: {models[rv['model']]['label']} cannot run now, so it cannot have reviewed this plan. Fix: "
           "say not_available, and why, so that the principal knows they are the reviewer.")
    if rv.get("status") == "not_available" and pm in models:
        others = [m for m in frontier if m in models and models[m]["provider"] != models[pm]["provider"]
                  and models[m].get("reachable_now")]
        # The principal's permission for a provider may leave out some uses (settings: permissions.<provider>.not_for);
        # a model the principal has not permitted for a plan review cannot be asked for one, so they are the reviewer.
        held = [m for m in others if not covers(cat, models[m]["provider"], "plan_review")]
        others = [m for m in others if m not in held]
        if held:
            why = permission(cat, models[held[0]]["provider"]).get("not_for_words")
            notes.append(f"plan_review: {models[held[0]]['label']} can run, but the principal's permission for "
                         f"{models[held[0]]['provider']} does not cover a plan review"
                         + (f" ({why.rstrip('.')})" if why else "") + ", so the plan is not reviewed and the principal is its reviewer.")
        if others:
            no(f"plan_review: {models[others[0]]['label']} (the other frontier model) can run now, so it should review "
               "the plan before the principal sees it. Fix: have it reviewed, then say reviewed with its note.")
    # allowance exception
    exc = (g.get("settings") or {}).get("allowance_exception")
    if isinstance(exc, dict) and exc.get("provider"):
        others = sorted({m["provider"] for m in models.values() if m.get("reachable_now") and m["provider"] != exc["provider"]})
        if others:
            no(f"settings.allowance_exception: {exc['provider']} is named, but {', '.join(others)} can run now; the "
               "exception is only for when the other provider cannot. Fix: put the inspections on that provider.")
    if (g.get("settings") or {}).get("ledger") == "on":
        notes.append("The hash ledger is on: that is for a serious research run only; say why in the objective.")
    # The engine's own checker refuses an unread inspection that is not marked advisory, an
    # undeclared verdict, a loop that goes back along no forward path, and a name outside the name rule, each
    # with its fix; the planner does not repeat those rules here. One planner note: when a plan says when it was made.
    if not isinstance(p.get("planned_at"), str):
        notes.append("planner: no \"planned_at\" (when the plan was made, as an ISO time); submit adds the time of "
                     "submission, and the principal's page says it near the top.")
    if len(g.get("nodes") or []) == 1:
        notes.append("A plan of one piece: if the task is truly one step, no workflow is needed; say so instead.")
    refusals += material_problems(g)
    return refusals, notes


def material_notes(g: dict) -> list:
    """The same warning the driver adds at submit (Run.with_materials), for a draft that has no run folder yet."""
    shape, mats = G.Shape(g), g.get("materials") or {}
    missing = sorted({r for n in g.get("nodes") or [] if isinstance(n, dict) for r in n.get("reads", [])
                      if isinstance(r, str) and r not in shape.nodes and r not in shape.groups
                      and not (Path(r).is_file() if r.startswith("/") else Path(mats.get(r) or "/nonexistent").is_file())})
    return [f"Material not found: {m} (a piece that reads it will fail)" for m in missing]


def shape_problems(g: dict) -> list:
    """Malformed pieces the engine's checker would trip over, stated plainly before it runs."""
    out = []
    for e in g.get("edges") or []:
        if not isinstance(e, dict):
            out.append(f"edge {e!r} must be an object such as {{\"from\": \"a\", \"to\": \"b\"}}")
            continue
        if "when" in e and not isinstance(e["when"], str):
            out.append(f"edge {e.get('from')} -> {e.get('to')}: 'when' must be a condition's name as a string, with "
                       "any outcome in 'is' beside it, for example {\"from\": \"assess\", \"to\": \"second_read\", "
                       f"\"when\": \"choice\", \"is\": \"unclear\"}} (conditions: {', '.join(sorted(G.CONDITIONS))})")
        if "is" in e and not isinstance(e["is"], str):
            out.append(f"edge {e.get('from')} -> {e.get('to')}: 'is' must be one outcome's name as a string")
    for n in g.get("nodes") or []:
        d = n.get("deliverable") if isinstance(n, dict) else None
        if isinstance(d, dict) and isinstance(d.get("name"), str) and not G.plain(G.FILE, d["name"]):
            out.append(f"node {n.get('id')}: deliverable name {d['name']!r} must be 1 to 100 characters: letters of any "
                       "script and digits (combining marks after the first), with spaces, dots, hyphens and underscores "
                       "after the first; no folders, no brackets, no '..'")
    return out


def full_check(g: dict, cat: dict) -> dict:
    if pre := shape_problems(g):
        return {"ok": False, "engine_refusals": pre, "planner_refusals": [], "page_notes": [], "planner_notes": [],
                "unmet": list(g.get("unmet") or []), "catalogue_built_at": cat.get("built_at")}
    try:
        engine = G.check(g, cat)
    except Exception as exc:  # noqa: BLE001 - a malformed draft is a refusal with its reason, never a traceback
        engine = {"ok": False, "refusals": [f"the engine's checker could not read the plan: {type(exc).__name__}: {exc}"],
                  "notes": []}
    try:
        mine, notes = planner_rules(g, cat) if engine["ok"] or g.get("nodes") else ([], [])
    except Exception as exc:  # noqa: BLE001
        mine, notes = [f"the planner's rules could not read the plan: {type(exc).__name__}: {exc}"], []
    return {"ok": engine["ok"] and not mine, "engine_refusals": engine["refusals"], "planner_refusals": mine,
            "page_notes": engine["notes"] + (material_notes(g) if engine["ok"] else []), "planner_notes": notes,
            "unmet": list(g.get("unmet") or []), "catalogue_built_at": cat.get("built_at")}


def check_words(r: dict) -> str:
    probs = r["engine_refusals"] + r["planner_refusals"]
    out = [("CLEAN: the plan passes the engine's checker and the planner's rules." if r["ok"] else
            f"REFUSED: {len(probs)} problem(s) to fix before this plan can go to the principal.")]
    out += [f"  {i}. {p}" for i, p in enumerate(probs, 1)]
    if r["page_notes"]:
        out.append("On the principal's page under 'What the plan could not satisfy, and warnings', besides your unmet list:")
        out += [f"  - {n}" for n in r["page_notes"]]
    if r["planner_notes"]:
        out.append("Notes for you (not refusals):")
        out += [f"  - {n}" for n in r["planner_notes"]]
    out.append("Your unmet list: " + ("; ".join(r["unmet"]) if r["unmet"] else "empty (say so only if nothing is unmet)."))
    out.append(f"Catalogue built {r['catalogue_built_at']}.")
    return "\n".join(out)


# ---- dry run --------------------------------------------------------------------------------------------------------
def stages(g: dict) -> list:
    """Places in the order they can run: each stage starts when everything before it that it waits for has finished.
    Loop back edges are left out (they repeat earlier stages)."""
    s = G.Shape(g)
    fwd = s.succ(s.main, forward=True)
    depth = {g["start"]: 0}
    order = [g["start"]]
    changed = True
    while changed:  # longest path from the start over the forward edges (the checker refuses any other cycle)
        changed = False
        for a in list(depth):
            for b in fwd.get(a, []):
                if depth.get(b, -1) < depth[a] + 1:
                    depth[b] = depth[a] + 1
                    changed = True
                    order.append(b)
    cond = {}
    for e in s.main:
        if e.get("when") and (e["from"], e["to"]) not in s.back:
            cond.setdefault(e["to"], []).append(f"{G.edge_words(e)} ({e['from']})")
    out = []
    for d in range(max(depth.values()) + 1):
        level = []
        for p in sorted(x for x, k in depth.items() if k == d):
            x = s.groups.get(p)
            if x is None:
                what = f"{p} ({s.nodes[p]['seat']}, {G.Shape(g).nodes[p]['model']})"
            elif "for_each" in x:
                fe = x["for_each"]
                what = (f"{p}: for each {fe['item']} that {fe['from']} lists, at most {fe['max_items']}, "
                        f"{fe.get('at_once', fe['max_items'])} at a time: " + " then ".join(s.lanes[p][0]))
            else:
                kind = "review panel" if "accept_rule" in x else "in parallel"
                what = f"{p} ({kind}): " + " | ".join(" then ".join(l) for l in s.lanes[p])
            level.append({"place": p, "what": what, "only_if": cond.get(p, [])})
        out.append(level)
    return out


def dry_run(g: dict, cat: dict) -> dict:
    import driver  # imported here: it loads the engine's ledger and Burr
    r = full_check(g, cat)
    if r["engine_refusals"]:
        return {"ok": False, "check": r, "words": "The engine's checker refuses this plan, so nothing can be worked "
                                                   "out yet:\n" + "\n".join(f"  - {p}" for p in r["engine_refusals"])}
    folder = SCRATCH / f"dry-{g.get('job', 'plan')}-{time.strftime('%Y%m%d-%H%M%S')}"
    folder.mkdir(parents=True)
    (folder / "graph.json").write_text(json.dumps(g, ensure_ascii=False, indent=1))
    (folder / "catalogue.json").write_text(json.dumps(cat, ensure_ascii=False))
    will = driver.Run(folder, {}, dry=True).dry_run()  # the driver itself, run dry: what the first go would start
    low, high = picture.estimate(g)
    most, inside = G.most_runs(g), G.lane_runs(g)
    st = stages(g)
    s = G.Shape(g)
    lines = [f"Dry run of {g.get('job')}: nothing is started.",
             f"The engine's own dry run: the first go starts {', '.join(will['run']) or 'nothing'}; after that, "
             f"depending on what those produce, it may run {', '.join(will['then_maybe']) or 'nothing more'}."]
    for i, level in enumerate(st, 1):
        lines.append(f"Stage {i}" + (" (these run at the same time)" if len(level) > 1 else "") + ":")
        for x in level:
            lines.append(f"  - {x['what']}" + (f"; only {' or '.join(x['only_if'])}" if x["only_if"] else ""))
    loops = [f"{l['id']}: {l['from']} back to {l['to']}, at most {l['max_rounds']} rounds" for l in g.get("loops") or []]
    lines.append("Loops: " + ("; ".join(loops) if loops else "none."))
    many = [f"{p} {n} times" for p, n in sorted(most.items()) if n > 1] + \
           [f"{n} {k} times per {s.groups[s.group_of[n]].get('for_each', {}).get('item', 'branch')}" for n, k in sorted(inside.items()) if k > 1]
    lines.append("At most: " + (", ".join(many) if many else "every piece runs once."))
    lines.append(f"Estimate: about {low:g} minutes of agent work if every review accepts the first time, up to {high:g} "
                 "if every loop uses all its rounds (parallel branches count once; a for-each counts its most items).")
    lines.append(f"Record: {'hash ledger' if (g.get('settings') or {}).get('ledger') == 'on' else 'ordinary record, no ledger'}.")
    if not r["ok"]:
        lines.append("Submit would still refuse it:\n" + "\n".join(f"  - {p}" for p in r["planner_refusals"]))
    return {"ok": True, "check": r, "engine_dry_run": will, "stages": st, "most_runs": most, "lane_runs": inside,
            "estimate_minutes": [low, high], "scratch": str(folder), "words": "\n".join(lines)}


# ---- show and submit ----------------------------------------------------------------------------------------------
def show(g: dict, cat: dict) -> dict:
    r = full_check(g, cat)
    if not r["ok"]:
        return {"ok": False, "check": r, "words": "No page: the plan is refused. " + check_words(r)}
    folder = SCRATCH / f"show-{g.get('job', 'plan')}"
    if folder.exists():  # the earlier rendering is moved aside, never deleted
        (SCRATCH / "_archive").mkdir(parents=True, exist_ok=True)
        folder.rename(SCRATCH / "_archive" / f"{folder.name}-{time.time_ns()}")
    report = {"ok": True, "refusals": [], "notes": r["page_notes"]}
    page = picture.checkpoint_page(g, cat, report, folder, version="draft", run="(not yet submitted)")
    return {"ok": True, "check": r, "page": str(page),
            "words": f"The page the principal would see, as a draft: {page}\nIt carries the plan's unmet list and these warnings: "
                     + ("; ".join(r["page_notes"]) or "none") + "."}


def engine_files() -> dict:
    """The engine a run is made with: its folder, each file with its sha256."""
    return {"folder": str(ENGINE), **{f: sha_file(ENGINE / f) for f in ("graph.py", "driver.py", "launch.py", "picture.py", "routes.py",
                                                  "home.py", "ledger.py", "notice.py")}}


def answer_commands(run: Path) -> dict:
    """The exact commands that answer a run's checkpoint (as the principal's page gives them)."""
    cmd, ref = picture.CMD, home.job_ref(run)
    return {"approve": f"{cmd} answer {ref} v1 approve", "send back": f"{cmd} answer {ref} v1 send back YOUR WORDS",
            "stop": f"{cmd} answer {ref} v1 stop", "then, after an approval, start the work": f"{cmd} go {ref}",
            "stop it once it runs": f"{cmd} stop {ref}"}


def submit(g: dict, plan_path: Path, run: Path) -> dict:
    """The plan into the job folder `run` (new, or holding only the planning seat's records), at its checkpoint."""
    import catalogue as C
    import driver
    cat = C.build()  # reachability checked again, now
    r = full_check(g, cat)
    if not r["ok"]:
        return {"ok": False, "check": r, "words": "Not submitted. " + check_words(r)}
    if isinstance(g.get("planner"), dict) and not isinstance(g["planner"].get("planned_at"), str):
        g = {**g, "planner": {**g["planner"], "planned_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}}
    if (run / "graph.json").exists():
        return {"ok": False, "check": r, "words": f"Not submitted: {run} has a plan already."}
    if probs := material_problems(g):  # looked at again just before anything is copied; one refuses all
        return {"ok": False, "check": r, "words": "Not submitted, and nothing was copied: " + "; ".join(probs)}
    run.mkdir(parents=True, exist_ok=True)
    (run / "catalogue.json").write_text(json.dumps(cat, ensure_ascii=False, indent=1) + "\n")
    copied, inside = {}, (run / "materials").resolve()
    for name, src in (g.get("materials") or {}).items():
        dest = run / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.parent.resolve().is_relative_to(inside):
            return {"ok": False, "check": r, "words": f"Not submitted: {name} would be copied outside {inside}"}
        shutil.copyfile(src, dest)
        copied[name] = {"from": src, "sha256": sha_file(dest)}
    # The plan is written last, so that a run folder with a plan has its materials (a submit cut short
    # before this line left no plan, and may be made again).
    (run / "graph.json").write_text(json.dumps(g, ensure_ascii=False, indent=1) + "\n")
    # The engine itself, with the real launchers in place (routes.py, through launch.real()), so that the principal's
    # approval and the next go would start real agents. A go at an unanswered checkpoint only shows the page: it
    # starts nothing, and that is checked below (no attempt folder, no start in the record).
    launchers = launch.real()
    d = driver.Run(run, launchers)
    out = d.locked(d.go)
    page = run / "checkpoints" / "v1" / "checkpoint.html"
    record = run / "record.jsonl"
    started = [str(p) for p in (run / "work").glob("*/*/attempt-*")] + (
        [l for l in record.read_text().splitlines() if '"node_start"' in l or '"branch_start"' in l] if record.is_file() else [])
    receipt = {"submitted_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
               "plan_file": str(plan_path), "plan_sha256": sha_file(plan_path), "materials": copied,
               "catalogue_built_at": cat["built_at"], "engine": engine_files(),
               "launchers": {r: f"{type(l).__module__}.{type(l).__name__}" for r, l in launchers.items()},
               "driver_said": out, "agents_started": started, "check": r, "page": str(page) if page.is_file() else None,
               "answer_commands": answer_commands(run)}
    (run / "submitted.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=1) + "\n")
    ok = out.startswith("waiting at checkpoint v1") and page.is_file() and not started
    words = (f"Submitted: job {home.job_ref(run)} ({run})\nThe driver says: {out}. No agent was started.\nThe principal's page: {page}\n"
             "The principal's answer, with the engine that will run it:\n" + "\n".join(f"  {k}: {v}" for k, v in answer_commands(run).items())
             if ok else f"Submit did not reach the checkpoint cleanly: the driver says {out!r}; agents started: {started}. "
                        f"The run folder is {run}.")
    return {"ok": ok, "run": str(run), "page": str(page), "driver_said": out, "agents_started": started,
            "check": r, "words": words}


# ---- catalogue ------------------------------------------------------------------------------------------------------
KINDS = ("bundles", "skills", "tools", "models", "routes", "graphs")


def entry_text(kind: str, name: str, cat: dict) -> str:
    if kind == "bundles":
        b = cat["bundles"][name]
        mr = b["model_rule"]
        return (f"{name} ({b['role']}): {b['for']} Skills: {', '.join(b['skills'])}. Its rules give it "
                f"{mr.get('model')} on {mr.get('route')} ({mr.get('account')}), {mr.get('basis')}"
                f"{'' if mr.get('reachable_now') else ' - NOT reachable now'}"
                + (f"; otherwise {mr['otherwise']['model']} on {mr['otherwise']['route']}" if mr.get("otherwise") else "")
                + (f". {mr['superseded'].rstrip('.')}" if mr.get("superseded") else "")
                + (f". Formerly: {', '.join(b['formerly'])}" if b["formerly"] else "") + ". An example bundle.")
    if kind == "skills":
        d = cat["skill_details"].get(name, {})
        return (f"{name} [{cat['skills'][name]}]: {d.get('for', '')} Tools it needs: {', '.join(d.get('tools') or []) or 'none'}."
                + (f" Held by: {', '.join(d.get('bundles') or [])}." if d.get("bundles") else ""))
    if kind == "tools":
        d = cat["tool_details"].get(name, {})
        return (f"{name} [{cat['tools'][name]}], effect {d.get('effect')}: {d.get('implementation', '')}"
                + (f" ({d['note']})" if d.get("note") else "")
                + ("; by program: " + "; ".join(f"{k}: {v}" for k, v in d["by_runner"].items()) if d.get("by_runner") else ""))
    if kind == "models":
        m = cat["models"][name]
        return (f"{name} ({m['label']}, {m['provider']}): "
                + ("; ".join(f"{r['route']} on {r['account']}: {'can run now' if r['reachable'] else 'NOT now: ' + r['why']}"
                             f", {r['attested_launches']} attested launch(es)" for r in m["runs_on"]) or "no engine route runs it"))
    if kind == "routes":
        x = cat["routes"][name]
        return (f"{name} ({x['words']}, {x['account']}): runs {', '.join(x['models'])}; "
                + ("can start now" if x["reachable_now"] else "NOT reachable: " + x["why"])
                + f"; {x['attested_launches']} attested launch(es).")
    g = next(x for x in cat["graphs"] if x["name"] == name)
    return (f"{name}: {g['for']} Shape: {g['shape']}. Proven: {g['proven']} Today: {g.get('today', 'not checked')}. "
            f"File: {g['file']}")


def names(kind: str, cat: dict) -> list:
    return [x["name"] for x in cat["graphs"]] if kind == "graphs" else list(cat[kind])


def catalogue_verb(args: list, cat: dict) -> dict:
    kind = args[args.index("--kind") + 1] if "--kind" in args else None
    read = args[args.index("--read") + 1] if "--read" in args else None
    words = [a for i, a in enumerate(args) if not a.startswith("--") and (i == 0 or args[i - 1] not in ("--kind", "--read"))]
    kinds = [kind] if kind in KINDS else list(KINDS)
    if read:
        hits = [(k, read, cat[k][read] if k != "graphs" else next(x for x in cat["graphs"] if x["name"] == read))
                for k in kinds if read in names(k, cat)]
        return {"ok": bool(hits), "entries": [{"kind": k, "name": n, "entry": e} for k, n, e in hits],
                "words": "\n".join(f"[{k}] " + entry_text(k, n, cat) for k, n, _ in hits) or f"Nothing named {read!r}."}
    if not words and kind in KINDS:  # one kind, every entry in full
        hits = [{"kind": kind, "name": n, "words": entry_text(kind, n, cat)} for n in names(kind, cat)]
        return {"ok": True, "matches": hits, "words": "\n".join(f"[{kind}] {h['words']}" for h in hits)}
    if not words:
        lines = [f"Catalogue built {cat['built_at']}.",
                 "Standing: " + ("; ".join(cat["standing"]["words"]) or "no standing restriction."),
                 "Routes: " + "; ".join(f"{r} ({x['account']}) " + ("can start now" if x["reachable_now"] else "NOT reachable")
                                        for r, x in cat["routes"].items()) + ".",
                 "Models that can run now: " + ", ".join(f"{m} ({x['label']})" for m, x in cat["models"].items() if x["reachable_now"]) + ".",
                 "Planning seat: " + f"{cat['planning_seat'].get('seat')}, on " + ", ".join(cat["planning_seat"].get("models", []))
                 + f"; can run now: {', '.join(cat['planning_seat'].get('reachable_models', [])) or 'none'}.",
                 "Allowances: " + "; ".join(f"{a['provider']} ({', '.join(a['hermes_profiles'])}): {a['words']}"
                                            + ("" if a.get("confirmed") else " [unconfirmed]") for a in cat["allowances"]) + "."]
        for k in kinds:
            lines.append(f"{k} ({len(names(k, cat))}): " + ", ".join(names(k, cat)))
        lines.append("Search with words (plan.py catalogue review citations), read one with --read NAME.")
        return {"ok": True, "words": "\n".join(lines)}
    pat = [w.lower() for w in words]
    hits = []
    for k in kinds:
        for n in names(k, cat):
            text = entry_text(k, n, cat)
            if all(w in text.lower() for w in pat):
                hits.append({"kind": k, "name": n, "words": text})
    return {"ok": True, "matches": hits,
            "words": "\n".join(f"[{h['kind']}] {h['words']}" for h in hits) or f"No entry mentions all of: {' '.join(words)}."}


# ---- command line --------------------------------------------------------------------------------------------------
def main(argv: list) -> int:
    as_json = "--json" in argv
    args = [a for a in argv if a != "--json"]
    if not args or args[0] not in ("catalogue", "check", "dry-run", "show", "submit"):
        print(__doc__)
        return 2
    verb = args[0]
    if verb == "catalogue":
        out = catalogue_verb([a for a in args[1:] if a != "--rebuild"], load_catalogue("--rebuild" in args))
    else:
        if len(args) < 2:
            print(f"usage: plan.py {verb} PLAN.json [--json]")
            return 2
        path = Path(args[1]).resolve()
        try:
            g = json.loads(path.read_text())
        except (OSError, ValueError) as exc:
            out = {"ok": False, "words": f"The plan cannot be read: {exc}"}
        else:
            if verb == "check":
                r = full_check(g, load_catalogue())
                out = {**r, "words": check_words(r)}
            elif verb == "dry-run":
                out = dry_run(g, load_catalogue())
            elif verb == "show":
                out = show(g, load_catalogue())
            else:
                jid = args[args.index("--id") + 1] if "--id" in args else \
                    re.sub(r"[^a-z0-9_-]+", "-", str(g.get("job", "plan")).lower())[:60] + time.strftime("-%Y%m%d-%H%M%S")
                out = submit(g, path, RUNS / jid)
    print(json.dumps(out, ensure_ascii=False, indent=1) if as_json else out["words"])
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
