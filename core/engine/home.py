"""Where the engine finds the home, and what the home says about this machine. The one module that reads the home.

The home is PRAXIS_HOME (a folder, or its praxis.yaml) or ~/Praxis, through core/tools/praxis_home.py. From it:
  praxis.yaml   home, handles.state (run folders under {state}/jobs, the catalogue under {state}/engine), the skill
                data handle (the planner's settings), principal (how a brief names the principal), skill_names
  engine.json   this machine's engine settings, credential-free, schema "praxis-engine-config-v2":
    {"schema": "praxis-engine-config-v2",
     "python": "<an interpreter with Burr>",          the engine runs with it (-I -B); default: the one running now
     "d2": "<the d2 program>",                         default: d2 on PATH
     "send_guard": "<the send guard program>",         required to start any agent
     "accounts": {"<account id>": {"words": "on your ... account", "provider": "anthropic" | "openai",
                                   "identity": {"email_domain": "..."} | {"email": "...", "orgId": "..."}
                                               | {"account_id": "..."} (OpenAI: Codex's creator_account_id)}},
     "routes": {"hermes-opus":  {"account": "<id>", "profile": "<Hermes profile>", "models": ["<model id>", ...],
                                 "signins": {"<Hermes sign-in label>": {"account": "<id>", "source": "words"}},
                                 "accept_configured_association": true | false},
                "claude-fable": {"account": "<id>", "config_dir": "<the Claude profile folder>", "models": [...]},
                "orca-openai":  {"account": "<id>", "models": [...], "accept_configured_association": true | false}},
       "models": the model ids the route may run, as its program names them; none is assumed.
       A sign-in's account in "signins" (and an OpenAI account without an account_id) is a configured
       association, not an observed identity; it counts as the run's account only where the route says
       "accept_configured_association": true, and the attestation, the ending and the page say which it was.
     "orca": {"workspace": "<Orca workspace selector, e.g. path:/some/folder>"},
     "never_open": ["<path>", ...],                    added to the files every brief forbids
     "brief_bounds": ["<one more bound, in words>", ...],
     "attested_elsewhere": ["<folder holding earlier run folders>", ...],
     "earlier_graphs": [{"file": "<graph.json>", "for": "words", "proven": "words"}]}
Nothing private is written in this file; every value above comes from the home.
"""
from __future__ import annotations

import json, os, shutil, sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
TREE = ENGINE.parent.parent
sys.path.insert(0, str(ENGINE.parent / "tools"))  # core/tools: praxis_home.py
import praxis_home  # noqa: E402

SCHEMA = "praxis-engine-config-v2"
ROUTE_NAMES = ("hermes-opus", "orca-openai", "claude-fable")
DEFAULT_ACCOUNTS = {"work": {"words": "on your work account", "provider": "anthropic"},
                    "personal": {"words": "on your personal account", "provider": "anthropic"},
                    "openai": {"words": "on your OpenAI account", "provider": "openai"}}
DEFAULT_ROUTES = {"hermes-opus": {"account": "work", "signins": {}},
                  "claude-fable": {"account": "personal"}, "orca-openai": {"account": "openai"}}
NEVER_OPEN = ["~/.hermes/.env", "~/.hermes/auth.json", "~/.hermes/gateway-connections.json",
              "~/.hermes/gateway-connection-tokens.json", "~/.config/praxis/**"]


COMMAND = "px job"  # how the principal's commands to the engine are written (adapters/praxis_cli.py hands them to job.py)


def home() -> Path:
    return praxis_home.home().expanduser()


def place(handle: str, default: str | None = None, **subst) -> Path:
    return Path(praxis_home.place(handle, default, **subst)).expanduser()


def state() -> Path:
    return place("state", str(home() / "state"))


def jobs() -> Path:
    """Run folders: {state}/jobs/<job id>/."""
    return state() / "jobs"


def job_ref(run) -> str:
    """How a command names a run: its job id when it is one of the home's jobs, otherwise its full path."""
    run = Path(run)
    try:
        return run.name if run.resolve().parent == jobs().resolve() else str(run)
    except OSError:
        return str(run)


def engine_state() -> Path:
    """The generated catalogue and its copies of earlier graphs: {state}/engine/ (never in the tree)."""
    return state() / "engine"


def settings_file() -> Path:
    """The principal's standing words for planning: the workflow-plan skill's data folder in the home; from an
    installation, the copy installed with this engine from the home commit."""
    inst = installation()
    if inst is not None:
        return inst / "homeproc/skills/workflow-plan/data/settings.json"
    return place("skill-data", str(home() / "skills/<skill name>/data"), **{"skill name": "workflow-plan"}) / "settings.json"


def settings() -> dict:
    f = settings_file()
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}


def config_file() -> Path:
    return home() / "engine.json"


# Set by the apply gate (job.py unresolved) for as long as it runs: it reads no engine.json, so that it runs
# the same before an apply, after it and after an undo (whatever schema the file has), and every setting is the default.
READ_ONLY_GATE = False


