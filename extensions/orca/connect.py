#!/usr/bin/env python3
"""px connect orca / px disconnect orca (adapters/extension.py gives the shape: plan | apply | off | status).

apply is refused, in one sentence, unless `orca` is on PATH and `orca status` says ready. It records the Orca version
and capabilities it saw (<home>/state/orca/record.json): px sync writes pages only while Orca is that version.
--roles ID,... writes bots/orca.yaml (only where there is none, where it lists no bot, or over the bytes px connect
orca wrote; a map written by hand is kept and used as it is). --adopt BOT,...|all makes pages a program wrote before
(an earlier generator's) this extension's own, by the hash of their current bytes, after the owner has read them; a
bot's page is in the folder whose bot.json holds the id Orca lists for it (build.bot_folder, as px sync and off find it);
--confirmed BOT,...|all records that the owner saw in Orca's window that those bots run the model their page says.
Then it prints the plan: what px sync will write, and the clicks only the owner can make (extensions/orca/build.py).
Orca creates a bot only when the owner presses Create bot; nothing here creates, removes or changes a bot.

off rewrites each page this extension wrote (its hash unchanged; its folder found by the bot's id as Orca lists it) to a short page saying the bot is not connected to
Praxis, removes the map it wrote, and names the bots to remove by hand. Before the map goes, the terminal commands a
5.0 home kept in it are written to bots/terminal.yaml when there is none, so they stay. It deletes nothing in Orca.
connect.py plan|apply|off|status [--home DIR] [--roles ID,...] [--adopt BOT,...|all] [--confirmed BOT,...|all]"""
import json, os, re, subprocess, sys
from pathlib import Path
HERE = Path(os.path.realpath(__file__, strict=True) if sys.version_info >= (3, 10) else Path(__file__).resolve(strict=True)).parent
TREE = HERE.parents[1]; sys.path.insert(0, str(TREE / "adapters")); sys.path.insert(0, str(TREE / "core/tools")); sys.path.insert(0, str(HERE))
from extension import Refused, main, sha  # noqa: E402
import connections, plainfile  # noqa: E402
import build  # noqa: E402

MAP, REC = "bots/orca.yaml", "state/orca/record.json"
OFF = "{bot} is not connected to Praxis any more and does no Praxis work. Remove it in Orca's window if it is no longer wanted.\n\n{mark}: not connected -->\n"


def ready():
    if not plainfile.which("orca"): raise Refused("Orca is not installed here (no orca on PATH). Nothing was written")
    try: seen = build.read_status()
    except build.Stop as e: raise Refused(f"Orca's state cannot be read ({e}). Nothing was written")
    if seen is None: raise Refused("Orca is not ready (orca status). Start Orca, then run this again. Nothing was written")
    try: bots = build.read_bots()   # the generator's own first reading, checked whole, taken before anything is written
    except build.Stop as e: raise Refused(f"Orca's bots cannot be read ({e}). Nothing was written")
    return seen, bots


def adoptions(arg, bots):
    """{bot name: hash of its page now} for --adopt BOT,...|all: each a bot Orca lists on this computer, its page in the
    folder whose bot.json holds its id (build.bot_folder); all of them looked at before anything is written."""
    if not arg: return {}
    by = {b["name"].casefold(): b for b in bots}
    if arg == "all": chosen = [b for b in bots if not b.get("server")]
    else:
        chosen = []
        for n in [x.strip() for x in arg.split(",") if x.strip()]:
            if n.casefold() not in by: raise Refused(f"{n} is not a bot Orca lists. Nothing was written")
            chosen.append(by[n.casefold()])
    bots_dir = Path.home() / ".orca/bots"; out = {}
    try:
        seen = build.folders(bots_dir) if chosen else {}
        for b in chosen:
            soul = build.bot_folder(b, bots_dir, seen) / "SOUL.md"; k, raw, _ = plainfile.read(soul)
            if k != "file": raise Refused(f"{soul} is {'absent' if k == 'absent' else plainfile.WHAT.get(k, k)}, not a plain file to adopt. Nothing was written")
            out[b["name"]] = (sha(raw), soul)
    except build.Stop as e: raise Refused(f"{e}")
    return out


