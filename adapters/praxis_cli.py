#!/usr/bin/env python3
"""praxis: the one command for keeping a Praxis home in step with its skills and roles.

  praxis setup [--yes ...]        set Praxis up on this computer: the core first, then each optional extension asked
                                  about, each No unless you say Yes (setup --help); run as python3 adapters/praxis_cli.py setup
  praxis check                    run the contract checker on the public tree and the home, the bundle checker on each
                                  bundle the home lists, and the release check (no personal information) on the public
                                  tree's release folders
  praxis sync                     check, then rebuild every doorway: home and user-level skill links, role files,
                                  Hermes agents, role commands. Safe to run any number of times.
  praxis new-skill NAME [--private]   start a new skill from the contract's outline, then sync
  praxis --version                this code's version, its commit, and whether that commit is a release (RELEASING.md)
  praxis status                   the version, then what exists: skills, loaders, roles, tools by status, last sync
  praxis connect obsidian|hermes|orca [ARGS] --by NAME    switch an optional extension on: it writes only its own
                                  files, commits them, installs and syncs (connect NAME --plan writes nothing)
  praxis disconnect obsidian|hermes|orca --by NAME        switch it off again, removing only what connect wrote
  praxis bundle add|update|remove|list|check ...   add a bundle (a body of work: skills, loaders, references, seats) to
                                  the home from the tree or a folder of your own; it reaches agents at px install
  praxis ask ROLE --ask BRIEF | --ask-file PATH   run a role (id or name) once on a brief and print its answer
  praxis job plan|show|answer|go|stop|status ...   the workflow engine: plan a job, answer its checkpoint, run and stop it
                                  (job --help for every verb; the earlier start/hold/release say what replaced them)
  praxis job take [MESSAGE_ID]    the workflow command (the skill `workflow`): the owner's own message, in the chat of the
                                  bot or the session that runs it, carried to the engine (extensions/orca/room.py)
  praxis room take MESSAGE_ID     the same program, as the room doorway has run it since the first release
  praxis routine list|status|open|close|when|plan ...   routine definitions, owners and occurrence records (routine --help)
  praxis routine align [--apply]  make the scheduled jobs fire when the routines are due, where the principal is (align --help)
  praxis manual build|check|where   the manual: build the public one, check that a tree's builds whole, say where this
                                  home's lands and whether it is its installation's (manual --help; core/tools/manual.py)
"""
import json, os, re, subprocess, sys, time
from pathlib import Path
HERE = Path(os.path.realpath(__file__, strict=True) if sys.version_info >= (3, 10) else Path(__file__).resolve(strict=True)).parent
sys.path.insert(0, str(HERE))
import plainfile
from skill_discovery import available
TREE = HERE.parent; PY = sys.executable
HOME = Path(os.environ.get("PRAXIS_HOME") or "~/Praxis").expanduser(); HOME = HOME.parent if HOME.suffix in (".yaml", ".yml") else HOME   # the home every command uses
def connections(home):
    """Which optional connections the home has on (core/tools/connections.py, read where it is needed)."""
    sys.path.insert(0, str(TREE / "core/tools")); import connections as c
    return c.connections(home)
def connections_line(found):
    sys.path.insert(0, str(TREE / "core/tools")); import connections as c
    return c.line(found)
def python_env():
    env = os.environ.copy(); env.pop("PYTHONOPTIMIZE", None); return env
def run(*a):
    r = subprocess.run([PY, "-I", "-B", *map(str, a)], env=python_env(), capture_output=True, text=True); out = (r.stdout + r.stderr).strip().splitlines()
    return r.returncode, out
