"""px connect NAME [ARGS] --by WHO and px disconnect NAME --by WHO: switch one optional extension (obsidian, hermes or
orca) on or off. Praxis is whole without any of them.

1. Before anything is written: the home is a git checkout; when it runs from an installation, its HEAD is the home
   commit installed (else the home commits that wait to be installed are named and nothing is done: a connect never
   makes another change live); the files the extension will write have no uncommitted changes; --by names who
   installs.
2. extensions/NAME/connect.py apply (connect) or off (disconnect) writes only its own files (adapters/extension.py)
   and names them.
3. Exactly those paths are committed, then px install --by WHO and px sync. Without an installation, px sync alone.

`px connect obsidian --off` is the 5.0 form of `px disconnect obsidian`. `px connect NAME --plan` prints the plan and
writes nothing. Exit 0 when done or when there was nothing to change; 1 when refused or a step failed (the step's own
output is printed whole); 2 for a name that is not an extension.
"""
import json, os, subprocess, sys
from pathlib import Path

HERE = Path(os.path.realpath(__file__, strict=True) if sys.version_info >= (3, 10) else Path(__file__).resolve(strict=True)).parent
TREE = HERE.parent
sys.path.insert(0, str(HERE))
import plainfile  # noqa: E402
from skill_plan import installed  # noqa: E402

NAMES = ("obsidian", "hermes", "orca")


class Stop(Exception):
    pass


def git(home, *a):
    r = subprocess.run(["git", "-C", str(home), *a], capture_output=True, text=True)
    if r.returncode: raise Stop(f"git {' '.join(a[:2])} failed: {(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout


def last(out, key):
    """The JSON list on the line `key: [...]` an extension's connect.py ends with."""
    lines = [l for l in out.splitlines() if l.startswith(key + ": ")]
    if len(lines) != 1: raise Stop(f"the extension's answer has no single `{key}:` line")
    v = json.loads(lines[0][len(key) + 2:])
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v): raise Stop(f"the extension's `{key}:` line is not a list of paths")
    return v


def uncommitted(home, paths):
    """Those of `paths` (home-relative) that have changes not committed: changed, added, removed or untracked, each
    file named (git status, untracked files listed one by one)."""
    if not paths: return []
    out, items = [], git(home, "status", "--porcelain", "-z", "--untracked-files=all", "--", *paths).split("\0")
    i = 0
    while i < len(items):
        e = items[i]; i += 1
        if not e: continue
        out.append(e[3:])
        if e[0] in "RC": i += 1   # a rename or copy names its source next
    return out


def extension(name, action, home, args):
    r = subprocess.run([sys.executable, "-I", "-B", str(TREE / "extensions" / name / "connect.py"), action, "--home", str(home), *args],
                       capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def waiting(home):
    """The home files changed by commits after the installed one, [] when HEAD is installed or there is no
    installation; None when the home runs from no installation."""
    inst = installed(home)
    if inst is None: return None
    m = json.loads(plainfile.text(inst / "MANIFEST.json"))
    hc = m.get("home_commit"); head = git(home, "rev-parse", "HEAD").strip()
    if not hc: raise Stop("the installation records no home commit; install once with px install --by NAME first")
    return [] if head == hc else sorted(set(git(home, "diff", "--name-only", hc, head).split())) or [f"(commits {hc[:12]}..{head[:12]})"]


def commit(home, paths, message):
    """Commit exactly `paths` (added, changed or removed) and nothing else."""
    git(home, "add", "-A", "--", *paths)
    git(home, "commit", "-q", "-m", message, "--only", "--", *paths)


def finish(home, by, inst):
    """px install --by and px sync after a commit (px sync alone without an installation); False when one failed."""
    for cmd in ((["install", "--by", by],) if inst else ()) + (["sync"],):
        r = subprocess.run([sys.executable, "-I", "-B", str(TREE / "adapters/praxis_cli.py"), *cmd], capture_output=True, text=True,
                           env={**os.environ, "PRAXIS_HOME": str(home)})
        out = (r.stdout + r.stderr).strip(); print(f"px {cmd[0]}: {'ok' if r.returncode == 0 else 'FAILED'}")
        if r.returncode: print(out); return False
        tail = [l for l in out.splitlines() if l.startswith(("installed", "skill doorways", "Hermes agents", "Orca bots", "role commands"))]
        if tail: print("  " + "\n  ".join(tail))
    if not inst: print("this home has no installation yet: px install --by NAME makes one")
    return True


def main(argv, home):
    verb, rest = argv[0], argv[1:]
    if not rest or rest[0] not in NAMES:
        print(f"usage: px {verb} {'|'.join(NAMES)} [options] --by NAME   (praxis works without any of them)"); return 2
    name, rest = rest[0], rest[1:]
    by = None; plan = "--plan" in rest; rest = [x for x in rest if x != "--plan"]
    if "--by" in rest:
        i = rest.index("--by"); by = rest[i + 1] if i + 1 < len(rest) else None; rest = rest[:i] + rest[i + 2:]
    if name == "obsidian" and "--off" in rest: verb, rest = "disconnect", [x for x in rest if x != "--off"]
    action = "apply" if verb == "connect" else "off"
    try:
        if plan:
            rc, out = extension(name, "plan" if action == "apply" else "status", home, rest); print(out); return rc
        if plainfile.kind(home / ".git") == "absent": raise Stop(f"the home {home} is not a git checkout; px setup makes it one")
        wait = waiting(home); inst = wait is not None
        if wait: raise Stop("these home changes are committed and not yet installed; px " + verb + " never makes them live: "
                            + ", ".join(wait) + ". Install them first (px install --by NAME), or undo them, then run this again")
        if inst and not (by or "").strip(): raise Stop("say who installs: --by NAME (it is recorded with the installation)")
        if action == "apply":
            rc, out = extension(name, "plan", home, rest)
            if rc: print(out); return 1
            touches = last(out, "touches")
        else: touches = ["bots/hermes.yaml", "bots/orca.yaml", "bots/terminal.yaml", "tools.yaml"]
        dirty = uncommitted(home, touches)
        if dirty: raise Stop(f"{', '.join(dirty)} has changes not committed; commit or undo them first, so that px {verb} commits only its own")
        rc, out = extension(name, action, home, rest); print("\n".join(l for l in out.splitlines() if not l.startswith("changed: ")))
        if rc: return 1
        paths = [p for p in last(out, "changed") if not p.startswith("state/")]
        if not paths: print(f"px {verb} {name}: nothing to change"); return 0
        commit(home, paths, f"px {verb} {name}"); print(f"committed: {', '.join(paths)}")
        return 0 if finish(home, by, inst) else 1
    except (Stop, plainfile.Error, ValueError) as e:
        print(f"px {verb} {name}: {e}"); return 1
