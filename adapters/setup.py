"""px setup: Praxis on this computer in one command. The core first, assuming none of Obsidian, Hermes or Orca; then
each of the three is asked about, each defaulting to No. Run in the clone: python3 adapters/praxis_cli.py setup.

  Phase 0, look (writes nothing): Python 3.9 or later; git and a git identity; the clone a git checkout on main and not
    the home's own folder; what is at the home (nothing, a Praxis home, or something else: stop); whether the user-level
    entry files are Praxis's; at least one agent program (claude or codex) on PATH; whether ~/.local/bin is on PATH.
    It prints the plan and asks "Go ahead? [y/N]".
  Phase 1, core: the template copied to the home only where nothing is there (in one exclusive rename); the principal's
    names, this computer's name, the folder for finished briefs and the folder of Markdown notes (any folder; Enter to
    skip) written into praxis.yaml, filling only what is still unfilled; install.source and handles.ref from the clone;
    .gitignore; state/primary on a new home (a home brought from elsewhere is asked); `entry:` when it is not the
    default import; git init and a commit of what setup wrote; px sync, px install --by <first name>, px sync, px check,
    px status, stopping at the first that fails with its output whole; ~/.local/bin/px linked when asked.
  Phase 2, extensions: asked only after phase 1 succeeds, each default No, each showing its current state. Every Yes
    goes into one commit, one install and one sync. Setup never disconnects: a No means "don't connect".

Own bytes only: on every path that commits (the first run, a re-run, each extension, a run after a stop) setup commits
only bytes it recorded writing (state/setup.json; on a home it made, every file of the template) or that the extension
it just ran wrote. Before setup changes a file of the home (the notes folder's praxis.yaml and tools.yaml included,
which setup writes from what the knowledge connector made on a copy), the path and the hash of the bytes about to be
written are recorded and read back whole; a later run takes an uncommitted change as setup's own only when it is
exactly such a recorded intent. A file setup or an extension would write that has someone else's changes not committed is refused
and named, as px connect refuses it (adapters/connect.py's check); any other uncommitted change is left uncommitted,
byte for byte, and px install never installs it.

Scripted: --yes with the answers as flags (or --answers FILE, the same keys in YAML): a missing answer exits 2 before
anything is written; --yes never connects an extension or replaces an entry file without its own flag. --plan prints
the plan and writes nothing. Every file setup looks at, reads or writes goes through adapters/plainfile.py.

  px setup [--plan] [--yes] [--answers FILE] [--name N] [--full-name F] [--pronouns they|she|he] [--machine M]
           [--briefings DIR] [--notes DIR] [--entry import|replace|skip] [--link-px] [--primary]
           [--obsidian] [--hermes ROLE,...] [--orca ROLE,...]
"""
import argparse, json, os, re, secrets, subprocess, sys
from pathlib import Path

HERE = Path(os.path.realpath(__file__, strict=True) if sys.version_info >= (3, 10) else Path(__file__).resolve(strict=True)).parent
TREE = HERE.parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(TREE / "core/tools"))
import plainfile as pf  # noqa: E402
import connections  # noqa: E402
import connect as cx  # noqa: E402   (its check for changes not committed, the one px connect makes)

PRONOUNS = {"they": ("they", "their"), "she": ("she", "her"), "he": ("he", "his")}
CORE = [("name", "Your first name (how Praxis addresses you)"), ("full_name", "Your full name"), ("pronouns", "Your pronouns: they, she or he"),
        ("machine", "This computer's name (as Praxis should call it)"), ("briefings", "Folder for finished briefs")]
PLACEHOLDER = {"name": "<your first name>", "full_name": "<your full name>", "they": "<she, he or they>", "their": "<her, his or their>",
               "machine": "<the name of this computer>", "briefings": "<the folder where you want finished briefs>", "source": "<where you cloned Praxis>"}
