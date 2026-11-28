"""A made-up home for the engine's tests. Nothing in it is anyone's: the principal is "Alex Example", the accounts are
"work", "personal" and "openai" with example identities, the roles are ids only, and the send guard is the stand-in in
fakes/no_send.py. Each suite writes it afresh under its output folder and points PRAXIS_HOME at it before it imports
any engine module (they read the home when they are imported).

Output folder: PRAXIS_ENGINE_TEST_OUT, else <TMPDIR>/praxis-engine-tests. The picture needs d2: PRAXIS_TEST_D2, else d2
on PATH. A ledger is verified against an independent verifier when PRAXIS_TRACE_REFERENCE names one, else by the
engine's own ledger.verify only.
"""
import json, os, shutil, sys, tempfile
from pathlib import Path

TESTS = Path(__file__).resolve().parent
ROLES = {"planner": "Planner", "researcher": "Literature research",
         "writer": "Scholarly writer", "inspector": "Inspector", "economist": "Economics",
         "organization-theorist": "Organization", "computational-scientist": "Computational",
         "coordinator": "Coordinator", "assistant": "Executive assistant"}


def out_root() -> Path:
    # resolved, as the engine names its run folders: the default temporary folder may sit behind a link (macOS /tmp)
    return Path(os.environ.get("PRAXIS_ENGINE_TEST_OUT") or Path(tempfile.gettempdir()) / "praxis-engine-tests").resolve()


def make(root: Path) -> Path:
    h = root / "home"
    for d in ("state", "skills/workflow-plan/data", "claude-profile"):
        (h / d).mkdir(parents=True, exist_ok=True)
    (h / "praxis.yaml").write_text(
        f"home: {h}\nprincipal:\n  name: Alex\n  full_name: Alex Example\n"
        f"handles:\n  state: {h}/state\n  skill-data: {h}/skills/<skill name>/data\n")
    reg = "roles:\n" + "".join(f"  - id: {rid}\n    name: {name}\n    skills: [briefing]\n" for rid, name in ROLES.items())
    (h / "roles").mkdir(exist_ok=True)
    (h / "roles/registry.yaml").write_text(reg)
    for rid, name in ROLES.items():
        (h / "roles" / rid).mkdir(exist_ok=True)
        (h / "roles" / rid / "ROLE.md").write_text(f"---\nid: {rid}\n---\n## Responsibility\n{name}, for the tests.\n")
    d2 = os.environ.get("PRAXIS_TEST_D2") or shutil.which("d2")
    engine = {
        "schema": "praxis-engine-config-v2", "python": sys.executable, "send_guard": str(TESTS / "fakes/no_send.py"),
        **({"d2": d2} if d2 else {}),
        "accounts": {
            "work": {"words": "on your work account", "provider": "anthropic", "identity": {"email_domain": "work.example"}},
            "personal": {"words": "on your personal account", "provider": "anthropic",
                         "identity": {"email": "principal@personal.example", "orgId": "personal-org"}},
            "openai": {"words": "on your OpenAI account", "provider": "openai",
                       "identity": {"account_id": "fake-account"}}},  # the id the fake codex records
        "routes": {
            "hermes-opus": {"account": "work", "profile": "made-up-profile", "models": ["claude-alpha-1-0"],
                            "signins": {"anthropic-oauth-1": {"account": "work", "source": "the test home's statement"}},
                            # a sign-in's account is a configured association; this home accepts it, explicitly
                            "accept_configured_association": True},
            "claude-fable": {"account": "personal", "config_dir": str(h / "claude-profile"),
                             "models": ["claude-beta-2-0", "claude-alpha-1-0"]},
            "orca-openai": {"account": "openai", "models": ["gpt-1.1-gamma", "gpt-1-delta"]}},
        "orca": {"workspace": f"path:{root}"},
        "brief_bounds": ["Never run the test's forbidden file through anything."]}
    (h / "engine.json").write_text(json.dumps(engine, indent=1))
    (h / "skills/workflow-plan/data/settings.json").write_text(json.dumps({
        "planning_seat": {"seat": "Planner", "role": "planner", "models": ["claude-beta-2-0"]},
        "frontier_models": ["claude-beta-2-0", "gpt-1-delta"],
        "permissions": {"openai": {"permitted": False, "words": "No OpenAI run in these tests.",
                                   "source": "the test home"}}}, indent=1))
    (h / "tools.yaml").write_text("tools:\n  files.read:\n    effect: read\n    implementation: \"the program's own Read "
                                  "tool\"\n    status: verified\n")
    os.environ["PRAXIS_HOME"] = str(h)
    return h


def identity(account: str) -> dict:
    """The login a fake program reports for an account of the test home."""
    return {"work": {"email": "principal@work.example", "orgId": "work-org"},
            "personal": {"email": "principal@personal.example", "orgId": "personal-org"}}[account]
