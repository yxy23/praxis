"""How the generated doorways name the principal: the `principal:` entry of <home>/praxis.yaml.

    principal:
      name: Alex              # how the doorways address the principal
      full_name: Alex Example
      they: she               # how the doorways say the principal as a subject
      their: her              # and as a possessive
      machine: workstation    # the primary machine, as a satellite doorway names it
      machine_short: station  # the same, where the doorway names it a second time

Every key is optional. A home without the entry gets the generic wording ("the principal", "the primary machine").
The earlier names of the two pronoun keys, `he` and `his`, are still read when `they` and `their` are absent.
In a template, `{{key}}` is replaced by the value; `{{Key}}` capitalises its first letter.
"""
import os
import re
import sys
from pathlib import Path

HERE = Path(os.path.realpath(__file__, strict=True) if sys.version_info >= (3, 10) else Path(__file__).resolve(strict=True)).parent
sys.path.insert(0, str(HERE))
import plainfile  # noqa: E402

GENERIC = {"name": "the principal", "full_name": "the principal", "they": "the principal", "their": "the principal's",
           "machine": "primary machine", "machine_short": "primary machine"}


def principal(home):
    """The values for this home, generic where the home says nothing. praxis.yaml is read strictly (plainfile): a
    file that cannot be looked at or read raises plainfile.Unknown, and is never taken as a home that says nothing."""
    settings = Path(home).expanduser() / "praxis.yaml"
    k, raw, _ = plainfile.read(plainfile.real(settings), any_links=True)
    if k not in ("file", "absent"): raise plainfile.Unknown(f"{settings} is not a plain file")
    return principal_of(raw)


def principal_of(raw):
    """The values for the bytes of a praxis.yaml already read and checked by the caller (None: there is none)."""
    entry = {}
    if raw is not None:
        sys.path.insert(0, str(HERE.parent / "core/tools"))
        from praxis_home import parse_yaml
        entry = (parse_yaml(raw.decode("utf-8")) or {}).get("principal") or {}
    entry = dict(entry)
    for old, new in (("he", "they"), ("his", "their")):   # the earlier key names, as a home may still have them
        if old in entry and new not in entry:
            entry[new] = entry[old]
    values = dict(GENERIC)
    values.update({k: str(v) for k, v in entry.items() if k in GENERIC and v})
    if "full_name" not in entry and "name" in entry:
        values["full_name"] = values["name"]
    if "machine_short" not in entry and "machine" in entry:
        values["machine_short"] = values["machine"]
    return values


def render(text, values):
    def one(m):
        key = m.group(1)
        value = values[key.lower()] if key.lower() in values else m.group(0)
        return value[:1].upper() + value[1:] if key[:1].isupper() and key.lower() in values else value
    return re.sub(r"\{\{(\w+)\}\}", one, text)
