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


def _plan(edit=None) -> dict:
    plan = copy.deepcopy(PLAN)
    if edit:
        edit(plan["metadata"])
    return plan


def _set_details(i, details):
    def edit(meta):
        meta["caseAppConfig"]["sections"][i]["details"] = json.dumps(details)
    return edit


def test_the_compiled_plan_passes() -> None:
    assert grader.check(PLAN).startswith("caseAppConfig carries")


def test_details_as_an_object_pass() -> None:
    def edit(meta):
        for s in meta["caseAppConfig"]["sections"]:
            s["details"] = json.loads(s["details"])
    assert grader.check(_plan(edit))


@pytest.mark.parametrize(
    "edit,match",
    [
        (lambda m: m.pop("caseAppConfig"), "caseAppConfig is missing"),
        (lambda m: m.__setitem__("caseAppEnabled", False), "not enabled"),
        (lambda m: m.__setitem__("caseAppVersion", "v2"), "caseAppVersion is platform-owned"),
        (lambda m: m["caseAppConfig"].__setitem__("caseSummary", "CLM-1001"), "does not read claimRef"),
        (lambda m: m["caseAppConfig"].pop("caseAppAiSummaryEnabled"), "AI Summary is On"),
        (lambda m: m["caseAppConfig"]["sections"].reverse(), "in order"),
        (lambda m: m["caseAppConfig"]["sections"].pop(), "in order"),
        (_set_details(0, {"Claim": "=js:vars.claimRef", "Amount": "=js:vars.amount", "Urgent": "true"}), "'Urgent' is 'true'"),
        (_set_details(0, {"Claim": "CLM-1001", "Amount": "=js:vars.amount", "Urgent": True}), "as a variable read"),
        (_set_details(1, {"Queue": "Claims", "Extra": 1}), "labels"),
    ],
    ids=["no-config", "disabled", "version-stamped", "literal-summary", "ai-off", "reordered", "section-missing",
         "bool-as-string", "literal-for-variable", "extra-label"],
)
def test_a_plan_that_drops_or_changes_what_the_sdd_states_fails(edit, match, capsys) -> None:
    with pytest.raises(SystemExit):
        grader.check(_plan(edit))
    assert match in capsys.readouterr().err
