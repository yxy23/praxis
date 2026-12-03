#!/usr/bin/env python3
"""px connect obsidian / px disconnect obsidian: the Obsidian extension's one switch, `knowledge.app` in tools.yaml
(adapters/extension.py gives the shape: plan | apply | off | status).

apply maps knowledge.app, one block of text at the end of `tools:`; the knowledge connector then asks the app's own
index for search by meaning (extensions/obsidian/app.py). With --vault PATH (5.0's `px connect obsidian --vault`) it
first sets the notes folder, which is core and not this extension's: core/tools/knowledge/connector.py setup --folder.
off removes exactly the block apply wrote. Neither ever touches the `knowledge` handle or the other knowledge.* tools.
connect.py plan|apply|off|status [--home DIR] [--vault PATH]"""
import os, re, subprocess, sys
from pathlib import Path
HERE = Path(os.path.realpath(__file__, strict=True) if sys.version_info >= (3, 10) else Path(__file__).resolve(strict=True)).parent
TREE = HERE.parents[1]; sys.path.insert(0, str(TREE / "adapters")); sys.path.insert(0, str(TREE / "core/tools"))
from extension import Refused, main  # noqa: E402
import connections  # noqa: E402

BLOCK = ("  knowledge.app:\n    effect: read\n"
         '    implementation: "the notes app\'s own index of meaning, asked by core/tools/knowledge/connector.py through extensions/obsidian/app.py"\n'
         "    status: fixed-untested\n")


def ours(ext, text):
    """The exact text px connect inserted, when it is in tools.yaml once as recorded; else None."""
    return next((b for b in ext.rec["blocks"].get("tools.yaml", []) if BLOCK in b and ext.owns_block("tools.yaml", text, b)), None)


def mapped(text):
    return text is not None and "knowledge.app" in connections.tools(text)


def with_block(text):
    """(tools.yaml's text with BLOCK at the end of `tools:`, the exact text inserted): a new `tools:` section at the
    end when there is none. Taking the inserted text out again gives back `text` byte for byte."""
    if re.search(r"(?m)^tools:[ \t]*[^#\s]", text): raise Refused("tools.yaml writes `tools:` on one line; map knowledge.app by hand, or write the section out")
    m = re.search(r"(?m)^tools:[ \t]*(?:#.*)?$", text)
    if not m:
        ins = ("" if not text or text.endswith("\n") else "\n") + "tools:\n" + BLOCK; return text + ins, ins
    pos = m.end(); i = pos
    while i < len(text):   # the section: blank lines and lines that start with a space; its last such non-blank line
        j = text.find("\n", i + 1); j = len(text) if j < 0 else j
        line = text[i + 1:j]
        if line.strip() and not line.startswith(" "): break
        if line.strip(): pos = j
        i = j
    if pos == len(text): ins = "\n" + BLOCK if not text.endswith("\n") else BLOCK
    else: pos += 1; ins = BLOCK
    return text[:pos] + ins + text[pos:], ins


def plan(ext, a):
    _, text = ext.read("tools.yaml")
    print("obsidian: " + ("knowledge.app is mapped already; nothing to change" if mapped(text) else "would map knowledge.app in tools.yaml")
          + ("; would first set the notes folder to " + a.vault if a.vault else ""))
    print('touches: ["tools.yaml"' + (', "praxis.yaml"' if a.vault else "") + "]")


def apply(ext, a):
    if a.vault:   # the notes folder is core: its own setup, strict, writes praxis.yaml and tools.yaml
        before = {f: ext.read(f)[0] for f in ("praxis.yaml", "tools.yaml")}
        r = subprocess.run([sys.executable, "-I", "-B", str(TREE / "core/tools/knowledge/connector.py"), "setup", "--folder", a.vault],
                           capture_output=True, text=True, env={**os.environ, "PRAXIS_HOME": str(ext.home)})
        print(r.stdout.strip())
        for f, raw in before.items():
            if ext.read(f)[0] != raw: ext.note(f)
        if r.returncode: raise Refused(f"the notes folder could not be set: {(r.stdout + r.stderr).strip().splitlines()[-1:]}")
    raw, text = ext.read("tools.yaml")
    if mapped(text):
        print("obsidian: knowledge.app is mapped already" + ("" if ours(ext, text) else " (not by px connect); left as it is") + "; nothing to change")
        return
    if text is None: ext.put("tools.yaml", ("tools:\n" + BLOCK).encode("utf-8"), None)   # a new file: the extension's whole
    else: new, ins = with_block(text); ext.put("tools.yaml", new.encode("utf-8"), raw, block=ins)
    print("obsidian: knowledge.app mapped in tools.yaml: search by meaning may now ask the app's own index")


def off(ext, a):
    raw, text = ext.read("tools.yaml")
    if not mapped(text): print("obsidian: not connected; nothing to change"); return
    if ext.owns("tools.yaml", raw): ext.drop("tools.yaml", raw)
    else:
        ins = ours(ext, text)
        if not ins: raise Refused(f"knowledge.app in {ext.home / 'tools.yaml'} was not written by px connect obsidian on this machine, or has changed since; left as it is")
        ext.put("tools.yaml", text.replace(ins, "", 1).encode("utf-8"), raw, block=ins)
    print("obsidian: knowledge.app removed from tools.yaml; the notes folder and its knowledge.* tools are kept")


def status(ext, a):
    _, text = ext.read("tools.yaml")
    print("obsidian: " + ("on (knowledge.app mapped" + (" by px connect)" if ours(ext, text) or ext.owns("tools.yaml", ext.read("tools.yaml")[0]) else " by hand)") if mapped(text) else "off"))


if __name__ == "__main__":
    sys.exit(main("obsidian", {"plan": plan, "apply": apply, "off": off, "status": status,
                               "flags": [("--vault", "set the notes folder first (core): any folder of Markdown notes")]}, sys.argv[1:]))
