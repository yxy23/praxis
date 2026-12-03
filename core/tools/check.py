#!/usr/bin/env python3
"""Check Praxis 5 files against the contracts. check.py PATH [PATH ...]   (a skill folder, a role folder, or a tree)
Exit 0 when everything passes; otherwise list every problem and exit 1.

check.py --bundle FOLDER   a bundle (core/contracts/bundle.md), with no skip rule: every .md file in it, README.md
included, is checked, whatever its name or the names on its path; the forbidden words (products, models, runners,
machine paths, schedules) are matched without regard to case; and `about:` lifts the app and product rules only, never
a model name, a runner, a schedule or a machine path. The home's apps are read from PRAXIS_HOME (or ~/Praxis),
never from a file in the bundle."""
import re, sys
from pathlib import Path
LIMITS = {"SKILL.md": 1200, "ROLE.md": 600, "LOADER.md": 300, "ENTRY.md": 400}
LANE_LIMIT = 300
# Apps and services a skill must reach through a tool interface: a short generic list, and the home's own
# (`check: apps: [...]` in the praxis.yaml of the folder checked, else of PRAXIS_HOME or ~/Praxis).
GENERIC_APPS = ("Gmail", "Outlook", "Dropbox", "iCloud", "OneDrive", "Google Drive", "Slack", "Notion", "Obsidian",
                "Zotero", "PowerPoint", "Keynote")
BUNDLE = sys.argv[1:2] == ["--bundle"]
MODELS = {"GPT", "Gemini", "Opus", "Sonnet", "Haiku", "Qwen"}   # in a bundle, never lifted by about:
def home_apps(paths):
    import os
    sys.path.insert(0, str(Path(__file__).resolve().parent)); from praxis_home import parse_yaml
    env = os.environ.get("PRAXIS_HOME")
    for c in [*([] if BUNDLE else (Path(p) for p in paths)), *([Path(env).expanduser()] if env else []), Path.home() / "Praxis"]:
        f = c if c.suffix in (".yaml", ".yml") else c / "praxis.yaml"
        if f.is_file():
            try: node = (parse_yaml(f.read_text(encoding="utf-8")) or {}).get("check") or {}
            except Exception: return []
            return [str(x) for x in (node.get("apps") or [])] if isinstance(node, dict) else []
    return []
APPS = r"\b(?:" + "|".join(re.escape(a) for a in dict.fromkeys([*GENERIC_APPS, *home_apps(sys.argv[1:])])) + r")\b"
FORBID = [(r"\b(?:Orca|Hermes)\b", "a product used as a runner"), (r"\b(?:dispatcher|dispatch plan|worktree|as an? (?:Orca )?worker|terminal pane)\b", "a runner"),
          (r"\b(?:Claude|Codex|GPT|Gemini|Opus|Sonnet|Haiku|Qwen|OpenAI|Anthropic)\b", "a product or model"),
          (r"(?:/Users/|~/\.|\$HOME|system/memory|<vault>|VAULT_ROOT|iCloud~)", "a machine or vault path"),
          (r"\b(?:cron|launchd|LaunchAgent)\b|\bat (?:[01]?\d|2[0-3]):[0-5]\d\b", "a schedule")]
SKILL_SECTIONS = ["## Purpose", "## When not to use", "## Inputs", "## Procedure", "## Output", "## Done means", "## Stop and ask"]
def front(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S); return (m.group(1), text[m.end():]) if m else (None, text)
def _named(p):
    own = p if p.name in ("ROLE.md", "SKILL.md") else next((q for q in (p.parent / "ROLE.md", p.parent.parent / "ROLE.md", p.parent / "SKILL.md", p.parent.parent / "SKILL.md") if q.is_file()), None)
    return re.findall(r"[\w-]+", (re.search(r"(?m)^about:\s*\[(.*?)\]", own.read_text(errors="replace")) or [None, ""])[1]) if own else []