def check(release_gates=True):
    ok = True
    for where in (TREE, HOME):
        rc, out = run(TREE / "core/tools/check.py", where); print(f"check {where}: {out[-1] if out else ''}")
        whole = rc == 0 and out == ["checked; files with problems: 0"]   # its answer, whole: exit 0 and that one line alone
        ok &= whole
        if rc: print("\n".join(out[:20]))
        elif not whole: print(f"check {where}: answered other than exit 0 and that one line alone:\n" + "\n".join(out[:20]))
    # Each bundle the home lists, with the bundle checker (core/tools/check_bundle.py) and its source's rule.
    import bundle
    try: _, entries = bundle.read_record(HOME)
    except bundle.BundleError as e: print(f"bundles: {e}"); entries, ok = {}, False
    for name, e in sorted(entries.items()):
        src = e.get("source") or ""; kind = "tree" if src == "tree" else "folder"
        if bundle.git_address(src): print(f"check_bundle {name}: the record gives the source {src[:160]!r}: {bundle.NOT_YET}"); ok = False; continue
        try: inc = bundle.include_args(HOME, bundle.manifest(bundle.placed_files(HOME, name) or {})["includes"], entries)
        except bundle.BundleError as x: print(f"check_bundle {name}: {x}"); ok = False; continue
        rc, out = run(TREE / "core/tools/check_bundle.py", HOME / "bundles" / name, "--tree", TREE, "--home", HOME, "--source", kind, *inc)
        print(out[-1] if out else f"check_bundle {name}: no answer"); ok &= rc == 0 and out[-1:] == [f"check_bundle {name}: 0 problems"]
        if rc: print("\n".join(x for x in out if x.startswith("FAIL"))[:2000])
    # Personal information in the release folders: generic patterns and the home's private terms (check_release.py).
    rc, out = run(TREE / "core/tools/check_release.py", TREE, "--home", HOME); print(out[-1] if out else "release check: no output")
    if rc: print("\n".join(x for x in out if x.startswith("FAIL"))[:4000] or "\n".join(out[:20]))
    return ok and (rc == 0 or not release_gates)
def sync_record(raw):
    """Whether `raw` is a record of a sync, as sync() writes it: a JSON object with its time."""
    try: m = json.loads(raw.decode("utf-8"))
    except (ValueError, AttributeError): return False
    return isinstance(m, dict) and "time" in m


