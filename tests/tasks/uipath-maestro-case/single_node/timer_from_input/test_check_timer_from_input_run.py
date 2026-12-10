"""check_timer_from_input_run.py plan check against an SDK-compiled TimerHoldCase.

testdata/plan.json is `case-compile` output (builder-sdk 6.120.17) for an input
holdFor (default PT10S) and `waitForTimer({ duration: '=js:vars.holdFor' })`;
the Case Designer saves the same timer data when a variable is picked. No tenant
is touched.

    cd tests && uv run -q --with pytest python -m pytest -q tasks/uipath-maestro-case/single_node/timer_from_input
"""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE / "testdata" / "plan.json").read_text())


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


grader = _load("check_timer_from_input_run_under_test", HERE / "check_timer_from_input_run.py")


def _timer_data(plan: dict) -> dict:
    return next(t for t in grader.iter_tasks(plan) if t.get("type") == "wait-for-timer")["data"]


def _with_value(value: str) -> dict:
    plan = copy.deepcopy(PLAN)
    _timer_data(plan)["timeDuration"] = value
    return plan


def test_the_compiled_plan_passes() -> None:
    assert grader.timer_task(PLAN)["data"]["timeDuration"] == "=js:vars.holdFor"


@pytest.mark.parametrize(
    "value",
    ["=js:vars.holdFor", "=js:(vars.holdFor)", "=vars.holdFor", "=js: ( vars.holdFor ) ", "=js:((vars.holdFor))"],
    ids=["designer-pick", "designer-editor", "bare-runs", "spaced", "nested-parens"],
)
def test_every_direct_read_of_hold_for_passes(value: str) -> None:
    assert grader.timer_task(_with_value(value))


NOT_A_READ = "does not read holdFor's variable"


@pytest.mark.parametrize(
    "value",
    ["PT10S", "=js:vars.other", "=js:vars.holdFor + 'S'", "", "=js:(vars.holdFor", "=(vars.holdFor)", "=js:(vars.holdFor))", "=js:(vars.a)+(vars.holdFor)"],
    ids=["literal", "other-variable", "expression-not-a-read", "empty", "unbalanced", "parens-without-js", "extra-close", "two-reads"],
)
def test_a_timer_that_does_not_read_hold_for_fails(value: str) -> None:
    with pytest.raises(SystemExit, match=NOT_A_READ):
        grader.timer_task(_with_value(value))


def test_a_timer_reading_the_inputs_row_id_fails() -> None:
    row_id = next(v["id"] for v in grader.get_variables(PLAN)["inputs"] if v["name"] == "holdFor")
    assert row_id != "holdFor"
    with pytest.raises(SystemExit, match=NOT_A_READ):
        grader.timer_task(_with_value(f"=js:vars.{row_id}"))


def test_a_date_timer_fails() -> None:
    plan = copy.deepcopy(PLAN)
    _timer_data(plan)["timerType"] = "timeDate"
    with pytest.raises(SystemExit, match=NOT_A_READ):
        grader.timer_task(plan)


def _trigger_outputs(plan: dict) -> list[dict]:
    return next(n for n in plan["nodes"] if "trigger" in str(n.get("type", "")).lower())["data"]["inputs"]["outputs"]


def test_a_start_value_that_never_reaches_the_variable_fails() -> None:
    plan = copy.deepcopy(PLAN)
    for out in _trigger_outputs(plan):
        if out["var"] == "holdFor":
            out["source"] = "PT10S"
    with pytest.raises(SystemExit, match="no manual starter copies the holdFor start value"):
        grader.timer_task(plan)


def test_a_second_task_fails() -> None:
    plan = copy.deepcopy(PLAN)
    for node in plan["nodes"]:
        lanes = (node.get("data") or {}).get("tasks")
        if lanes:
            lanes[0].append({**copy.deepcopy(lanes[0][0]), "id": "second", "displayName": "Second wait"})
            break
    with pytest.raises(SystemExit, match="exactly one task; found 2"):
        grader.timer_task(plan)


def test_an_only_task_that_is_not_a_timer_fails() -> None:
    plan = copy.deepcopy(PLAN)
    for t in grader.iter_tasks(plan):
        t["type"] = "process"
    with pytest.raises(SystemExit, match="not a wait-for-timer"):
        grader.timer_task(plan)


def test_a_wrong_default_fails() -> None:
    plan = copy.deepcopy(PLAN)
    for v in grader.get_variables(plan)["inputs"]:
        if v["name"] == "holdFor":
            v["default"] = "PT1H"
    with pytest.raises(SystemExit, match="defaults to 'PT1H'"):
        grader.timer_task(plan)


def test_a_missing_default_fails() -> None:
    plan = copy.deepcopy(PLAN)
    for v in grader.get_variables(plan)["inputs"]:
        if v["name"] == "holdFor":
            v.pop("default", None)
    with pytest.raises(SystemExit, match="defaults to None.*declare holdFor with default PT10S"):
        grader.timer_task(plan)


def test_no_hold_for_input_fails() -> None:
    plan = copy.deepcopy(PLAN)
    variables = grader.get_variables(plan)
    for group in ("inputOutputs", "inputs"):
        variables[group] = [v for v in variables.get(group) or [] if v["name"] != "holdFor"]
    with pytest.raises(SystemExit, match="no input named holdFor is declared"):
        grader.timer_task(plan)


def _trigger(plan: dict) -> dict:
    return next(n for n in plan["nodes"] if n.get("type") == "uipath.case.trigger")


def test_a_binding_only_on_a_scheduled_starter_fails() -> None:
    plan = copy.deepcopy(PLAN)
    manual = _trigger(plan)
    scheduled = copy.deepcopy(manual)
    scheduled["id"] = "trigger_2"
    scheduled["data"]["inputs"]["serviceType"] = "Intsvc.TimerTrigger"
    manual["data"]["inputs"]["outputs"] = []
    plan["nodes"].append(scheduled)
    for group in ("inputs", "inputOutputs"):
        for v in grader.get_variables(plan)[group]:
            v["elementId"] = "trigger_2"
    with pytest.raises(SystemExit, match="no manual starter copies the holdFor start value"):
        grader.timer_task(plan)


def test_rows_on_another_starter_do_not_count() -> None:
    plan = copy.deepcopy(PLAN)
    for v in grader.get_variables(plan)["inputOutputs"]:
        v["elementId"] = "some_other_trigger"
    with pytest.raises(SystemExit, match="no manual starter copies the holdFor start value"):
        grader.timer_task(plan)


def test_the_default_is_read_from_the_bound_slot() -> None:
    plan = copy.deepcopy(PLAN)
    inputs = grader.get_variables(plan)["inputs"]
    bound = inputs[0]
    bound["default"] = "PT1H"
    inputs.insert(0, {**copy.deepcopy(bound), "id": "unboundSlot", "default": "PT10S"})
    with pytest.raises(SystemExit, match="defaults to 'PT1H'"):
        grader.timer_task(plan)


def test_a_legacy_trigger_reads_its_binding_from_data_uipath() -> None:
    plan = copy.deepcopy(PLAN)
    trigger = _trigger(plan)
    trigger["type"] = "case-management:Trigger"
    trigger["data"]["uipath"] = trigger["data"].pop("inputs")
    assert grader.timer_task(plan)


def test_a_manual_starter_marked_none_counts() -> None:
    plan = copy.deepcopy(PLAN)
    _trigger(plan)["data"]["inputs"]["serviceType"] = "None"
    assert grader.timer_task(plan)
