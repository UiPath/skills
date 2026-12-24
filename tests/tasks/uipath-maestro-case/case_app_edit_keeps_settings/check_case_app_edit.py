#!/usr/bin/env python3
"""ClaimSummaryCase: a partial Case App edit keeps the settings it does not restate.

The fixture's Case App is already configured: summary reading claimRef,
sections Overview and Handling, AI summary on. The request asks only to add a
third section, "Contacts" with Owner ("Claims desk"). The plan must keep the
summary, the AI summary and both existing sections as they were, and append
Contacts after them. The Review stage's Hold timer must survive too, because
the request says to change nothing else.
"""

from __future__ import annotations

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.case_check import iter_tasks, read_caseplan  # noqa: E402

READ = re.compile(r"^=(?:js:\s*)?vars\.([A-Za-z_]\w*)\s*$")
KEPT = [
    ("Overview", {"Claim": ("var", "claimRef"), "Amount": ("var", "amount"), "Urgent": ("lit", True)}),
    ("Handling", {"Queue": ("lit", "Claims"), "Open items": ("lit", 3)}),
]
ADDED = ("Contacts", {"Owner": ("lit", "Claims desk")})


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    sys.exit(1)


def _reads(value: object, var: str) -> bool:
    m = READ.match(value) if isinstance(value, str) else None
    return bool(m and m.group(1) == var)


def _details(section: dict) -> dict:
    raw = section.get("details")
    try:
        parsed = json.loads(raw) if isinstance(raw, str) else None
    except ValueError:
        parsed = None
    if not isinstance(parsed, dict):
        fail(f"section {section.get('title')!r} details is not the JSON map the SDK writes: {raw!r}")
    return parsed


def _check_section(section: dict, title: str, want: dict) -> None:
    got = _details(section)
    if list(got) != list(want):
        fail(f"section {title!r} labels {list(got)} are not {list(want)} in order")
    for label, (kind, value) in want.items():
        ok = _reads(got[label], value) if kind == "var" else (got[label] == value and type(got[label]) is type(value))
        if not ok:
            fail(f"section {title!r} detail {label!r} is {got[label]!r}; expected {value!r}")


def check(plan: dict) -> str:
    if not any(t.get("type") == "wait-for-timer" and t.get("displayName") == "Hold" for t in iter_tasks(plan)):
        fail("the Review stage's Hold wait-for-timer task is gone: the case was rebuilt, not edited")
    meta = plan.get("metadata") or {}
    if meta.get("caseAppEnabled") is not True:
        fail(f"Case App is not enabled (caseAppEnabled={meta.get('caseAppEnabled')!r})")
    cfg = meta.get("caseAppConfig")
    if not isinstance(cfg, dict):
        fail("metadata.caseAppConfig is missing: the existing configuration was dropped")
    if not _reads(cfg.get("caseSummary"), "claimRef"):
        fail(f"caseSummary {cfg.get('caseSummary')!r} no longer reads claimRef: the edit dropped the summary it did not restate")
    if cfg.get("caseAppAiSummaryEnabled") is not True:
        fail(f"caseAppAiSummaryEnabled={cfg.get('caseAppAiSummaryEnabled')!r}: the edit dropped the AI summary it did not restate")
    sections = cfg.get("sections") or []
    titles = [s.get("title") for s in sections]
    expected = [t for t, _ in KEPT] + [ADDED[0]]
    if titles != expected:
        fail(f"sections {titles} are not {expected}: existing sections must stay, in order, with Contacts after them")
    for section, (title, want) in zip(sections, KEPT + [ADDED]):
        _check_section(section, title, want)
    return "the existing summary, AI summary and sections are kept, and Contacts is appended"


if __name__ == "__main__":
    print("OK: " + check(read_caseplan()))
