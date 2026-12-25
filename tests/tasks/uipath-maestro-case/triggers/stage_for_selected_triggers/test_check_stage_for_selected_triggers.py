"""Unit tests for check_stage_for_selected_triggers.py, on plans derived from the staged fixture."""

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).parent
CHECKER = HERE / "check_stage_for_selected_triggers.py"
PLAN_PATH = Path("SupplierIntake/SupplierIntake/caseplan.case")
FIXTURE = json.loads((HERE / "fixtures" / PLAN_PATH).read_text())
TRIGGER_IDS = {n["data"]["display"]["label"]: n["id"] for n in FIXTURE["nodes"] if n["type"] == "uipath.case.trigger"}
PORTAL, NIGHTLY, QUARTERLY = (TRIGGER_IDS[n] for n in ("Portal request", "Nightly import", "Quarterly review"))
BULK_ID = "Stage_Bulk01"


def stage(plan, label):
    return next(n for n in plan["nodes"] if n["data"].get("label") == label)


def entered(*trigger_ids):
    return {"rules": [[{"rule": "case-entered", "selectedTriggerIds": list(trigger_ids)}]]}


def after(*stage_ids):
    return {"rules": [[{"rule": "selected-stage-completed", "selectedStageIds": list(stage_ids)}]]}


def built(*, screening=None, bulk=None, decision=None, required=("Decision",)):
    """The fixture edited as the request asks; each argument replaces one part."""
    plan = copy.deepcopy(FIXTURE)
    first = stage(plan, "Screening")
    new = copy.deepcopy(first)
    new["id"] = BULK_ID
    new["data"]["label"] = "Bulk Check"
    task = new["data"]["tasks"][0][0]
    task["displayName"] = "Check supplier batch"
    task["data"]["script"] = "=return { checked: true };"
    plan["nodes"].append(new)
    first["data"]["entryConditions"] = screening or [entered(PORTAL)]
    new["data"]["entryConditions"] = bulk or [entered(NIGHTLY, QUARTERLY)]
    stage(plan, "Decision")["data"]["entryConditions"] = decision or [after(first["id"]), after(BULK_ID)]
    for label in ("Screening", "Bulk Check", "Decision"):
        stage(plan, label)["data"]["isRequired"] = label in required
    return plan


def edited(change, **parts):
    """A correct plan with one more change made in place."""
    plan = built(**parts)
    change(plan)
    return plan


def run(tmp_path, plan, check):
    target = tmp_path / PLAN_PATH
    target.parent.mkdir(parents=True)
    target.write_text(json.dumps(plan))
    return subprocess.run([sys.executable, str(CHECKER), check], cwd=tmp_path, capture_output=True, text=True)


SCREENING_ID = stage(FIXTURE, "Screening")["id"]


def closing_on_decision():
    plan = built(required=("Screening", "Bulk Check", "Decision"))
    rule = {"rule": "selected-stage-completed", "selectedStageIds": [stage(plan, "Decision")["id"]]}
    plan["metadata"]["caseExitRules"] = [{"rules": [[rule]], "marksCaseComplete": True}]
    return plan


@pytest.mark.parametrize("check", ["opening", "closing", "work"])
@pytest.mark.parametrize("plan", [
    pytest.param(built(), id="one-list-per-stage"),
    pytest.param(built(bulk=[entered(NIGHTLY), entered(QUARTERLY)]), id="one-condition-per-trigger"),
    pytest.param(closing_on_decision(), id="closes-on-decision-with-every-stage-required"),
])
def test_accepts_a_correct_plan(tmp_path, plan, check):
    result = run(tmp_path, plan, check)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(("plan", "message"), [
    pytest.param(FIXTURE, "'Nightly import' opens ['Screening']", id="untouched"),
    pytest.param(built(screening=[{"rules": [[{"rule": "case-entered"}]]}]), "opens ['Bulk Check', 'Screening']", id="no-list-means-any"),
    pytest.param(built(screening=[entered()]), "'Portal request' opens no stage", id="empty-list-means-none"),
    pytest.param(built(bulk=[entered(NIGHTLY)]), "'Quarterly review' opens no stage", id="one-trigger-missed"),
])
def test_rejects_a_wrong_opening(tmp_path, plan, message):
    result = run(tmp_path, plan, "opening")
    assert result.returncode != 0
    assert message in result.stderr


