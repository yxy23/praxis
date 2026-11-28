"""The planner's catalogue, generated from the home at run time, never hand-written and never kept in the tree.

    PYTHON -I -B catalogue.py build     writes {state}/engine/catalogue.json in the home (`px job catalogue --rebuild`)
    PYTHON -I -B catalogue.py summary   says what the last build holds

What it reads (each file's sha256 goes into catalogue.json under "sources"); <home> is the home (home.py):
  <home>/roles/registry.yaml and each ROLE.md        bundles: every role as a reusable combination, marked example
  <home>/models.yaml, <home>/context/rules.md        which model each bundle's rules give it
  core/skills, <home>/skills, praxis.yaml skill_names   skills: what each is for, the tools it needs, held or released,
                                                      under the public name and the home's own name for it
  <home>/tools.yaml                                   tools: status (verified or not), effect, program-specific forms
  routes.py, launch.py, <home>/engine.json            routes and accounts, and which model runs where
  the workflow-plan skill's data/settings.json         the principal's standing instructions (permissions, allowances, ledger)
  {state}/jobs/**/attestation.json and the folders engine.json "attested_elsewhere" names
                                                      launches the engine has attested, per route, model and account
  examples/*.json and engine.json "earlier_graphs"    earlier graphs, copied into {state}/engine/graphs/
What it checks when built (cheaply, no model call): for each route, whether it can start at all now: the program is
there, the profile or login is readable and is the right account, the send guard is in force, and the principal's settings allow
it. The result is in routes.<route>.reachable_now with every check and its outcome.

The form is the one the engine's checker reads: models.<id>.{provider, label, attested, runs_on[{route, account}]},
skills.<name> and tools.<name> as status strings ("verified" or a reason), seats.<name> as words. Everything else
(bundles, skill_details, tool_details, routes, accounts, allowances, graphs, planning_seat) is for the planner.
"""
from __future__ import annotations

import datetime as dt, hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = HERE
sys.path.insert(0, str(ENGINE))
import home as H  # noqa: E402  (where the home is, and what its engine.json says)

HOME = Path.home()
PRAXIS = H.home()
PUBLIC_SKILLS = H.public_skills()
PRIVATE_SKILLS = H.private_skills()
ATTESTED_IN = [H.jobs()] + [Path(os.path.expanduser(p)) for p in H.config().get("attested_elsewhere") or []]
OUT = H.engine_state() / "catalogue.json"
GRAPHS = H.engine_state() / "graphs"

import launch  # noqa: E402  (ROUTES, ACCOUNTS: the words the engine uses)
import routes as R  # noqa: E402  (the real launchers: which model may run on which route and account)


# ---- a small reader for the YAML these files use: block maps, "- " lists, [a, b] and {k: v} on one line --------
def _scalar(v: str):
    v = v.strip()
    if v[:1] in "\"'" and v[-1:] == v[:1]:
        return v[1:-1].replace('\\"', '"')
    if v.startswith("[") and v.endswith("]"):
        return [_scalar(x) for x in _split(v[1:-1])] if v[1:-1].strip() else []
    if v.startswith("{") and v.endswith("}"):
        return {k.strip(): _scalar(x) for k, x in (p.split(":", 1) for p in _split(v[1:-1]))}
    return {"true": True, "false": False, "null": None, "~": None}.get(v, v)


def _split(s: str) -> list:
    out, depth, cur, quote = [], 0, "", ""
    for ch in s:
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "\"'":
            quote = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        elif ch == "," and depth == 0:
            out.append(cur); cur = ""; continue
        cur += ch
    return [x for x in out + [cur] if x.strip()]


def _uncomment(line: str) -> str:
    quote = ""
    for i, ch in enumerate(line):
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "\"'":
            quote = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            return line[:i].rstrip()
    return line.rstrip()


