#!/usr/bin/env python3
"""Which of the three optional connections a home has switched on: one rule, in one place, for px setup, px status,
px sync, px connect and the builders (core/contracts/bots.md).

  hermes    on when <home>/bots/hermes.yaml lists at least one bot
  orca      on when <home>/bots/orca.yaml lists at least one bot (a 5.0 entry whose channels leave out `chat` is a
            terminal command only, not a bot)
  obsidian  on when <home>/tools.yaml maps `knowledge.app`, the interface only the notes app provides (a folder of
            notes alone is core: the `knowledge` handle and the other knowledge.* tools)

An absent file, or a map with no bots, is off. Each file is read once and strictly (adapters/plainfile.py): one that
cannot be looked at or read whole, is not a plain file, is not UTF-8 or does not parse to its end raises
plainfile.Unknown, and is never taken as off.

connections.py [--home DIR]   prints the line px status shows; exit 1, with the reason, when it cannot be told.
"""
import argparse, os, re, sys
from pathlib import Path

HERE = Path(os.path.realpath(__file__, strict=True) if sys.version_info >= (3, 10) else Path(__file__).resolve(strict=True)).parent
sys.path.insert(0, str(HERE.parents[1] / "adapters")); sys.path.insert(0, str(HERE))
import plainfile  # noqa: E402

KEY = re.compile(r"^([A-Za-z_][\w-]*):(?:[ \t]+(.*?))?[ \t]*$")


def _text(path):
    """The file's text, read whole; None when it is established absent."""
    k, raw, _ = plainfile.read(path)
    if k == "absent": return None
    if k != "file": raise plainfile.Unknown(f"{path} is {plainfile.WHAT.get(k, k)}, not a plain file")
    try: return raw.decode("utf-8")
    except UnicodeDecodeError as e: raise plainfile.Unknown(f"{path} is not UTF-8 text ({e})")


def bots(text, where="the map"):
    """The bot entries of a map's text, parsed to its end: [{key: value}] for each `  - role: <id>` entry of `bots:`.
    Top-level keys other than `bots` are skipped whole (their lines indented). `bots: []` or `bots:` with no entry is
    an empty list. Anything else raises plainfile.Unknown."""
    out, top = [], None
    for n, line in enumerate(text.split("\n"), 1):
        bare = line.split(" #", 1)[0].rstrip() if not line.lstrip().startswith("#") else ""
        if not bare.strip(): continue
        if not line.startswith(" "):
            m = KEY.match(bare)
            if not m: raise plainfile.Unknown(f"{where}, line {n}: not a `key:` line; it does not parse")
            top = m.group(1)
            if top == "bots" and (m.group(2) or "") not in ("", "[]"):
                raise plainfile.Unknown(f"{where}, line {n}: `bots:` must be `[]` or a list of `- role:` entries")
            continue
        if top != "bots": continue
        m = re.match(r"^  - role:[ \t]*([\w-]+)$", bare)
        if m: out.append({"role": m.group(1)}); continue
        m = re.match(r"^    ([\w-]+):[ \t]*(.*)$", bare)
        if m and out: out[-1][m.group(1)] = m.group(2).strip().strip("'\""); continue
        raise plainfile.Unknown(f"{where}, line {n}: not a `- role:` entry or a line of one; it does not parse")
    return out


def orca_bots(text, where="bots/orca.yaml"):
    """The entries of an Orca map that are Orca bots: a 5.0 entry whose `channels:` does not include `chat` is a
    terminal command only (5.0 kept those here), not a bot."""
    return [b for b in bots(text, where) if "channels" not in b or "chat" in re.findall(r"[\w-]+", b["channels"])]


def tools(text, where="tools.yaml"):
    """The interface names mapped under `tools:`, parsed to its end."""
    out, top = set(), None
    for n, line in enumerate(text.split("\n"), 1):
        if not line.strip() or line.lstrip().startswith("#"): continue
        if not line.startswith(" "):
            m = KEY.match(line.split(" #", 1)[0].rstrip())
            if not m: raise plainfile.Unknown(f"{where}, line {n}: not a `key:` line; it does not parse")
            top = m.group(1)
            if top == "tools" and (m.group(2) or "") not in ("", "{}"): raise plainfile.Unknown(f"{where}, line {n}: `tools:` must be a mapping")
            continue
        if top != "tools": continue
        m = re.match(r"^  ([\w.-]+):[ \t]*(?:#.*)?$", line)
        if m: out.add(m.group(1)); continue
        if not line.startswith("    "): raise plainfile.Unknown(f"{where}, line {n}: not a tool entry or a line of one; it does not parse")
    return out


def connections(home):
    """{"hermes": bots in hermes.yaml, "orca": bots in orca.yaml, "obsidian": whether knowledge.app is mapped}."""
    home = Path(home); out = {}
    for name in ("hermes", "orca"):
        f = home / "bots" / f"{name}.yaml"; t = _text(f)
        out[name] = 0 if t is None else len((orca_bots if name == "orca" else bots)(t, str(f)))
    t = _text(home / "tools.yaml")
    out["obsidian"] = t is not None and "knowledge.app" in tools(t, str(home / "tools.yaml"))
    return out


def line(c):
    on = lambda n: f"on ({n} bot{'s' if n != 1 else ''})" if n else "off"
    return f"connections: hermes {on(c['hermes'])} | orca {on(c['orca'])} | obsidian {'on' if c['obsidian'] else 'off'}"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(prog="connections.py"); ap.add_argument("--home", default=os.environ.get("PRAXIS_HOME") or "~/Praxis")
    home = Path(ap.parse_args().home).expanduser(); home = home.parent if home.suffix in (".yaml", ".yml") else home
    try: print(line(connections(home)))
    except plainfile.Error as e: print(f"connections: which are on cannot be told ({e})"); sys.exit(1)
