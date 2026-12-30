#!/usr/bin/env python3
"""ClaimSummaryCase: the modern Case App and the two roles the request states reach the plan.

`metadata.caseAppVersion` is "v2" and `metadata.caseRoles` holds Claims Handler
(whole case: View, Edit, Close) and Fraud Reviewer (View, only in the Review
stage). ViewSummary beside View is accepted: the summary is part of seeing a case.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.case_check import find_stages, iter_tasks, read_caseplan  # noqa: E402

CASES = "CaseManagement.Cases."
HANDLER = {CASES + "View", CASES + "Edit", CASES + "Close"}
OPTIONAL = {CASES + "ViewSummary"}


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    sys.exit(1)


def check(plan: dict) -> str:
    review = [s["id"] for s in find_stages(plan) if (s.get("data") or {}).get("label") == "Review"]
    if len(review) != 1:
        fail("the plan does not have exactly one 'Review' stage: the case was rebuilt, not edited")
    if not any(t.get("type") == "wait-for-timer" and t.get("displayName") == "Hold" for t in iter_tasks(plan)):
        fail("the Review stage's Hold wait-for-timer task is gone: the case was rebuilt, not edited")
    meta = plan.get("metadata") or {}
    if meta.get("caseAppEnabled") is not True:
        fail(f"Case App is not enabled (caseAppEnabled={meta.get('caseAppEnabled')!r})")
    if meta.get("caseAppVersion") != "v2":
        fail(f"caseAppVersion is {meta.get('caseAppVersion')!r}, not 'v2'")
    if "caseAppCreatedVersion" in meta:
        fail("caseAppCreatedVersion is platform-owned, but the plan sets it")
    roles = {r.get("name"): r for r in meta.get("caseRoles") or []}
    if sorted(map(str, roles)) != ["Claims Handler", "Fraud Reviewer"] or len(meta["caseRoles"]) != 2:
        fail(f"roles {[r.get('name') for r in meta.get('caseRoles') or []]} are not the two stated")
    handler, reviewer = roles["Claims Handler"], roles["Fraud Reviewer"]
    if handler.get("scope") != "case":
        fail(f"Claims Handler works the whole case, but its scope is {handler.get('scope')!r}")
    if set(handler.get("actions") or []) - OPTIONAL != HANDLER:
        fail(f"Claims Handler grants {handler.get('actions')}, not view, edit and close")
    if reviewer.get("scope") != "stages" or reviewer.get("stageIds") != review:
        fail(f"Fraud Reviewer is not limited to the Review stage: scope {reviewer.get('scope')!r}, stageIds {reviewer.get('stageIds')!r}")
    if reviewer.get("actions") != [CASES + "View"]:
        fail(f"Fraud Reviewer grants {reviewer.get('actions')}, not only view")
    return "modern Case App with the two stated roles"


if __name__ == "__main__":
    print("OK: " + check(read_caseplan()))
