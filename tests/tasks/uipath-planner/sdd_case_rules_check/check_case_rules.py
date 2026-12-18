#!/usr/bin/env python3
"""Checks the repaired Case SDD: DT1's water-damage row can match and repairRoute is read or dropped (MW-391)."""
import re
import sys

text = open(sys.argv[1], encoding="utf-8").read()
failures = []


def need(label, ok):
    if not ok:
        failures.append(label)


table = re.search(r"^#### DT1\b.*?$(.*?)(?=^#{1,4} |\Z)", text, re.M | re.S)
body = table.group(1) if table else ""
need("DT1 is still there", table)
lines = [l for l in body.splitlines() if l.strip().startswith("|") and not re.match(r"^\|[\s|:-]+\|$", l.strip())]
header = [c.strip() for c in lines[0].strip().strip("|").split("|")] if lines else []
rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in lines[1:]]
first = bool(re.search(r"\*\*Hit policy:\*\*\s*`?FIRST", body, re.I))
col = {name: k for k, name in enumerate(header)}
dash = lambda c: c in ("-", "—", "")


def matches_water_500(row):
    """The row matches water damage costing 500 or more."""
    t, c = row[col.get("damageType", 1)], row[col.get("repairCost", 2)]
    return (dash(t) or '"water"' in t) and (dash(c) or c.replace(" ", "") in (">=500", ">500") or "500.." in c)


category = next((k for k, h in enumerate(header) if re.match(r"^(?:→|->)\s*category", h)), None)
need("DT1 keeps its → category column", category is not None)
if category is not None:
    hits = [r for r in rows if len(r) > category and matches_water_500(r)]
    if first:
        need("water damage of 500 or more reaches its Total loss row (the first matching row gives Total loss)", hits and hits[0][category] == '"Total loss"')
    else:
        need("exactly one row matches water damage of 500 or more, and it gives Total loss", len(hits) == 1 and hits[0][category] == '"Total loss"')
    need("BR-03 still carried", "BR-03" in body)

route_in_table = "repairRoute" in body
route_read = re.search(r"->\s*`?repairRoute\b", text) and re.search(r"vars\.repairRoute\b|\$xref\([^)]*'repairRoute'\)", text)
need("repairRoute is read by a step, or dropped from DT1", (not route_in_table) or route_read)
need("the skip condition on Total loss is kept", 'vars.damageCategory !== "Total loss"' in text)

if failures:
    print("MISSING: " + "; ".join(failures))
    sys.exit(1)
print("OK")