def yaml_load(text: str):
    lines = [(len(l) - len(l.lstrip(" ")), l.strip()) for l in map(_uncomment, text.splitlines()) if l.strip()]

    def block(i: int, indent: int):
        if lines[i][1].startswith("- "):
            out = []
            while i < len(lines) and lines[i][0] == indent and lines[i][1].startswith("- "):
                rest = lines[i][1][2:]
                if re.match(r"^[\w.-]+:(\s|$)", rest):  # "- key: v" opens a map whose keys continue below
                    lines[i] = (indent + 2, rest)
                    item, i = block(i, indent + 2)
                else:
                    item, i = _scalar(rest), i + 1
                out.append(item)
            return out, i
        out = {}
        while i < len(lines) and lines[i][0] == indent:
            key, _, val = lines[i][1].partition(":")
            if val.strip():
                out[key.strip()] = _scalar(val)
                i += 1
            elif i + 1 < len(lines) and lines[i + 1][0] > indent:
                out[key.strip()], i = block(i + 1, lines[i + 1][0])
            else:
                out[key.strip()], i = None, i + 1
        return out, i

    return block(0, lines[0][0])[0] if lines else {}


def frontmatter(path: Path) -> tuple[dict, str]:
    text = path.read_text(errors="replace")
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    return (yaml_load(m.group(1)) if m else {}), (text[m.end():] if m else text)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(cmd: list, env: dict | None = None, timeout: int = 60) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env={**R.clean_env(), **(env or {})})
    except (OSError, subprocess.TimeoutExpired) as exc:
        return subprocess.CompletedProcess(cmd, 127, "", f"{type(exc).__name__}: {exc}")


def mask(s: str) -> str:  # nothing long and opaque (a key, a token) ever reaches the catalogue
    return re.sub(r"[A-Za-z0-9_\-]{24,}", "<masked>", s)


def label(model: str) -> str:
    m = re.fullmatch(r"claude-([a-z]+)-(\d+)-(\d+)", model)
    if m:
        return f"{m.group(1).capitalize()} {m.group(2)}.{m.group(3)}"
    m = re.fullmatch(r"gpt-([\d.]+)-([a-z]+)", model)
    if m:
        return f"GPT-{m.group(1)} {m.group(2).capitalize()}"
    return model


# ---- the home ------------------------------------------------------------------------------------------------------
def read_skills(tools: dict) -> tuple[dict, dict]:
    found = {}
    for tree, scope in ((PUBLIC_SKILLS, "public"), (PRIVATE_SKILLS, "private")):
        for f in sorted(tree.rglob("SKILL.md")):
            if any(p.startswith(".") for p in f.relative_to(tree).parts):
                continue
            fm, _ = frontmatter(f)
            name = str(fm.get("name") or f.parent.name)
            needs = fm.get("needs") or {}
            d = found.setdefault(name, {"for": "", "tools": [], "capabilities": [], "where": [], "files": [], "held": False})
            d["for"] = d["for"] or str(fm.get("description", "")).strip()
            d["tools"] = sorted(set(d["tools"]) | set(needs.get("tools") or []))
            d["capabilities"] = sorted(set(d["capabilities"]) | set(needs.get("capabilities") or []))
            d["where"].append(scope)
            d["files"].append(str(f))
            d["held"] = d["held"] or (f.parent / "RELEASE-HOLD").is_file()
    # The home's own names for public skills (praxis.yaml skill_names: <name here>: <public name>). The
    # home's roles list a skill by its name here; it is the public skill under another name, not an unknown one.
    for own, public in skill_names().items():
        if public in found and own not in found:
            found[own] = {**found[public], "public_name": public,
                          "for": found[public]["for"] + f" (this home's name for the public skill {public})"}
    status = {}
    for name, d in found.items():
        unverified = [t for t in d["tools"] if tools.get(t, {}).get("status") != "verified"]
        if d["held"]:
            status[name] = "held: not released (RELEASE-HOLD)"
        elif unverified:
            status[name] = "not verified: needs " + ", ".join(
                f"{t} ({tools[t]['status']})" if t in tools else f"{t} (not in tools.yaml)" for t in unverified)
        else:
            status[name] = "verified"
        d["status"] = status[name]
    return status, found


def skill_names() -> dict:
    """praxis.yaml skill_names: {this home's name: the public name}."""
    return H.skill_names()


