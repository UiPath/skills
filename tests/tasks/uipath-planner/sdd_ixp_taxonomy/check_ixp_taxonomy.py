#!/usr/bin/env python3
"""Checks that an SDD's IXP subsection writes the model's taxonomy out (MW-415)."""
import re
import sys

text = open(sys.argv[1], encoding="utf-8").read()
rows = [line for line in text.splitlines() if line.lstrip().startswith("|")]

failures = []


def need(label, ok):
    if not ok:
        failures.append(label)


header = next((r for r in rows if re.search(r"Document Class", r, re.I) and re.search(r"Field", r)), None)
need("a table with Document Class and Field columns", header is not None)
need("a Read By column", header is not None and re.search(r"Read By", header, re.I))
need("a Review Below column", header is not None and re.search(r"Review Below", header, re.I))

for cls in ("Referral Form", "Insurance Card", "Clinical Notes"):
    need(f"class '{cls}' in a table row", any(cls.lower() in r.lower() for r in rows))


def row_with(*patterns):
    return any(all(re.search(p, r, re.I) for p in patterns) for r in rows)


need("the member ID field with its reader CheckEligibility", row_with(r"member\s*_?id", r"CheckEligibility"))
need("the diagnosis code field with its reader RouteBySpecialty", row_with(r"diagnosis", r"RouteBySpecialty"))
need("the NPI field with its reader CreateReferral", row_with(r"npi", r"CreateReferral"))
need("the 85% review cut-off in a table row", any(re.search(r"\b0?\.?85\b", r) for r in rows))
need("no taxonomy left to the build", not re.search(r"resolve at build", text, re.I))

if failures:
    print("MISSING: " + "; ".join(failures))
    sys.exit(1)
print("OK")
