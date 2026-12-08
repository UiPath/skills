#!/usr/bin/env python3
"""Checks that a persona's action tasks name one shared Action App (MW-416)."""
import re
import sys

text = open(sys.argv[1], encoding="utf-8").read()

INTAKE = ("Verify Demographics", "Resolve Missing Information", "Confirm Insurance")
DIRECTOR = "Approve Exception"

# Each task block starts at its heading; its app is the HITL Implementation cell inside it.
blocks = re.split(r"^(?=#{3,6} )", text, flags=re.M)
apps = {}
for block in blocks:
    heading = block.splitlines()[0] if block.strip() else ""
    name = next((t for t in INTAKE + (DIRECTOR,) if t.lower() in heading.lower()), None)
    cell = re.search(r"\*\*HITL Implementation:\*\*\s*Action App:\s*([^<\n|]+)", block)
    if name and cell and name not in apps:
        apps[name] = re.sub(r"[`*\s]+$", "", cell.group(1)).strip(" `*").lower()

failures = []
for task in INTAKE + (DIRECTOR,):
    if task not in apps:
        failures.append(f"no 'HITL Implementation: Action App: <title>' in the block of '{task}'")

if not failures:
    intake_apps = {apps[t] for t in INTAKE}
    if len(intake_apps) != 1:
        failures.append("the Intake Specialist's three tasks name " + str(len(intake_apps)) + " apps: " + ", ".join(sorted(intake_apps)))
    elif apps[DIRECTOR] in intake_apps:
        failures.append("the Medical Director's task names the Intake Specialist's app")

if failures:
    print("FAILED: " + "; ".join(failures))
    sys.exit(1)
print("OK: " + "; ".join(f"{t} -> {a}" for t, a in apps.items()))
