#!/usr/bin/env python3
"""ClaimHoldCase: an SDD with Case Metadata `Case App: Disabled` builds a plan with the Case App off.

`uip maestro case init` 1.209.0 seeds `metadata.caseAppEnabled: true`, and the
decompiled seed carries `.caseApp()`, so a build that never acts on the SDD's
row ships the Case App on. The plan must not have `caseAppEnabled: true`
(`.caseApp(false)` writes false; deleting `.caseApp()` drops the key) and must
carry no `caseAppConfig` sections, no `caseAppVersion` and no `caseRoles`. The SDD's stage and timer must be there, so
an unbuilt seed (1.207.0 seeds false) cannot pass.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.case_check import iter_tasks, read_caseplan  # noqa: E402


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    sys.exit(1)


def _stage_names(plan: dict) -> list[str]:
    names = []
    for node in plan.get("nodes") or []:
        data = node.get("data") or {}
        if "stage" in str(node.get("type", "")).lower():
            names.append(str(data.get("label") or data.get("name") or ""))
    return names


def check(plan: dict) -> str:
    if "Review" not in _stage_names(plan):
        fail(f"no 'Review' stage (stages: {_stage_names(plan)}) — build the SDD's stage, not only the seed")
    if not any(t.get("type") == "wait-for-timer" for t in iter_tasks(plan)):
        fail("no wait-for-timer task — build the SDD's Hold timer, not only the seed")
    meta = plan.get("metadata") or {}
    if meta.get("caseAppEnabled") is True:
        fail("metadata.caseAppEnabled is true, but the SDD's Case Metadata says Case App: Disabled — write .caseApp(false)")
    if ((meta.get("caseAppConfig") or {}).get("sections")):
        fail("metadata.caseAppConfig has sections, but the Case App is Disabled and the SDD states none")
    for key in ("caseAppVersion", "caseRoles"):
        if key in meta:
            fail(f"metadata.{key} is set, but a new case with its Case App off gets no version and no roles")
    return f"OK: Case App off (caseAppEnabled={meta.get('caseAppEnabled')!r}); Review stage and timer built"


if __name__ == "__main__":
    print(check(read_caseplan()))
