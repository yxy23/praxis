#!/usr/bin/env python3
"""Generate the Claude and Codex entry points of a Praxis home: links to skills, generated stubs for loaders and
aliases, and the two entry files. Removes only what it generated. build_entry.py [--home DIR] [--tree DIR] [--earlier-tree DIR ...] [--apply] [--plan FILE]
A skill doorway is this builder's when it is a link into the home, the tree or an earlier tree named with
--earlier-tree (by whole path components, a relative target read from the link's own folder), or a folder it
generated; any other entry is left alone and named.
Prints every change it makes (with --apply) or would make (without), one per path, removals included; unchanged
entries are counted apart, and what a stopped run left is named and kept. --plan also writes that list to FILE as
JSON at the very end (FILE must not exist), so no file means no plan.
Every file and folder that decides a change is looked at strictly (adapters/plainfile.py): a look that fails stops the
builder (exit 1) before its next change, and is never read as absent or as \"not generated here\". An entry file is
replaced only over the bytes read (plainfile.replace); every other entry is replaced in one step (publish.py)."""
import argparse, json, os, re, sys
from pathlib import Path
HERE = Path(os.path.realpath(__file__, strict=True) if sys.version_info >= (3, 10) else Path(__file__).resolve(strict=True)).parent
sys.path.insert(0, str(HERE))
import plainfile as pf
from principal import principal, render
import publish
import owned   # a generated file is ours by its whole bytes: sealed, or exactly what is generated there now
ap = argparse.ArgumentParser(); ap.add_argument("--home", default=os.environ.get("PRAXIS_HOME") or "~/Praxis"); ap.add_argument("--tree", default=str(HERE.parent)); ap.add_argument("--earlier-tree", action="append", default=[]); ap.add_argument("--apply", action="store_true"); ap.add_argument("--plan")
a = ap.parse_args(); home = Path(a.home).expanduser(); tree = Path(a.tree).expanduser()
OWNED = [home, tree, *(Path(x).expanduser() for x in a.earlier_tree)]   # known, never inferred from a path
from skill_plan import MARK, fm, field, found, plan as skill_plan, installed


def stopped(kind, e, tb):
    """A look or a read that failed: the builder stops here, before its next change, and says so."""
    if issubclass(kind, (pf.Error, ValueError)): print(f"build_entry: FAILED, stopped: {e}"); return
    sys.__excepthook__(kind, e, tb)


sys.excepthook = stopped
inst = installed(home)   # an installed home's skill doorways are kept by install.py; a failed look raises
plan = []; stale = []; problems = []   # every entry is replaced in one step (publish.py); stale ones go only after all are in place
unchanged = {"skill links": 0, "renamed skills": 0, "loader and alias stubs": 0, "role doorways": 0, "entry files": 0}
skills, stubs, doors = {}, {}, {}
if inst is None:   # the skill map decides only the skill doorways
    s = skill_plan(home, tree); skills, stubs, doors, problems = s["skills"], s["stubs"], s["doors"], list(s["notes"])
    if s["fatal"]:   # an unsound map stops the builder before it changes anything
        print("build_entry: the skill map is not sound; nothing was changed"); [print("  fatal:", x) for x in s["fatal"]]; sys.exit(1)
def was(p):
    k = pf.kind(p); return (k, pf.target(p) if k == "link" else None)
def prepare(d):
    """Make the published folder `d` and this run's staging folder; what a stopped run left in staging is named."""
    if not pf.is_dir(d): plan.append(("folder", d, "new"))
    problems.extend(f"{lo} was left by a stopped run; kept, never used again" for lo in publish.leftover(d))
    if a.apply: d.mkdir(parents=True, exist_ok=True); return publish.staging(d)
def same(p, text, links, exact=False):
    """`p` is a generated folder holding exactly `text` as its SKILL.md and the `links` (with `exact`, nothing else)."""
    if pf.kind(p) != "dir" or not pf.is_file(p / "SKILL.md") or pf.text(p / "SKILL.md") != text: return False
    if exact and {n for n in pf.names(p) or [] if n != "SKILL.md"} != set(links): return False
    return all(pf.kind(p / c) == "link" and Path(pf.target(p / c)) == Path(t) for c, t in links.items())
def stub_body(n, stub):
    desc, text, srcdir = (*stub, None)[:3]
    body = f"---\nname: {n}\ndescription: {json.dumps(desc.replace(chr(10), ' '))}\n---\n{MARK}\n\n{text}\n"
    return body, ({c: srcdir / c for c in pf.names(srcdir) or [] if c != "SKILL.md"} if srcdir is not None else {})
