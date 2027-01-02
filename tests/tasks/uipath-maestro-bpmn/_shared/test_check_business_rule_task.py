"""check_business_rule_task.py passes a builder-compiled ClaimIntake and fails each way the team read can go wrong.

`testdata/business_rule_task/ClaimIntake` is what `uip maestro bpmn compile`, `format` and
`refresh` wrote for `.businessRule('route', { process: 'ClaimRouting', folder: 'Shared', ... ,
outputs: { team: '=result.team.team' } })` followed by a `.choose` on `vars.team`.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).parent
CHECKER = HERE / "check_business_rule_task.py"
PROJECT = HERE / "testdata" / "business_rule_task" / "ClaimIntake"
TEAM_ROW = 'source="=result.team.team" var="team"'


def run(tmp_path: Path, edits: list[tuple[str, str]] = ()) -> subprocess.CompletedProcess[str]:
    shutil.copytree(PROJECT, tmp_path / "ClaimIntake")
    bpmn = tmp_path / "ClaimIntake" / "ClaimIntake.bpmn"
    text = bpmn.read_text(encoding="utf-8")
    for old, new in edits:
        assert old in text, old
        text = text.replace(old, new)
    bpmn.write_text(text, encoding="utf-8")
    completed = subprocess.run([sys.executable, str(CHECKER)], cwd=tmp_path, capture_output=True, text=True, check=False)
    completed.stdout += completed.stderr
    return completed


def test_builder_output_passes(tmp_path: Path) -> None:
    result = run(tmp_path)
    assert result.returncode == 0, result.stdout


def test_whole_result_read_by_the_gateway_passes(tmp_path: Path) -> None:
    result = run(tmp_path, [(TEAM_ROW, 'source="=result.severity.severity" var="team"'),
                            ('=js:vars.team == "Specialist"', '=js:vars.route_businessRuleResponse.team.team == "Specialist"')])
    assert result.returncode == 0, result.stdout


def test_team_decision_read_by_its_column_passes(tmp_path: Path) -> None:
    result = run(tmp_path, [(TEAM_ROW, 'source="=result.team" var="team"'),
                            ('=js:vars.team == "Specialist"', '=js:vars.team.team == "Specialist"')])
    assert result.returncode == 0, result.stdout


def test_team_set_from_the_kept_result_passes(tmp_path: Path) -> None:
    result = run(tmp_path, [(TEAM_ROW, 'source="=js:vars.route_businessRuleResponse.team.team" var="team" custom="true"')])
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("read", ["vars.route_businessRuleResponse?.team?.team",
                                  "vars.route_businessRuleResponse['team']['team']"])
def test_optional_chaining_and_quoted_access_pass(tmp_path: Path, read: str) -> None:
    result = run(tmp_path, [(TEAM_ROW, 'source="=result.severity.severity" var="team"'),
                            ('=js:vars.team == "Specialist"', f'=js:{read} === "Specialist"')])
    assert result.returncode == 0, result.stdout


def test_default_to_specialist_with_a_complement_flow_passes(tmp_path: Path) -> None:
    # The Standard flow tests != "Specialist"; the unconditioned default goes to Specialist review.
    result = run(tmp_path, [(' default="Flow_byTeam_standard"', ' default="Flow_byTeam_specialist"'),
                            ('=js:vars.team == "Specialist"', ''),
                            ('sourceRef="byTeam" targetRef="standard" />',
                             'sourceRef="byTeam" targetRef="standard"><bpmn:conditionExpression '
                             'xsi:type="bpmn:tFormalExpression">=js:vars.team !== "Specialist"'
                             '</bpmn:conditionExpression></bpmn:sequenceFlow>')])
    assert result.returncode == 0, result.stdout


def test_reversed_equality_passes(tmp_path: Path) -> None:
    result = run(tmp_path, [('=js:vars.team == "Specialist"', "=js:('Specialist' === vars.team)")])
    assert result.returncode == 0, result.stdout


def test_inputs_from_variables_named_otherwise_pass(tmp_path: Path) -> None:
    result = run(tmp_path, [('id="claimAmount" name="claimAmount"', 'id="claimAmountIn" name="claimAmountIn"'),
                            ('"claimAmount":"=vars.claimAmount"', '"claimAmount":"=js:vars.claimAmountIn"')])
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("edits, message", [
    # A bare column or the entry point's display name reads nothing, so the gateway's
    # `vars.team` holds no team; the whole `=result` row the builder always writes is not read.
    ([(TEAM_ROW, 'source="=result.team" var="team"')], "not 'specialist review'"),
    ([(TEAM_ROW, 'source="=result.Business rule.team" var="team"')], "not 'specialist review'"),
    ([('=js:vars.team == "Specialist"', '=js:vars.team == "Standard"')], "not 'specialist review'"),
    ([('value="Orchestrator.BusinessRules" version="v3"', 'value="Orchestrator.BusinessRules" version="v2"')], "must be version v3"),
    ([('resourceKey="Shared.ClaimRouting"', 'resourceKey="ClaimRouting"')], "keyed"),
    ([('"policyTier":"=vars.policyTier"', '"policyTier":"Gold"')], "policyTier"),
    ([('{"claimAmount":"=vars.claimAmount","policyTier":"=vars.policyTier"}',
       '{"claimAmount":"=vars.policyTier","policyTier":"=vars.claimAmount"}')], "number process variable"),
    ([('"claimAmount":"=vars.claimAmount"', '"claimAmount":"=vars.team"')], "number process variable"),
    ([('id="claimAmount" name="claimAmount" type="number"', 'id="claimAmount" name="claimAmount" type="boolean"')],
     "number process variable"),
    # Reversed polarity: the flow named for Specialist is taken for every other team.
    ([('=js:vars.team == "Specialist"', '=js:vars.team != "Specialist"')], "not 'specialist review'"),
    ([('=js:vars.team == "Specialist"', '=js:!(vars.team == "Specialist")')], "not 'specialist review'"),
    # Swapped end events: the routing test is right, every claim lands at the wrong outcome.
    ([('targetRef="specialist"', 'targetRef="TMP"'), ('targetRef="standard"', 'targetRef="specialist"'),
      ('targetRef="TMP"', 'targetRef="standard"')], "not 'specialist review'"),
    ([('name="Standard handling"', 'name="Specialist review"')], "not 'standard handling'"),
    ([('sourceRef="route" targetRef="byTeam"', 'sourceRef="route" targetRef="standard"')], "does not lead to one exclusive gateway"),
    # Disabled fallback: no default, and the Standard flow is never taken.
    ([(' default="Flow_byTeam_standard"', ''),
      ('sourceRef="byTeam" targetRef="standard" />',
       'sourceRef="byTeam" targetRef="standard"><bpmn:conditionExpression xsi:type="bpmn:tFormalExpression">'
       '=js:false</bpmn:conditionExpression></bpmn:sequenceFlow>')], "takes no gateway flow"),
    # A condition on the default flow: UiPath does not define how it is treated.
    ([('sourceRef="byTeam" targetRef="standard" />',
       'sourceRef="byTeam" targetRef="standard"><bpmn:conditionExpression xsi:type="bpmn:tFormalExpression">'
       '=js:false</bpmn:conditionExpression></bpmn:sequenceFlow>')], "default flow"),
    # A preempting branch: whatever the order, `=js:true` can send a Specialist claim to Standard handling.
    ([('<bpmn:sequenceFlow id="Flow_byTeam_specialist"',
       '<bpmn:sequenceFlow id="Flow_true" sourceRef="byTeam" targetRef="standard"><bpmn:conditionExpression '
       'xsi:type="bpmn:tFormalExpression">=js:true</bpmn:conditionExpression></bpmn:sequenceFlow>'
       '<bpmn:sequenceFlow id="Flow_byTeam_specialist"')], "not 'specialist review'"),
    # Two true conditions leading to different ends: the route would depend on an undefined order.
    ([('<bpmn:sequenceFlow id="Flow_byTeam_specialist"',
       '<bpmn:sequenceFlow id="Flow_gold" sourceRef="byTeam" targetRef="standard"><bpmn:conditionExpression '
       'xsi:type="bpmn:tFormalExpression">=js:vars.policyTier == "Gold"</bpmn:conditionExpression></bpmn:sequenceFlow>'
       '<bpmn:sequenceFlow id="Flow_byTeam_specialist"')], "not 'specialist review'"),
])
def test_task_that_misses_the_request_fails(tmp_path: Path, edits: list[tuple[str, str]], message: str) -> None:
    result = run(tmp_path, edits)
    assert result.returncode != 0 and message in result.stdout, result.stdout


def test_an_extra_branch_that_routes_correctly_passes(tmp_path: Path) -> None:
    # Standard claims match this branch, the rest the Specialist test or the default: every route is right.
    result = run(tmp_path, [('<bpmn:sequenceFlow id="Flow_byTeam_specialist"',
       '<bpmn:sequenceFlow id="Flow_std" sourceRef="byTeam" targetRef="standard"><bpmn:conditionExpression '
       'xsi:type="bpmn:tFormalExpression">=js:vars.team == "Standard"</bpmn:conditionExpression></bpmn:sequenceFlow>'
       '<bpmn:sequenceFlow id="Flow_byTeam_specialist"')])
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("condition", ['=js:vars.team != "Specialist"', "=js:'Specialist' !== vars.team",
                                       '=js:!(vars.team === "Specialist")'])
def test_complement_condition_without_default_passes(tmp_path: Path, condition: str) -> None:
    result = run(tmp_path, [(' default="Flow_byTeam_standard"', ''),
                            ('sourceRef="byTeam" targetRef="standard" />',
                             'sourceRef="byTeam" targetRef="standard"><bpmn:conditionExpression '
                             f'xsi:type="bpmn:tFormalExpression">{condition}</bpmn:conditionExpression></bpmn:sequenceFlow>')])
    assert result.returncode == 0, result.stdout


def test_no_bpmn_fails(tmp_path: Path) -> None:
    result = subprocess.run([sys.executable, str(CHECKER)], cwd=tmp_path, capture_output=True, text=True, check=False)
    assert result.returncode != 0
