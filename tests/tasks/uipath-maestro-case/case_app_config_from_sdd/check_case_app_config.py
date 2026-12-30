#!/usr/bin/env python3
"""ClaimSummaryCase: the Case App configuration the task states reaches the plan.

The task states it in an SDD's Section 3 `### Case App` table
(case_app_config_from_sdd) or in a plain request against an existing case
(case_app_config_from_request): a summary, two detail sections and AI summary
on. The plan must carry them in `metadata.caseAppConfig` (the shape the Case
Designer opens and keeps, MST-16030): `caseSummary`, `sections[]` of
`{id, title, details}` in stated order with `details` a JSON map, and
`caseAppAiSummaryEnabled: true`. The case built from the SDD is new, so it gets
the modern Case App (`caseAppVersion: "v2"`) with the four default roles: its
Personas table states none. The edited case (--keep-hold) keeps its version,
which is none. `caseAppCreatedVersion` is platform-owned and stays absent.
"""

from __future__ import annotations

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.case_check import iter_tasks, read_caseplan  # noqa: E402

READ = re.compile(r"^=(?:js:\s*)?vars\.([A-Za-z_]\w*)\s*$")
EXPECTED = [
    ("Overview", {"Claim": ("var", "claimRef"), "Amount": ("var", "amount"), "Urgent": ("lit", True)}),
    ("Handling", {"Queue": ("lit", "Claims"), "Open items": ("lit", 3)}),
]


CASES = "CaseManagement.Cases."
READ_ONLY = {CASES + "View", CASES + "ViewSummary", "Orchestrator.Logs.View"}
WORKER = READ_ONLY | {CASES + a for a in ("Edit", "Close", "RunAdhocTasks")}
OWNER = WORKER | {CASES + a for a in ("Create", "Reopen", "ManageSLA", "SelectStage")}
DEFAULT_ROLES = {"Auditor": READ_ONLY, "Observer": READ_ONLY, "Owner": OWNER, "Worker": WORKER}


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


def _stage_names(plan: dict) -> list[str]:
    return [
        str((n.get("data") or {}).get("label") or (n.get("data") or {}).get("name") or "")
        for n in plan.get("nodes") or []
        if "stage" in str(n.get("type", "")).lower()
    ]


def _check_version(meta: dict, new_case: bool) -> None:
    version = meta.get("caseAppVersion")
    roles = meta.get("caseRoles") or []
    if not new_case:
        if version is not None or roles:
            fail(f"the edit states no version or roles, but the plan has caseAppVersion={version!r} and {len(roles)} roles")
        return
    if version != "v2":
        fail(f"a new case gets the modern Case App (v2), but caseAppVersion is {version!r}")
    names = sorted(str(r.get("name")) for r in roles)
    if names != sorted(DEFAULT_ROLES):
        fail(f"no role is stated, so the roles are {sorted(DEFAULT_ROLES)}; the plan has {names}")
    for role in roles:
        want = DEFAULT_ROLES[role["name"]]
        if set(role.get("actions") or []) != want:
            fail(f"default role {role['name']} grants {role.get('actions')}, not {sorted(want)}")
        if role.get("scope") != "case":
            fail(f"default role {role['name']} covers the whole case, but its scope is {role.get('scope')!r}")


def check(plan: dict, keep_hold: bool = False) -> str:
    if keep_hold and not any(t.get("type") == "wait-for-timer" and t.get("displayName") == "Hold" for t in iter_tasks(plan)):
        fail("the Review stage's Hold wait-for-timer task is gone: the case was rebuilt, not edited")
    if "Review" not in _stage_names(plan):
        fail(f"no 'Review' stage (stages: {_stage_names(plan)}): the case was rebuilt or its stage dropped, not configured")
    meta = plan.get("metadata") or {}
    if meta.get("caseAppEnabled") is not True:
        fail(f"Case App is not enabled (caseAppEnabled={meta.get('caseAppEnabled')!r})")
    if "caseAppCreatedVersion" in meta:
        fail(f"caseAppCreatedVersion is platform-owned, but the plan sets it to {meta['caseAppCreatedVersion']!r}")
    _check_version(meta, new_case=not keep_hold)
    cfg = meta.get("caseAppConfig")
    if not isinstance(cfg, dict):
        fail("metadata.caseAppConfig is missing: the stated Case App configuration was not built")
    ids = _variable_ids(plan)
    for var in ("claimRef", "amount"):
        if var not in ids:
            fail(f"the plan declares no variable {var!r} (inputOutputs ids: {sorted(ids)}), but the Case App reads it")
    if not _reads(cfg.get("caseSummary"), "claimRef"):
        fail(f"caseSummary {cfg.get('caseSummary')!r} does not read claimRef")
    if cfg.get("caseAppAiSummaryEnabled") is not True:
        fail(f"AI summary is stated On, but caseAppAiSummaryEnabled={cfg.get('caseAppAiSummaryEnabled')!r}")
    sections = cfg.get("sections") or []
    titles = [s.get("title") for s in sections]
    if titles != [t for t, _ in EXPECTED]:
        fail(f"sections {titles} are not the stated {[t for t, _ in EXPECTED]} in order")
    for section, (title, want) in zip(sections, EXPECTED):
        got = _details(section)
        if list(got) != list(want):
            fail(f"section {title!r} labels {list(got)} are not the stated {list(want)} in stated order")
        for label, (kind, value) in want.items():
            ok = _reads(got[label], value) if kind == "var" else (got[label] == value and type(got[label]) is type(value))
            if not ok:
                fail(f"section {title!r} detail {label!r} is {got[label]!r}; the task states {value!r}" + (" as a variable read" if kind == "var" else ""))
    return f"caseAppConfig carries the stated summary, {len(sections)} sections and AI summary"


if __name__ == "__main__":
    print("OK: " + check(read_caseplan(), keep_hold="--keep-hold" in sys.argv[1:]))
