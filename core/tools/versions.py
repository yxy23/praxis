"""The version of this code, in one place, and the words every command uses to name it.

The number is the one line of `VERSION` at the top of the tree. `CHANGELOG.md` holds one section per release,
newest first: `## X.Y.Z, D Month YYYY` once released, `## Unreleased, to be X.Y.Z` before. A release is two tags on
one release: `vX.Y.Z` on the general code and `public/vX.Y.Z` on the public repository. RELEASING.md gives the rule
and the steps.

Whether a copy is a release is read, never assumed:

- a checkout (git history present): the commit, whether a release tag of the number in VERSION is on it, and else the
  latest release tag it lies after and how many commits after;
- an installation (code/ without history, beside its MANIFEST.json): what the install recorded from the code tree
  at the commit it installed (`version` in the manifest), as it stood at installation: a release tag made on that
  commit later does not change the record, and the words say "as recorded at installation";
- anything else: the number, and that the commit is not known.

A copy that is not a release says so in words ("5.1.0, not yet released"); it never shows the bare number of a release
it is not. Standard library only; reads, never writes.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

NUMBER = re.compile(r"(\d+)\.(\d+)\.(\d+)")
TAG = re.compile(r"(?:public/)?v(\d+\.\d+\.\d+)")
RELEASED = re.compile(r"##\s+(\d+\.\d+\.\d+),\s+(\d{1,2} [A-Z][a-z]+ \d{4})\s*")
UNRELEASED = re.compile(r"##\s+Unreleased(?:,\s+to be\s+(\d+\.\d+\.\d+))?\s*")
NOTES = "changes"   # one file per merged change not yet gathered into CHANGELOG.md (RELEASING.md)


class VersionError(Exception):
    pass


def parse_number(text: str) -> str:
    """The number in the text of a VERSION file: exactly one line, X.Y.Z. A VersionError otherwise."""
    if text.count("\n") > 1 or (text and "\n" in text and not text.endswith("\n")):
        raise VersionError("VERSION must be one line")
    n = text.strip()
    if not NUMBER.fullmatch(n):
        raise VersionError(f"VERSION holds {n[:40]!r}, not three numbers X.Y.Z")
    return n


def key(number: str):
    return tuple(int(x) for x in number.split("."))


def _plainfile():
    """The reviewed strict file module (adapters/plainfile.py): a look or read that fails raises, never reads as absent."""
    import os, sys
    here = Path(os.path.realpath(__file__)).parent
    if str(here.parents[1] / "adapters") not in sys.path: sys.path.insert(0, str(here.parents[1] / "adapters"))
    import plainfile
    return plainfile


def _read(path):
    """(kind, text): the file read whole and unchanged as UTF-8, or (kind, None) where it is absent or not a plain file.
    A read that fails, or bytes that are not UTF-8, is a VersionError."""
    pf = _plainfile()
    try: k, raw, _ = pf.read(path)
    except pf.Error as e: raise VersionError(f"{Path(path).name} cannot be read whole: {e}")
    if k != "file": return k, None
    try: return k, raw.decode("utf-8")
    except UnicodeDecodeError as e: raise VersionError(f"{Path(path).name} is not UTF-8 text ({e})")


def read_number(tree) -> str:
    k, text = _read(Path(tree) / "VERSION")
    if k == "absent": raise VersionError(f"no VERSION file in {tree}")
    if text is None: raise VersionError(f"VERSION in {tree} is {_plainfile().WHAT.get(k, k)}, not a plain file")
    return parse_number(text)


MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
          "December")
HEADING = re.compile(r"(#{2,})[ \t]+\S.*|#{2,}[ \t]*")


def _real_date(text):
    import datetime
    d, m, y = text.split()
    try: datetime.date(int(y), MONTHS.index(m) + 1, int(d)); return True
    except ValueError: return False


def sections(text: str):
    """The sections of a change list, in file order: each {heading, line, version, date, unreleased, form, entries}.
    Every heading of the second level or below is a section heading; `form` says whether it is one of the two forms
    (`## X.Y.Z, D Month YYYY` with a day that exists, or `## Unreleased, to be X.Y.Z`). An entry is any line of the
    section that is not blank and not a comment."""
    out, cur = [], None
    for n, line in enumerate(text.splitlines(), 1):
        if HEADING.fullmatch(line.rstrip()):
            r, u = RELEASED.fullmatch(line), UNRELEASED.fullmatch(line)
            form = bool(r and _real_date(r.group(2))) or bool(u and u.group(1))
            cur = {"heading": line, "line": n, "version": r.group(1) if r else (u.group(1) if u else None),
                   "date": r.group(2) if r else None, "unreleased": bool(u), "form": form, "entries": []}
            out.append(cur)
        elif cur is not None and line.strip() and not line.lstrip().startswith("<!--"):
            cur["entries"].append(line)
    return out


NOTE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\.md")


def inventory(tree):
    """Everything under changes/, each entry by its path: (notes {name: text}, problems). A note is a plain file directly
    in changes/, named `<name>.md` (the branch name with each `/` written `-`), holding one line that is not blank. The
    folder's own README.md is not a note. Any other entry (a folder and everything in it, a link, a hidden or other
    file, an empty note, a note of more lines) is a problem, named. A listing or read that fails is a VersionError."""
    pf = _plainfile(); d = Path(tree) / NOTES
    try:
        k = pf.kind(d)
        if k == "absent": return {}, []
        if k != "dir": return {}, [f"{NOTES}: {pf.WHAT.get(k, k)}, not a folder"]
        names = pf.names(d)
        if names is None: raise VersionError(f"{d} is gone while it was listed")
    except pf.Error as e: raise VersionError(f"{NOTES}/ cannot be listed whole: {e}")
    found, probs = {}, []
    for n in names:
        p = d / n; rel = f"{NOTES}/{n}"
        try: k = pf.kind(p)
        except pf.Error as e: raise VersionError(f"{rel} cannot be looked at: {e}")
        if k == "dir":
            try: inside = pf.walk(p)
            except pf.Error as e: raise VersionError(f"{rel}/ cannot be listed whole: {e}")
            probs.append(f"{rel}/: a folder in {NOTES}/; a note is a file `{NOTES}/<name>.md`, the branch name with each `/` "
                         f"written `-`" + (f"; it holds {', '.join(f'{rel}/{x}' for x in sorted(inside))}" if inside else "; it is empty"))
            continue
        if k != "file":
            probs.append(f"{rel}: {pf.WHAT.get(k, k)} in {NOTES}/; only plain files `<name>.md` belong there"); continue
        if n == "README.md": continue
        if not NOTE_NAME.fullmatch(n):
            probs.append(f"{rel}: not a change note's name (`<name>.md`: letters, digits, `.`, `_`, `-`; not hidden)")
        kk, text = _read(p)
        if text is None: raise VersionError(f"{rel} changed while it was read")
        lines = [x for x in text.splitlines() if x.strip()]
        if len(lines) != 1:
            probs.append(f"{rel}: a change note is one line; it has {len(lines)}")
        found[n] = text
    return found, probs


def notes(tree):
    """The change notes in changes/ not yet gathered: {name: text}. Anything else there is a problem of inventory()."""
    return inventory(tree)[0]


# Every version check, the modes it runs in, and its rule. Strict includes every everyday check and adds the
# publication checks; it never replaces one (RELEASING.md). `python3 versions.py --checks` prints this list.
CHECKS = [
    ("version-file", ("everyday", "strict"), "VERSION is one line, three numbers X.Y.Z (everyday: where VERSION exists; strict: required)"),
    ("heading-form", ("everyday", "strict"), "every heading of the second level or below in CHANGELOG.md is `## X.Y.Z, D Month YYYY` with a day that exists, or `## Unreleased, to be X.Y.Z`"),
    ("duplicate-section", ("everyday", "strict"), "no two sections of CHANGELOG.md name the same number"),
    ("order", ("everyday", "strict"), "newest first: an Unreleased section comes first, and released sections descend by number"),
    ("unreleased-number", ("everyday", "strict"), "an Unreleased section names the number in VERSION"),
    ("section-for-number", ("everyday", "strict"), "CHANGELOG.md exists and has a section for the number in VERSION"),
    ("note-form", ("everyday", "strict"), "changes/ holds only its README.md and plain files `<name>.md` of one line each: no folder, link, hidden or other entry"),
    ("section-not-empty", ("strict",), "the section for the number in VERSION is not empty"),
    ("notes-gathered", ("strict",), "no change note is left in changes/: each is gathered into the section, and named if not"),
    ("not-published", ("strict",), "VERSION does not name a version already published (a release tag in a --published repository; none given fails)"),
]


def check(tree, strict=False, published=None, notices=None):
    """Every check in CHECKS that runs in this mode, each problem as `[check id] what`; [] when none. The everyday mode
    checks a tree only where it has a VERSION file. `published`: the versions already published (strict). A section for
    the number still headed `Unreleased, to be` it passes under strict with a line in `notices`."""
    tree = Path(tree); probs = []
    def bad(cid, text): probs.append(f"[{cid}] {text}")
    try:
        k, vtext = _read(tree / "VERSION")
        if k == "absent" and not strict: return []
        if k == "absent": bad("version-file", f"no VERSION file in {tree}"); number = None
        elif vtext is None: bad("version-file", f"VERSION is {_plainfile().WHAT.get(k, k)}, not a plain file"); number = None
        else:
            try: number = parse_number(vtext)
            except VersionError as e: bad("version-file", str(e)); number = None
        ck, text = _read(tree / "CHANGELOG.md")
        found, nprobs = inventory(tree)
    except VersionError as e:
        return probs + [f"[unread] {e}"]
    secs = sections(text) if text is not None else []
    if ck == "absent": bad("section-for-number", f"no CHANGELOG.md, so no section for {number or 'VERSION'}")
    elif text is None: bad("section-for-number", f"CHANGELOG.md is {_plainfile().WHAT.get(ck, ck)}, not a plain file")
    seen, last = {}, None
    for i, s in enumerate(secs):
        where = f"CHANGELOG.md:{s['line']}"
        if not s["form"]:
            bad("heading-form", f"{where}: {s['heading'].strip()!r} is not `## X.Y.Z, D Month YYYY` (a day that exists) nor `## Unreleased, to be X.Y.Z`")
        if s["version"]:
            if s["version"] in seen: bad("duplicate-section", f"{where}: {s['version']} has a section already (line {seen[s['version']]})")
            seen.setdefault(s["version"], s["line"])
        if s["unreleased"]:
            if i: bad("order", f"{where}: an Unreleased section comes first, newest first")
            if number and s["version"] and s["version"] != number:
                bad("unreleased-number", f"{where}: a section headed {s['heading'][3:]!r} beside the one for {number}; an Unreleased section names the number in VERSION")
        elif s["form"]:
            if last is not None and key(s["version"]) >= key(last[0]):
                bad("order", f"{where}: {s['version']} after {last[0]} (line {last[1]}); released sections descend, newest first")
            last = (s["version"], s["line"])
    if number and text is not None and number not in seen:
        bad("section-for-number", f"CHANGELOG.md has no section for {number}, the number in VERSION")
    for x in nprobs: bad("note-form", x)
    if strict:
        mine = [s for s in secs if number and s["version"] == number]
        if mine and not mine[0]["entries"]:
            bad("section-not-empty", f"CHANGELOG.md: the section for {number} (line {mine[0]['line']}) is empty")
        elif mine and mine[0]["unreleased"] and notices is not None:
            notices.append(f"CHANGELOG.md:{mine[0]['line']}: the section for {number} is still headed {mine[0]['heading'][3:]!r}; "
                           "the release gives it the day of publication (RELEASING.md, step 1)")
        if found:
            bad("notes-gathered", f"{len(found)} change note(s) in {NOTES}/ not gathered into CHANGELOG.md: " + ", ".join(f"{NOTES}/{n}" for n in found))
        if published is None: bad("not-published", "no --published repository: which versions are published is never assumed")
        elif number and number in published: bad("not-published", f"{number} is already published; raise VERSION (RELEASING.md)")
    return probs


def lint(tree):
    """The everyday mode of check()."""
    return check(tree, strict=False)


# ---- git ----------------------------------------------------------------------------------------------------------
# Every git answer is read strictly: an exit other than 0, anything on standard error, or an answer not of its form is
# a VersionError, never read as "no tag" or "not after". The installer gives its own strict helpers (adapters/install.py).

COMMIT_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


class Git:
    """The four questions the release state asks of a repository, each answered whole or refused."""
    def __init__(self, repo):
        self.repo = repo

    def run(self, *a, ok=(0,)):
        r = subprocess.run(["git", "-C", str(self.repo), *a], capture_output=True)
        err = r.stderr.decode(errors="replace").strip()
        if r.returncode not in ok or err:
            raise VersionError(f"git {' '.join(a)[:80]}: exit {r.returncode}{': ' + err[:200] if err else ''}")
        return r

    def tags(self):
        out = self.run("tag", "--list").stdout.decode("utf-8", errors="replace")
        if out and not out.endswith("\n"):
            raise VersionError("git tag --list: an answer cut short")
        return out.splitlines()

    def commit_of(self, ref):
        out = self.run("rev-parse", "--verify", f"{ref}^{{commit}}").stdout.decode(errors="replace").strip()
        if not COMMIT_ID.fullmatch(out):
            raise VersionError(f"git rev-parse {ref}: not one commit id")
        return out

    def is_ancestor(self, a, b):
        return self.run("merge-base", "--is-ancestor", a, b, ok=(0, 1)).returncode == 0

    def count(self, a, b):
        out = self.run("rev-list", "--count", f"{a}..{b}").stdout.decode(errors="replace").strip()
        if not out.isdigit():
            raise VersionError(f"git rev-list --count {a}..{b}: not a count")
        return int(out)


def release_tags(repo, g=None):
    """{tag: version} for every release tag in repo: vX.Y.Z and public/vX.Y.Z."""
    return {t.strip(): m.group(1) for t in (g or Git(repo)).tags() for m in [TAG.fullmatch(t.strip())] if m}


def published(repos):
    """Every version a release tag in any of `repos` names. A VersionError when one cannot be read."""
    found = set()
    for r in repos:
        if not Path(r, ".git").exists() and not (Path(r) / "HEAD").is_file():
            raise VersionError(f"{r} is not a git repository: which versions are published cannot be told from it")
        found.update(release_tags(r).values())
    return found


def state(g, commit, number, changelog_text):
    """The release state of `commit` for the number its VERSION holds, asked of `g` (Git, or the installer's own)."""
    full = g.commit_of(commit)
    tags = release_tags(None, g)
    at = sorted(v for t, v in tags.items() if g.commit_of(t) == full)
    rec = {"number": number, "commit": full, "release": number is not None and number in at, "tagged_here": at,
           "after": None, "commits_after": None, "date": None}
    if rec["release"]:
        for s in sections(changelog_text or ""):
            if s["version"] == number and s["date"]:
                rec["date"] = s["date"]
        return rec
    best = None
    for t, v in tags.items():
        if v not in at and g.is_ancestor(t, full) and (best is None or key(v) > key(best[1])):
            best = (t, v)
    if best:
        rec["after"], rec["commits_after"] = best[1], g.count(best[0], full)
    else:   # no release tag in this copy: the latest dated section of the change list, with its tag missing
        dated = [s for s in sections(changelog_text or "") if s["date"] and s["version"] != number]
        if dated:
            rec["after"], rec["after_untagged"] = dated[0]["version"], True
    return rec


def words(rec):
    """The plain words for a version record: never the bare number of a release the copy is not."""
    c = (rec.get("commit") or "")[:12]
    commit = f"commit {c}" if c else "commit not known"
    n = rec.get("number")
    if rec.get("unknown"):
        return f"Praxis{' ' + n if n else ''}, release state not known ({rec['unknown']}); {commit}"
    if not n:
        return f"Praxis, version not recorded (no VERSION file); {commit}"
    if rec.get("release"):
        return f"Praxis {n}, released{' ' + rec['date'] if rec.get('date') else ''}; {commit}"
    if not c:
        return f"Praxis {n}, release state not known (no git history and no installation record); {commit}"
    after = rec.get("after")
    if after == n:
        return f"Praxis {n} and {rec['commits_after']} commit(s) after it, not a release; {commit}"
    tail = ("" if not after else f", after release {after} (its tag is not in this copy)" if rec.get("after_untagged")
            else f", {rec['commits_after']} commit(s) after release {after}")
    other = rec.get("tagged_here") or []
    clash = f" (this commit is tagged as release {', '.join(other)}, which VERSION does not say)" if other else ""
    return f"Praxis {n}, not yet released; {commit}{tail}{clash}"


def describe(tree):
    """The version record of the code at `tree`, the copy this command runs from: a checkout (git), an installation
    (its manifest), or a copy with neither."""
    tree = Path(tree)
    try:
        number = read_number(tree)
    except VersionError:
        number = None
    if (tree / ".git").exists():
        try:
            cl = (tree / "CHANGELOG.md").read_text(encoding="utf-8") if (tree / "CHANGELOG.md").is_file() else ""
            g = Git(tree); rec = state(g, "HEAD", number, cl)
            rec["dirty"] = bool(g.run("status", "--porcelain", "--untracked-files=no").stdout.strip())
            rec["where"] = f"the checkout at {tree}"
        except VersionError as e:
            rec = {"number": number, "commit": None, "unknown": str(e), "where": f"the checkout at {tree}"}
        rec["words"] = words(rec) + ("; with uncommitted changes" if rec.get("dirty") else "")
        return rec
    man = tree.parent / "MANIFEST.json"
    if tree.name == "code" and man.is_file():
        try:
            m = json.loads(man.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            m = {"unreadable": str(e)}
        rec = dict(m.get("version") or {}) if isinstance(m.get("version"), dict) else {}
        if not rec:   # installed before versions were recorded
            rec = {"number": number, "commit": m.get("core_commit"),
                   "unknown": m.get("unreadable") or "this installation was made before versions were recorded"}
        rec["where"] = f"installation {m.get('id', tree.parent.name)}, release state as recorded at installation"   # a tag made later does not change it
        rec["words"] = words(rec)
        return rec
    rec = {"number": number, "commit": None, "release": False, "where": str(tree)}
    rec["words"] = words(rec)
    return rec


if __name__ == "__main__":
    import sys
    if sys.argv[1:2] == ["--checks"]:   # the scripted list of every version check and the modes it runs in
        if "--json" in sys.argv: print(json.dumps([{"id": c, "modes": list(m), "rule": r} for c, m, r in CHECKS], indent=1))
        else:
            for c, m, r in CHECKS: print(f"{c:20} {' + '.join(m):17} {r}")
        raise SystemExit(0)
    r = describe(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2])
    print(f"{r['words']} ({r['where']})")
