"""The read-fault sweep, the stop-after-write sweep and the invariant (tests/writer_sweep.py) for each new writer of live
files in the plumbing: the entry files under `entry: import`, the notes folder's setup, px connect obsidian and hermes
(apply and off), and the role commands on a bare machine. Standard library only: python3 -m unittest
test_plumbing_sweeps (a few minutes; PRAXIS_SWEEP_LANES sets how many worlds run side by side, default 2)."""
import sys, unittest
from pathlib import Path
from writer_sweep import Sweep, listing, TREE

ROLE = "---\nid: coordinator\nname: Alex\n---\n# Alex\n\n## Responsibility\n\nKeeps the work moving.\n"
TOOLS = "# my tools\ntools:\n  mail.read:\n    effect: read\n    status: verified\n\n# kept at the end\n"
SETTINGS = "home: ~/Praxis\n# mine\nprincipal:\n  name: Robin\nhandles:\n  state: ~/Praxis/state\n"


def home(w, primary=False, maps=None):
    h = w / "user/Praxis"
    for d in ("roles/coordinator", "bots", "context", "state"): (h / d).mkdir(parents=True, exist_ok=True)
    (h / "praxis.yaml").write_text(SETTINGS); (h / "tools.yaml").write_text(TOOLS)
    (h / "roles/coordinator/ROLE.md").write_text(ROLE); (h / "roles/registry.yaml").write_text("roles:\n  - id: coordinator\n    name: Alex\n")
    (h / "context/ENTRY.md").write_text("# Entry\n")
    for f, t in (maps or {}).items(): (h / "bots" / f).write_text(t)
    if primary: (h / "state/primary").write_text("primary\n")
    (w / "bin").mkdir(exist_ok=True)
    return h


def same_except(w, keep):
    """Everything under the world but the paths in `keep` (and folders that hold them) is as at the start."""
    a, b = listing(w.parent / "start"), listing(w); keep = list(keep) + ["hermes/calls.jsonl"]   # the stand-in's own log of calls
    return [f"{k} changed" for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k) and not any(k == x or x.startswith(k + "/") or k.startswith(x + "/") for x in keep)]


def py(*a): return list(a)   # the script and its arguments; the sweep runs it under the instrument or plainly


def hermes_bin(w):
    """The Hermes stand-in of test_hermes_build in the world: profile list, show, create, config set and get answered as
    Hermes answers them, profiles under <world>/hermes."""
    from test_hermes_build import STANDIN
    (w / "hermes/profiles").mkdir(parents=True, exist_ok=True); (w / "hermes.py").write_text(STANDIN)
    (w / "bin").mkdir(exist_ok=True); hb = w / "bin/hermes"; hb.write_text(f"#!/bin/sh\nexec {sys.executable} -I -B {w / 'hermes.py'} \"$@\"\n"); hb.chmod(0o755)


def hermes_env(w): return {"FAKE_HERMES": str(w / "hermes")}