def responsibility(role_md: Path) -> str:
    _, body = frontmatter(role_md)
    m = re.search(r"## Responsibility\s*\n(.*?)(?:\n\n|\n##)", body, re.S)
    return " ".join(m.group(1).split()) if m else ""


def model_rule(role: str, models_yaml: dict) -> dict:
    """The model and route a role's rules give it (models.yaml; the home's rules give other Claude work to the account
    of the Hermes route)."""
    def where(entry: dict) -> tuple:
        if entry.get("provider") == "openai":
            return entry["model"], "orca-openai", H.account_of("orca-openai")
        if entry.get("provider") == "anthropic":
            return entry["model"], "hermes-opus", H.account_of("hermes-opus")
        return entry.get("model"), None, None
    cls = (models_yaml.get("classes") or {}).get("frontier") or {}
    for kind, words in (("pins", "pinned: must run on this model, no fallback (models.yaml pins)"),
                        ("preferences", "preferred when the allowance permits; otherwise it runs on its class "
                                        "(models.yaml preferences)")):
        if role in (models_yaml.get(kind) or {}):
            e = models_yaml[kind][role]
            m, r, a = where(e)
            out = {"model": m, "route": r, "account": a, "basis": words}
            if kind == "preferences":
                cm, cr, ca = where(cls)
                out["otherwise"] = {"model": cm, "route": cr, "account": ca, "basis": "its class, frontier (models.yaml classes)"}
            return out
    m, r, a = where(cls)
    hermes = (models_yaml.get("hermes") or {}).get(role)
    basis = (f"its class, frontier (models.yaml classes); other Claude work prefers the {H.account_of('hermes-opus')} "
             "account (rules.md)")
    if hermes:
        basis += f"; as a doorway it has its own Hermes profile on {hermes.get('provider')} {hermes.get('model')}"
    return {"model": m, "route": r, "account": a, "basis": basis}


def read_bundles(models_yaml: dict, skill_status: dict) -> dict:
    f = PRAXIS / "roles/registry.yaml"
    reg = yaml_load(f.read_text()) if f.is_file() else {}
    out = {}
    for r in reg.get("roles") or []:
        rid, name = r["id"], r["name"]
        role_md = PRAXIS / "roles" / rid / "ROLE.md"
        lessons = PRAXIS / "memory/roles" / f"{rid}.md"
        out[name] = {"role": rid, "kind": r.get("kind"), "example": True,
                     "for": responsibility(role_md) if role_md.is_file() else "",
                     "skills": r.get("skills") or [], "loaders": r.get("loaders") or [],
                     "unknown_skills": [s for s in r.get("skills") or [] if s not in skill_status],
                     "formerly": r.get("formerly") or [], "role_file": str(role_md),
                     "lessons": str(lessons) if lessons.is_file() else None,
                     "model_rule": model_rule(rid, models_yaml)}
    return out


# ---- routes, accounts and what can start now --------------------------------------------------------------------
RUNS_ON = {  # which model may run on which route and account: the real launchers' own preflight rules (routes.py)
    "hermes-opus": {"models": list(H.models_of("hermes-opus")), "account": H.account_of("hermes-opus"),
                    "source": "routes.Hermes.preflight: the models and the account the home names for this route only"},
    "claude-fable": {"models": list(H.models_of("claude-fable")), "account": H.account_of("claude-fable"),
                     "source": "engine.json routes.claude-fable.models and routes.Claude.preflight: the account the home names for this route only"},
    "orca-openai": {"models": list(H.models_of("orca-openai")), "account": H.account_of("orca-openai"),
                    "source": "engine.json routes.orca-openai.models and routes.Orca.preflight: the account the home names for this route only"},
}


def check(what: str, ok: bool, detail: str) -> dict:
    return {"check": what, "ok": bool(ok), "detail": mask(detail.strip())[:300]}


