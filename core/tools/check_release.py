#!/usr/bin/env python3
"""Release check: scan the folders a public release is built from for personal information.

    check_release.py [TREE] [--home DIR] [--terms FILE] [--json] [--strict --published REPO ...]

Two kinds of finding, in every text file under TREE's release folders (core, adapters, extensions, tests, guide,
bundles and the top-level files; never reference/ or docs/, which are working records and are not released; a release's
documents are in guide/):

- generic patterns, the same for everyone: email addresses, home paths, IP addresses and phone-like numbers;
- every term in the private terms file. That file lives only in the private home (handle `context.private-terms`
  in <home>/praxis.yaml, by default <home>/context/private-terms.txt) and this tool holds no private term itself.

Terms file: one term per line; `#` starts a comment. A term matches as a whole word, ignoring case; a line that
starts with `=` matches with exact case (for names that are also common words). Terms under a `[decide]` line
are reported separately, for the principal to decide (persona names, for example), and do not fail the check;
terms under `[fail]`, the default, do. Under `[pattern]`, each line is a regular expression that fails wherever it
matches (a home whose own writing uses a script that the release never should, for example). Under `[allow]`, a line `<file>: <term>` records that the term was read in that
released file and found generic (a journal list in a search reference, say); such a match is counted, not failed.

Exit 0 when nothing fails, 1 when something does. Without a terms file only the generic patterns are checked, and
the output says so.

This default mode is lint for everyday use (`px check` runs it); it is not a publication gate. The gate is
`--strict`, run on the exact export that would be published (the separate clean copy, never the working tree):

- the private terms file is required: missing or unreadable is a failure, never a pass;
- every file under TREE is checked, whatever its folder, except `.git/`; a `reference/` or `docs/` folder is itself
  a failure (working records are never released);
- file and folder names are checked with the same patterns and terms as contents;
- a `[decide]` match, a file that cannot be read as text (binary, not UTF-8) and a link are failures;
- an `[allow]` exception counts only when it names the reviewed content by hash, `<file> sha256=<hex>: <term>`, and the
  file still has that hash; `<file> sha256=<hex>: (binary)` lets one reviewed binary file through the same way.
  An exception without a hash, or with a stale one, is reported and not applied;
- the version (RELEASING.md, core/tools/versions.py, whose `--checks` prints every check and its modes): every check
  the everyday mode makes, and then the publication checks: `VERSION` must not name a version already published (a
  release tag `vX.Y.Z` or `public/vX.Y.Z` in any repository given with `--published`, required: give the general code
  and the public repository), the section for it must not be empty, and no change note may be left in `changes/`.
  A section for it still headed `Unreleased, to be X.Y.Z` is said in a note, not failed (an export of a tree on its
  way checks the same); the release dates it.

The everyday mode checks the version where the tree has a `VERSION` file: the number well formed; every heading of the
change list of one of the two forms; no number with two sections; newest first; an Unreleased section for the number
in VERSION only; a section for that number; and `changes/` holding only one-line notes `<name>.md`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

RELEASE_FOLDERS = ("core", "adapters", "extensions", "tests", "guide", "bundles", "changes")
NOT_RELEASED = ("reference", "docs")
SKIP_PARTS = {"__pycache__", ".git", ".pytest_cache", "node_modules"}
SKIP_SUFFIXES = {".pyc", ".pyo"}

# Values reserved for examples and documentation, never anyone's own.
RESERVED_DOMAIN = re.compile(r"(?i)(?:^|\.)(?:example(?:\.(?:com|org|net))?|invalid|test|localhost)$")
DOC_IP = re.compile(r"^(?:127\.\d+\.\d+\.\d+|0\.0\.0\.0|255\.255\.255\.\d+|192\.0\.2\.\d+|198\.51\.100\.\d+|203\.0\.113\.\d+)$")
HOME_PLACEHOLDER = re.compile(r"^(?:/Users|/home)/(?:\.\.\.|<[^>]*>|\$\w+|\{[^}]*\}|you|me|user|username|name|USER)$")

GENERIC = [
    ("email address", re.compile(r"(?<![\w.+-])[\w.+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)")),
    ("home path", re.compile(r"(?:/Users|/home)/(?:[A-Za-z0-9._-]+|<[^>]*>)|[A-Za-z]:\\\\?Users\\\\?[^\\\s\"'`]+")),
    ("IP address", re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.]*\d)")),
    ("phone-like number", re.compile(r"(?<![\w.+-])(?:\+\d{1,3}[ .-]?)?(?:\(\d{1,4}\)[ .-]?)?\d{2,4}(?:[ .-]\d{2,4}){1,4}(?![\w.-]*\d)")),
]


def generic_ok(kind: str, match: re.Match) -> bool:
    text = match.group(0)
    if kind == "email address":
        return bool(RESERVED_DOMAIN.search(match.group(1)))
    if kind == "home path":
        return bool(HOME_PLACEHOLDER.match(text))
    if kind == "IP address":
        return DOC_IP.match(text) is not None or any(int(p) > 255 for p in text.split("."))
    if kind == "phone-like number":
        digits = re.sub(r"\D", "", text)
        groups = re.split(r"[ .()+-]+", text.strip("+() "))
        # Dates, times, version numbers and ISO stamps are not phone numbers.
        if len(digits) < 9 or len(digits) > 15:
            return True
        if re.fullmatch(r"\d{4}[-.]\d{2}[-.]\d{2}(?:[ T.-]\d{2}){0,3}", text):
            return True
        return len(groups) < 3
    return False


def home_dir(arg: str | None) -> Path | None:
    if arg:
        return Path(arg).expanduser()
    env = os.environ.get("PRAXIS_HOME")
    if env:
        p = Path(env).expanduser()
        return p.parent if p.suffix in (".yaml", ".yml") else p
    p = Path.home() / "Praxis"
    return p if p.is_dir() else None


def terms_path(home: Path | None) -> Path | None:
    if home is None:
        return None
    settings = home / "praxis.yaml"
    if settings.is_file():
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import praxis_home
        node = praxis_home.load(settings).get("handles", {}).get("context", {})
        value = node.get("private-terms") if isinstance(node, dict) else None
        if value:
            return Path(os.path.expanduser(str(value)))
    return home / "context" / "private-terms.txt"


def read_terms(path: Path):
    """Return the terms, each (section, term, pattern), and the reviewed exceptions, each (file, term)."""
    terms, allow, section = [], set(), "fail"
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = re.sub(r"(?:^|\s)#.*$", "", raw).strip()
        if not line:
            continue
        if line in ("[fail]", "[decide]", "[allow]", "[pattern]"):
            section = line[1:-1]
            continue
        if section == "allow":
            file, _, term = line.rpartition(": ")
            file, _, digest = file.strip().partition(" sha256=")
            allow.add((file.strip(), term.strip().lstrip("=").casefold(), digest.strip().lower() or None))
            continue
        if section == "pattern":
            terms.append(("fail", f"/{line}/", re.compile(line)))
            continue
        exact = line.startswith("=")
        term = line[1:].strip() if exact else line
        body = r"\s+".join(re.escape(w) for w in term.split())
        pattern = re.compile(rf"(?<![\w]){body}(?![\w])", 0 if exact else re.IGNORECASE)
        terms.append((section, term, pattern))
    return terms, allow


def release_files(tree: Path):
    for top in sorted(tree.iterdir()):
        if top.name.startswith(".") or top.name in NOT_RELEASED:
            continue
        if top.is_file():
            yield top
        elif top.is_dir() and top.name in RELEASE_FOLDERS:
            for p in sorted(top.rglob("*")):
                if p.is_file() and not SKIP_PARTS.intersection(p.parts) and p.suffix not in SKIP_SUFFIXES \
                        and p.name != ".DS_Store":
                    yield p


def text_of(p: Path) -> str | None:
    data = p.read_bytes()
    if b"\0" in data[:8192]:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def every_file(tree: Path):
    """Strict mode: everything under TREE but `.git/`, links included (a link is itself a finding)."""
    for p in sorted(tree.rglob("*")):
        rel = p.relative_to(tree)
        if rel.parts[0] == ".git":
            continue
        if p.is_symlink() or p.is_file():
            yield p


INCLUDED = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*@\d+\.\d+")


def _lines(found, rel, n, line, terms, allowed):
    for kind, rx in GENERIC:
        for m in rx.finditer(line):
            if kind == "email address" and Path(str(rel)).name == "bundle.md" and line.startswith("includes:") and INCLUDED.fullmatch(m.group(0)):
                continue                                              # a bundle's includes: <bundle>@<major.minor>, not an address
            if not generic_ok(kind, m):
                found["fail"].append({"file": rel, "line": n, "kind": kind, "text": m.group(0)})
    for section, term, rx in terms:
        for m in rx.finditer(line):
            found["allowed" if allowed(term) else section].append({"file": rel, "line": n, "kind": "private term", "term": term,
                                                                  "text": m.group(0)})


def scan(tree: Path, terms, allow=frozenset(), strict=False) -> dict:
    found = {"fail": [], "decide": [], "allowed": []}
    skipped, links, stale = [], [], []
    by_file = {}
    for f, term, digest in allow:
        by_file.setdefault(f, []).append((term, digest))
    for p in (every_file(tree) if strict else release_files(tree)):
        rel = str(p.relative_to(tree))
        if strict and p.is_symlink():
            links.append(rel)
            continue
        data = p.read_bytes()
        digest = hashlib.sha256(data).hexdigest()

        def allowed(term, rel=rel, digest=digest):
            for t, d in by_file.get(rel, []):
                if t != term.casefold():
                    continue
                if not strict:
                    return True
                if d == digest:
                    return True
                stale.append({"file": rel, "term": t, "reviewed": d, "now": digest})
            return False
        if strict:   # the names of the file and of each folder above it
            _lines(found, rel, 0, rel, terms, lambda term: False)
        text = text_of(p)
        if text is None:
            if not (strict and allowed("(binary)")):
                skipped.append(rel)
            continue
        for n, line in enumerate(text.splitlines(), 1):
            _lines(found, rel, n, line, terms, allowed)
    for f in found["fail"]:
        if f["line"] == 0:
            f["kind"] = "file name: " + f["kind"]
    return {"tree": str(tree), "strict": strict, "failures": found["fail"], "for_the_principal_to_decide": found["decide"],
            "allowed_after_review": found["allowed"], "binary_files_not_read": skipped, "links": links,
            "exceptions_not_applied": stale}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("tree", nargs="?", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument("--home", help="the private home whose terms file to use (default: PRAXIS_HOME or ~/Praxis)")
    ap.add_argument("--terms", help="a terms file, instead of the home's")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="the publication gate, on the exact export (see above)")
    ap.add_argument("--published", action="append", default=[], metavar="REPO",
                    help="a git repository whose release tags name the versions already published (strict: required)")
    a = ap.parse_args(argv)
    tree = Path(a.tree).expanduser().resolve()
    tp = Path(a.terms).expanduser() if a.terms else terms_path(home_dir(a.home))
    if a.strict and not (tp and tp.is_file()):
        print(f"FAIL strict release check: no private terms file{f' at {tp}' if tp else ''}; a release is never checked without it")
        return 1
    try:
        terms, allow = read_terms(tp) if tp and tp.is_file() else ([], set())
    except (OSError, UnicodeDecodeError) as e:
        print(f"FAIL release check: the private terms file {tp} cannot be read: {e}")
        return 1
    if a.strict and not terms:
        print(f"FAIL strict release check: the private terms file {tp} holds no term")
        return 1
    result = scan(tree, terms, allow, strict=a.strict)
    result["terms_file"] = str(tp) if terms else None
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import versions
    vnotes = []
    # The version checks (versions.CHECKS): strict runs every everyday check and adds the publication checks.
    vprobs, done = [], None
    if a.strict and a.published:
        try: done = versions.published(a.published); result["published_versions"] = sorted(done, key=versions.key)
        except versions.VersionError as e: vprobs, done = [f"[not-published] {e}"], set()
    vprobs += versions.check(tree, strict=a.strict, published=done, notices=vnotes)
    result["version_problems"], result["version_notices"] = vprobs, vnotes
    result["failures"] += [{"file": "VERSION", "line": 0, "kind": "version", "text": v} for v in vprobs]
    if a.strict:
        records = sorted({p for p in NOT_RELEASED if (tree / p).exists()})
        result["failures"] += [{"file": p, "line": 0, "kind": "working records in a release", "text": p} for p in records]
        result["failures"] += [{"file": f["file"], "line": f["line"], "kind": "for the principal to decide, unresolved",
                                "text": f["text"]} for f in result["for_the_principal_to_decide"]]
        result["failures"] += [{"file": p, "line": 0, "kind": "not read (binary or not UTF-8)", "text": p} for p in result["binary_files_not_read"]]
        result["failures"] += [{"file": p, "line": 0, "kind": "a link", "text": p} for p in result["links"]]
    here = Path(os.path.abspath(__file__)).parent
    sys.path.insert(0, str(here)); sys.path.insert(0, str(here.parent.parent / "adapters"))
    import plainfile
    try:   # the manual tool beside this checker, looked at strictly: only a file that is not there is absent
        tool = plainfile.kind(here / "manual.py")
    except plainfile.Error as e:
        tool = f"cannot be looked at ({e})"
    if tool == "file":
        import manual
        try:   # whether the tree has a manual is looked at strictly: a look that fails is a failure, never "no manual"
            has_manual = manual.Disk(tree).exists("guide/manual/outline.txt") or (a.strict and manual.Disk(tree).exists("adapters/praxis_cli.py"))
            unseen = None
        except manual.ManualError as e:
            has_manual, unseen = True, str(e)
    else:   # no tool here: a tree with a manual is a failure with its reason; one without is checked as before
        try:
            seen = [r for r in ("guide/manual/outline.txt",) + (("adapters/praxis_cli.py",) if a.strict else ()) if plainfile.kind(tree / r) != "absent"]
        except plainfile.Error as e:
            seen = [f"(cannot be looked at: {e})"]
        has_manual = bool(seen)
        unseen = (f"the tree has a manual ({', '.join(seen)}), but {here / 'manual.py'} "
                  f"{'is not there' if tool == 'absent' else 'is ' + plainfile.WHAT.get(tool, tool)}: the manual cannot be checked") if seen else None
    if has_manual:
        # The manual of the general code (core/tools/manual.py): it must build whole, every skill, command and routine
        # with its entry and every chapter the outline names present; on the export (--strict) of the general code it
        # must be there, outline and built MANUAL.md and manual.html, as the export builds them now. Built files in a
        # checkout are never compared; the everyday check looks only where the tree has an outline.
        result["manual_problems"] = [unseen] if unseen else manual.check(manual.Disk(tree), compare=a.strict)
        result["failures"] += [{"file": "guide/manual", "line": 0, "kind": "manual", "text": p} for p in result["manual_problems"]]
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        if not terms:
            print(f"no private terms file{f' at {tp}' if tp else ''}: generic patterns only")
        for f in result["failures"]:
            print(f"FAIL {f['file']}:{f['line']}: {f['kind']}: {f['text']}")
        if result["for_the_principal_to_decide"]:
            print("for the principal to decide (not failures):")
            for f in result["for_the_principal_to_decide"]:
                print(f"  {f['file']}:{f['line']}: {f['text']}")
        for n in result["version_notices"]: print(f"note: {n}")
        for s in result["exceptions_not_applied"]:
            print(f"exception not applied (no hash, or the file changed since review): {s['file']}: {s['term']}")
        print(f"{'STRICT ' if a.strict else ''}release check {tree}: {len(result['failures'])} failures, "
              f"{len(result['for_the_principal_to_decide'])} for the principal to decide, "
              f"{len(result['allowed_after_review'])} allowed after review"
              + ("" if a.strict else " (informative; the publication gate is --strict on the export)"))
    return 1 if result["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