class PlumbingSweeps(unittest.TestCase):
    maxDiff = None

    def sweep(self, s):
        try:
            reads, runs, bad = s.faults(); writes, bad2 = s.stops()
        finally: s.close()
        print(f"\n  {s.name}: {reads} reads, {runs} fault runs; {writes} stops; unsafe {len(bad) + len(bad2)}", end=" ", file=sys.stderr)
        self.assertEqual(bad + bad2, [])

    def test_entry_files_import(self):
        def make(w):
            home(w); u = w / "user"
            for p, t in ((".claude/CLAUDE.md", "My own Claude rules.\n"), (".codex/AGENTS.md", "My own Codex rules.\n"), (".claude/agents/foreign.md", "mine\n")):
                (u / p).parent.mkdir(parents=True, exist_ok=True); (u / p).write_text(t)
        def inv(w):
            u = w / "user"; out = []
            for p, t in ((".claude/CLAUDE.md", "My own Claude rules.\n"), (".codex/AGENTS.md", "My own Codex rules.\n")):
                if not (u / p).read_text().startswith(t): out.append(f"{p}: the user's own text is not kept")
            return out + same_except(w, ["user/.claude/CLAUDE.md", "user/.codex/AGENTS.md", "user/.claude/praxis-entry.md", "user/.claude/agents/coordinator.md",
                                         "user/.claude/skills", "user/.agents/skills"])
        self.sweep(Sweep("entry import", make, lambda w: py(TREE / "adapters/build_user_level.py", "--home", w / "user/Praxis", "--apply"), inv))

    def test_notes_folder_setup(self):
        def make(w):
            home(w); n = w / "user/Notes"; n.mkdir(); (n / "Tide.md").write_text("# Tide\n\n[[Erosion]]\n")
        def inv(w):
            h = w / "user/Praxis"; out = []
            s = "".join(l for l in (h / "praxis.yaml").read_text().splitlines(True) if not l.startswith(("  knowledge:", "  knowledge.")))
            if s != SETTINGS: out.append("praxis.yaml: a line not the notes folder's changed")
            t = (h / "tools.yaml").read_text(); kept = []; skip = False
            for l in t.splitlines(True):
                if l.startswith("  knowledge."): skip = True; continue
                if skip and l.startswith("    "): continue
                skip = False; kept.append(l)
            if "".join(kept) != TOOLS: out.append("tools.yaml: a line not the knowledge tools' changed")
            return out + same_except(w, ["user/Praxis/praxis.yaml", "user/Praxis/tools.yaml", "user/Praxis/state/knowledge-index"])
        self.sweep(Sweep("notes folder setup", make, lambda w: py(TREE / "core/tools/knowledge/connector.py", "setup", "--folder", w / "user/Notes"), inv,
                         env=lambda w: {"PRAXIS_HOME": str(w / "user/Praxis")}, ignore=["user/Praxis/state/knowledge-index"]))   # the index: a cache, rebuilt

    def connect_sweep(self, name, action, maps=None, primary=False, args=(), first=None):
        def make(w):
            home(w, primary=primary, maps=maps)
            hermes_bin(w)
            if first:
                import subprocess
                r = subprocess.run([sys.executable, "-I", "-B"] + py(TREE / "extensions" / name / "connect.py", first, "--home", w / "user/Praxis", *args), capture_output=True, text=True)
                assert r.returncode == 0, r.stdout + r.stderr
        own = {"obsidian": ["user/Praxis/tools.yaml"], "hermes": ["user/Praxis/bots/hermes.yaml"]}[name] + [f"user/Praxis/state/connections/{name}.json", "user/Praxis/state/connections"]
        def inv(w):
            out = same_except(w, own)
            if name == "obsidian":
                t = (w / "user/Praxis/tools.yaml").read_text(); BLOCK = t[t.find("  knowledge.app:"):]
                body = t if "  knowledge.app:" not in t else t.replace(BLOCK[:BLOCK.find("status: fixed-untested\n") + len("status: fixed-untested\n")], "", 1)
                if body != TOOLS: out.append("tools.yaml: a line not knowledge.app's changed")
            return out
        self.sweep(Sweep(f"{name} {action}", make, lambda w: py(TREE / "extensions" / name / "connect.py", action, "--home", w / "user/Praxis", *args), inv,
                         env=hermes_env, ignore=["hermes/calls.jsonl"]))

    def test_obsidian_apply(self): self.connect_sweep("obsidian", "apply")
    def test_obsidian_off(self): self.connect_sweep("obsidian", "off", first="apply")
    def test_hermes_apply(self):
        self.connect_sweep("hermes", "apply", maps={"terminal.yaml": "bots:\n  - role: coordinator\n    name: Alex\n"}, primary=True, args=("--roles", "coordinator"))
    def test_hermes_off(self):
        def make(w):
            home(w, primary=True, maps={"terminal.yaml": "bots:\n  - role: coordinator\n    name: Alex\n"})
            hermes_bin(w)
            import os, subprocess
            r = subprocess.run([sys.executable, "-I", "-B"] + py(TREE / "extensions/hermes/connect.py", "apply", "--home", w / "user/Praxis", "--roles", "coordinator"), capture_output=True, text=True,
                               env={**os.environ, "PATH": f"{w / 'bin'}:/usr/bin:/bin", **hermes_env(w)})
            assert r.returncode == 0, r.stdout + r.stderr
        self.sweep(Sweep("hermes off", make, lambda w: py(TREE / "extensions/hermes/connect.py", "off", "--home", w / "user/Praxis"),
                         lambda w: same_except(w, ["user/Praxis/bots/hermes.yaml", "user/Praxis/state/connections/hermes.json"]), env=hermes_env, ignore=["hermes/calls.jsonl"]))

    def test_hermes_plan(self):
        """plan writes nothing, and a failed or cut answer of any read, the Hermes builder's or Hermes's, never ends 0."""
        def make(w): home(w, primary=True, maps={"terminal.yaml": "bots:\n  - role: coordinator\n    name: Alex\n"}); hermes_bin(w)
        self.sweep(Sweep("hermes plan", make, lambda w: py(TREE / "extensions/hermes/connect.py", "plan", "--home", w / "user/Praxis", "--roles", "coordinator"),
                         lambda w: same_except(w, []), env=hermes_env, ignore=["hermes/calls.jsonl"]))

    def test_role_commands_on_a_bare_machine(self):
        def make(w): home(w, maps={"terminal.yaml": "bots:\n  - role: coordinator\n    name: Alex\n"})
        self.sweep(Sweep("role commands", make, lambda w: py(TREE / "adapters/build_launchers.py", "--home", w / "user/Praxis", "--apply"),
                         lambda w: same_except(w, ["user/Praxis/bin/alex", "user/.local/bin/alex"])))


if __name__ == "__main__":
    unittest.main()