def config() -> dict:
    """engine.json, or {} when the home has none. A file of another schema is refused, with the reason."""
    f = config_file()
    if READ_ONLY_GATE or not f.is_file():
        return {}
    value = json.loads(f.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or value.get("schema") != SCHEMA:
        raise ValueError(f"{f} is not an engine configuration of schema {SCHEMA}")
    return value


def accounts() -> dict:
    """{account id: {"words", "provider", "identity"}}: the home's own account names, or generic ones."""
    return config().get("accounts") or DEFAULT_ACCOUNTS


def route(name: str) -> dict:
    return {**DEFAULT_ROUTES.get(name, {}), **((config().get("routes") or {}).get(name) or {})}


def models_of(route_name: str) -> tuple:
    """The models the home lets this route run (engine.json routes.<route>.models); none when it names none."""
    return tuple(str(m) for m in route(route_name).get("models") or ())


def account_of(route_name: str) -> str:
    return route(route_name).get("account", "")


def login_matches(ident: dict, email: str, org=None) -> str:
    """How an account's identity claims this login: "email and organisation", "email", "email domain", or ""."""
    if ident.get("email") and email.lower() == str(ident["email"]).lower() and ident.get("orgId") in (None, org):
        return "email and organisation" if ident.get("orgId") else "email"
    if ident.get("email_domain") and email.lower().endswith("@" + str(ident["email_domain"]).lower()):
        return "email domain"
    return ""


def account_of_login(email, org=None) -> str | None:
    """The account a login proves, by the identity each account names in engine.json. Only a single match
    counts; a login that more than one account claims (identity_problems) proves none, so None, as when none
    matches."""
    if not isinstance(email, str) or not email:
        return None
    hits = [aid for aid, a in accounts().items() if isinstance(a, dict) and login_matches(a.get("identity") or {}, email, org)]
    return hits[0] if len(hits) == 1 else None


def identity_problems() -> list:
    """Identities in engine.json that overlap, so that one login (or one OpenAI account id) would be claimed
    by more than one account. Two equal domains; an exact email inside another account's domain; two equal emails
    unless both name different orgIds; two equal account ids. Each in words; [] when the identities are distinct."""
    ids = [(aid, a.get("identity") or {}) for aid, a in accounts().items() if isinstance(a, dict)]
    low = lambda v: str(v).lower() if v else ""
    out = []
    for i, (a, x) in enumerate(ids):
        for b, y in ids[i + 1:]:
            why = ""
            if x.get("email_domain") and low(x["email_domain"]) == low(y.get("email_domain")):
                why = f"both claim every login at {x['email_domain']}"
            elif x.get("email_domain") and low(y.get("email")).endswith("@" + low(x["email_domain"])):
                why = f"{b}'s login {y['email']} is also inside {a}'s domain {x['email_domain']}"
            elif y.get("email_domain") and low(x.get("email")).endswith("@" + low(y["email_domain"])):
                why = f"{a}'s login {x['email']} is also inside {b}'s domain {y['email_domain']}"
            elif x.get("email") and low(x["email"]) == low(y.get("email")) and \
                    not (x.get("orgId") and y.get("orgId") and x["orgId"] != y["orgId"]):
                why = f"both claim the login {x['email']}"
            elif x.get("account_id") and x["account_id"] == y.get("account_id"):
                why = f"both claim the OpenAI account id {x['account_id']}"
            if why:
                out.append(f"accounts {a} and {b} overlap in {config_file()}: {why}; a login there would prove neither")
    return out


def python() -> str:
    return os.path.expanduser(config().get("python") or sys.executable)


def d2() -> str | None:
    named = config().get("d2")
    return os.path.expanduser(named) if named else shutil.which("d2")


def send_guard() -> Path | None:
    named = config().get("send_guard")
    return Path(os.path.expanduser(named)) if named else None


def orca_workspace() -> str | None:
    return (config().get("orca") or {}).get("workspace")


def never_open() -> list:
    return list(dict.fromkeys(NEVER_OPEN + list(config().get("never_open") or [])))


# Parts of a path that no agent may read wherever they are (credential files, other programs' private data).
FORBIDDEN_PARTS = [".hermes/.env", ".hermes/auth.json", ".hermes/gateway-connections.json",
                   ".hermes/gateway-connection-tokens.json", ".config/praxis/", "Library/Containers/",
                   "Library/Group Containers/"]


def protected(path) -> str:
    """Why no agent may read `path`, or "" when nothing forbids it. Checked on the path as written (with ~
    expanded and . and .. taken out) and as resolved (a symbolic link, at any depth, is its target), each without
    regard to case (this machine's disks ignore it): FORBIDDEN_PARTS anywhere in it, and every pattern of the home's
    never_open. Only the path is looked at: the file is never opened (os.path.realpath reads links, not files)."""
    import fnmatch
    raw = os.path.expanduser(str(path))
    forms = {os.path.normpath(raw).lower()}
    try:
        forms.add(os.path.realpath(raw).lower())
    except (OSError, ValueError):
        pass
    for part in FORBIDDEN_PARTS:
        if any(part.lower() in f for f in forms):
            return f"it is a credential file or another program's private data ({part})"
    for pattern in never_open():
        pat = os.path.normpath(os.path.expanduser(str(pattern))).lower()
        if any(fnmatch.fnmatchcase(f, pat) or (pat.endswith("/**") and f == pat[:-3]) for f in forms):
            return f"the home forbids it (never_open: {pattern})"
    return ""


def brief_bounds() -> list:
    return [str(x) for x in config().get("brief_bounds") or []]


def principal_name() -> str:
    """How a brief names the principal: praxis.yaml principal.full_name, or "the principal"."""
    try:
        p = (praxis_home.load().get("principal") or {})
    except OSError:
        p = {}
    return str(p.get("full_name") or p.get("name") or "the principal")


def skill_names() -> dict:
    """praxis.yaml skill_names: {this home's name: the public name}."""
    try:
        return {str(k): str(v) for k, v in (praxis_home.load().get("skill_names") or {}).items()}
    except OSError:
        return {}


def public_skills() -> Path:
    return TREE / "core/skills"


class DamagedInstallation(RuntimeError):
    """This engine runs from an installed layout whose record is missing or wrong."""


def installation() -> Path | None:
    """The installation this engine belongs to (install.md: <installation>/code is this tree, beside its MANIFEST.json
    and the home's procedure in homeproc/), or None when it runs from a checkout (a git checkout or worktree, or a
    copy with no sign of an installed layout). An installed layout that is not whole (its manifest missing, unreadable
    or naming another installation, or its homeproc/ gone) raises DamagedInstallation: the engine then reads none of
    the home's procedure from the live home in its place. engine.json and the jobs' run folders are read live either
    way (config_file(), jobs()), as they are machine settings and data, not procedure."""
    inst = TREE.parent
    if (TREE / ".git").exists():
        return None
    signs = [x.name for x in (inst / "MANIFEST.json", inst / "homeproc", inst / "skills") if x.exists()]
    if inst.parent.name == "installs":
        signs.append("installs/")
    if TREE.name != "code" or not signs:
        return None
    return whole(inst, "this engine runs from the installation")


def whole(inst: Path, said: str = "the installation") -> Path:
    """`inst` when it is a whole installation (its MANIFEST.json names it and both commits, its homeproc/ is there);
    otherwise DamagedInstallation, which begins with `said`."""
    inst = Path(inst)
    wrong = []
    try:
        m = json.loads((inst / "MANIFEST.json").read_text(encoding="utf-8"))
        if not isinstance(m, dict):
            wrong.append("MANIFEST.json is not an object")
        else:
            if m.get("id") != inst.name:
                wrong.append(f"MANIFEST.json names installation {m.get('id')!r}, not {inst.name!r}")
            if not m.get("core_commit") or not m.get("home_commit"):
                wrong.append("MANIFEST.json names no core or home commit")
    except (OSError, ValueError) as exc:
        wrong.append(f"MANIFEST.json cannot be read ({exc.__class__.__name__})")
    if not (inst / "homeproc").is_dir():
        wrong.append("homeproc/ is missing")
    if not (inst / "code").is_dir():
        wrong.append("code/ is missing")
    if wrong:
        raise DamagedInstallation(f"{said} {inst}, which is not whole: " + "; ".join(wrong)
                                  + ". It reads nothing of the home's procedure from the live home instead; install again "
                                  "(px install) or return to the previous installation (px rollback).")
    return inst


def inherited() -> Path | None:
    """The installation a continuation inherits: PRAXIS_INSTALLATION, as the process that started this one
    named it, or None when none is named. A named installation must be whole and one of this home's (directly under
    <install root>/installs/, praxis.yaml install.root); anything else raises DamagedInstallation. It is never
    replaced by another installation, `current` included."""
    named = os.environ.get("PRAXIS_INSTALLATION")
    if not named:
        return None
    inst = Path(named).expanduser()
    try:
        node = praxis_home.load().get("install") or {}
    except (OSError, ValueError):
        node = {}
    root = node.get("root") if isinstance(node, dict) else None
    installs = Path(os.path.expanduser(str(root))) / "installs" if root else None
    try:
        mine = installs is not None and inst.is_absolute() and inst.is_dir() and inst.resolve().parent == installs.resolve()
    except OSError:
        mine = False
    if not mine:
        raise DamagedInstallation(f"PRAXIS_INSTALLATION names {named}, which is not an installation of this home (none "
                                  f"under {installs or 'an install root the home names'}); the run that named it is "
                                  "not moved to another installation. Start it again from the top.")
    return whole(inst, "PRAXIS_INSTALLATION names the installation")


def private_skills() -> Path:
    """The home's skills: from an installation, the copy installed with this engine from the home commit (pinned, as
    the public skills are); from a checkout, the home's working copy."""
    inst = installation()
    return inst / "homeproc/skills" if inst is not None else home() / "skills"


def roles() -> Path:
    return home() / "roles"
