"""px sync's manual step (install.place_manual), a writer into a live folder (the home's handle out.manual): the
read-fault sweep, the stop-after-write sweep and the invariant of tests/writer_sweep.py, over four worlds: the pair
placed where nothing is yet, an earlier installation's pair replaced while an edited page is kept, a pair a stopped
run left half placed, and a current installation that holds no manual (nothing placed, nothing written). The
invariant, checked after every run: each of the two pages is either its bytes before or the current installation's
bytes, whole; a page the owner edited is byte for byte as before; nothing outside the handle's folder changes (the
installations, their record and the home included). Standard library only:
python3 -m unittest test_manual_sweeps."""
import hashlib, json, os, sys, unittest
from pathlib import Path
from writer_sweep import Sweep, listing, TREE

sys.path.insert(0, str(TREE / "core/tools")); import manual  # noqa: E402
MARK = manual.MARK


def page(n, kind): return f"{MARK}\n# Praxis 5 manual for this home\n\nInstallation {n}: the {kind}.\n".encode()
PAIRS = {n: {"MANUAL.md": page(n, "markdown"), "manual.html": page(n, "page")} for n in ("A", "B")}
EDITED = PAIRS["A"]["MANUAL.md"] + b"\nMy own note.\n"


def world(w, there, b_has_none=False):
    """An installation root with two installations (A, then B, current), a home whose out.manual is user/pages, and
    `there`: {file: bytes} already in the pages folder (None: the folder does not exist). b_has_none: B was installed
    before manuals were built (its manifest records none and no version; its code has a VERSION file)."""
    u = w / "user"; h = u / "Praxis"; h.mkdir(parents=True); root = u / "inst"
    (h / "praxis.yaml").write_text(f"handles:\n  out:\n    manual: {u / 'pages'}\n")
    for n, pair in PAIRS.items():
        i = root / "installs" / n; (i / "manual").mkdir(parents=True)
        for f, b in pair.items(): (i / "manual" / f).write_bytes(b)
        files = {f"manual/{f}": hashlib.sha256(b).hexdigest() for f, b in pair.items()}
        if n == "B" and b_has_none:
            files = {}; (i / "code").mkdir(); (i / "code/VERSION").write_text("5.9.0\n")
        (i / "MANIFEST.json").write_text(json.dumps({"files": files, "names": [], "notes": []}))
    (root / "current").symlink_to("installs/B")
    if there is not None:
        (u / "pages").mkdir()
        for f, b in there.items(): (u / "pages" / f).write_bytes(b)
    (w / "bin").mkdir()


def invariant(before, keep=(), none=False):
    """none: the current installation holds no manual, so nothing in the pages folder may change."""
    def inv(w):
        out = []; pages = w / "user/pages"
        for f in manual.BUILT:
            p = pages / f
            if os.path.lexists(p):
                if not p.is_file() or p.is_symlink(): out.append(f"{f} is not a plain file"); continue
                have = p.read_bytes()
                if f in keep and have != before[f]: out.append(f"{f}: the owner's edit is lost")
                if have not in (before.get(f), PAIRS["B"][f]) or (none and have != before.get(f)): out.append(f"{f} is neither its bytes before nor the current installation's, whole")
            elif before.get(f) is not None: out.append(f"{f} is gone")
        a = listing(w.parent / "start", ignore=["user/pages"]); b = listing(w, ignore=["user/pages"])
        out += [f"{k} changed outside the handle's folder" for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
        if os.path.lexists(pages):
            extra = sorted(n for n in os.listdir(pages) if n not in manual.BUILT and ".praxis-new-" not in n)
            if extra: out.append(f"in the pages folder, more than the pair and a stopped run's temporaries: {extra}")
        return out
    return inv


class ManualPlaceSweeps(unittest.TestCase):
    maxDiff = None

    def sweep(self, name, there, keep=(), none=False):
        s = Sweep(name, lambda w: world(w, there, none), lambda w: [TREE / "tests/manual_place.py", w / "user/Praxis", w / "user/inst"],
                  invariant(there or {}, keep, none))
        try:
            reads, runs, bad = s.faults(); writes, bad2 = s.stops()
        finally: s.close()
        print(f"\n  {name}: {reads} reads, {runs} fault runs; {writes} stops; unsafe {len(bad) + len(bad2)}", end=" ", file=sys.stderr)
        self.assertEqual(bad + bad2, [])
        if none: self.assertEqual(writes, 0)    # nothing to place: nothing written, and so no stop to take
        else: self.assertGreater(writes, 0)

    def test_placed_fresh(self): self.sweep("manual placed fresh", None)
    def test_earlier_replaced_edit_kept(self): self.sweep("manual replaced, an edit kept", {"MANUAL.md": EDITED, "manual.html": PAIRS["A"]["manual.html"]}, keep=("MANUAL.md",))
    def test_no_manual_in_the_current_installation(self): self.sweep("manual none in the current installation", {"MANUAL.md": PAIRS["A"]["MANUAL.md"], "manual.html": PAIRS["A"]["manual.html"]}, none=True)
    def test_half_placed_completed(self): self.sweep("manual half placed, completed", {"MANUAL.md": PAIRS["B"]["MANUAL.md"], "manual.html": PAIRS["A"]["manual.html"]})


if __name__ == "__main__":
    unittest.main()