def record(ext):
    raw, t = ext.read(REC)
    try: rec = json.loads(t) if t is not None else {}
    except ValueError: raise Refused(f"{ext.home / REC} is not the record the Orca extension keeps; left as it is")
    for k in ("pages", "confirmed", "adopted", "pending"): rec.setdefault(k, {} if k != "pending" else [])
    return raw, rec


def save(ext, raw, rec):
    data = (json.dumps(rec, indent=1, sort_keys=True) + "\n").encode("utf-8")
    if data != raw: plainfile.make_folders((ext.home / REC).parent); plainfile.replace(ext.home / REC, data, raw, mode=0o600)
    return data


def map_text(ext, wanted):
    _, reg = ext.read("roles/registry.yaml")
    names = dict(re.findall(r"(?m)^\s*- id:\s*(\S+)\s*\n\s*name:\s*(.+?)\s*$", reg or ""))
    ids = [x.strip() for x in wanted.split(",") if x.strip()]
    bad = [x for x in ids if x not in names]
    if bad or not ids: raise Refused(f"not roles in roles/registry.yaml: {', '.join(bad) or '(none given)'}")
    routes = {}
    _, t = ext.read("bots/terminal.yaml")
    for b in connections.bots(t, "bots/terminal.yaml") if t is not None else []: routes[b["role"]] = b.get("route")
    out = "# Doorways to roles in Orca: an Orca bot is expected for each. Written by px connect orca; px disconnect orca removes it.\nextension: orca\nbots:\n"
    for x in dict.fromkeys(ids): out += f"  - role: {x}\n    name: {names[x]}\n" + (f"    route: {routes[x]}\n" if routes.get(x) else "")
    return out


def run_build(ext, apply=False):
    """The generator's plan (or run), its answer printed whole; one that failed stops the action, said."""
    try: r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "build.py"), "--home", str(ext.home)] + (["--apply"] if apply else []), capture_output=True, text=True)
    except OSError as e: raise Refused(f"the Orca generator cannot be run ({e})")
    out = (r.stdout + r.stderr).strip(); print(out)
    if r.returncode: raise Refused(f"the Orca generator's plan failed (exit {r.returncode}), as above")
    return out


def plan(ext, a):
    ready(); raw, t = ext.read(MAP)
    listed = connections.bots(t, MAP) if t is not None else []
    if a.roles:
        new = map_text(ext, a.roles)
        if listed and not ext.owns(MAP, raw): raise Refused(f"{ext.home / MAP} lists bots and was not written by px connect orca on this machine; edit it by hand")
        print(f"orca: would write {MAP}:\n{new}")
    elif not listed: raise Refused("say which roles have an Orca bot: --roles ID,...")
    run_build(ext); print(f'touches: ["{MAP}"]')


def names(arg, rec, keys):
    return list(keys) if arg == "all" else [x.strip() for x in (arg or "").split(",") if x.strip()]


def apply(ext, a):
    seen, bots = ready(); adopt = adoptions(a.adopt, bots); raw, t = ext.read(MAP); listed = connections.bots(t, MAP) if t is not None else []
    if a.roles:
        new = map_text(ext, a.roles).encode("utf-8")
        if raw != new:
            if listed and not ext.owns(MAP, raw):
                raise Refused(f"{ext.home / MAP} lists bots and was not written by px connect orca on this machine, or has changed since; edit it by hand. Nothing was written")
            ext.put(MAP, new, raw); listed = connections.bots(new.decode("utf-8"), MAP)
    elif not listed: raise Refused("say which roles have an Orca bot: --roles ID,...")
    rraw, rec = record(ext); rec["seen"] = seen
    for n, (h, soul) in adopt.items():
        rec["adopted"][n] = h; print(f"orca: {n}'s page ({soul}) adopted as it is now (its hash recorded); px sync may now rewrite it")
    if a.confirmed:
        P = {e.get("name", e["role"]): e for e in listed}
        _, models = ext.read("models.yaml")
        sys.path.insert(0, str(TREE / "core/tools")); from praxis_home import parse_yaml
        classes = ((parse_yaml(models or "") or {}).get("classes") or {})
        for n in names(a.confirmed, rec, P):
            if n not in P: raise Refused(f"{n} is not a bot in {MAP}")
            rec["confirmed"][n] = build.model_line(P[n], classes)
    save(ext, rraw, rec)
    print(f"orca: connected to Orca {seen['version']}; px sync writes the pages of the bots on this computer and lists the owner's clicks")
    run_build(ext)


