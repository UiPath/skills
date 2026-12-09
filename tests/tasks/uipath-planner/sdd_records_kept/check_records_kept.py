#!/usr/bin/env python3
"""Checks that an SDD's Data section gives the records a case keeps a store (MW-417)."""
import re
import sys

text = open(sys.argv[1], encoding="utf-8").read()
match = re.search(r"^#{2,4} Records Kept\s*$(.*?)(?=^#{1,3} |\Z)", text, re.M | re.S)
section = match.group(1) if match else ""
rows = [line for line in section.splitlines() if line.lstrip().startswith("|")]

failures = []


def need(label, ok):
    if not ok:
        failures.append(label)


need("a Case Variables subsection", re.search(r"^### Case Variables", text, re.M))
need("a Records Kept subsection", match is not None)
header = next((r for r in rows if re.search(r"Store", r) and re.search(r"Field", r)), None)
need("a table with Store and Field columns", header is not None)
need("a Written By column", header is not None and re.search(r"Written By", header, re.I))
need("a Read By column", header is not None and re.search(r"Read By", header, re.I))
need("the audit record written by Decide Routing", any(re.search(r"Decide Routing", r) for r in rows))
need("the status record written by Update Status", any(re.search(r"Update Status", r) for r in rows))
need("the rules version as a field of the decision record", any(re.search(r"version", r, re.I) for r in rows))
need("Compliance as a reader", any(re.search(r"compliance", r, re.I) for r in rows))
need("the 7-year retention", re.search(r"\b(7|seven)[ -]years?\b", section, re.I))

if failures:
    print("MISSING: " + "; ".join(failures))
    sys.exit(1)
print("OK")