def sync():
    if not check(release_gates=False): print("sync stopped: fix the problems above first"); return 1   # the release check informs a sync; it gates a release
    steps = [("home doorways", [TREE / "adapters/build_entry.py", "--home", HOME, "--apply"]), ("user-level doorways", [TREE / "adapters/build_user_level.py", "--home", HOME, "--apply"]),
             ("Hermes agents", [TREE / "extensions/hermes/build.py", "--home", HOME, "--apply"]), ("role commands", [TREE / "adapters/build_launchers.py", "--home", HOME, "--apply"])]
    try:   # Hermes only when it is connected (a bot in bots/hermes.yaml), on the primary machine, and installed
        skip = ("not connected (bots/hermes.yaml lists no bot)" if not connections(HOME)["hermes"] else
                "skipped (this is not the primary machine)" if not plainfile.exists(HOME / "state/primary") else
                "skipped (Hermes is not installed: no hermes on PATH)" if not plainfile.which("hermes") else None)
    except plainfile.Error as e: print(f"sync stopped: whether Hermes is connected here cannot be told ({e})"); return 1
    if skip:
        steps = [x for x in steps if x[0] != "Hermes agents"]; print(f"Hermes agents: {skip}")
    try:   # Orca only when it is connected (a bot in bots/orca.yaml) and installed; it writes pages only where it may
        oskip = ("not connected (bots/orca.yaml lists no bot)" if not connections(HOME)["orca"] else
                 "skipped (Orca is not installed: no orca on PATH)" if not plainfile.which("orca") else None)
    except plainfile.Error as e: print(f"sync stopped: whether Orca is connected here cannot be told ({e})"); return 1
    if oskip: print(f"Orca bots: {oskip}")
    else: steps.append(("Orca bots", [TREE / "extensions/orca/build.py", "--home", HOME, "--apply"]))
    bad = 0
    for name, cmd in steps:
        rc, out = run(*cmd); print(f"{name}: {'ok' if rc == 0 else 'FAILED'} | {out[0] if out else ''}"); bad += rc != 0
        if name == "Orca bots": print("\n".join("   " + l for l in out[1:]))   # each bot's line and each owner's click
        for l in out[1:]:
            # failures, and every file a builder kept and left for the owner: an exit 0 never reads as "all updated"
            if any(w in l for w in ("problem", "FAILED", "Traceback", "note:", "left alone", "left as it is", "LEFT ALONE", "left in place")): print("   ", l)
    rec = HOME / "state/last-sync.json"   # the record of this sync, replaced in one step over what was read
    try:
        (HOME / "state").mkdir(exist_ok=True); k, raw, _ = plainfile.read(rec)
        if k not in ("file", "absent"): raise plainfile.Refused(f"{rec} is not a plain file")
        if k == "file" and not sync_record(raw): raise plainfile.Refused(f"{rec} is not a record of a sync; it is left as it is: move it aside")
        plainfile.replace(rec, json.dumps({"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "failed_steps": bad}).encode(), raw)
    except plainfile.Error as e: print(f"the record of this sync cannot be written: {e}"); return 1
    return 1 if bad else 0
OUTLINE = """---
name: {name}
description: Use when ... (one sentence saying when to use this skill)
scope: {scope}
needs:
  tools: []
  memory: [workspace]
---

## Purpose

## When not to use

## Inputs

## Procedure

1.

## Output

## Done means

## Stop and ask
"""
def new_skill(name, private):
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,40}", name): print("name: lower-case letters, digits and hyphens"); return 1
    d = (HOME / "skills" if private else TREE / "core/skills") / name
    if (d / "SKILL.md").exists() or (TREE / "core/skills" / name / "SKILL.md").exists(): print("a skill of that name exists"); return 1
    d.mkdir(parents=True, exist_ok=True); (d / "SKILL.md").write_text(OUTLINE.format(name=name, scope="private" if private else "public"))
    print(f"written: {d / 'SKILL.md'}\nFill it in, add the name to a role in {HOME / 'roles/registry.yaml'} and that role's ROLE.md, then run: praxis sync"); return 0
def version():
    """The version of the code this command runs from, in words (core/tools/versions.py), and where that code is."""
    sys.path.insert(0, str(TREE / "core/tools")); import versions
    r = versions.describe(TREE); return f"{r['words']} ({r['where']})"
def status():
    print(f"version: {version()}")
    pub = sum(available(p.parent) for p in [*(TREE / "core/skills").glob("*/SKILL.md"), *(TREE / "core/skills/meta").glob("*/SKILL.md"), *(TREE / "extensions").glob("*/skills/*/SKILL.md")])
    prv = sum(available(p.parent) for p in (HOME / "skills").glob("*/SKILL.md")); loaders = len(list((TREE / "core/context/loaders").glob("*/LOADER.md"))) + len(list((HOME / "context/loaders").glob("*/LOADER.md")))
    roles = len(list((HOME / "roles").glob("*/ROLE.md"))); t = (HOME / "tools.yaml").read_text() if (HOME / "tools.yaml").is_file() else ""
    st = {k: len(re.findall(rf"status: {k}\b", t)) for k in ("verified", "fixed-untested", "parked", "missing")}
    last = json.loads((HOME / "state/last-sync.json").read_text()) if (HOME / "state/last-sync.json").is_file() else {}
    print(f"skills: {pub} public, {prv} private | loaders: {loaders} | roles: {roles} | tools: {st} | last sync: {last.get('time', 'never')}")
    try:
        c = connections(HOME); print(connections_line(c))
        if c["orca"]:
            rc, out = run(TREE / "extensions/orca/connect.py", "status", "--home", HOME)
            print("\n".join(out) if rc == 0 else "orca: which clicks are pending cannot be told (" + " ".join(out)[-200:] + ")")
    except plainfile.Error as e: print(f"connections: which are on cannot be told ({e})")
    return 0
def setup(a):
    import setup as px_setup   # adapters/setup.py: the core first, then each optional extension asked about
    return px_setup.main(a, HOME)
def connect(a):
    import connect as switch   # adapters/connect.py: px connect / px disconnect, one shape for every extension
    return switch.main(a, HOME)
def selected():
    """The installation this command keeps. A continuation that arrives with PRAXIS_INSTALLATION keeps that
    one (checked whole and of this home; anything else is refused, never replaced by `current`); a fresh command
    takes the installation this command belongs to (through `current`, as the launcher found it), or None from a
    checkout. Raises engine home's DamagedInstallation."""
    sys.path.insert(0, str(TREE / "core/engine")); import home as engine_home
    return engine_home.inherited() or engine_home.installation()
def job(a):
    if a[:1] == ["take"]: return room(a)   # px job take [ID]: the workflow command, the same program as px room take
    # Keep lifecycle and argument validation in the engine; job.py hands itself to the interpreter the home's engine.json names.
    # The engine of the installation this command keeps (selected()); a checkout's own engine otherwise.
    sys.path.insert(0, str(TREE / "core/engine")); import home as engine_home
    try: inst = selected()
    except engine_home.DamagedInstallation as e: print(f"px job: {e}"); return 1
    engine = (inst / "code" if inst is not None else TREE) / "core/engine/job.py"
    return subprocess.run([PY, "-I", "-B", str(engine), *a], env=python_env()).returncode
def room(a):
    # The Orca room doorway of the same code as `job` (the installation this command keeps, else this checkout).
    sys.path.insert(0, str(TREE / "core/engine")); import home as engine_home
    try: inst = selected()
    except engine_home.DamagedInstallation as e: print(f"px room: {e}"); return 1
    code = (inst / "code" if inst is not None else TREE) / "extensions/orca/room.py"
    return subprocess.run([PY, "-I", "-B", str(code), *a, "--home", str(HOME)], env=python_env()).returncode
def routine(a):
    # The home's routines tool; PRAXIS_HOME passes through, so a rehearsal home works unchanged. routines.py never
    # schedules; `routine align` is the scheduler connection and edits only the jobs OWNERS.yaml names. From an
    # installation, the tool is the one installed with it from the home commit (homeproc/tools), and the run keeps
    # that installation for every handle it resolves (PRAXIS_INSTALLATION); a damaged installation is refused.
    # The installation is selected(): a continuation keeps the one it inherits, even when `current` has
    # moved on; an inherited value that is not a whole installation of this home is refused.
    home = HOME
    sys.path.insert(0, str(TREE / "core/engine")); import home as engine_home
    try: inst = selected()
    except engine_home.DamagedInstallation as e: print(f"px routine: {e}"); return 1
    env = python_env()
    if inst is not None: env["PRAXIS_INSTALLATION"] = str(inst)
    tool = (inst / "homeproc" if inst is not None else home) / "tools/routines" / ("align.py" if a[:1] == ["align"] else "routines.py"); a = a[1:] if a[:1] == ["align"] else a   # align: the scheduler connection
    if not tool.is_file(): print(f"no routines tool at {tool}"); return 1
    return subprocess.run([PY, "-B", str(tool), *a], env=env).returncode   # -B: the tool may import installed modules
def ask(a):
    if len(a) != 3 or a[1] not in ("--ask", "--ask-file"): print("usage: praxis ask ROLE --ask BRIEF | --ask-file PATH"); return 2
    reg = (HOME / "roles/registry.yaml").read_text(); m = re.search(rf"(?mi)^\s*- id:\s*{re.escape(a[0])}\s*\n\s*name:\s*(.+)$", reg)
    if not m: m = re.search(rf"(?mi)^\s*- id:\s*\S+\s*\n\s*name:\s*(.+)\n(?:\s+(?!- id:)\S.*\n)*?\s+formerly:\s*\[[^\]]*\b{re.escape(a[0])}\b[^\]]*\]", reg)   # a former name or id
    name = m.group(1).strip() if m else a[0]; f = HOME / "bin" / re.sub(r"[^a-z]", "", name.lower().split()[0])
    if not f.is_file(): print(f"no role command for {a[0]}: run praxis sync"); return 2
    t0 = time.time(); rc = subprocess.run([str(f), a[1], str(Path(a[2]).resolve()) if a[1] == "--ask-file" else a[2]]).returncode
    head = f.read_text().splitlines()[1]; print(f"[role.ask] {f.name}: {head.split('; ', 1)[-1]}; {time.time() - t0:.0f}s; exit {rc}", file=sys.stderr); return rc
def main(a):
    if not a or a[0] in ("-h", "--help"): print(__doc__); return 0
    if a[0] == "--version": print(version()); return 0
    if a[0] == "bundle":   # bundles: adapters/bundle.py (px bundle --help)
        import bundle; return bundle.cli(a[1:], HOME)
    if a[0] == "manual":   # the manual: core/tools/manual.py (px manual --help); `where` reads this home and its installation
        import install; return install.manual_cli(a[1:], HOME)
    if a[0] in ("install", "rollback", "status", "sync"):   # the pinned installation: adapters/install.py (px install --help)
        import install; r = install.cli(a, HOME, {"status": status, "sync": sync})
        if r is not None: return r
    return {"check": lambda: 0 if check() else 1, "sync": sync, "status": status, "connect": lambda: connect(a), "disconnect": lambda: connect(a), "setup": lambda: setup(a[1:]), "ask": lambda: ask(a[1:]), "job": lambda: job(a[1:]), "room": lambda: room(a[1:]), "routine": lambda: routine(a[1:]), "new-skill": lambda: new_skill(a[1], "--private" in a) if len(a) > 1 else 1}.get(a[0], lambda: (print(__doc__), 1)[1])()
if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