EXPECT = {**{n: stub_body(n, s)[0] for n, s in stubs.items()}, **{n: text for n, (text, _) in doors.items()}}   # unsealed, as 5.0 wrote them
for sub in ((".claude/skills", ".agents/skills") if inst is None else ()):
    d = home / sub; want = set(skills) | set(stubs) | set(doors)
    stage = prepare(d)
    for n in (pf.names(d) or []) if pf.is_dir(d) else []:
        old = d / n; k = pf.kind(old)
        gen = (k == "link" and pf.points_into(old, OWNED)) or (k == "dir" and pf.is_file(old / "SKILL.md") and owned.ours(pf.text(old / "SKILL.md", errors="replace"), EXPECT.get(n)))
        if not gen: problems.append(f"{old} was not generated here, or was edited since (its bytes are not Praxis's); left alone"); want.discard(n); continue
        if n not in want: stale.append((old, was(old)))
    for n, (text, children) in doors.items():
        text = owned.seal(text)
        if n not in want: continue
        if same(d / n, text, children, exact=True): unchanged["renamed skills"] += 1
        else:
            plan.append(("door", d / n, "the home's own name for a public skill"))
            if a.apply: w = was(d / n); publish.put(publish.tree(stage / n, {"SKILL.md": text}, children), d / n, was=w)
    for n, target in skills.items():
        if n not in want: continue
        if pf.kind(d / n) == "link" and Path(pf.target(d / n)) == target: unchanged["skill links"] += 1
        else:
            plan.append(("link", d / n, f"to {target}"))
            if a.apply: w = was(d / n); publish.put(publish.link(stage / n, target), d / n, was=w)
    for n, stub in stubs.items():
        body, links = stub_body(n, stub); body = owned.seal(body)   # the loader says "references/x.md": its links resolve from the stub's own folder
        if n not in want: continue
        if same(d / n, body, links): unchanged["loader and alias stubs"] += 1
        else:
            plan.append(("stub", d / n, "generated SKILL.md and its links"))
            if a.apply: w = was(d / n); publish.put(publish.tree(stage / n, {"SKILL.md": body}, links), d / n, was=w)
agents = {}
for r in found(home / "roles", "*", "ROLE.md"):
    front, body = fm(r); rid = field(front, "id") or r.parent.name; nm = field(front, "name") or rid
    resp = re.search(r"## Responsibility\s*\n+(.+?)(?:\n\s*\n|\n## |\Z)", body, re.S); first = (resp.group(1).replace("\n", " ").strip() if resp else "")[:240]
    agents[rid] = owned.seal(f"---\nname: {rid}\ndescription: {json.dumps(nm + '. ' + first)}\n---\n{MARK}\n\nYou are {nm}, the `{rid}` role of Praxis. Read `roles/{rid}/ROLE.md` in this folder in full, with `PROCEDURE.md` and `persona.md` beside it when present, and act within it. Then read `context/ENTRY.md`. Use only the skills and loaders the role lists.\n")
ad = home / ".claude/agents"
unsealed = lambda s: s[:s.rindex("<!-- praxis sha256")]
astage = prepare(ad)
for n in (pf.names(ad) or []) if pf.is_dir(ad) else []:
    if not n.endswith(".md"): continue
    old = ad / n
    k, raw, _ = pf.read(old, any_links=True)
    if k != "file" or not owned.ours(raw.decode("utf-8", errors="replace"), unsealed(agents[old.stem]) if old.stem in agents else None):
        problems.append(f"{old} was not generated here, or was edited since (its bytes are not Praxis's); left alone"); agents.pop(old.stem, None)
    elif old.stem not in agents: stale.append((old, ("file", raw)))
for rid, text in agents.items():
    f = ad / f"{rid}.md"; k, raw, _ = pf.read(pf.real(f), any_links=True)
    if k not in ("file", "absent"): problems.append(f"{f} is not a plain file; left alone"); continue
    if k == "file" and raw == text.encode("utf-8"): unchanged["role doorways"] += 1
    else:
        plan.append(("agent", f, "replaced" if k == "file" else "new"))
        if a.apply: publish.file(f, text, raw)
entry = pf.text(tree / "adapters/ENTRY.tmpl.md")
if not pf.exists(home / "state/primary"): entry = entry.rstrip("\n") + "\n" + pf.text(tree / "adapters/SATELLITE.tmpl.md")   # only a satellite carries the extra lines
entry = render(entry, principal(home))   # the principal is named by the home, never by the template
for name in ("CLAUDE.md", "AGENTS.md"):
    f = home / name; real = pf.real(f)
    problems.extend(f"{lo} was left by a stopped run; kept, never used again" for lo in pf.leftovers(real))
    k, raw, _ = pf.read(real, any_links=True)
    if k not in ("file", "absent"): problems.append(f"{f} is not a plain file; left alone"); continue
    cur = raw.decode("utf-8", errors="replace") if k == "file" else None
    if cur is not None and not owned.ours(cur, entry): problems.append(f"{f} exists and is not Praxis's by its bytes (not generated here, or edited since); left alone"); continue
    if cur == owned.seal(entry): unchanged["entry files"] += 1
    else:
        plan.append(("entry", f, ("replaced" if cur is not None else "new") + (f", written at {real}" if real != f else "")))
        if a.apply: publish.file(f, owned.seal(entry), raw)
for old, w in stale:   # only now that everything that should exist is in place, and only while each is as looked at
    plan.append(("remove", old, "generated here, no longer wanted"))
    if a.apply: publish.retire(old, was=w)
if a.apply: [publish.done(x) for x in ((home / ".claude/skills", home / ".agents/skills") if inst is None else ()) + (ad,)]
print(f"skills {len(skills)} | loader and alias stubs {len(stubs)} | role doorways {len(agents)} | changes {'made' if a.apply else 'planned'}: {len(plan)} | unchanged: " + ", ".join(f"{k} {v}" for k, v in unchanged.items()))
for k, p, d in plan: print(f"  {k} {p}: {d}")
for p in problems: print("  problem:", p)
if a.plan:
    with open(a.plan, "x") as fh: fh.write(json.dumps({"builder": "build_entry.py", "apply": a.apply, "tree": str(tree), "home": str(home), "changes": [[k, str(p), d] for k, p, d in plan], "unchanged": unchanged, "problems": problems, "complete": True}, indent=1))