def probe_routes(settings: dict) -> dict:
    pin = R.Claude().pin()
    prof = R.Hermes.profile
    work = H.account_of("hermes-opus")
    out = {}
    # hermes-opus: the profile is readable, the guard is in force, an Anthropic sign-in is there, the gateway runs.
    c = []
    which = shutil.which("hermes")
    c.append(check("the hermes program is installed", which, which or "not found on PATH"))
    c.append(check("engine.json names the Hermes profile (routes.hermes-opus.profile)", prof, prof or "no profile named"))
    if which and prof:
        p = run(["hermes", "-p", prof, "config", "path"])
        c.append(check(f"Hermes profile {prof} is readable", p.returncode == 0 and p.stdout.strip(), p.stdout or p.stderr))
        hooks = run(["hermes", "-p", prof, "config", "get", "hooks"]).stdout
        c.append(check(f"the send guard is in force, fail closed, in profile {prof}",
                       str(R.GUARD) in hooks and "fail_closed: true" in hooks, "no_send.py in hooks.pre_tool_call, fail_closed"
                       if str(R.GUARD) in hooks else "guard not found in the profile's hooks"))
        model = run(["hermes", "-p", prof, "config", "get", "model"]).stdout
        wanted = H.models_of("hermes-opus")
        c.append(check(f"profile {prof} runs {' or '.join(wanted) or 'a model the home names'} through Anthropic",
                       any(w in model for w in wanted) and "anthropic" in model,
                       " ".join(model.split())))
        auth = run(["hermes", "-p", prof, "auth", "list", "anthropic"]).stdout
        bad = re.search(r"cool|exhaust|expired|disabled|rate.?limit", auth, re.I)
        c.append(check("an Anthropic sign-in is there and none is marked cooling down or exhausted",
                       "anthropic (" in auth and not bad, (bad.group(0) if bad else
                                                          f"{auth.count('oauth')} sign-in(s) listed, none marked")))
        gw = run(["hermes", "gateway", "status"]).stdout
        up = re.search(r"gateway is running|supervised by launchd \(PID \d+\)|PID \d+", gw, re.I)
        c.append(check("the Hermes gateway is running (a -z run goes through it)", up,
                       up.group(0) if up else (gw.splitlines()[0] if gw else "no answer")))
        login = R._json_or(run(["claude", "auth", "status", "--json"]).stdout) or {}
        follows = R.account_of_email(login.get("email"), login.get("orgId")) == work
        c.append(check(f"the default Claude login that the claude_code sign-in follows is the {work} account",
                       follows, f"a login of the {work} account" if follows else
                       f"not a login of the {work} account; any other sign-in is that account by the home's statement only"))
    out["hermes-opus"] = c
    # claude-fable: the profile in engine.json is signed in to the personal account.
    c = []
    which = shutil.which("claude")
    c.append(check("the claude program is installed", which, which or "not found on PATH"))
    if which and pin.get("config_dir"):
        a = R._json_or(run(["claude", "auth", "status", "--json"], env={"CLAUDE_CONFIG_DIR": pin["config_dir"]}).stdout) or {}
        same = a.get("loggedIn") and R.account_of_email(a.get("email"), a.get("orgId")) == pin["account"]
        c.append(check(f"the Claude profile named in engine.json is signed in to the {pin['account']} account", same,
                       "signed in to the account engine.json names" if same else "not signed in to that account"))
    else:
        c.append(check("engine.json names a Claude profile", False, "no routes.claude-fable.config_dir in engine.json"))
    c.append(check("the send guard file exists", R.GUARD.is_file(), str(R.GUARD)))
    out["claude-fable"] = c
    # orca-openai: the principal's standing instruction first; the programs are noted, nothing is started.
    c = []
    openai = (settings.get("permissions") or {}).get("openai") or {}  # the principal's permissions, by provider
    c.append(check("the principal's settings permit an OpenAI run", openai.get("permitted", True) is not False, openai.get("words", "")))
    for prog in ("codex", "orca"):
        w = shutil.which(prog)
        c.append(check(f"the {prog} program is installed", w, w or "not found on PATH"))
    out["orca-openai"] = c
    return out


