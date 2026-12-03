"""Source release holds shared by the existing doorway generators. Both questions are answered strictly
(adapters/plainfile.py): a hold or a SKILL.md that cannot be looked at raises plainfile.Unknown, never reads as there
or not there."""
from pathlib import Path
import plainfile

HOLD = "RELEASE-HOLD"


def held(skill, fs=plainfile):
    return fs.kind(Path(skill) / HOLD) != "absent"


def available(skill, fs=plainfile):
    """`fs`: plainfile by default; the installer passes a reader of its build's record (skill_plan.plan)."""
    return fs.is_file(Path(skill) / "SKILL.md") and not held(skill, fs)
