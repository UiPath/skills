#!/usr/bin/env python3
"""ClaimSummaryCase: the Case App configuration the SDD states reaches the plan.

The SDD's Section 3 `### Case App` gives a summary, two detail sections and AI
summary On. The plan must carry them in `metadata.caseAppConfig` (the shape the
Case Designer opens and keeps, MST-16030): `caseSummary`, `sections[]` of
`{id, title, details}` in SDD order with `details` a JSON map, and
`caseAppAiSummaryEnabled: true`. The platform-owned version stamps stay absent.
"""

from __future__ import annotations

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.case_check import read_caseplan  # noqa: E402

READ = re.compile(r"^=(?:js:\s*)?vars\.([A-Za-z_]\w*)\s*$")
EXPECTED = [
    ("Overview", {"Claim": ("var", "claimRef"), "Amount": ("var", "amount"), "Urgent": ("lit", True)}),
    ("Handling", {"Queue": ("lit", "Claims"), "Open items": ("lit", 3)}),
]


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    sys.exit(1)


def _reads(value: object, var: str) -> bool:
    m = READ.match(value) if isinstance(value, str) else None
    return bool(m and m.group(1) == var)


def _details(section: dict) -> dict:
    raw = section.get("details")
    if not isinstance(raw, str):
        fail(f"section {section.get('title')!r} details must be the JSON string the SDK writes, got {type(raw).__name__}")
    try:
        parsed = json.loads(raw)
    except ValueError:
        fail(f"section {section.get('title')!r} details is not valid JSON: {raw!r}")
    if not isinstance(parsed, dict):
        fail(f"section {section.get('title')!r} details is not a map: {parsed!r}")
    return parsed


def _variable_ids(plan: dict) -> set[str]:
    rows = (plan.get("variables") or {}).get("inputOutputs") or []
    return {str(r.get("id")) for r in rows if r.get("id")}


def check(plan: dict) -> str:
    meta = plan.get("metadata") or {}
    if meta.get("caseAppEnabled") is not True:
        fail(f"Case App is not enabled (caseAppEnabled={meta.get('caseAppEnabled')!r})")
    for stamp in ("caseAppVersion", "caseAppCreatedVersion"):
        if stamp in meta:
            fail(f"{stamp} is platform-owned and the SDD states no version, but the plan sets it to {meta[stamp]!r}")
    cfg = meta.get("caseAppConfig")
    if not isinstance(cfg, dict):
        fail("metadata.caseAppConfig is missing: the SDD's Case App subsection was not built")
    ids = _variable_ids(plan)
    for var in ("claimRef", "amount"):
        if var not in ids:
            fail(f"the plan declares no variable {var!r} (inputOutputs ids: {sorted(ids)}), but the Case App reads it")
    if not _reads(cfg.get("caseSummary"), "claimRef"):
        fail(f"caseSummary {cfg.get('caseSummary')!r} does not read claimRef")
    if cfg.get("caseAppAiSummaryEnabled") is not True:
        fail(f"AI Summary is On in the SDD, but caseAppAiSummaryEnabled={cfg.get('caseAppAiSummaryEnabled')!r}")
    sections = cfg.get("sections") or []
    titles = [s.get("title") for s in sections]
    if titles != [t for t, _ in EXPECTED]:
        fail(f"sections {titles} are not the SDD's {[t for t, _ in EXPECTED]} in order")
    for section, (title, want) in zip(sections, EXPECTED):
        got = _details(section)
        if list(got) != list(want):
            fail(f"section {title!r} labels {list(got)} are not the SDD's {list(want)} in table order")
        for label, (kind, value) in want.items():
            ok = _reads(got[label], value) if kind == "var" else (got[label] == value and type(got[label]) is type(value))
            if not ok:
                fail(f"section {title!r} detail {label!r} is {got[label]!r}; the SDD gives {value!r}" + (" as a variable read" if kind == "var" else ""))
    return f"caseAppConfig carries the SDD's summary, {len(sections)} sections and AI summary"


if __name__ == "__main__":
    print("OK: " + check(read_caseplan()))
