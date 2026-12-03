#!/usr/bin/env python3
"""Check one bundle folder against the bundle contract (core/contracts/bundle.md).

    check_bundle.py FOLDER [--tree TREE] [--home HOME] [--source folder|tree] [--include FOLDER ...]

TREE is the Praxis tree whose contracts, tool interfaces and shared references apply (default: the tree this file is
in). HOME is the private home whose private-terms file the release check reads for a public bundle; there is no
default home: without one only the generic patterns are checked, and the output says so. SOURCE is where the bundle
comes from: a folder on the person's machine (the default) or the tree; both are read by the same rules. Each --include is the folder of a bundle this one includes:
its skills and references are what seats and `{ref:}` may name through `includes`. Exit 0 when the bundle passes;
otherwise every problem is listed and the exit is 1. Standard library only. It reads the bundle, follows no link and
runs nothing in it.

What it checks: every entry first, without following anything (a link, a hidden entry, anything not a file or a
folder, a file that is not UTF-8 text, a file or a name holding a control character other than tab and newline or a
direction character, a THIRD-PARTY.md or a *.private.md anywhere, a skill, loader, reference or seat not named in
lower-case letters, digits and single hyphens are refused). Scripts by content: a file that can run (an
executable bit, or a first line `#!`) is accepted only in a skill's `tools/`. A bundle holds only the contract's text
kinds (`.md` files, `LICENSE`, `graphs/*.json`) and a skill's `tools/` besides; the suffix as written (a `.MD` is
refused, never skipped). Then credential-shaped strings in every file; the manifest (bundle.md) and its fields; that the bundle holds a
skill, loader or seat; every .md file, README.md included, with the tree's own check.py in its bundle mode (no skip
rule, its words in any case; its
answer taken only when it completes: exit 0 or 1, its last line, nothing on standard error); each include's version
and scope against this bundle's `includes`; seats
against the seat outline, a seat's route a routing class (never a model or product); graphs as shapes (no model,
route, account, planner or plan_review key anywhere); every seat skill and every `{ref:}` resolved in this bundle, its
includes or the tree; every tool in needs a public interface, every extension one the tree knows; LICENSE when public;
and, for a public bundle, the release check's generic patterns (the `includes:` line is exempt from the address
pattern) and the home's private terms. Name clashes and `includes` against an installed home are px bundle's and the
installer's checks, not this one's.
"""
from __future__ import annotations

import argparse, json, os, re, stat, subprocess, sys, unicodedata
from pathlib import Path

NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SEMVER = re.compile(r"\d+\.\d+\.\d+")
INCLUDE = re.compile(r"([a-z0-9]+(?:-[a-z0-9]+)*)@(\d+)\.(\d+)")
SPDX = re.compile(r"[A-Za-z0-9.+-]+(?: (?:OR|AND|WITH) [A-Za-z0-9.+-]+)*")
HANDLE = re.compile(r"(?:memory|context|out|tool|ref|skill|knowledge|state)(?::[\w.-]+)?")
CAPABILITIES = {"parallel-agents", "schedule", "knowledge-graph", "viewer"}
EXTENSIONS = {"obsidian", "hermes", "orca"}
TOP_KEYS = {"bundle", "scope", "license", "includes", "needs"}
NEEDS_KEYS = {"tools", "capabilities", "handles", "extensions"}
FOLDER_ENTRIES = {"bundle.md", "skills", "loaders", "references", "seats", "graphs", "LICENSE", "README.md"}
SEAT_KEYS = {"id", "kind", "skills", "loaders", "tools", "route"}
SEAT_SECTIONS = ["## Responsibility", "## Decision rights", "## Done means"]
BODY_LIMIT, SEAT_LIMIT = 300, 300
# Direction characters: they reorder what a terminal or an editor shows. With a control character other than tab and
# newline (C0, DEL, C1), they are refused in every file and every name of a bundle, so that what is shown is what is read.
DIRECTION = set("\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")