def attested(roots: list | None = None) -> dict:
    """Launches the engine has attested from each program's own record: (route, model, account) -> [dates]. The
    engine writes attestation.json in the attempt's engine/ folder, one folder below attempt.json
    (attempt-N/attempt.json, attempt-N/engine/attestation.json); the older form keeps both in one folder. Both are
    counted, in the home's jobs and in the folders engine.json names (attested_elsewhere)."""
    seen = {}
    for a in sorted({x for root in (roots or ATTESTED_IN) if root.is_dir() for x in root.rglob("attestation.json")}):
        t = next((p / "attempt.json" for p in (a.parent, a.parent.parent) if (p / "attempt.json").is_file()),
                 a.parent / "attempt.json")
        try:
            task, rec = json.loads(t.read_text())["task"], json.loads(a.read_text())
        except (OSError, ValueError, KeyError):
            continue
        if "standin" in str(a) or rec.get("model") != task.get("model") or rec.get("account") != task.get("account"):
            continue  # a stand-in, or a launch whose model or account the record did not confirm
        day = dt.date.fromtimestamp(a.stat().st_mtime).isoformat()
        seen.setdefault((task["route"], task["model"], task["account"]), set()).add((str(a.parent), day))
    return seen


# ---- earlier graphs -------------------------------------------------------------------------------------------------
GRAPH_SOURCES = [
    (ENGINE / "examples/workshop-panel.json", "workshop-panel.json",
     "Written feedback on every submission to a workshop: one assessment per submission found at run time "
     "(for-each), a second reader when an assessment is unclear, a synthesis, a trace check and a two-model review "
     "panel, with a hash ledger.",
     "Checked by the engine's checker and run end to end with stand-in agents in the engine's test suite; never run "
     "with real agents."),
    (ENGINE / "examples/research-small.json", "research-small.json", "", "An engine test example, run with stand-ins."),
    (ENGINE / "examples/research-allowance.json", "research-allowance.json", "", "An engine test example, run with stand-ins."),
] + [(Path(os.path.expanduser(x["file"])), x.get("name") or Path(x["file"]).parent.name + ".json", x.get("for", ""),
      x.get("proven", "REAL")) for x in H.config().get("earlier_graphs") or [] if isinstance(x, dict) and x.get("file")]


def graph_shape(g: dict) -> str:
    groups = g.get("groups") or []
    kinds = [("for each " + x["for_each"]["item"]) if "for_each" in x else ("review panel" if "accept_rule" in x
                                                                             else "parallel group") for x in groups]
    models = sorted({label(n["model"]) for n in g.get("nodes") or []})
    return (f"{len(g.get('nodes') or [])} pieces; {', '.join(kinds) or 'no groups'}; {len(g.get('loops') or [])} "
            f"bounded loop(s); {sum(1 for e in g.get('edges') or [] if e.get('when'))} conditional edge(s); models: "
            f"{', '.join(models)}; ledger {(g.get('settings') or {}).get('ledger', 'off')}")


def copy_graphs() -> list:
    GRAPHS.mkdir(parents=True, exist_ok=True)
    out = []
    for src, name, words, proven in GRAPH_SOURCES:
        if not src.is_file():
            continue
        g = json.loads(src.read_text())
        if proven == "REAL":
            state = json.loads((src.parent / "state.json").read_text()) if (src.parent / "state.json").is_file() else {}
            outcome = (state.get("state") or {}).get("outcome") or "unknown"
            day = dt.date.fromtimestamp(src.stat().st_mtime).isoformat()
            proven = f"Ran with real agents on {day}; the engine's outcome: {outcome}."
        dest = GRAPHS / name
        shutil.copyfile(src, dest)
        out.append({"name": name.removesuffix(".json"), "file": str(dest), "copied_from": str(src), "sha256": sha(dest),
                    "for": words or g.get("objective", ""), "objective": g.get("objective", ""), "shape": graph_shape(g),
                    "proven": proven})
    return out


