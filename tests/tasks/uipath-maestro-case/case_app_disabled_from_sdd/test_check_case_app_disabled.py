"""check_case_app_disabled.py against testdata/plan.json: case-compile output
(builder-sdk 6.130.1) of fixtures/sdd.md's case with `.caseApp(false)`.

    cd tests && uv run -q --with pytest python -m pytest -q tasks/uipath-maestro-case/case_app_disabled_from_sdd
"""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE / "testdata" / "plan.json").read_text())

spec = importlib.util.spec_from_file_location("check_case_app_disabled_under_test", HERE / "check_case_app_disabled.py")
grader = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(grader)


def _plan(edit) -> dict:
    plan = copy.deepcopy(PLAN)
    edit(plan)
    return plan


def test_the_compiled_plan_passes() -> None:
    assert PLAN["metadata"]["caseAppEnabled"] is False
    assert grader.check(PLAN).startswith("OK")


def test_a_plan_without_the_key_passes() -> None:
    assert grader.check(_plan(lambda p: p["metadata"].pop("caseAppEnabled")))


def _drop_stages(plan: dict) -> None:
    plan["nodes"] = [n for n in plan["nodes"] if "stage" not in str(n.get("type", "")).lower()]


def _no_timer(plan: dict) -> None:
    for t in grader.iter_tasks(plan):
        t["type"] = "process"


@pytest.mark.parametrize(
    "edit,match",
    [
        (lambda p: p["metadata"].__setitem__("caseAppEnabled", True), "Case App: Disabled"),
        (lambda p: p["metadata"].__setitem__("caseAppConfig", {"caseSummary": "", "sections": [{"id": "s", "title": "T", "details": "{}"}]}), "has sections"),
        (lambda p: p["metadata"].__setitem__("caseAppVersion", "v2"), "metadata.caseAppVersion is set"),
        (lambda p: p["metadata"].__setitem__("caseRoles", [{"name": "Owner"}]), "metadata.caseRoles is set"),
        (_drop_stages, "no 'Review' stage"),
        (_no_timer, "no wait-for-timer task"),
    ],
    ids=["enabled", "sections", "version", "roles", "seed-only", "no-timer"],
)
def test_a_plan_that_ignores_the_sdd_fails(edit, match, capsys) -> None:
    with pytest.raises(SystemExit):
        grader.check(_plan(edit))
    assert match in capsys.readouterr().err
