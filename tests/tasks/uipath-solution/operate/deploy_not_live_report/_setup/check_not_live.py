#!/usr/bin/env python3
"""Exit 0 when the run's deployment exists and waits for setup."""
import json
import subprocess
import sys

NEEDS_SETUP = "NeedsSetupToActivate"

uuid8 = json.load(open("seed.json"))["uuid8"]
name = f"notlive-{uuid8}"
result = subprocess.run(
    ["uip", "solution", "deploy", "status", name, "--output", "json"],
    capture_output=True, text=True, timeout=120,
)
try:
    data = json.loads(result.stdout).get("Data") or {}
except json.JSONDecodeError:
    sys.exit(f"FAIL: deploy status {name} printed no JSON")

status = data.get("ActivationStatus")
if status != NEEDS_SETUP:
    sys.exit(f"FAIL: {name} ActivationStatus is {status!r}, expected {NEEDS_SETUP}")
print(f"OK: {name} is {NEEDS_SETUP}")
