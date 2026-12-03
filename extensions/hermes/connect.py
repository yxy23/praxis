#!/usr/bin/env python3
"""px connect hermes / px disconnect hermes (adapters/extension.py gives the shape: plan | apply | off | status).

apply --roles ID,... writes bots/hermes.yaml, one bot per role, named as the role registry names it; the next px sync
then makes or updates each role's Hermes profile (extensions/hermes/build.py). It is refused, in one sentence, unless
`hermes` is on PATH and this is the primary machine (<home>/state/primary), where scheduled jobs and chat bots run.
The map is written only where there is none, where it lists no bot, or over the bytes px connect hermes wrote; a map
written by hand is left as it is. off removes that map and never deletes a Hermes profile: it names them, to delete in
Hermes if wanted. plan and apply both run the Hermes builder's dry run of the map first (it writes nothing); when it
fails, they stop with its answer before anything is written.
connect.py plan|apply|off|status [--home DIR] [--roles ID,...]"""
import os, re, subprocess, sys
from pathlib import Path
HERE = Path(os.path.realpath(__file__, strict=True) if sys.version_info >= (3, 10) else Path(__file__).resolve(strict=True)).parent
TREE = HERE.parents[1]; sys.path.insert(0, str(TREE / "adapters")); sys.path.insert(0, str(TREE / "core/tools"))
from extension import Refused, main  # noqa: E402
import connections, plainfile  # noqa: E402

MAP = "bots/hermes.yaml"


def roles(ext, wanted):
    """[(id, name, route or None)] for the role ids asked, from the registry and the terminal map; Refused for one that
    is not a role."""
    _, reg = ext.read("roles/registry.yaml")
    names = dict(re.findall(r"(?m)^\s*- id:\s*(\S+)\s*\n\s*name:\s*(.+?)\s*$", reg or ""))
    routes = {}
    for f in ("bots/terminal.yaml", "bots/orca.yaml"):
        _, text = ext.read(f)
        for b in connections.bots(text, str(ext.home / f)) if text is not None else []: routes.setdefault(b["role"], b.get("route"))
    ids = [x.strip() for x in (wanted or "").split(",") if x.strip()]
    if not ids: raise Refused("say which roles get a Hermes bot: --roles ID,... (role ids from roles/registry.yaml)")
    bad = [x for x in ids if x not in names]
    if bad: raise Refused(f"not roles in roles/registry.yaml: {', '.join(bad)}")
    return [(x, names[x], routes.get(x)) for x in dict.fromkeys(ids)]


def text_of(rs):
    out = "# Doorways to roles in Hermes, one Hermes profile per bot. Written by px connect hermes; px disconnect hermes removes it.\nextension: hermes\nbots:\n"
    for rid, name, route in rs: out += f"  - role: {rid}\n    name: {name}\n" + (f"    route: {route}\n" if route else "")
    return out


def where_ok(ext):
    if not plainfile.exists(ext.home / "state/primary"):
        raise Refused("Hermes runs scheduled jobs and chat bots, so it is connected only on the primary machine (state/primary); this is not it. Nothing was written")
    if not plainfile.which("hermes"): raise Refused("Hermes is not installed here (no hermes on PATH). Nothing was written")


def current(ext):
    raw, text = ext.read(MAP)
    listed = connections.bots(text, str(ext.home / MAP)) if text is not None else []
    return raw, text, listed


def dry_run(ext, new):
    """The Hermes builder's dry run of the map `new` (writes nothing). Its answer is printed whole; a run that failed
    stops here, so that nothing is written, committed or installed after a failed look at Hermes."""
    try: r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "build.py"), "--home", str(ext.home), "--map", "-"], input=new.encode("utf-8"), capture_output=True)
    except OSError as e: raise Refused(f"the Hermes builder's dry run cannot be run ({e}). Nothing was written")
    said = (r.stdout + r.stderr).decode("utf-8", "replace").strip()
    print("Hermes builder, dry run:\n" + said)
    if r.returncode: raise Refused(f"the Hermes builder's dry run failed (exit {r.returncode}), as above. Nothing was written")


def plan(ext, a):
    where_ok(ext); rs = roles(ext, a.roles); new = text_of(rs); raw, text, listed = current(ext)
    if listed and not ext.owns(MAP, raw): raise Refused(f"{ext.home / MAP} lists bots and was not written by px connect hermes on this machine; edit it by hand")
    print(f"hermes: would write {MAP}:\n{new}")
    dry_run(ext, new)
    print(f'touches: ["{MAP}"]')


def apply(ext, a):
    where_ok(ext); rs = roles(ext, a.roles); new = text_of(rs).encode("utf-8"); raw, text, listed = current(ext)
    if raw == new: print("hermes: bots/hermes.yaml is as asked; nothing to change"); return
    if listed and not ext.owns(MAP, raw):
        raise Refused(f"{ext.home / MAP} lists bots and was not written by px connect hermes on this machine, or has changed since; edit it by hand. Nothing was written")
    dry_run(ext, new.decode("utf-8"))   # apply too, so that no caller writes the map after a failed look at Hermes
    ext.put(MAP, new, raw)
    print(f"hermes: {MAP} lists {', '.join(n for _, n, _ in rs)}; the next px sync makes or updates their Hermes profiles")


def off(ext, a):
    raw, text, listed = current(ext)
    if raw is None: print("hermes: not connected; nothing to change"); return
    ext.drop(MAP, raw)
    names = [b.get("name", b["role"]).lower() for b in listed]
    print("hermes: bots/hermes.yaml removed. Hermes profiles are never deleted by Praxis; kept: " + (", ".join(names) or "none")
          + ". Delete one in Hermes (hermes profile delete NAME) if you want it gone.")


def status(ext, a):
    _, _, listed = current(ext)
    print(f"hermes: {'on (' + str(len(listed)) + ' bots)' if listed else 'off'}")


if __name__ == "__main__":
    sys.exit(main("hermes", {"plan": plan, "apply": apply, "off": off, "status": status,
                             "flags": [("--roles", "the role ids that get a Hermes bot, comma-separated")]}, sys.argv[1:]))