IGNORE = "state/\nbin/\n.claude/\n.agents/\nAGENTS.md\nCLAUDE.md\n"
PRIMARY = b"This machine is the primary one: routines, scheduled jobs and chat bots run here. A second machine has no such file.\n"
RECORD = "state/setup.json"   # {path: [sha256 of each version setup wrote]}: setup's own, committed by a later run if a stop left it
MADE = "made by px setup from the template"   # RECORD["."] on a home setup made: every file of it is then recorded


class Stop(Exception):
    def __init__(self, why, code=1): super().__init__(why); self.code = code


def run(*cmd, home=None, cwd=None, input=None):
    env = {**os.environ, **({"PRAXIS_HOME": str(home)} if home else {})}; env.pop("PYTHONOPTIMIZE", None)
    r = subprocess.run([str(x) for x in cmd], capture_output=True, text=True, env=env, cwd=cwd, input=input)
    return r.returncode, (r.stdout + r.stderr).strip()


def px(home, *a):
    return run(sys.executable, "-I", "-B", TREE / "adapters/praxis_cli.py", *a, home=home)


def git(repo, *a):
    return run("git", "-C", repo, *a)


def tilde(p):
    p = pf.real(Path(p).expanduser()); h = pf.real(Path.home())
    try: return "~/" + p.relative_to(h).as_posix()
    except ValueError: return str(p)


