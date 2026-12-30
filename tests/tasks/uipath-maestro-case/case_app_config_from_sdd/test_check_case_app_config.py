"""check_case_app_config.py against testdata/plan.json, SDK case-compile output
(builder-sdk 6.130.1) of `.caseApp({...})` built from fixtures/sdd.md. The same
shape, uploaded to Studio Web on alpha and saved, came back with an identical
`caseAppConfig` (MST-16030). No tenant is touched.

    cd tests && uv run -q --with pytest python -m pytest -q tasks/uipath-maestro-case/case_app_config_from_sdd
"""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE / "testdata" / "plan.json").read_text())
spec = importlib.util.spec_from_file_location("check_case_app_config_under_test", HERE / "check_case_app_config.py")
grader = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(grader)


def _plan(edit=None, modern=True) -> dict:
    plan = copy.deepcopy(PLAN)
    if modern:
        plan["metadata"]["caseAppVersion"] = "v2"
        plan["metadata"]["caseRoles"] = [
            {"id": f"role-{n}", "name": n, "scope": "case", "actions": sorted(actions)}
            for n, actions in grader.DEFAULT_ROLES.items()
        ]
    if edit:
        edit(plan["metadata"])
    return plan


def _set_details(i, details):
    def edit(meta):
        meta["caseAppConfig"]["sections"][i]["details"] = json.dumps(details)
    return edit


def test_the_compiled_plan_passes() -> None:
    assert grader.check(_plan()).startswith("caseAppConfig carries")


@pytest.mark.parametrize(
    "edit,match",
    [
        (lambda m: m.pop("caseAppConfig"), "caseAppConfig is missing"),
        (lambda m: m.__setitem__("caseAppEnabled", False), "not enabled"),
        (lambda m: m.pop("caseAppVersion"), "gets the modern Case App"),
        (lambda m: m.pop("caseRoles"), "no role is stated"),
        (lambda m: m["caseRoles"].pop(), "no role is stated"),
        (lambda m: m["caseRoles"][0].__setitem__("actions", []), "default role Auditor grants"),
        (lambda m: m["caseRoles"][2].__setitem__("actions", ["CaseManagement.Cases.Close", "CaseManagement.Cases.Manage"]), "default role Owner grants"),
        (lambda m: m["caseRoles"][0].update(scope="stages", stageIds=["Stage_1"]), "covers the whole case"),
        (lambda m: m["caseAppConfig"].__setitem__("caseSummary", "CLM-1001"), "does not read claimRef"),
        (lambda m: m["caseAppConfig"].pop("caseAppAiSummaryEnabled"), "AI summary is stated On"),
        (lambda m: m["caseAppConfig"]["sections"].reverse(), "in order"),
        (lambda m: m["caseAppConfig"]["sections"].pop(), "in order"),
        (_set_details(0, {"Claim": "=js:vars.claimRef", "Amount": "=js:vars.amount", "Urgent": "true"}), "'Urgent' is 'true'"),
        (_set_details(0, {"Claim": "CLM-1001", "Amount": "=js:vars.amount", "Urgent": True}), "as a variable read"),
        (_set_details(1, {"Queue": "Claims", "Open items": 3, "Extra": 1}), "labels"),
        (lambda m: m.__setitem__("caseAppCreatedVersion", "v1"), "caseAppCreatedVersion is platform-owned"),
        (_set_details(0, {"Claim": "=js:vars.amount", "Amount": "=js:vars.amount", "Urgent": True}), "as a variable read"),
        (_set_details(0, {"Claim": "=js:vars.claimRef", "Amount": "=js:vars.amount", "Urgent": 1}), "'Urgent' is 1"),
        (_set_details(1, {"Queue": "Claims", "Open items": "3"}), "'Open items' is '3'"),
        (lambda m: m["caseAppConfig"].__setitem__("caseAppAiSummaryEnabled", "true"), "AI summary is stated On"),
        (lambda m: m["caseAppConfig"]["sections"][0].__setitem__("details", "[1, 2]"), "is not a map"),
        (lambda m: m["caseAppConfig"]["sections"][0].__setitem__("details", {"Claim": "=js:vars.claimRef"}), "must be the JSON string"),
        (_set_details(1, {"Queue": "Claims"}), "labels"),
        (_set_details(0, {"Claim": "=js:claimRef", "Amount": "=js:vars.amount", "Urgent": True}), "as a variable read"),
        (lambda m: m["caseAppConfig"].__setitem__("sections", []), "in order"),
        (_set_details(1, {"Open items": 3, "Queue": "Claims"}), "in stated order"),
    ],
    ids=["no-config", "disabled", "no-version", "no-roles", "role-missing", "role-empty", "role-wrong-permissions", "role-stage-scoped", "literal-summary", "ai-off", "reordered", "section-missing",
         "bool-as-string", "literal-for-variable", "extra-label", "created-version-stamped", "wrong-variable",
         "bool-as-int", "number-as-string", "ai-as-string", "details-as-list", "details-as-object", "label-dropped", "read-without-vars", "no-sections", "details-reordered"],
)
def test_a_plan_that_drops_or_changes_what_the_sdd_states_fails(edit, match, capsys) -> None:
    with pytest.raises(SystemExit):
        grader.check(_plan(edit))
    assert match in capsys.readouterr().err


def test_a_read_of_an_undeclared_variable_fails(capsys) -> None:
    plan = _plan()
    for row in plan["variables"]["inputOutputs"]:
        if row["id"] == "claimRef":
            row["id"] = "claimRef2"
    with pytest.raises(SystemExit):
        grader.check(plan)
    assert "declares no variable 'claimRef'" in capsys.readouterr().err


def test_a_bare_vars_read_passes() -> None:
    """`=vars.x` runs like `=js:vars.x` (MST-18607 probe runs); the grader judges the read, not its prefix."""
    assert grader.check(_plan(_set_details(0, {"Claim": "=vars.claimRef", "Amount": "=js:vars.amount", "Urgent": True})))


def test_a_plan_without_the_review_stage_fails(capsys) -> None:
    plan = _plan()
    for node in plan["nodes"]:
        if "stage" in str(node.get("type", "")).lower():
            node["data"]["label"] = "Stage 1"
    with pytest.raises(SystemExit):
        grader.check(plan)
    assert "no 'Review' stage" in capsys.readouterr().err


def test_keep_hold_passes_when_the_hold_timer_survives() -> None:
    assert grader.check(_plan(modern=False), keep_hold=True)


def test_an_edit_that_adds_the_modern_app_fails(capsys) -> None:
    with pytest.raises(SystemExit):
        grader.check(_plan(), keep_hold=True)
    assert "the edit states no version or roles" in capsys.readouterr().err


def test_keep_hold_fails_when_the_hold_timer_is_dropped(capsys) -> None:
    plan = _plan(modern=False)
    for node in plan["nodes"]:
        tasks = (node.get("data") or {}).get("tasks")
        if tasks:
            node["data"]["tasks"] = [[t for t in lane if t.get("displayName") != "Hold"] for lane in tasks]
    with pytest.raises(SystemExit):
        grader.check(plan, keep_hold=True)
    assert "Hold wait-for-timer task is gone" in capsys.readouterr().err