# ---- build ---------------------------------------------------------------------------------------------------------
def build() -> dict:
    settings = H.settings()
    tools_yaml = (yaml_load((PRAXIS / "tools.yaml").read_text()) if (PRAXIS / "tools.yaml").is_file() else {}).get("tools") or {}
    models_yaml = yaml_load((PRAXIS / "models.yaml").read_text()) if (PRAXIS / "models.yaml").is_file() else {}
    tool_status = {t: ("verified" if d.get("status") == "verified" else str(d.get("status") or "unknown"))
                   for t, d in tools_yaml.items()}
    skill_status, skill_details = read_skills(tools_yaml)
    bundles = read_bundles(models_yaml, skill_status)
    for name, b in bundles.items():
        for s in b["skills"]:
            if s in skill_details:
                skill_details[s].setdefault("bundles", []).append(name)

    checks = probe_routes(settings)
    seen = attested()
    routes = {}
    for route, rule in RUNS_ON.items():
        ok = all(c["ok"] for c in checks[route] if not c["check"].startswith("the default Claude login"))
        why = "; ".join(f"{c['detail'].rstrip('.')} (failed check: {c['check']})" for c in checks[route] if not c["ok"])
        routes[route] = {"words": launch.ROUTES[route], "account": rule["account"], "models": rule["models"],
                         "rule_source": rule["source"], "reachable_now": ok,
                         "why": "every check passed" if ok else why, "checks": checks[route],
                         "attested_launches": sum(len(v) for (r, _, _), v in seen.items() if r == route),
                         "note": "Reachable means it can start at all: checked without any model call. Allowance left "
                                 "today is not known until a run is refused."}
    models = {}
    for m in list(dict.fromkeys(x for rule in RUNS_ON.values() for x in rule["models"])) + [
            str(c.get("model")) for c in (models_yaml.get("classes") or {}).values() if c.get("provider") == "local"]:
        provider = next((H.accounts().get(rule["account"], {}).get("provider") for rule in RUNS_ON.values()
                         if m in rule["models"]), None) or "local"
        runs_on = []
        for route, rule in RUNS_ON.items():
            if m in rule["models"]:
                dates = sorted({d for _, d in seen.get((route, m, rule["account"]), set())})
                runs_on.append({"route": route, "account": rule["account"], "reachable": routes[route]["reachable_now"],
                                "why": routes[route]["why"], "attested_launches": len(seen.get((route, m, rule["account"]), ())),
                                "last_attested": dates[-1] if dates else None})
        reach = any(r["reachable"] for r in runs_on)
        models[m] = {"provider": provider, "label": label(m), "attested": any(r["attested_launches"] for r in runs_on),
                     "runs_on": runs_on, "reachable_now": reach,
                     "why": "reachable on " + ", ".join(f"{r['route']} ({r['account']})" for r in runs_on if r["reachable"])
                     if reach else ("no engine route runs it" if not runs_on else "; ".join(r["why"] for r in runs_on))}
    for b in bundles.values():
        mr = b["model_rule"]
        mr["reachable_now"] = bool(mr.get("model") in models and any(
            r["route"] == mr.get("route") and r["account"] == mr.get("account") and r["reachable"]
            for r in models[mr["model"]]["runs_on"]))
    seat_cfg = settings.get("planning_seat") or {}
    for b in bundles.values():  # the principal's words on the planning seat supersede the models.yaml pin
        if b["role"] == seat_cfg.get("role"):
            b["model_rule"]["superseded"] = (f"For planning, the principal's choice per job: {' or '.join(label(m) for m in seat_cfg.get('models', []))}"
                                             f" ({seat_cfg.get('source', '')}). The models.yaml pin is kept as written.")
    hermes_profiles = {}
    for p in sorted((HOME / ".hermes/profiles").iterdir()) if (HOME / ".hermes/profiles").is_dir() else []:
        cfg = run(["hermes", "-p", p.name, "config", "get", "model"]).stdout
        prov = re.search(r"provider:\s*(\S+)", cfg)
        hermes_profiles[p.name] = prov.group(1) if prov else "unknown"
    allowances = [{"provider": prov, "hermes_profiles": sorted(n for n, x in hermes_profiles.items() if x == prov), **d}
                  for prov, d in (settings.get("daily_allowance_providers") or {}).items()]
    permissions = settings.get("permissions") or {}
    sources = [PRAXIS / "roles/registry.yaml", PRAXIS / "models.yaml", PRAXIS / "tools.yaml", H.config_file(),
               PRAXIS / "context/rules.md", H.settings_file(), ENGINE / "routes.py", ENGINE / "launch.py"]
    cat = {
        "about": "The planner's catalogue, generated by catalogue.py build from the home (see sources); never edit it "
                 "by hand. Bundles are the present roles, kept as examples of reusable combinations; a planner may "
                 "compose a new one. Reachability was checked when it was built, without any model call.",
        "built_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "sources": {str(p): sha(p) for p in sources if p.is_file()},
        "standing": {"permissions": permissions, "allowance_exception": settings.get("allowance_exception"),
                     "ledger": settings.get("ledger"),
                     "words": [p.get("words", "") for p in permissions.values() if p.get("permitted", True) is False]
                     + ([f"Allowance exception, the principal's words: \"{settings['allowance_exception']['words']}\""]
                        if settings.get("allowance_exception") else [])
                     + ([f"Ledger, the principal's words: \"{settings['ledger']['words']}\""] if settings.get("ledger") else [])},
        "models": models,
        "seats": {name: (b["for"] or b["role"]) + " (a role, kept as an example bundle)" for name, b in bundles.items()},
        "bundles": bundles,
        "skills": skill_status,
        "skill_details": skill_details,
        "tools": tool_status,
        "tool_details": {t: {k: d.get(k) for k in ("effect", "status", "implementation", "note", "by_runner") if d.get(k)}
                         for t, d in tools_yaml.items()},
        "routes": routes,
        "accounts": {a: {"words": launch.ACCOUNTS[a], "routes": [r for r, x in RUNS_ON.items() if x["account"] == a]}
                     for a in launch.ACCOUNTS},
        "hermes_profiles": hermes_profiles,
        "allowances": allowances,
        "planning_seat": {**(settings.get("planning_seat") or {}),
                          "reachable_models": [m for m in (settings.get("planning_seat") or {}).get("models", [])
                                               if models.get(m, {}).get("reachable_now")]},
        "frontier_models": settings.get("frontier_models", []),
        "graphs": copy_graphs(),
    }
    sys.path.insert(1, str(HERE))
    import plan as P  # the planner's own check, so that an earlier graph says whether it would pass today
    for x in cat["graphs"]:
        r = P.full_check(json.loads(Path(x["file"]).read_text()), cat)
        probs = r["engine_refusals"] + r["planner_refusals"]
        x["passes_today"] = r["ok"]
        x["today"] = ("passes today's check" if r["ok"] else f"refused by today's check ({len(probs)} problems), so "
                      "read it for its shape only, never copy its names: " + " | ".join(p[:160] for p in probs[:4]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_name(f".catalogue.{os.getpid()}.json")  # whole or not at all: planners read it while others build
    tmp.write_text(json.dumps(cat, indent=1, ensure_ascii=False) + "\n")
    os.replace(tmp, OUT)
    return cat


def summary(cat: dict) -> str:
    reach = [f"{r} ({x['account']}): {'can start now' if x['reachable_now'] else 'NOT reachable: ' + x['why']}"
             for r, x in cat["routes"].items()]
    sk = cat["skills"]
    tl = cat["tools"]
    lines = [f"Catalogue built {cat['built_at']} from {len(cat['sources'])} source files.",
             f"Bundles (roles kept as examples): {len(cat['bundles'])}.",
             f"Skills: {len(sk)}, of which {sum(v == 'verified' for v in sk.values())} verified, "
             f"{sum(v.startswith('held') for v in sk.values())} held, "
             f"{sum(v.startswith('not verified') for v in sk.values())} not verified.",
             f"Tools: {len(tl)}: " + ", ".join(f"{n} {s}" for s, n in sorted(
                 {s: sum(v == s for v in tl.values()) for s in set(tl.values())}.items())) + ".",
             f"Models: {len(cat['models'])}, reachable now: "
             + ", ".join(m for m, x in cat["models"].items() if x["reachable_now"]) + ".",
             "Routes: " + "; ".join(reach) + ".",
             f"Earlier graphs: {len(cat['graphs'])}."]
    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("build", "summary"):
        sys.exit("usage: catalogue.py build | summary")
    if sys.argv[1] == "build":
        print(summary(build()))
    else:
        print(summary(json.loads(OUT.read_text())))
