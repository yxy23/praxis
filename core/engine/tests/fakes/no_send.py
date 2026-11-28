#!/usr/bin/env python3
"""A stand-in send guard for the engine's tests (a home's own guard is named in its engine.json, "send_guard"). It reads a
tool call on stdin and blocks one whose command would send mail (`mail -s`), printing {"message": ...}; anything else
passes with no output. The engine treats any output or failure as a refusal."""
import json, sys

payload = sys.stdin.read()
if "mail -s" in payload:
    print(json.dumps({"decision": "block", "message": "sending always needs the principal (the test guard)"}))
sys.exit(0)
