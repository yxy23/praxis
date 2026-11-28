#!/usr/bin/env python3
"""Resolve Praxis 5 handles from ~/Praxis/praxis.yaml.

Standard library only. The settings file location is ~/Praxis/praxis.yaml unless the
PRAXIS_HOME environment variable names another home folder (or the yaml file itself).

    from praxis_home import place
    place("memory:workspace")          -> <home>/memory/workspace.md
    place("knowledge")                 -> vault root
    place("memory:role", **{"role id": "coordinator"})
    place("memory")                    -> memory:root when the handle is a group

CLI:  python3 praxis_home.py <handle> [<handle> ...]     prints one path per line
      python3 praxis_home.py --tool <interface>           prints the mapped command
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

_CACHE: dict[str, dict] = {}


# ---------------------------------------------------------------- tiny yaml
def _strip_comment(line: str) -> str:
    out, quote = [], None
    for i, ch in enumerate(line):
        if quote:
            out.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            break
        out.append(ch)
    return "".join(out).rstrip()


def _scalar(text: str):
    text = text.strip()
    if text == "":
        return None
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        body = text[1:-1]
        if text[0] == '"':
            body = body.replace('\\"', '"').replace("\\\\", "\\")
        else:
            body = body.replace("''", "'")
        return body
    if text == "{}":
        return {}
    if text == "[]":
        return []
    if text.startswith("[") and text.endswith("]"):
        return [_scalar(p) for p in _split_flow(text[1:-1])]
    if text.startswith("{") and text.endswith("}"):
        result = {}
        for part in _split_flow(text[1:-1]):
            k, _, v = part.partition(":")
            result[_scalar(k)] = _scalar(v)
        return result
    if text in ("true", "True"):
        return True
    if text in ("false", "False"):
        return False
    if text in ("null", "~"):
        return None
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    return text


def _split_flow(body: str) -> list[str]:
    parts, buf, quote, depth = [], [], None, 0
    for ch in body:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
            continue
        buf.append(ch)
    if "".join(buf).strip():
        parts.append("".join(buf).strip())
    return parts


def _split_key(text: str):
    """Split 'key: value' at the first colon outside quotes that is followed by space/end."""
    quote = None
    for i, ch in enumerate(text):
        if quote:
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
        elif ch == ":" and (i + 1 == len(text) or text[i + 1] in " \t"):
            return _scalar(text[:i]), text[i + 1 :].strip()
    return None, None


def parse_yaml(text: str):
    lines = []
    for raw in text.splitlines():
        if raw.strip() in ("---", "..."):
            continue
        line = _strip_comment(raw)
        if line.strip():
            lines.append((len(line) - len(line.lstrip(" ")), line.strip()))

    def block(i: int, indent: int):
        if i >= len(lines):
            return None, i
        if lines[i][1].startswith("- ") or lines[i][1] == "-":
            items = []
            while i < len(lines) and lines[i][0] == indent and (lines[i][1].startswith("- ") or lines[i][1] == "-"):
                rest = lines[i][1][1:].strip()
                i += 1
                if rest == "":
                    if i < len(lines) and lines[i][0] > indent:
                        val, i = block(i, lines[i][0])
                    else:
                        val = None
                    items.append(val)
                else:
                    items.append(_scalar(rest))
            return items, i
        mapping = {}
        while i < len(lines) and lines[i][0] == indent:
            key, rest = _split_key(lines[i][1])
            if key is None:
                raise ValueError(f"cannot parse line: {lines[i][1]!r}")
            i += 1
            if rest == "":
                if i < len(lines) and (lines[i][0] > indent or (lines[i][0] == indent and lines[i][1].startswith("-"))):
                    val, i = block(i, lines[i][0])
                else:
                    val = None
                mapping[key] = val
            else:
                mapping[key] = _scalar(rest)
        return mapping, i

    if not lines:
        return {}
    result, _ = block(0, lines[0][0])
    return result


# ---------------------------------------------------------------- lookup
def settings_path() -> Path:
    env = os.environ.get("PRAXIS_HOME")
    if env:
        p = Path(os.path.expanduser(env))
        return p if p.suffix in (".yaml", ".yml") else p / "praxis.yaml"
    return Path.home() / "Praxis" / "praxis.yaml"


def load(path: str | os.PathLike | None = None) -> dict:
    p = Path(path) if path else settings_path()
    key = str(p)
    if key not in _CACHE:
        _CACHE[key] = parse_yaml(p.read_text(encoding="utf-8")) or {}
    return _CACHE[key]


def _expand(value: str, subst: dict) -> str:
    for name, rep in subst.items():
        value = value.replace(f"<{name}>", str(rep)).replace(f"<{name.replace('_', ' ')}>", str(rep))
    return pin(os.path.expanduser(value))


# ------------------------------------------------- one run, one installation
_PIN: dict = {}


def installation() -> Path | None:
    """The installation this run uses, resolved once and kept (adapters/install.py; core/contracts/install.md). A
    home's settings name places under `<install root>/current`, which an install moves; a run must not follow it
    half-way. In order: PRAXIS_INSTALLATION, when the process that started this one named it; else the installation
    this file belongs to, when it runs from one; else where `current` points at the first lookup. The answer is put
    in PRAXIS_INSTALLATION, so that every process this one starts keeps it. None when the home names no installation."""
    if "found" in _PIN:
        return _PIN["found"]
    found, link = None, None
    try:
        node = load().get("install") or {}
        root = node.get("root") if isinstance(node, dict) else None
    except (OSError, ValueError):
        root = None
    if root:
        link = Path(os.path.expanduser(str(root))) / "current"
        installs = link.parent / "installs"
        named = os.environ.get("PRAXIS_INSTALLATION")
        if named:
            found = Path(named)
        else:
            try:
                found = installs / Path(__file__).resolve().relative_to(installs.resolve()).parts[0]
            except (ValueError, OSError, IndexError):
                found = installs / Path(os.readlink(link)).name if link.is_symlink() else None
        if found is not None:
            os.environ.setdefault("PRAXIS_INSTALLATION", str(found))
    _PIN.update(found=found, link=link)
    return found


def pin(text: str) -> str:
    """`text` with every path under `<install root>/current` (as written with ~ or expanded) read in this run's
    installation instead (installation()). Unchanged when the home names no installation or `text` names no such path."""
    if "found" not in _PIN:
        installation()
    link = _PIN.get("link")
    if link is None:
        return text
    forms = {str(link)}
    try:
        forms.add("~/" + link.relative_to(Path.home()).as_posix())
    except ValueError:
        pass
    found = _PIN.get("found")
    if found is None or not any(f in text for f in forms):
        return text
    for form in sorted(forms, key=len, reverse=True):
        text = re.sub(re.escape(form) + r"(?=/|$|[\s\"'`;)])", str(found).replace("\\", "\\\\"), text)
    return text


def place(handle: str, default: str | None = None, **subst) -> str:
    """Return the expanded place of a handle such as 'memory:workspace' or 'out:briefings'."""
    cfg = load()
    if handle in ("home", ""):
        return _expand(str(cfg.get("home", settings_path().parent)), subst)
    node = cfg.get("handles", {})
    for part in re.split(r"[:.]", handle):
        if not isinstance(node, dict) or part not in node:
            if default is not None:
                return _expand(default, subst)
            raise KeyError(f"praxis handle not defined: {handle}")
        node = node[part]
    if isinstance(node, dict):
        if "root" in node:
            node = node["root"]
        else:
            raise KeyError(f"praxis handle is a group without a root: {handle}")
    if node is None:
        raise KeyError(f"praxis handle has no value: {handle}")
    return _expand(str(node), subst)


def path(handle: str, *parts: str, **subst) -> Path:
    return Path(place(handle, **subst)).joinpath(*parts)


def home() -> Path:
    return Path(place("home"))


def tools_dir() -> Path:
    return Path(__file__).resolve().parents[1]


def tool(interface: str) -> str | None:
    value = (load().get("tools") or {}).get(interface)
    return pin(value) if isinstance(value, str) else value


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    if argv[0] == "--tool":
        for name in argv[1:]:
            value = tool(name)
            if value is None:
                print(f"no tool mapped: {name}", file=sys.stderr)
                return 1
            print(value)
        return 0
    try:
        for h in argv:
            print(place(h))
    except FileNotFoundError as exc:
        print(f"praxis settings not found: {exc.filename}", file=sys.stderr)
        return 1
    except KeyError as exc:
        print(exc.args[0], file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
