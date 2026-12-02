"""check_business_rule_deployed_run.py on a builder-compiled BPMN and run variables shaped like a deployed instance's.

The BPMN is the C1 reference (`_shared/testdata/business_rule_task`) bound to ClaimRules instead of
ClaimRouting. The variables follow `instances variables-all` for a deployed run recorded on a
tenant: the rule task's Outputs keyed by decision, the process variable `team` in Globals.
No tenant is touched.
"""

from __future__ import annotations

import copy
import importlib.util
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
BPMN = (HERE.parent.parent / "_shared" / "testdata" / "business_rule_task" / "ClaimIntake" / "ClaimIntake.bpmn").read_text()
FOLDER = "Shared/uipath-maestro-bpmn-e2e/rule-deploy-run-ab12cd34"
BPMN = BPMN.replace("ClaimRouting", "ClaimRules").replace("Shared", FOLDER)


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


grader = _load("check_business_rule_deployed_run_under_test", HERE / "check_business_rule_deployed_run.py")
VARIABLES = {"Variables": [{
    "ParentElementId": None,
    "Globals": {"team": "Fast track", "route_businessRuleResponse": {"severity": {"severity": "Medium"}, "team": {"team": "Fast track"}}},
    "GlobalDefinitions": {},
    "Elements": [{"ElementId": "route", "Outputs": {"severity": {"severity": "Medium"}, "team": {"team": "Fast track"}}}],
}]}


def check(bpmn: str = BPMN, variables: dict = VARIABLES, team: str = "Fast track") -> str:
    return grader.assert_team(ET.fromstring(bpmn.encode("utf-8")), variables, team, FOLDER)


def test_a_same_named_rule_in_another_folder_fails() -> None:
    with pytest.raises(grader.CheckFailure, match="not the seeded folder"):
        check(BPMN.replace(f'default="{FOLDER}"', 'default="OtherFolder"'))


def test_a_binding_keyed_to_another_folder_fails() -> None:
    with pytest.raises(grader.CheckFailure, match="keyed 'OtherFolder.ClaimRules'"):
        check(BPMN.replace(f'resourceKey="{FOLDER}.ClaimRules"', 'resourceKey="OtherFolder.ClaimRules"'))


def test_solution_folder_literal_passes() -> None:
    bpmn = BPMN.replace('value="=bindings.route_folderPath"', 'value="solution_folder"')
    assert check(bpmn) == "route"


def test_the_rule_answering_the_team_passes() -> None:
    assert check() == "route"


def test_a_team_the_rule_did_not_answer_fails() -> None:
    variables = copy.deepcopy(VARIABLES)
    variables["Variables"][0]["Elements"][0]["Outputs"] = {"team": {"team": "Standard"}}
    with pytest.raises(grader.CheckFailure, match="did not answer 'Fast track'"):
        check(variables=variables)


def test_a_matching_leaf_outside_the_team_decision_fails() -> None:
    variables = copy.deepcopy(VARIABLES)
    variables["Variables"][0]["Elements"][0]["Outputs"] = {"team": {"team": "Standard"}, "note": "Fast track"}
    with pytest.raises(grader.CheckFailure, match="did not answer 'Fast track'"):
        check(variables=variables)


def test_an_unused_claimrules_binding_does_not_count() -> None:
    # The task's own binding names another rule; a spare ClaimRules binding sits beside it.
    bpmn = BPMN.replace('default="ClaimRules" resource="BusinessRule"', 'default="OtherRules" resource="BusinessRule"')
    spare = ('<uipath:binding id="spare_name" name="Business rule" type="string" default="ClaimRules" '
             'resource="BusinessRule" resourceKey="Shared.ClaimRules" propertyAttribute="name" />')
    bpmn = bpmn.replace("</uipath:bindings>", spare + "</uipath:bindings>")
    with pytest.raises(grader.CheckFailure, match="own binding names 'OtherRules'"):
        check(bpmn)


def test_every_evaluation_runs_all_three_teams() -> None:
    assert sorted(team for _, _, team in grader.CLAIMS) == ["Fast track", "Specialist", "Standard"]
    for amounts, tiers, _ in grader.CLAIMS:
        claim = grader.draw(amounts, tiers)
        assert amounts[0] <= claim["claimAmount"] <= amounts[1] and claim["policyTier"] in tiers


def test_a_wrong_process_output_fails() -> None:
    with pytest.raises(grader.CheckFailure, match="output `team` should be 'Specialist'"):
        check(team="Specialist")


@pytest.mark.parametrize("old, new, message", [
    ('version="v3"', 'version="v2"', "not v3"),
    ('default="ClaimRules"', 'default="OtherRules"', "not ClaimRules"),
    ("bpmn:businessRuleTask", "bpmn:serviceTask", "expected one"),
])
def test_a_process_not_bound_to_the_rule_fails(old: str, new: str, message: str) -> None:
    with pytest.raises(grader.CheckFailure, match=message):
        check(BPMN.replace(old, new))


def test_no_seed_fails(tmp_path: Path) -> None:
    result = subprocess.run([sys.executable, str(HERE / "check_business_rule_deployed_run.py")], cwd=tmp_path,
                            capture_output=True, text=True, check=False)
    assert result.returncode != 0 and "seed.json is missing" in result.stdout + result.stderr
