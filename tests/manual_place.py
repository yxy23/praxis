"""Run px sync's manual step alone: place_manual of adapters/install.py for a home and an installation root. Prints its
line; ends 1 when the pair could not be placed or judged (a fault), 0 otherwise. Used by test_manual_sweeps."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapters"))
import install  # noqa: E402
ok, line = install.place_manual_result(Path(sys.argv[1]), Path(sys.argv[2]))
print(line)
sys.exit(0 if ok else 1)
