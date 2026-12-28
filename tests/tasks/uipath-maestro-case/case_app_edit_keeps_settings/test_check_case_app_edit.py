"""Unit tests for check_case_app_edit.py: what a partial Case App edit may and may not drop."""

import copy
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from check_case_app_edit import check  # noqa: E402

FIXTURE = HERE / "fixtures/ClaimSummaryCase/ClaimSummaryCase/caseplan.case"


def seed() -> dict:
    return json.loads(FIXTURE.read_text())


def edited() -> dict:
    """The correct result: the seed with Contacts appended."""
    plan = seed()
    plan["metadata"]["caseAppConfig"]["sections"].append(
        {"id": "section-new", "title": "Contacts", "details": json.dumps({"Owner": "Claims desk"})}
    )
    return plan


def test_correct_edit_passes():
    assert "kept" in check(edited())


def test_untouched_seed_fails():
    with pytest.raises(SystemExit):
        check(seed())


def test_rebuilt_call_with_only_the_stated_section_fails():
    """The MST-16030 review case: the agent rebuilds .caseApp from the request alone."""
    plan = edited()
    cfg = plan["metadata"]["caseAppConfig"]
    cfg["caseSummary"] = ""
    cfg.pop("caseAppAiSummaryEnabled")
    cfg["sections"] = [cfg["sections"][-1]]
    with pytest.raises(SystemExit):
        check(plan)


@pytest.mark.parametrize("mutate", [
    lambda c: c.__setitem__("caseSummary", ""),
    lambda c: c.pop("caseAppAiSummaryEnabled"),
    lambda c: c["sections"].pop(0),
    lambda c: c["sections"].insert(0, c["sections"].pop()),
    lambda c: c["sections"][1].__setitem__("details", json.dumps({"Queue": "Claims"})),
    lambda c: c["sections"][2].__setitem__("details", json.dumps({"Owner": "claims desk"})),
])
def test_each_dropped_or_changed_setting_fails(mutate):
    plan = edited()
    mutate(plan["metadata"]["caseAppConfig"])
    with pytest.raises(SystemExit):
        check(plan)


def test_dropped_hold_timer_fails():
    plan = edited()
    for node in plan["nodes"]:
        tasks = (node.get("data") or {}).get("tasks")
        if tasks:
            node["data"]["tasks"] = [[t for t in lane if t.get("displayName") != "Hold"] for lane in tasks]
    with pytest.raises(SystemExit):
        check(plan)


def test_disabled_case_app_fails():
    plan = copy.deepcopy(edited())
    plan["metadata"]["caseAppEnabled"] = False
    with pytest.raises(SystemExit):
        check(plan)
