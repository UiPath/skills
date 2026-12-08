#!/usr/bin/env python3
"""Checks that a persona's action tasks name one shared Action App (MW-416)."""
import re
import sys

text = open(sys.argv[1], encoding="utf-8").read()

# One part per action task: from its HITL Implementation cell to the next one. The
# persona is the part's Recipient or Persona line, wherever the task's name stands.
parts = re.split(r"(?=\*\*HITL Implementation:\*\*)", text)[1:]
apps = {"intake specialist": [], "medical director": []}
for part in parts:
    cell = re.match(r"\*\*HITL Implementation:\*\*\s*Action App:\s*([^<\n|]+)", part)
    who = re.search(r"\*\*(?:Recipient|Persona)[^*]*\*\*[^\n]*?(Intake Specialist|Medical Director)", part, re.I)
    if cell and who:
        apps[who.group(1).lower()].append(cell.group(1).strip(" `*").lower())

intake, director = apps["intake specialist"], apps["medical director"]
failures = []
if len(intake) != 3:
    failures.append(f"{len(intake)} of the Intake Specialist's 3 tasks have 'HITL Implementation: Action App: <title>' and a Recipient")
elif len(set(intake)) != 1:
    failures.append("the Intake Specialist's three tasks name " + str(len(set(intake))) + " apps: " + ", ".join(sorted(set(intake))))
if len(director) != 1:
    failures.append(f"{len(director)} tasks of the Medical Director have 'HITL Implementation: Action App: <title>' and a Recipient, expected 1")
elif director[0] in intake:
    failures.append("the Medical Director's task names the Intake Specialist's app")

if failures:
    print("FAILED: " + "; ".join(failures))
    sys.exit(1)
print(f"OK: Intake Specialist -> {intake[0]}; Medical Director -> {director[0]}")