def off(ext, a):
    raw, t = ext.read(MAP); listed = connections.bots(t, MAP) if t is not None else []
    rraw, rec = record(ext); bots_dir = Path.home() / ".orca/bots"; where = {}
    if rec["pages"]:   # each page's folder by the bot's verified id, all found before anything is written
        if not plainfile.which("orca"): print("orca: Orca is not installed here (no orca on PATH): its bots' pages cannot be found and are left as they are")
        else:
            try:
                bots = {b["name"]: b for b in build.read_bots()}; seen = build.folders(bots_dir)
                for n in rec["pages"]:
                    b = bots.get(n)
                    if b is None: print(f"orca: {n}: not a bot Orca lists now; its page is left as it is"); continue
                    if b.get("server"): print(f"orca: {n}: lives on another computer; its page is left as it is"); continue
                    where[n] = build.bot_folder(b, bots_dir, seen)
            except build.Stop as e: raise Refused(f"{e}")
    for n, hashes in sorted(rec["pages"].items()):
        if n not in where: continue
        soul = where[n] / "SOUL.md"; k, cur, _ = plainfile.read(soul)
        if k != "file" or sha(cur) not in hashes: print(f"orca: {n}: page not Praxis's as written (or not here); left as it is"); continue
        new = OFF.format(bot=n, mark=build.MARK).encode("utf-8")
        if cur != new:
            if sha(new) not in hashes: hashes.append(sha(new))   # once: a run after a stop records nothing twice
            rraw = save(ext, rraw, rec); plainfile.replace(soul, new, cur)
            print(f"orca: {n}: page now says it is not connected to Praxis")
    if raw is None: print("orca: no bots/orca.yaml; nothing more to change"); return
    if not ext.owns(MAP, raw): raise Refused(f"{ext.home / MAP} was not written by px connect orca on this machine, or has changed since; left as it is (pages above done)")
    traw, tt = ext.read("bots/terminal.yaml")
    if traw is None and listed:   # the 5.0 place of the terminal commands: keep them
        keep = "bots:\n" + "".join(f"  - role: {b['role']}\n" + "".join(f"    {k}: {v}\n" for k, v in b.items() if k != "role" and k != "channels") for b in listed)
        ext.put("bots/terminal.yaml", keep.encode("utf-8"), None); print("orca: the terminal commands are kept in bots/terminal.yaml")
    ext.drop(MAP, raw)
    print("orca: bots/orca.yaml removed. Orca's bots are never removed by Praxis; remove them in Orca's window if wanted: "
          + (", ".join(b.get("name", b["role"]) for b in listed) or "none"))


def status(ext, a):
    _, t = ext.read(MAP); listed = connections.bots(t, MAP) if t is not None else []
    _, pend = ext.read("state/orca/pending.md")
    n = len([l for l in (pend or "").splitlines() if l.startswith("- ")])
    print(f"orca: {'on (' + str(len(listed)) + ' bots)' if listed else 'off'}" + (f"; {n} owner clicks pending: {ext.home / 'state/orca/pending.md'}" if listed and pend is not None else ""))
    for l in (pend or "").splitlines() if listed else []:
        if l.startswith("- Set up: "): print(f"orca: {l[10:].split('. ', 1)[0]}")


if __name__ == "__main__":
    sys.exit(main("orca", {"plan": plan, "apply": apply, "off": off, "status": status,
                           "flags": [("--roles", "the role ids that have an Orca bot"), ("--adopt", "pages written before to take as this extension's (bot names, or all)"),
                                     ("--confirmed", "bots whose model the owner confirmed in Orca's window (names, or all)")]}, sys.argv[1:]))