def unshown(text: str) -> list:
    """The control characters other than tab and newline, and the direction characters, in text (each once, in order)."""
    return list(dict.fromkeys(c for c in text if c in DIRECTION or (unicodedata.category(c) == "Cc" and c not in "\t\n")))


def said(chars: list) -> str:
    return ", ".join(f"U+{ord(c):04X}" for c in chars[:6])
SOURCES = ("folder", "tree")
# A model or a product is never a routing class (the products and models the tree's check.py names, and model-shaped
# names: a family name with a version).
MODEL = re.compile(r"(?i)\b(?:claude|codex|gpt|gemini|opus|sonnet|haiku|fable|qwen|openai|anthropic|llama|mistral|deepseek|o\d)\b|\d+[.-]\d+")
GRAPH_KEYS = {"model", "route", "account", "planner", "plan_review"}
# Credential-shaped strings: refused in every file of every bundle.
CREDENTIAL = [
    ("an API key", re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_-]{16,}")),
    ("a GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})")),
    ("an AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("a Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("a Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("a private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
]


# ---- a small reader for the frontmatter these files use: block maps, flow lists [a, b], scalars ----------------
def _scalar(v: str):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    if v.startswith("[") and v.endswith("]"):
        return [_scalar(x) for x in v[1:-1].split(",") if x.strip()]
    return v


def parse(text: str) -> dict:
    lines = [(len(l) - len(l.lstrip(" ")), l.strip()) for l in text.splitlines()
             if l.strip() and not l.strip().startswith("#")]

    def block(i: int, indent: int):
        out = {}
        while i < len(lines) and lines[i][0] == indent:
            key, sep, val = lines[i][1].partition(":")
            if not sep:
                raise ValueError(f"cannot read the line {lines[i][1]!r}")
            val = re.sub(r"\s+#.*$", "", val)
            if val.strip():
                out[key.strip()], i = _scalar(val), i + 1
            elif i + 1 < len(lines) and lines[i + 1][0] > indent:
                out[key.strip()], i = block(i + 1, lines[i + 1][0])
            else:
                out[key.strip()], i = None, i + 1
        if i < len(lines) and lines[i][0] > indent:
            raise ValueError(f"unexpected indentation at {lines[i][1]!r}")
        return out, i

    return block(0, lines[0][0])[0] if lines else {}


def split(text: str) -> tuple[dict | None, str]:
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    return (parse(m.group(1)), text[m.end():]) if m else (None, text)


def interfaces(tree: Path) -> set:
    return {m for f in (tree / "core/tools").glob("*/TOOL.md")
            for m in re.findall(r"(?m)^\s*name:\s*([a-z][\w.-]*)\s*$", f.read_text(errors="replace"))}


def as_list(v) -> list:
    return v if isinstance(v, list) else [] if v in (None, "") else [v]


# ---- every entry, looked at without following anything --------------------------------------------------------
def entries(folder: Path) -> tuple[dict, list]:
    """({relative path: text} of every file, problems): each entry looked at by lstat, never followed."""
    texts, p = {}, []
    def go(d: Path, rel: str):
        for n in sorted(os.listdir(d)):
            q, r = d / n, f"{rel}/{n}" if rel else n
            if unshown(n): p.append(f"{ascii(r)}: a name holding {said(unshown(n))}, a control or direction character; a bundle holds none"); continue
            s = os.lstat(q); parts = r.split("/")
            if n.startswith("."): p.append(f"{r}: a hidden entry; a bundle holds none"); continue
            if stat.S_ISLNK(s.st_mode): p.append(f"{r}: a link; a bundle holds none, and it is not followed"); continue
            if n == "THIRD-PARTY.md" or n.endswith(".private.md"): p.append(f"{r}: a {n if n == 'THIRD-PARTY.md' else '*.private.md'} file; a bundle holds none (the contract check never skips a bundle's files)"); continue
            if len(parts) == 2 and parts[0] in ("skills", "loaders") and not (NAME.fullmatch(n) and len(n) <= 64):
                p.append(f"{r}: a {parts[0][:-1]} is named in lower-case letters, digits and single hyphens"); continue
            if stat.S_ISDIR(s.st_mode):
                go(q, r); continue
            if not stat.S_ISREG(s.st_mode): p.append(f"{r}: neither a file nor a folder"); continue
            in_tools = len(parts) >= 4 and parts[0] == "skills" and parts[2] == "tools"
            raw = q.read_bytes()
            runs = bool(s.st_mode & 0o111) or raw.startswith(b"#!")
            if runs and not in_tools: p.append(f"{r}: an executable file outside a skill's tools/ (a first line #! counts as one)")
            # the contract's kinds; the suffix as written, so that a .MD the contract check would not read (it reads *.md)
            # is refused, never skipped. A skill's tools/ stays a person's own, from a folder or the tree.
            if not (r.endswith(".md") or r == "LICENSE" or (len(parts) == 2 and parts[0] == "graphs" and r.endswith(".json")) or in_tools):
                folded = (" (its suffix is written in lower case: .md, .json)" if n.casefold().endswith((".md", ".json")) else "")
                p.append(f"{r}: not one of the contract's text kinds (.md, LICENSE, graphs/*.json, a skill's tools/); nothing else is accepted{folded}")
            try: texts[r] = raw.decode("utf-8")
            except UnicodeDecodeError: p.append(f"{r}: not UTF-8 text; a bundle holds text only"); continue
            if "\0" in texts[r]: p.append(f"{r}: not text (a NUL byte); a bundle holds text only"); del texts[r]; continue
            if unshown(texts[r]): p.append(f"{r}: holds {said(unshown(texts[r]))}, a control character other than tab and newline or a direction character; "
                                           f"a bundle holds none, so that what is shown is what is read")
    go(folder, "")
    return texts, p


# ---- the checks ---------------------------------------------------------------------------------------------------
def check(folder: Path, tree: Path, home: str | None, source: str = "folder", include: list | None = None) -> list[str]:
    s = os.lstat(folder)
    if stat.S_ISLNK(s.st_mode) or not stat.S_ISDIR(s.st_mode): return [f"{folder} is not a folder (a link is not followed)"]
    texts, p = entries(folder)   # the same rules from either source
    if "bundle.md" not in texts:
        return p + ["no bundle.md"]
    try:
        fm, body = split(texts["bundle.md"])
    except ValueError as e:
        return p + [f"bundle.md: frontmatter: {e}"]
    if fm is None:
        return p + ["bundle.md: no frontmatter"]
    known = interfaces(tree)
    for r, t in texts.items():
        for n, line in enumerate(t.splitlines(), 1):
            for what, rx in CREDENTIAL:
                if rx.search(line): p.append(f"{r}:{n}: {what}, or a string shaped like one; a bundle never holds a credential")

    # manifest
    for k in sorted(set(fm) - TOP_KEYS):
        p.append(f"bundle.md: unknown key '{k}'")
    meta = fm.get("bundle") if isinstance(fm.get("bundle"), dict) else {}
    if not meta:
        p.append("bundle.md: no 'bundle:' block with name, version and description")
    name, version, desc = str(meta.get("name") or ""), str(meta.get("version") or ""), str(meta.get("description") or "")
    if not NAME.fullmatch(name) or len(name) > 64:
        p.append(f"bundle.name {name!r}: lower-case letters, digits and single hyphens, at most 64 characters")
    if name != folder.name:
        p.append(f"bundle.name {name!r} differs from the folder name {folder.name!r}")
    if not SEMVER.fullmatch(version):
        p.append(f"bundle.version {version!r}: write major.minor.patch")
    if not desc or len(desc) > 300 or desc.count(". ") > 0:
        p.append("bundle.description: one sentence, at most 300 characters")
    scope = fm.get("scope")
    if scope not in ("public", "private"):
        p.append("scope: public or private")
    if scope == "public":
        if not SPDX.fullmatch(str(fm.get("license") or "")):
            p.append("license: a public bundle names an SPDX identifier")
        if "LICENSE" not in texts:
            p.append("LICENSE: a public bundle ships its licence")
    includes = as_list(fm.get("includes"))
    inc_folders = {Path(f).name: Path(f) for f in include or []}
    inc_skills, inc_refs = set(), set()
    for inc in includes:
        m = INCLUDE.fullmatch(str(inc))
        if not m:
            p.append(f"includes: {inc!r} is not <bundle>@<major.minor>"); continue
        if m.group(1) == name:
            p.append("includes: a bundle cannot include itself"); continue
        f = inc_folders.get(m.group(1))
        if f is None:
            p.append(f"includes: {inc}: its folder was not given (--include), so seats and references through it cannot be resolved"); continue
        inc_skills |= {d.name for d in (f / "skills").glob("*") if (d / "SKILL.md").is_file()}
        inc_refs |= {x.stem for x in (f / "references").glob("*.md")}
        try: ifm, _ = split((f / "bundle.md").read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeDecodeError) as e: p.append(f"includes: {inc}: its bundle.md cannot be read ({e})"); continue
        imeta = (ifm or {}).get("bundle") if isinstance((ifm or {}).get("bundle"), dict) else {}
        iv = str(imeta.get("version") or "").split(".")
        if len(iv) < 2 or iv[0] != m.group(2) or not iv[1].isdigit() or int(iv[1]) < int(m.group(3)):
            p.append(f"includes: {inc}: the included bundle is {m.group(1)} {imeta.get('version')!r}, not {m.group(2)}.{m.group(3)} or a later {m.group(2)}.x")
        if scope == "public" and (ifm or {}).get("scope") != "public":
            p.append(f"includes: {inc}: a public bundle includes only public bundles ({m.group(1)} is {(ifm or {}).get('scope')!r})")
    needs = fm.get("needs") or {}
    if not isinstance(needs, dict):
        p.append("needs: a map of tools, capabilities, handles and extensions")
        needs = {}
    for k in sorted(set(needs) - NEEDS_KEYS):
        p.append(f"needs: unknown key '{k}'")
    for t in as_list(needs.get("tools")):
        if t not in known:
            p.append(f"needs.tools: {t} is not a public tool interface in core/tools")
    for c in as_list(needs.get("capabilities")):
        if c not in CAPABILITIES:
            p.append(f"needs.capabilities: {c} is not one of {', '.join(sorted(CAPABILITIES))}"
                     + (" (an extension is named under needs.extensions)" if c in EXTENSIONS else ""))
    for x in as_list(needs.get("extensions")):
        if x not in EXTENSIONS:
            p.append(f"needs.extensions: {x} is not one of {', '.join(sorted(EXTENSIONS))}")
    for h in as_list(needs.get("handles")):
        if not HANDLE.fullmatch(str(h)):
            p.append(f"needs.handles: {h} is not a handle")
    words = len(body.split())
    if words == 0:
        p.append("bundle.md: the body is empty; it is the instruction for the bundle's work")
    elif words > BODY_LIMIT:
        p.append(f"bundle.md: {words} words below the frontmatter; the limit is {BODY_LIMIT}")

    # contents
    for e in sorted({r.split("/")[0] for r in texts} | {x.name for x in folder.iterdir() if not x.name.startswith(".")}):
        if e not in FOLDER_ENTRIES:
            p.append(f"{e}: not part of a bundle (bundle.md, skills, loaders, references, seats, graphs, LICENSE, README.md)")
    skills = sorted({r.split("/")[1] for r in texts if r.startswith("skills/") and r.count("/") >= 2})
    loaders = sorted({r.split("/")[1] for r in texts if r.startswith("loaders/") and r.count("/") >= 2})
    seats = sorted(r for r in texts if r.startswith("seats/") and r.count("/") == 1)
    for r in seats:
        if not NAME.fullmatch(Path(r).stem) or not r.endswith(".md"): p.append(f"{r}: a seat is seats/<lower-case-name>.md")
    if not (skills or loaders or seats):
        p.append("the bundle holds no skill, loader or seat")
    for sname in skills:
        if f"skills/{sname}/SKILL.md" not in texts:
            p.append(f"skills/{sname}: no SKILL.md"); continue
        try: sfm, _ = split(texts[f"skills/{sname}/SKILL.md"])
        except ValueError as e: p.append(f"skills/{sname}/SKILL.md: frontmatter: {e}"); continue
        if sfm and sfm.get("scope") != scope:
            p.append(f"skills/{sname}: scope {sfm.get('scope')!r} differs from the bundle's {scope!r}")
    for d in loaders:
        if f"loaders/{d}/LOADER.md" not in texts:
            p.append(f"loaders/{d}: no LOADER.md")
    for r in sorted(r for r in texts if r.startswith("references/")):
        f = Path(r)
        if r.count("/") != 1 or f.suffix != ".md" or not NAME.fullmatch(f.stem):
            p.append(f"{r}: a reference is references/<lower-case-name>.md")
    for r in seats:
        f = Path(r)
        try:
            sfm, sbody = split(texts[r])
        except ValueError as e:
            p.append(f"{r}: frontmatter: {e}"); continue
        if sfm is None:
            p.append(f"{r}: no frontmatter"); continue
        for k in sorted(set(sfm) - SEAT_KEYS):
            p.append(f"{r}: unknown key '{k}'" + (" (a seat has no name or persona)" if k == "name" else ""))
        if sfm.get("id") != f.stem:
            p.append(f"{r}: id differs from the file name")
        if sfm.get("kind") not in ("domain", "specialist"):
            p.append(f"{r}: kind is domain or specialist")
        for sk in as_list(sfm.get("skills")):
            if sk not in skills and sk not in inc_skills:
                p.append(f"{r}: skill {sk} is neither in this bundle nor in a bundle it includes")
        for t in as_list(sfm.get("tools")):
            if t not in known:
                p.append(f"{r}: tool {t} is not a public tool interface")
        route = sfm.get("route")
        if route is not None and (not isinstance(route, str) or not NAME.fullmatch(route) or MODEL.search(route)):
            p.append(f"{r}: route {route!r} is not a routing class (a model or a product is never one)")
        pos = -1
        for sec in SEAT_SECTIONS:
            i = sbody.find(sec)
            if i < 0:
                p.append(f"{r}: missing section '{sec}'")
            elif i < pos:
                p.append(f"{r}: section '{sec}' is out of order")
            else:
                pos = i
        if len(sbody.split()) > SEAT_LIMIT:
            p.append(f"{r}: {len(sbody.split())} words; the limit is {SEAT_LIMIT}")
    for r in sorted(r for r in texts if r.startswith("graphs/")):
        try:
            g = json.loads(texts[r])
        except ValueError as e:
            p.append(f"{r}: not readable JSON ({e})"); continue
        bad = sorted(set(keys_of(g)) & GRAPH_KEYS)
        if bad:
            p.append(f"{r}: {', '.join(bad)}: a bundle's graph is a shape; the planner fills models, routes and accounts from the home")

    # every {ref:...} resolves to this bundle's references, an included bundle's or the tree's
    own = {Path(r).stem for r in texts if r.startswith("references/") and r.endswith(".md")}
    shared = {f.stem for f in (tree / "core/references").glob("*.md")}
    for r, t in texts.items():
        if not r.endswith(".md"): continue
        for ref in re.findall(r"\{ref:([\w.-]+)\}", t):
            if ref not in own | inc_refs | shared:
                p.append(f"{r}: {{ref:{ref}}} is neither in references/, in a bundle it includes, nor in the tree's core/references")

    # the tree's own contract checker in its bundle mode: every .md file, README.md included, no skip rule. It passes on one
    # answer only: exit 0, its whole output the one line "checked; files with problems: 0", and nothing on standard
    # error. Every other answer fails the check: a positive count always, whether or not its detail lines came with it,
    # and an answer that is not whole (another exit, no count, a count not read whole or not last, two counts, a count
    # that disagrees with the exit, detail lines with a count of 0, text on standard error) says which. What it printed
    # is kept: each count it gave, its detail lines and its standard error.
    if not any(x.endswith(("a link; a bundle holds none, and it is not followed", "a hidden entry; a bundle holds none")) for x in p):
        env = {k: v for k, v in os.environ.items() if k != "PRAXIS_HOME"}
        if home: env["PRAXIS_HOME"] = str(Path(home).expanduser())
        r = subprocess.run([sys.executable, "-I", "-B", str(tree / "core/tools/check.py"), "--bundle", str(folder)], capture_output=True, text=True, env=env)
        head = "checked; files with problems:"
        if not (r.returncode == 0 and r.stdout == f"{head} 0\n" and not r.stderr):
            lines = r.stdout.splitlines(); counts = [l[len(head):].strip() for l in lines if l.startswith(head)]
            details = [l.strip() for l in lines if l.strip() and not l.startswith(head)]
            n = int(counts[0]) if len(counts) == 1 and re.fullmatch(r"\d+", counts[0]) else -1
            why = [f"exit {r.returncode}" + (" (stopped by a signal)" if r.returncode < 0 else "")] if r.returncode not in (0, 1) else []
            if not counts: why.append("no count line")
            elif len(counts) > 1: why.append(f"{len(counts)} count lines")
            elif n < 0: why.append(f"a count that is not a number ({counts[0][:40]!r})")
            elif not (lines[-1].startswith(head) and r.stdout.endswith("\n")): why.append("its count line is not its last, whole line")
            elif r.returncode in (0, 1) and r.returncode != (1 if n > 0 else 0): why.append(f"exit {r.returncode} with a count of {n}")
            if details and n == 0: why.append("detail lines with a count of 0")
            if r.stderr.strip(): why.append("text on standard error")
            if not why and n <= 0: why.append("an answer of another shape")
            if why: p.append(f"check.py did not complete (exit {r.returncode}): {'; '.join(why)}")
            p += [f"check.py: files with problems: {c[:40]}" for c in counts]
            p += [f"check.py: {l}" for l in details]
            if r.stderr.strip(): p.append(f"check.py on standard error: {r.stderr.strip()[-400:]}")

    # a public bundle: the release check's generic patterns and the home's private terms
    if scope == "public":
        sys.dont_write_bytecode = True  # a check writes nothing into the tree it reads
        sys.path.insert(0, str(tree / "core/tools"))
        import check_release as CR
        terms = []
        if home:
            tp = CR.terms_path(Path(home).expanduser())
            terms, _ = CR.read_terms(tp) if tp and tp.is_file() else ([], set())
        if not terms:
            p.append("release check: no private-terms file was given (--home), so only the generic patterns were checked")
        fm_end = texts["bundle.md"].find("\n---\n", 4)
        for r, t in sorted(texts.items()):
            for n, line in enumerate(t.splitlines(), 1):
                for kind, rx in CR.GENERIC:
                    if kind == "email address" and r == "bundle.md" and line.startswith("includes:") and \
                            len(texts["bundle.md"][:texts["bundle.md"].find(line)]) < fm_end:
                        continue                                      # <bundle>@<major.minor> is not an address
                    for m in rx.finditer(line):
                        if not CR.generic_ok(kind, m):
                            p.append(f"{r}:{n}: {kind}")
                for section, term, rx in terms:
                    if section == "fail" and rx.search(line):
                        p.append(f"{r}:{n}: a private term")
    return p


def keys_of(v):
    if isinstance(v, dict):
        for k, x in v.items():
            yield k; yield from keys_of(x)
    elif isinstance(v, list):
        for x in v: yield from keys_of(x)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("folder")
    ap.add_argument("--tree", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument("--home")
    ap.add_argument("--source", choices=SOURCES, default="folder")
    ap.add_argument("--include", action="append", default=[])
    a = ap.parse_args(argv)
    folder, tree = Path(os.path.abspath(a.folder)), Path(a.tree).expanduser().resolve()
    probs = check(folder, tree, a.home, a.source, a.include)
    blocking = [x for x in probs if not x.startswith("release check: no private-terms")]
    for x in probs:
        print(("note " if x not in blocking else "FAIL ") + x)
    print(f"check_bundle {folder.name}: {len(blocking)} problems")
    return 1 if blocking else 0


if __name__ == "__main__":
    raise SystemExit(main())
