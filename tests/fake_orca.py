"""A stand-in for the `orca` program, answering only the read-only commands the Orca extension uses, in the shapes
Orca 1.4.273 answers them, as observed read only on a machine that runs it: `status --json`, `bot list --json`,
`automations list --json` (a bot-bound automation has executionTargetType `local` and names its bot in `bot.botId`,
beside `runsIn`, `resultsTo` and `chat`), and `bot chats --json` (an envelope of `bot` and `chats`; each chat has
`id`, `title`, `lastActivityAt`, `lastAsked`, `lastSaid`, `home`, `self`, `closed`). Only the keys of the chat
envelope and rows were observed: the values here are the stand-in's own. A bot's folder is the one under
~/.orca/bots whose bot.json holds the bot's id; its name need not be the bot's display name. Its state is the JSON
file $FAKE_ORCA:

  {"version": "1.4.273", "ready": true, "capabilities": [...], "bots": [{"id", "name", "agent", "paused", "server",
   "soul_purpose"}], "chats": {"<bot>": [{"id", "title", "lastSaid"}]}, "automations": [{"id", "name", "enabled",
   "executionTargetType", "executionTargetId", "bot"}]}

A bot's `specialty` is the first paragraph of SOUL.md in its folder when that file exists (as Orca shows it), else its
`soul_purpose`; a bot with "not_set_up": true has specialty null (Orca 1.4.284: a bot its owner has not set up yet;
on this computer its row also carries `chats`: {count, home}; tests/fixtures/orca-bot-list-not-set-up.json). The chats
of a bot on another computer are refused as Orca refuses them ("No bot named ..."). Every call is appended to
$FAKE_ORCA.calls; any other command (create, offer, send, remove, account, automations create...) is refused with exit 3 and logged, so a test can show it was never made. A test may give the
`result` of one command whole, of any shape, under "override": {"status" | "bot list" | "bot chats" | "automations
list": result}. For the room doorway's tests (test_workflow_room.py) only: "self": <bot> answers `bot chats --json`
without --bot as that bot's own listing (as Orca does when run from a bot's chat; the row marked `self` is the chat it
runs in), and "allow_send": true accepts `orchestration send` (exit 0, or exit 1 with "send_fails": true); only its
exit status is relied on, its words are the stand-in's own."""
import json, os, sys
from pathlib import Path

state = json.loads(Path(os.environ["FAKE_ORCA"]).read_text()); a = sys.argv[1:]
with open(os.environ["FAKE_ORCA"] + ".calls", "a") as f: f.write(json.dumps(a) + "\n")
J = "--json" in a; a = [x for x in a if x != "--json"]


def out(result):
    print(json.dumps({"id": "local", "ok": True, "result": result, "_meta": {"runtimeId": "r-1"}}))


def folder(b):
    root = Path.home() / ".orca/bots"
    for d in sorted(root.iterdir()) if root.is_dir() else []:
        try:
            if json.loads((d / "bot.json").read_text()).get("id") == b["id"]: return d
        except (OSError, ValueError): continue
    return None


def specialty(b):
    d = folder(b); p = d / "SOUL.md" if d else Path("/nonexistent")
    text = p.read_text() if p.is_file() else b.get("soul_purpose", "")
    first = next((x.strip().replace("\n", " ") for x in text.split("\n\n") if x.strip()), "")
    return first[:120] + ("…" if len(first) > 120 else "")


key = " ".join(a[:2]) if a[:2] in (["bot", "list"], ["bot", "chats"], ["automations", "list"]) else " ".join(a)
if "--help" in a: print("orca (stand-in)"); sys.exit(0)
if J and key in state.get("override", {}): out(state["override"][key])   # a test's answer of another shape, given whole
elif a == ["status"] and J:
    out({"app": {"running": True}, "runtime": {"state": "ready" if state.get("ready", True) else "starting", "reachable": state.get("ready", True),
                                              "appVersion": state.get("version", "1.4.273"), "capabilities": state.get("capabilities", ["bots.v1"])},
         "graph": {"state": "ready"}})
elif a == ["bot", "list"] and J:
    out({"bots": [{"id": b["id"], "name": b["name"], "agent": b.get("agent", "claude"), "paused": b.get("paused", False), "specialty": None if b.get("not_set_up") else specialty(b),
                   "linked": [], **({"chats": {"count": len(state.get("chats", {}).get(b["name"], [])), "home": True}} if b.get("not_set_up") and not b.get("server") else {}), **({"server": {"name": b["server"], "on": b["server"]}} if b.get("server") else {})} for b in state.get("bots", [])]})
elif a[:2] == ["bot", "chats"] and J and ("--bot" in a or state.get("self")):
    name = a[a.index("--bot") + 1] if "--bot" in a else state["self"]   # run from a bot's own chat: that bot, its chat marked self
    if name not in {b["name"] for b in state.get("bots", []) if not b.get("server")}: print(json.dumps({"id": "local", "ok": False, "error": "no such bot"})); sys.exit(1)
    b = next(b for b in state["bots"] if b["name"] == name)
    row = {"id": "", "title": "", "lastActivityAt": 0, "lastAsked": None, "lastSaid": None, "home": False, "self": False, "closed": False}
    out({"bot": {"id": b["id"], "name": b["name"]}, "chats": [{**row, **c} for c in state.get("chats", {}).get(name, [])]})
elif a == ["automations", "list"] and J:
    out({"automations": state.get("automations", []), "items": [], "orphanCount": 0})
elif a[:2] == ["orchestration", "send"] and state.get("allow_send"):   # only where a test allows it (the room's notices)
    if state.get("send_fails"): print("could not reach the bot", file=sys.stderr); sys.exit(1)
    print("Sent")
else:
    print(f"the stand-in refuses: orca {' '.join(a)}", file=sys.stderr); sys.exit(3)