@pytest.mark.parametrize(("plan", "message"), [
    pytest.param(built(required=("Screening", "Decision")), "'Nightly import' never closes the case", id="required-stage-not-on-route"),
    pytest.param(built(decision=[after(SCREENING_ID)]), "'Nightly import' never reaches Decision", id="decision-waits-for-one-route"),
    pytest.param(built(decision=[after(SCREENING_ID, BULK_ID)]), "'Portal request' never reaches Decision", id="decision-waits-for-both"),
    pytest.param(built(required=("Screening",)), "can end the case before Decision", id="closes-early"),
])
def test_rejects_a_route_that_does_not_close(tmp_path, plan, message):
    result = run(tmp_path, plan, "closing")
    assert result.returncode != 0
    assert message in result.stderr


def add_early_exit(plan):
    plan["metadata"]["caseExitRules"].append({**after(BULK_ID), "marksCaseComplete": False})


@pytest.mark.parametrize(("plan", "message"), [
    pytest.param(built(bulk=[entered(NIGHTLY, QUARTERLY), after(SCREENING_ID)]), "'Portal request' goes through", id="portal-also-gets-bulk-check"),
    pytest.param(built(screening=[entered(PORTAL), after(BULK_ID)]), "'Nightly import' goes through", id="import-also-gets-screening"),
    pytest.param(edited(add_early_exit), "'Nightly import' can end the case before Decision", id="ends-early-without-completing"),
])
def test_rejects_a_route_with_the_wrong_stages(tmp_path, plan, message):
    result = run(tmp_path, plan, "closing")
    assert result.returncode != 0
    assert message in result.stderr


def set_expression(conditions):
    conditions[0]["rules"][0][0]["conditionExpression"] = "=js:false"


def exited(*stage_ids):
    return {"rules": [[{"rule": "selected-stage-exited", "selectedStageIds": list(stage_ids)}]]}


@pytest.mark.parametrize("check", ["opening", "closing"])
@pytest.mark.parametrize(("plan", "where"), [
    pytest.param(built(screening=[entered(PORTAL), {"rules": [[{"rule": "case-entered", "conditionExpression": "=js:true"}]]}]), "Screening entry", id="expression-on-entry"),
    pytest.param(built(decision=[exited(SCREENING_ID), exited(BULK_ID)]), "Decision entry", id="exited-never-fires-on-completion"),
    pytest.param(edited(lambda p: set_expression(stage(p, "Bulk Check")["data"]["exitConditions"])), "Bulk Check exit", id="expression-on-stage-exit"),
    pytest.param(edited(lambda p: set_expression(p["metadata"]["caseExitRules"])), "case exit", id="expression-on-case-exit"),
    pytest.param(edited(lambda p: p["metadata"]["caseExitRules"][0]["rules"][0].append({"rule": "wait-for-connector"})), "case exit", id="event-wait-on-case-exit"),
])
def test_rejects_a_rule_it_cannot_grade(tmp_path, plan, where, check):
    result = run(tmp_path, plan, check)
    assert result.returncode != 0
    assert f"cannot grade the {where} rule" in result.stderr


def set_task(plan, **changes):
    task = stage(plan, "Bulk Check")["data"]["tasks"][0][0]
    task["displayName"] = changes.get("name", task["displayName"])
    task["data"]["script"] = changes.get("script", task["data"]["script"])


@pytest.mark.parametrize(("plan", "message"), [
    pytest.param(FIXTURE, "no stage named 'Bulk Check'", id="no-stage"),
    pytest.param(edited(lambda p: set_task(p, name="Placeholder")), "expected one script task", id="wrong-task"),
    pytest.param(edited(lambda p: set_task(p, script="=return {};")), "does not return", id="wrong-result"),
])
def test_rejects_missing_work(tmp_path, plan, message):
    result = run(tmp_path, plan, "work")
    assert result.returncode != 0
    assert message in result.stderr


def test_rejects_a_dropped_trigger(tmp_path):
    plan = built()
    plan["nodes"] = [n for n in plan["nodes"] if n["id"] != QUARTERLY]
    result = run(tmp_path, plan, "opening")
    assert result.returncode != 0
    assert "triggers are" in result.stderr
