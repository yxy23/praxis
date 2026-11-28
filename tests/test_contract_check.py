"""The contract check's app list (core/tools/check.py): a short generic list, and the home's own from praxis.yaml.
Standard library only: python3 -m unittest test_contract_check"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parents[1] / "core/tools/check.py"
SKILL = """---
name: x
description: Use when testing.
scope: public
---

## Purpose
Read the notes in {app}.
## When not to use
## Inputs
## Procedure
## Output
## Done means
## Stop and ask
"""


def run(path, home):
    env = {k: v for k, v in os.environ.items() if k != "PRAXIS_HOME"}
    env["PRAXIS_HOME"] = str(home)
    r = subprocess.run([sys.executable, "-I", "-B", str(CHECK), str(path)], capture_output=True, text=True, env=env)
    return r.returncode, r.stdout


class AppList(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); root = Path(self.tmp.name)
        self.skill = root / "tree/x"; self.skill.mkdir(parents=True)
        self.home = root / "home"; self.home.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_generic_app_named_in_a_skill_fails(self):
        (self.skill / "SKILL.md").write_text(SKILL.format(app="Dropbox"))
        rc, out = run(self.skill, self.home)
        self.assertEqual(rc, 1); self.assertIn("'Dropbox' is an app or service", out)

    def test_home_app_list_is_read(self):
        (self.skill / "SKILL.md").write_text(SKILL.format(app="Acmemail"))
        self.assertEqual(run(self.skill, self.home)[0], 0)          # not an app anyone knows of
        (self.home / "praxis.yaml").write_text("home: ~/Praxis\ncheck:\n  apps: [Acmemail]\n")
        rc, out = run(self.skill, self.home)
        self.assertEqual(rc, 1); self.assertIn("'Acmemail' is an app or service", out)


if __name__ == "__main__":
    unittest.main()
