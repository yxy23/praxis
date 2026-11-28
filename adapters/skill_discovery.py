"""Source release holds shared by the existing doorway generators. Both questions are answered strictly
(adapters/plainfile.py): a hold or a SKILL.md that cannot be looked at raises plainfile.Unknown, never reads as there
or not there."""
from pathlib import Path
import plainfile

HOLD = "RELEASE-HOLD"


def held(skill):
    return plainfile.kind(Path(skill) / HOLD) != "absent"


def available(skill):
    return plainfile.is_file(Path(skill) / "SKILL.md") and not held(skill)
