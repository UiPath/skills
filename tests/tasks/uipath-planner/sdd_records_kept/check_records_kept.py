#!/usr/bin/env python3
"""Checks that an SDD's Data section gives the records a case keeps a Data model object (MW-417)."""
import re
import sys

text = open(sys.argv[1], encoding="utf-8").read()
match = re.search(r"^#{2,4} Data model\s*$(.*?)(?=^#{1,3} |\Z)", text, re.M | re.S | re.I)
section = match.group(1) if match else ""
table = [line for line in section.splitlines() if line.lstrip().startswith("|")]
header = next((r for r in table if re.search(r"Object", r) and re.search(r"Source of record", r, re.I)), None)
rows = [r for r in table if r is not header and not re.fullmatch(r"[|\s:-]+", r)]

failures = []


def need(label, ok):
    if not ok:
        failures.append(label)


need("a Case Variables subsection", re.search(r"^### Case Variables", text, re.M))
need("a Data model subsection", match is not None)
need("a table with Object and Source of record columns", header is not None)
need("a Written by column", header is not None and re.search(r"Written by", header, re.I))
need("a Read by column", header is not None and re.search(r"Read by", header, re.I))
need("an object for the audit and one for the status", len(rows) >= 2)
need("UiPath as the source of record of a kept object", any(re.search(r"\|\s*UiPath\s*\|", r) for r in rows))
need("no description in place of an object name", not any(re.search(r"repository|proposed", r.split("|")[1], re.I) for r in rows))
need("the rules version as a field of the decision record", any(re.search(r"version", r, re.I) for r in rows))
need("Compliance as a reader", re.search(r"compliance", section, re.I))
need("the 7-year retention", re.search(r"\b(7|seven)[ -]years?\b", section, re.I))

if failures:
    print("MISSING: " + "; ".join(failures))
    sys.exit(1)
print("OK")