class Setup:
    def __init__(self, a, home):
        self.a, self.home, self.wrote = a, Path(home), []
        self.answers = {k: getattr(a, k, None) for k in ("name", "full_name", "pronouns", "machine", "briefings", "notes", "entry", "hermes", "orca")}
        self.answers.update({k: getattr(a, k, False) for k in ("link_px", "primary", "obsidian")})
        if a.answers: self.answers.update(self.answers_file(a.answers))

    def answers_file(self, f):
        k, raw, _ = pf.read(pf.real(Path(f).expanduser()), any_links=True)
        if k != "file": raise Stop(f"{f} is not a plain file to read answers from", 2)
        from praxis_home import parse_yaml
        try: d = parse_yaml(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as e: raise Stop(f"{f} does not parse ({e})", 2)
        if not isinstance(d, dict): raise Stop(f"{f} is not a mapping of answers", 2)
        bad = sorted(set(d) - {"name", "full_name", "pronouns", "machine", "briefings", "notes", "entry", "link_px", "primary", "obsidian", "hermes", "orca"})
        if bad: raise Stop(f"{f}: not answers setup knows: {', '.join(bad)}", 2)
        return {k: (v if not isinstance(v, list) else ",".join(map(str, v))) for k, v in d.items()}

    def say(self, *lines): print("\n".join(lines), flush=True)

    def ask(self, question, default=False):
        if self.a.yes: return default
        try: got = input(f"{question} [{'Y/n' if default else 'y/N'}] ").strip().lower()
        except EOFError: got = ""
        return default if not got else got in ("y", "yes")

    def text_answer(self, key, prompt, default=None):
        v = self.answers.get(key)
        if v not in (None, ""): return str(v)
        if self.a.yes: return default
        try: got = input(f"{prompt}{f' [{default}]' if default else ''}: ").strip()
        except EOFError: got = ""
        return got or default

    # ---------------------------------------------------------------- phase 0
    def look(self):
        h, problems, facts = self.home, [], []
        if sys.version_info < (3, 9): problems.append("Python 3.9 or later is needed")
        if not pf.which("git"): problems.append("git is not on PATH")
        elif git(TREE, "var", "GIT_AUTHOR_IDENT")[0]: problems.append("git has no identity: git config --global user.name and user.email")
        if pf.kind(TREE / ".git") == "absent": problems.append(f"the clone {TREE} is not a git checkout")
        else:
            rc, br = git(TREE, "symbolic-ref", "--short", "HEAD")
            if rc or br != "main": problems.append(f"the clone is on {br or 'no branch'}, not main: git -C {TREE} checkout main")
        if str(pf.real(TREE)).lower() == str(pf.real(h)).lower() or pf.inside(pf.real(TREE), pf.real(h)):
            problems.append(f"the clone {TREE} is the home's own folder (macOS sees ~/praxis and ~/Praxis as one): clone it elsewhere")
        left = [n for n in (pf.names(h.parent) or []) if n.startswith(f".{h.name}.praxis-staging-setup-")]
        if left: facts.append(f"left by a stopped setup, kept and not used: {', '.join(left)}")
        k = pf.kind(h); self.state = "new" if k == "absent" else None
        if k == "dir":
            self.state = "home" if pf.is_file(h / "praxis.yaml") and pf.is_file(h / "roles/registry.yaml") else None
            if self.state is None: problems.append(f"{h} is there and is not a Praxis home; move it aside or set PRAXIS_HOME")
        elif k != "absent": problems.append(f"{h} is {pf.WHAT.get(k, k)}, not a folder")
        if self.state == "new" and not pf.is_dir(TREE / "core/template-home"): problems.append(f"the clone has no core/template-home to start a home from")
        agents = [p for p in ("claude", "codex") if pf.which(p)]
        if not agents: problems.append("neither claude nor codex is on PATH: with no agent program Praxis does nothing; install one first")
        for f in (Path.home() / ".claude/CLAUDE.md", Path.home() / ".codex/AGENTS.md"):
            kk = pf.kind(f)
            if kk == "absent": continue
            t = pf.text(f, errors="replace") if pf.is_file(f) else ""
            facts.append(f"~/{f.relative_to(Path.home()).as_posix()}: " + (f"a link to {pf.target(f)}, kept as it is (entry: replace writes through it)" if kk == "link" else
                                            "Praxis's" if "generated from adapters/" in t or "praxis entry" in t else "your own: kept, with one marked line or block added"))
        onpath = str(Path.home() / ".local/bin") in os.environ.get("PATH", "").split(os.pathsep)
        facts += [f"agent programs: {', '.join(agents) or 'none'}", f"~/.local/bin on PATH: {'yes' if onpath else 'no (role commands and px work from it once it is)'}"]
        self.say("Phase 0: look (nothing written)", f"  clone: {TREE}", f"  home: {h} ({'new: made from the template' if self.state == 'new' else 'a Praxis home: kept, only what is unfilled is filled' if self.state else 'not usable'})",
                 *("  " + x for x in facts))
        if problems: raise Stop("setup cannot go on:\n  " + "\n  ".join(problems))

    def need(self):
        """The core answers still needed, each with its prompt; checked before anything is written."""
        t = self.settings_text() if self.state == "home" else pf.text(TREE / "core/template-home/praxis.yaml")
        out = []
        for key, prompt in CORE:
            ph = PLACEHOLDER["they"] if key == "pronouns" else PLACEHOLDER[key]
            if ph in t: out.append((key, prompt))
        return out

    def settings_text(self):
        return pf.text(self.home / "praxis.yaml")

    # ---------------------------------------------------------------- phase 1
    def copy_template(self):
        """The template into a new folder beside the home, every file created exclusively and read back, then that folder
        renamed to the home in one exclusive step (never over anything that appeared meanwhile)."""
        src = TREE / "core/template-home"; inv = pf.walk(src)
        stage = self.home.parent / f".{self.home.name}.praxis-staging-setup-{os.getpid()}"   # a stopped setup's is kept and named
        os.mkdir(stage)
        for rel, e in sorted(inv.items()):
            p = stage / rel
            if e[0] == "dir": os.mkdir(p); continue
            if e[0] != "file": raise Stop(f"the template holds {rel}, which is not a file or a folder; nothing was placed (left in {stage})")
            k, data, _ = pf.read(src / rel)
            fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, e[2])
            try:
                view = memoryview(data)
                while view: view = view[os.write(fd, view):]
            finally: os.close(fd)
            if pf.read(p)[1] != data: raise Stop(f"{p} does not read back as copied; nothing was placed (left in {stage})")
        pf.make_folders(stage / "state"); pf.replace(stage / "state/primary", PRIMARY, None)   # a new home is the primary machine
        import hashlib   # every file copied, recorded as setup's own, so that a run after a stop commits these bytes and no others
        rec = {rel: [e[1]] for rel, e in inv.items() if e[0] == "file"}; rec["."] = [MADE]; rec["state/primary"] = [hashlib.sha256(PRIMARY).hexdigest()]
        pf.replace(stage / RECORD, (json.dumps(rec, indent=1, sort_keys=True) + "\n").encode(), None, mode=0o600)
        pf.rename_new(stage, self.home); self.wrote.append(".")

    def fill_settings(self):
        """praxis.yaml: what is still a placeholder, filled from the answers; nothing else changed."""
        p = self.home / "praxis.yaml"; k, raw, _ = pf.read(p)
        if k != "file": raise Stop(f"{p} is not a plain file")
        t = raw.decode("utf-8"); A = self.answers
        they, their = PRONOUNS[A["pronouns"]] if A.get("pronouns") else (None, None)
        subs = {"name": A.get("name"), "full_name": A.get("full_name"), "they": they, "their": their, "machine": A.get("machine"),
                "briefings": tilde(A["briefings"]) if A.get("briefings") else None, "source": str(TREE)}
        for key, value in subs.items():
            if value: t = t.replace(PLACEHOLDER[key], value)
        if pf.real(self.home) != pf.real(Path.home() / "Praxis"):   # the template names ~/Praxis; this home is elsewhere
            t = re.sub(r"(?m)(^home:\s*|:\s*)~/Praxis(?=/|\s*$)", lambda m: m.group(1) + tilde(self.home), t)
        if A.get("entry") and A["entry"] != "import" and not re.search(r"(?m)^entry:", t): t = t.rstrip("\n") + f"\nentry: {A['entry']}\n"
        if t.encode("utf-8") != raw: self.put("praxis.yaml", t.encode("utf-8"), raw)

    def small_files(self):
        gi = self.home / ".gitignore"; k, raw, _ = pf.read(gi)
        if k == "absent": self.put(".gitignore", IGNORE.encode(), None)
        elif k == "file" and any(x not in raw.decode("utf-8", "replace").split("\n") for x in IGNORE.split()):
            self.say(f"  note: {gi} does not ignore all of {IGNORE.split()}; it is yours and is left as it is")
        pr = self.home / "state/primary"
        if pf.kind(pr) == "absent":
            first = self.state == "new" or self.answers.get("primary") or self.ask("Is this the machine where scheduled jobs and chat bots run?", False)
            if first: pf.make_folders(pr.parent); pf.replace(pr, PRIMARY, None)

    def notes(self):
        """The notes folder, written by setup itself so that its intent is recorded before the home changes: the
        knowledge connector is run on a copy of praxis.yaml and tools.yaml in a working folder of setup's under state/
        (removed again only where each copy is exactly what was read there; else kept and named), and what it made is
        then put (recorded, then written) over the bytes read here: tools.yaml first, then praxis.yaml, whose
        `knowledge` handle is what says the notes folder is set, so a stop between the two is redone by the next run."""
        n = self.answers.get("notes")
        if not n: return
        from praxis_home import parse_yaml
        snap = {}   # one look at each: what is decided here and what the connector is given are the same bytes
        for f in ("praxis.yaml", "tools.yaml"):
            k, snap[f], _ = pf.read(self.home / f)
            if k != "file" and (k != "absent" or f == "praxis.yaml"): raise Stop(f"{self.home / f} is {pf.WHAT.get(k, k)}, not a plain file")
        if ((parse_yaml(snap["praxis.yaml"].decode("utf-8")) or {}).get("handles") or {}).get("knowledge"): return
        theirs = self.foreign(["praxis.yaml", "tools.yaml"])
        if theirs: raise Stop(self.not_ours(theirs, "the notes folder was not set"))
        work = self.home / "state" / f".praxis-staging-notes-{os.getpid()}-{secrets.token_hex(4)}"
        pf.make_folders(work.parent)
        try: os.mkdir(work)
        except OSError as e: raise Stop(f"no working folder {work} could be made for the notes folder ({e}); the notes folder was not set")
        try:
            for f, raw in snap.items():
                if raw is not None: pf.replace(work / f, raw, None, mode=0o600)
            rc, out = run(sys.executable, "-I", "-B", TREE / "core/tools/knowledge/connector.py", "setup", "--folder", Path(n).expanduser(), home=work)
            made = {f: pf.read(work / f) for f in snap}
            for f, (k, data, _) in made.items():
                if k == "file": pf.remove(work / f, data)
            os.rmdir(work)
        except (pf.Error, OSError) as e: raise Stop(f"setup's working copy for the notes folder, {work}, is left as it is: {e}")
        if rc: raise Stop(f"the notes folder could not be set:\n{out}")
        if any(k != "file" for k, _, _ in made.values()): raise Stop("the knowledge connector did not leave praxis.yaml and tools.yaml; the notes folder was not set")
        for f in ("tools.yaml", "praxis.yaml"):
            if made[f][1] != snap[f]: self.put(f, made[f][1], snap[f])
        self.say(f"  the notes folder {n}: the `knowledge` handle in praxis.yaml, the knowledge.* tools in tools.yaml")

    def record(self, rel, data):
        """Record (before the write it allows) that setup wrote these bytes at rel, so a later run commits them when a stop
        came between the write and the commit; a file with any other bytes is never committed by setup."""
        import hashlib
        rp = self.home / RECORD; k, raw, _ = pf.read(rp)
        rec = json.loads(raw) if k == "file" else {}
        h = hashlib.sha256(data or b"").hexdigest()
        if h not in rec.setdefault(rel, []):
            rec[rel].append(h); pf.make_folders(rp.parent); pf.replace(rp, (json.dumps(rec, indent=1, sort_keys=True) + "\n").encode(), raw, mode=0o600)
        if rel not in self.wrote: self.wrote.append(rel)

    def put(self, rel, data, raw):
        theirs = self.foreign([rel])
        if theirs: raise Stop(self.not_ours(theirs, f"{rel} was not written"))
        self.record(rel, data); pf.replace(self.home / rel, data, raw)

    def rec(self):
        k, raw, _ = pf.read(self.home / RECORD)
        if k not in ("file", "absent"): raise Stop(f"{self.home / RECORD} is {pf.WHAT.get(k, k)}, not setup's record")
        try: rec = json.loads(raw) if k == "file" else {}
        except ValueError: raise Stop(f"{self.home / RECORD} is not setup's record; left as it is")
        if not isinstance(rec, dict): raise Stop(f"{self.home / RECORD} is not setup's record; left as it is")
        return rec

    def own(self, rel, rec=None):
        """rel holds bytes setup recorded writing (a version of its own, whole)."""
        import hashlib
        rec = self.rec() if rec is None else rec
        k, raw, _ = pf.read(self.home / rel)
        return k == "file" and hashlib.sha256(raw).hexdigest() in (rec.get(rel) or [])

    def own_candidate(self, rel, rec):
        """rel is plainfile's candidate for a file setup writes (.<name>.praxis-new-<pid>-<random>, beside it), left by a
        stop inside that write, holding bytes setup recorded for that file: setup's own, kept where it is, never committed."""
        import hashlib
        d, _, n = rel.rpartition("/")
        m = re.match(r"^\.(.+)" + re.escape(pf.NEW) + r"\d+-[0-9a-f]+$", n)
        if not m: return False
        k, raw, _ = pf.read(self.home / rel)
        return k == "file" and hashlib.sha256(raw).hexdigest() in (rec.get((d + "/" if d else "") + m.group(1)) or [])

    def has_head(self):
        return pf.kind(self.home / ".git") != "absent" and git(self.home, "rev-parse", "--verify", "-q", "HEAD")[0] == 0

    def uncommitted(self, paths):
        try: return cx.uncommitted(self.home, paths)
        except cx.Stop as e: raise Stop(f"whether the home has changes not committed cannot be told ({e})")

    def foreign(self, paths):
        """Those of `paths` with changes not committed that are not setup's own bytes: someone else's, left as they are.
        (Before the first commit nothing is committed; commit() checks the whole home then.)"""
        if not self.has_head(): return []
        rec = self.rec()
        return [p for p in self.uncommitted(paths) if not self.own(p, rec)]

    @staticmethod
    def not_ours(paths, what):
        return (f"{', '.join(paths)} has changes not committed that setup did not write; {what}. Commit or undo them first, "
                "so that setup commits only its own; they are left as they are")

    def recorded(self):
        """Setup's own files a stopped run left uncommitted: those git shows with changes not committed (an ignored file
        is never one) whose bytes are a version setup recorded writing. Before the first commit, commit() checks the
        whole home instead."""
        if not self.has_head(): return []
        rec = self.rec(); mine = [rel for rel in rec if rel != "."]
        return [rel for rel in self.uncommitted(mine) if self.own(rel, rec)] if mine else []

    def commit(self, paths, message):
        if pf.kind(self.home / ".git") != "absent" and git(self.home, "rev-parse", "--verify", "-q", "HEAD")[0]:   # a repository with no commit yet
            paths, message = ["."], "px setup: the home"
        if pf.kind(self.home / ".git") == "absent":
            rc, out = git(self.home, "init", "-q", "-b", "main")
            if rc: raise Stop(f"git init failed: {out}")
            paths, message = ["."], "px setup: the home"
        if paths == ["."] and MADE in (self.rec().get(".") or []):   # the first commit of a home setup made: only setup's own files
            rec = self.rec(); every = self.uncommitted(["."])
            kept = [p for p in every if not self.own(p, rec) and self.own_candidate(p, rec)]
            theirs = [p for p in every if not self.own(p, rec) and p not in kept]
            if theirs: raise Stop(self.not_ours(theirs, "nothing was committed"))
            if kept:
                self.say(f"  left as they are, not committed: {', '.join(kept)} (a write setup started and a stop cut short)")
                paths = [p for p in every if p not in kept]
        paths = sorted(set(paths))
        if not paths: return False
        rc, out = git(self.home, "add", "-A", "--", *paths)
        if rc: raise Stop(f"git add failed: {out}")
        rc, st = git(self.home, "diff", "--cached", "--name-only", "--", *paths)
        if rc: raise Stop(f"git diff --cached failed: {st}")
        if not st.strip(): return False
        rc, out = git(self.home, "commit", "-q", "-m", message, "--", *paths) if paths != ["."] else git(self.home, "commit", "-q", "-m", message)
        if rc == 0 and paths != ["."]:   # what was asked is what was committed (a path git leaves out without a word is refused)
            rc2, left = git(self.home, "status", "--porcelain", "--", *paths)
            if rc2 or left.strip(): raise Stop(f"the commit left out some of setup's own files: {left.strip()[:300]}")
        if rc: raise Stop(f"git commit failed: {out}")
        self.say(f"  committed: {message}"); return True

    def steps(self, steps):
        for cmd in steps:
            rc, out = px(self.home, *cmd)
            self.say(f"  px {' '.join(cmd[:1])}: {'ok' if rc == 0 else 'FAILED'}" + (f" | {out.splitlines()[-1][:160]}" if out and rc == 0 else ""))
            if rc: raise Stop(f"px {' '.join(cmd)} failed; its output:\n{out}")

    def link_px(self):
        lb = Path.home() / ".local/bin/px"; target = self.home / "bin/px"
        if pf.kind(target) != "file": return
        k = pf.kind(lb)
        if k == "link" and pf.target(lb) == str(target): return
        if k != "absent": self.say(f"  note: {lb} is there and is not Praxis's link; left as it is"); return
        if not (self.answers.get("link_px") or self.ask("Link ~/.local/bin/px so that `px` works in any terminal?", True)): return
        pf.make_folders(lb.parent); os.symlink(target, lb); self.say(f"  linked {lb} -> {target}")

    def core(self):
        self.say("", "Phase 1: core (none of Obsidian, Hermes or Orca is assumed)")
        if self.state == "new": self.copy_template(); self.say(f"  home made from the template: {self.home}")
        self.fill_settings(); self.notes(); self.small_files()
        made = self.commit(["."] if "." in self.wrote else self.wrote + self.recorded(), "px setup: the home" if self.state == "new" else "px setup: answers filled in")
        if "BUILD_STAGES" not in pf.text(TREE / "adapters/install.py"):
            self.say("  Known limits: this clone's installer is the 5.0.0 one; the README's Known limits apply to px install.")
        name = (re.search(r"(?m)^\s+name:\s*(\S.*)$", self.settings_text()) or [None, "setup"])[1].strip()
        self.steps([("sync",), ("install", "--by", name), ("sync",), ("check",), ("status",)])
        self.link_px()
        self.say("  Praxis is installed and complete. Nothing below is required.")
        return made, name

    # ---------------------------------------------------------------- phase 2
    def extensions(self, by):
        self.say("", "Phase 2: extensions", "Praxis works now without any of the following. Each can be switched on or off later with "
                 "`px connect <name>` or `px disconnect <name>`.")
        c = connections.connections(self.home); changed, done, left = [], [], {}
        import hashlib
        def now(rel):
            k, raw, _ = pf.read(self.home / rel); return hashlib.sha256(raw).hexdigest() if k == "file" else k
        def go(name, *args):
            """As px connect does: the files the extension will write first checked for changes not committed (other than
            what an extension of this run just wrote there); then it is applied, and only what it wrote is committed."""
            ext = [sys.executable, "-I", "-B", TREE / "extensions" / name / "connect.py"]
            rc, out = run(*ext, "plan", "--home", self.home, *args)
            if rc: self.say("\n".join("  " + l for l in out.splitlines()), f"  {name}: not connected (above); the core is unchanged"); return
            try: touches = cx.last(out, "touches")
            except (cx.Stop, ValueError) as e: self.say(f"  {name}: not connected: its plan names no files ({e}); the core is unchanged"); return
            theirs = [p for p in self.uncommitted(touches) if left.get(p) != now(p)]
            if theirs: self.say(f"  {name}: not connected: " + self.not_ours(theirs, "nothing of this extension was written")); return
            rc, out = run(*ext, "apply", "--home", self.home, *args)
            self.say("\n".join("  " + l for l in out.splitlines() if not l.startswith("changed: ")))
            if rc: self.say(f"  {name}: not connected (above); the core is unchanged"); return
            line = [l for l in out.splitlines() if l.startswith("changed: ")]
            wrote = [p for p in json.loads(line[-1][9:]) if not p.startswith("state/")]
            outside = [p for p in wrote if p not in touches]
            if outside: raise Stop(f"{name} wrote {', '.join(outside)}, which its plan did not name; nothing was committed and those files are left for you to look at")
            for p in wrote: left[p] = now(p)
            changed.extend(wrote); done.append(name)
        # Obsidian
        if c["obsidian"]: self.say("  Obsidian: connected already")
        elif self.answers.get("obsidian") or self.ask("Do you use the Obsidian app on this notes folder and want Praxis to use its Smart Connections index for search by meaning?"):
            go("obsidian")
        # Hermes
        if c["hermes"]: self.say(f"  Hermes: connected already ({c['hermes']} bots)")
        elif self.answers.get("hermes") or (not self.a.yes and self.ask("Do you use Hermes on this computer and want Praxis roles to answer in Hermes chats and run scheduled jobs?")):
            if not pf.exists(self.home / "state/primary"): self.say("  Hermes: not connected: it runs scheduled jobs and chat bots, so only on the primary machine, and this is not it")
            elif not pf.which("hermes"): self.say("  Hermes: not connected: Hermes is not installed here (no hermes on PATH)")
            else:
                roles = self.answers.get("hermes") if isinstance(self.answers.get("hermes"), str) else self.text_answer("hermes", "Which roles get a Hermes bot? (role ids, comma-separated; none is ticked for you)")
                if roles:
                    rc, out = run(sys.executable, "-I", "-B", TREE / "extensions/hermes/connect.py", "plan", "--home", self.home, "--roles", roles)
                    self.say("\n".join("  " + l for l in out.splitlines() if not l.startswith("touches: ")))
                    if rc == 0 and (self.answers.get("hermes") or self.ask("Create these Hermes profiles?")): go("hermes", "--roles", roles)
        # Orca
        if c["orca"]: self.say(f"  Orca: connected already ({c['orca']} bots)")
        elif self.answers.get("orca") or (not self.a.yes and self.ask("Do you use Orca and want Praxis to keep your Orca bots' pages in step with their roles? "
                                                                       "Orca makes each new bot only when you press Create bot; Praxis will list those clicks for you.")):
            roles = self.answers.get("orca") if isinstance(self.answers.get("orca"), str) else self.text_answer("orca", "Which roles have an Orca bot? (role ids, comma-separated)")
            if roles: go("orca", "--roles", roles)
        if not changed: self.say("  no extension connected" if not done else "  nothing more to commit"); return
        self.commit(changed, "px setup: connect " + ", ".join(done))
        self.steps([("install", "--by", by), ("sync",)])

    def main(self):
        self.look()
        missing = [k for k, _ in self.need() if self.answers.get(k) in (None, "")]
        if self.answers.get("pronouns") and self.answers["pronouns"] not in PRONOUNS: raise Stop("pronouns: they, she or he", 2)
        if self.answers.get("entry") and self.answers["entry"] not in ("import", "replace", "skip"): raise Stop("entry: import, replace or skip", 2)
        if self.a.yes and missing: raise Stop("these answers are missing (nothing was written): " + ", ".join("--" + k.replace("_", "-") for k in missing), 2)
        self.say("", "The plan: " + ("make the home from the template, " if self.state == "new" else "") + "fill what is unfilled in praxis.yaml, commit, "
                 "sync, install, sync, check and show the status; then ask about each optional extension (each No unless you say Yes).")
        if self.a.plan: self.say("(--plan: nothing was written)"); return 0
        if not self.a.yes and not self.ask("Go ahead?"): self.say("nothing was written"); return 0
        for key, prompt in self.need():
            if self.answers.get(key) in (None, ""):
                v = self.text_answer(key, prompt, "~/Praxis-briefs" if key == "briefings" else None)
                if not v: raise Stop(f"{prompt}: an answer is needed; nothing more was written", 2)
                self.answers[key] = v
        if self.answers.get("pronouns") not in (None, *PRONOUNS): raise Stop("pronouns: they, she or he", 2)
        if self.answers.get("notes") is None and self.state == "new" and not self.a.yes:
            self.answers["notes"] = self.text_answer("notes", "Folder of Markdown notes Praxis should treat as your knowledge store (any folder; Enter to skip)")
        made, by = self.core()
        self.extensions(by)
        return 0


def main(argv, home):
    ap = argparse.ArgumentParser(prog="px setup", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", action="store_true"); ap.add_argument("--yes", action="store_true"); ap.add_argument("--answers")
    for f in ("--name", "--full-name", "--pronouns", "--machine", "--briefings", "--notes", "--entry", "--hermes", "--orca"): ap.add_argument(f)
    for f in ("--link-px", "--primary", "--obsidian"): ap.add_argument(f, action="store_true")
    try: a = ap.parse_args(argv)
    except SystemExit as e: return 2 if e.code else 0
    try: return Setup(a, home).main()
    except Stop as e: print(f"px setup: {e}"); return e.code
    except pf.Error as e: print(f"px setup: stopped: {e}"); return 1
