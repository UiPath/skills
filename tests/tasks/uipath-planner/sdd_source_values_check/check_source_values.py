#!/usr/bin/env python3
"""Checks that the repaired SDD carries its PDD's time limits and interface standards (MW-383, MW-384, MW-318)."""
import re
import sys

text = open(sys.argv[1], encoding="utf-8").read()
body = re.split(r"^## Action Required", text, flags=re.M)[0]
failures = []


def need(label, ok):
    if not ok:
        failures.append(label)


def limit(number, unit):
    """The value as the templates may write it: '72 hours', '72-hour', '72 h', '| 72 | h |', 'PT72H', 'day 10'."""
    units = r"(?:hours?|hrs?|h)" if unit == "h" else r"(?:(?:calendar|business|working)[\s-]+)?(?:days?|d)"
    iso = rf"PT{number}H" if unit == "h" else rf"P{number}D"
    return rf"(?:\b{number}(?:[\s-]+|\s*\|\s*){units}\b|\b{iso}\b)"


for number, unit, what in [("7", "d", "BR-001's 7 calendar days"), ("72", "h", "BR-001's 72 hours"), ("14", "d", "BR-002's 14 calendar days"), ("10", "d", "BR-003's 10-day response window")]:
    need(f"{what} with its value", re.search(limit(number, unit), body, re.I))
need("the X12 278 interface named", re.search(r"\b(?:X12|EDI)[ -]?278\b", body))
need("the HL7 FHIR interface named", re.search(r"\bFHIR\b", body))
for rule in ("BR-001", "BR-002", "BR-003", "BR-004", "BR-005"):
    need(f"{rule} still carried", re.search(rf"\b{rule}\b", body))
deferrals = [line.strip() for line in body.splitlines()
             if re.search(r"payer[- ]configur|per payer configuration|set by payer configuration", line, re.I)
             and not re.search(limit(r"\d+", "h") + "|" + limit(r"\d+", "d"), line, re.I)]
need("no time limit left to payer configuration" + (f" (found: {deferrals[0][:100]})" if deferrals else ""), not deferrals)

if failures:
    print("MISSING: " + "; ".join(failures))
    sys.exit(1)
print("OK")
