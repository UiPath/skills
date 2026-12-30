"""check_case_app_modern_roles.py against the task's own fixture plan with the roles added.

    cd tests && uv run -q --with pytest python -m pytest -q tasks/uipath-maestro-case/case_app_modern_roles_from_request
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
FIXTURE = HERE.parent / "case_app_config_from_request" / "fixtures" / "ClaimSummaryCase" / "ClaimSummaryCase" / "caseplan.case"
spec = importlib.util.spec_from_file_location("check_case_app_modern_roles_under_test", HERE / "check_case_app_modern_roles.py")
grader = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(grader)


def _plan() -> dict:
    plan = json.loads(FIXTURE.read_text())
    review = next(n["id"] for n in plan["nodes"] if n["type"] == "case-management:Stage")
    plan["metadata"]["caseAppVersion"] = "v2"
    plan["metadata"]["caseRoles"] = [
        {"id": "role-1", "name": "Claims Handler", "scope": "case",
         "actions": [grader.CASES + a for a in ("View", "Edit", "Close")]},
        {"id": "role-2", "name": "Fraud Reviewer", "scope": "stages", "stageIds": [review],
         "actions": [grader.CASES + "View"]},
    ]
    return plan


def test_the_stated_roles_pass() -> None:
    assert grader.check(_plan())


def test_seeing_the_summary_counts_as_seeing_the_case() -> None:
    plan = _plan()
    plan["metadata"]["caseRoles"][0]["actions"].append(grader.CASES + "ViewSummary")
    assert grader.check(plan)


@pytest.mark.parametrize(
    "edit,match",
    [
        (lambda m: m.pop("caseAppVersion"), "not 'v2'"),
        (lambda m: m.update(caseAppCreatedVersion="v2"), "platform-owned"),
        (lambda m: m.update(caseAppEnabled=False), "not enabled"),
        (lambda m: m.pop("caseRoles"), "not the two stated"),
        (lambda m: m["caseRoles"].append({**m["caseRoles"][0], "name": "Case Owner"}), "not the two stated"),
        (lambda m: m["caseRoles"][0].update(scope="stages"), "whole case"),
        (lambda m: m["caseRoles"][0]["actions"].pop(), "not view, edit and close"),
        (lambda m: m["caseRoles"][1].update(scope="case"), "not limited to the Review stage"),
        (lambda m: m["caseRoles"][1].update(stageIds=["Stage_other"]), "not limited to the Review stage"),
        (lambda m: m["caseRoles"][1]["actions"].append(grader.CASES + "ManageSLA"), "not only view"),
    ],
    ids=["no-version", "created-version", "app-off", "no-roles", "extra-role", "handler-scoped", "handler-missing-close",
         "reviewer-unscoped", "reviewer-wrong-stage", "reviewer-extra"],
)
def test_a_plan_that_differs_from_the_request_fails(edit, match, capsys) -> None:
    plan = _plan()
    edit(plan["metadata"])
    with pytest.raises(SystemExit):
        grader.check(plan)
    assert match in capsys.readouterr().err
