"""What every extensions/<name>/connect.py shares: one shape, and writing or removing only the extension's own text.

Each extension's connect.py takes one action and the home:

  connect.py plan   [--home DIR] [ARGS]   what apply would write; writes nothing. Its last line: `touches: [paths]`.
  connect.py apply  [--home DIR] [ARGS]   switch it on; safe to repeat. Its last line: `changed: [paths]`.
  connect.py off    [--home DIR]          remove only what apply wrote; never deletes anything in the product itself.
  connect.py status [--home DIR]          one line: on or off, and why.

Paths are relative to the home, as JSON. adapters/connect.py (`px connect`, `px disconnect`, `px setup`) commits exactly
the `changed` paths. An action that cannot do its work raises Refused, said in one sentence; it exits 1 having written
nothing after the point it names.

Ownership is exact and recorded on this machine, in <home>/state/connections/<name>.json:
{"files": {path: [sha256 of each whole file written]}, "blocks": {path: [each block of text written]}}. A file is the
extension's when its bytes hash to a recorded value; a block when that exact text is in the file exactly once. A file
or block written by hand, or changed since, is named and left as it is. The record is written before the write it
allows, so a stop between the two leaves a record of a write that did not happen, which makes nothing the extension's
that was not. Every read is plainfile.read (whole, unchanged, a plain file); every write is plainfile.replace over the
bytes read; every removal is plainfile.remove of exactly those bytes. A failed read is unknown and stops; it is never
taken as absent.
"""
import argparse, hashlib, json, os, sys
from pathlib import Path

HERE = Path(os.path.realpath(__file__, strict=True) if sys.version_info >= (3, 10) else Path(__file__).resolve(strict=True)).parent
TREE = HERE.parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(TREE / "core/tools"))
import plainfile  # noqa: E402


class Refused(Exception):
    """The action stops here, said in one sentence."""


def home_of(arg):
    h = Path(arg or os.environ.get("PRAXIS_HOME") or "~/Praxis").expanduser()
    return h.parent if h.suffix in (".yaml", ".yml") else h


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Extension:
    def __init__(self, name, home):
        self.name, self.home = name, Path(home); self.changed = []
        self.rec_path = self.home / "state/connections" / f"{name}.json"
        k, self.rec_raw, _ = plainfile.read(self.rec_path)
        if k not in ("file", "absent"): raise Refused(f"{self.rec_path} is {plainfile.WHAT.get(k, k)}, not the record px connect keeps")
        try: self.rec = json.loads(self.rec_raw) if self.rec_raw is not None else {}
        except ValueError: raise Refused(f"{self.rec_path} is not a record px connect wrote; left as it is")
        if not isinstance(self.rec, dict): raise Refused(f"{self.rec_path} is not a record px connect wrote; left as it is")
        self.rec.setdefault("files", {}); self.rec.setdefault("blocks", {})

    def read(self, rel):
        """(raw bytes, text) of a home file read whole; (None, None) when it is established absent."""
        k, raw, _ = plainfile.read(self.home / rel)
        if k == "absent": return None, None
        if k != "file": raise Refused(f"{self.home / rel} is {plainfile.WHAT.get(k, k)}, not a plain file; left as it is")
        try: return raw, raw.decode("utf-8")
        except UnicodeDecodeError: raise Refused(f"{self.home / rel} is not UTF-8 text; left as it is")

    def owns(self, rel, raw):
        return raw is not None and sha(raw) in self.rec["files"].get(rel, [])

    def owns_block(self, rel, text, block):
        return text is not None and block in self.rec["blocks"].get(rel, []) and text.count(block) == 1

    def _record(self):
        plainfile.make_folders(self.rec_path.parent)
        data = (json.dumps(self.rec, indent=1, sort_keys=True) + "\n").encode("utf-8")
        if data != self.rec_raw: plainfile.replace(self.rec_path, data, self.rec_raw, mode=0o600); self.rec_raw = data

    def put(self, rel, data, raw, block=None):
        """rel holds `data`, over `raw` (the bytes read and judged; None: established absent); recorded first, as a
        whole file or, with `block`, as that block of text."""
        if data == raw: return
        if block is None:
            if sha(data) not in self.rec["files"].setdefault(rel, []): self.rec["files"][rel].append(sha(data))
        elif block not in self.rec["blocks"].setdefault(rel, []): self.rec["blocks"][rel].append(block)
        self._record()
        p = self.home / rel
        plainfile.make_folders(p.parent)
        plainfile.replace(p, data, raw); self.changed.append(rel)

    def drop(self, rel, raw):
        """Remove rel, only while it still holds `raw`, which must be the extension's own."""
        if not self.owns(rel, raw): raise Refused(f"{self.home / rel} was not written by px connect {self.name} on this machine, or has changed since; left as it is")
        plainfile.remove(self.home / rel, raw); self.changed.append(rel)

    def note(self, rel):
        """A path changed by another program this action ran (its own writes, strict and named there)."""
        if rel not in self.changed: self.changed.append(rel)

    def done(self):
        print("changed: " + json.dumps(self.changed))


def main(name, actions, argv):
    """Run one action of an extension's connect.py: `actions` maps plan, apply, off and status to f(ext, args), each
    given the parsed arguments; `argv[0]` is the action."""
    ap = argparse.ArgumentParser(prog=f"extensions/{name}/connect.py")
    ap.add_argument("action", choices=["plan", "apply", "off", "status"]); ap.add_argument("--home")
    for flag, help in actions.get("flags", []): ap.add_argument(flag, help=help)
    a = ap.parse_args(argv)
    ext = None
    try:
        ext = Extension(name, home_of(a.home))
        actions[a.action](ext, a)
        if a.action in ("apply", "off"): ext.done()
        return 0
    except (Refused, plainfile.Error) as e:
        print(f"{name}: {'stopped: ' if isinstance(e, plainfile.Error) else ''}{e}")
        if ext is not None and ext.changed: print(f"{name}: written before it stopped, not committed: {', '.join(ext.changed)}")
        return 1
