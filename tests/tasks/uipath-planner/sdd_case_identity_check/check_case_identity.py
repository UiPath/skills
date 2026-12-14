#!/usr/bin/env python3
"""Checks the repaired Case SDD: the Case Identifier is the claim number both triggers carry (MW-389)."""
import re
import sys

text = open(sys.argv[1], encoding="utf-8").read()
failures = []


def need(label, ok):
    if not ok:
        failures.append(label)


identifier = re.search(r"^\|\s*Case Identifier\s*\|([^|]*)\|", text, re.M)
cell = identifier.group(1) if identifier else ""
need("a Case Identifier row", identifier)
need("an external Case Identifier", re.search(r"external", cell, re.I))
names = re.findall(r"vars\.([A-Za-z]\w*)", cell)
need("the Case Identifier reads a Case Variable (=vars.<name>)", names)
EVENT_ID = r"\b(?:event|message|msg|notification|trigger)\.id\b|\b(?:event|message)_?id\b"
for name in names:
    row = re.search(rf"^\|\s*`?{name}`?\s*\|\s*(?:In|Out|Variable)\s*\|[^|]*\|\s*([^|]*?)\s*\|\s*([^|]*?)\s*\|", text, re.M)
    need(f"{name} is a Case Variables row", row)
    if row:
        triggers, fields = row.group(1), row.group(2)
        need(f"{name} is never an event id (sourceFields: {fields})", not re.search(EVENT_ID, fields, re.I))
        need(f"{name} reads the claim number from both triggers (T02 and T03: claim.number)",
             all(re.search(rf"{t}\s*:\s*`?claim\.number", fields) for t in ("T02", "T03")))

if failures:
    print("MISSING: " + "; ".join(failures))
    sys.exit(1)
print("OK")
