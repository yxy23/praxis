#!/usr/bin/env python3
"""The knowledge connector's earlier place, kept so that every tools.yaml mapping written for it still answers: it runs
core/tools/knowledge/connector.py with the same arguments and gives back its output and exit status, whether this file
is reached through the clone or through an installation's code. `setup` here writes mappings to the new place. Nothing
else lives here; the connector itself is core."""
import os, runpy, sys

HERE = os.path.dirname(os.path.realpath(__file__, strict=True) if sys.version_info >= (3, 10) else os.path.realpath(__file__))
CORE = os.path.join(os.path.dirname(os.path.dirname(HERE)), "core", "tools", "knowledge", "connector.py")
sys.argv[0] = CORE
runpy.run_path(CORE, run_name="__main__")