def check_file(p):
    p = p.resolve(); out = []; t = p.read_text(errors="replace"); fm, body = front(t); words = len(body.split())
    if p.name in LIMITS and words > LIMITS[p.name]: out.append(f"{words} words; the limit is {LIMITS[p.name]}")
    if p.parent.name == "lanes" and words > LANE_LIMIT: out.append(f"{words} words; a lane's limit is {LANE_LIMIT}")
    root = p.parent if p.name == "SKILL.md" else p.parent.parent if p.parent.name in ("lanes", "references") else p.parent
    sk = root / "SKILL.md"; about = re.findall(r"[\w-]+", (re.search(r"(?m)^about:\s*\[(.*?)\]", sk.read_text(errors="replace")) or [None, ""])[1]) if sk.is_file() else []
    for m in re.finditer(APPS, t):
        if m.group(0) not in about and m.group(0) not in _named(p): out.append(f"line {t.count(chr(10), 0, m.start()) + 1}: '{m.group(0)}' is an app or service; name the tool interface, or list it under about:")
    own = p if p.name in ("ROLE.md", "SKILL.md") else next((q for q in (p.parent / "ROLE.md", p.parent.parent / "ROLE.md", p.parent / "SKILL.md", p.parent.parent / "SKILL.md") if q.is_file()), None)
    named = re.findall(r"[\w-]+", (re.search(r"(?m)^about:\s*\[(.*?)\]", own.read_text(errors="replace")) or [None, ""])[1]) if own else []
    ft, top = t, re.match(r"---\n.*?\n---\n", t, re.S)
    if BUNDLE and top and p == Path(sys.argv[2]).resolve() / "bundle.md":   # the extensions it needs are named there, and nowhere else
        ft = re.sub(r"(?m)^(\s*extensions:\s*\[)([^\]\n]*)(\])", lambda x: x.group(1) + " " * len(x.group(2)) + x.group(3), t[:top.end()], count=1) + t[top.end():]
    for pat, what in FORBID:
        for m in re.finditer(pat, ft, re.I if BUNDLE else 0):   # in a bundle, in any case: "claude", "CRON", "/users/"
            if BUNDLE:
                fold = m.group(0).casefold()
                if fold in {x.casefold() for x in named} and what in ("a product used as a runner", "a product or model") and fold not in {x.casefold() for x in MODELS}: continue
            elif m.group(0) in named: continue
            line = t.count("\n", 0, m.start()) + 1; out.append(f"line {line}: '{m.group(0)}' is {what}")
    if p.name == "SKILL.md":
        if fm is None: out.append("no frontmatter")
        else:
            for k in ("name", "description", "scope"):
                if not re.search(rf"(?m)^{k}:\s*\S", fm): out.append(f"frontmatter lacks '{k}'")
            n = re.search(r"(?m)^name:\s*(\S+)", fm)
            if n and n.group(1).strip("'\"") != p.parent.name: out.append("frontmatter name differs from the folder name")
        pos = -1
        for s in SKILL_SECTIONS:
            i = body.find("\n" + s); i = body.find(s) if i < 0 and body.startswith(s) else i
            if i < 0: out.append(f"missing section '{s}'")
            elif i < pos: out.append(f"section '{s}' is out of order")
            else: pos = i
    for h in re.findall(r"\{[a-z]+:[\w.-]+\}", t):
        if not re.fullmatch(r"\{(?:memory|context|out|tool|ref|skill):[\w.-]+\}", h): out.append(f"unknown handle {h}")
    return out
def targets(path):
    path = Path(path)
    if path.is_file(): return [path]
    return sorted(q for q in path.rglob("*.md") if q.name in LIMITS or q.name == "PROCEDURE.md" or q.parent.name in ("lanes", "references"))
bad = 0
if BUNDLE:
    top = Path(sys.argv[2]); files = sorted(top.rglob("*.md"))   # every .md, README.md included
    for f in files:
        probs = check_file(f)
        if probs:
            bad += 1; print(f"FAIL {f}"); [print("   ", x) for x in probs]
    print("checked; files with problems:", bad); sys.exit(1 if bad else 0)
for a in sys.argv[1:] or ["."]:
    for f in targets(a):
        if any(part in (".claude", ".agents", ".hermes") for part in f.parts): continue
        if any((q / "THIRD-PARTY.md").is_file() for q in [f.parent, *f.parents][:4]): continue
        if "/contracts/" in str(f) or "/docs/" in str(f) or "/reference/" in str(f) or f.name in ("README.md", "BARE-TEST.md") or f.name.endswith(".private.md"): continue
        probs = check_file(f)
        if probs:
            bad += 1; print(f"FAIL {f}"); [print("   ", x) for x in probs]
print("checked; files with problems:", bad); sys.exit(1 if bad else 0)
