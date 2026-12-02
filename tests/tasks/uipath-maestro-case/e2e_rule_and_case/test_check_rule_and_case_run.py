"""check_rule_and_case_run.py against a recorded, completed ClaimsDesk run, and a stubbed rules engine.

testdata/ holds a real run: `uip maestro case debug` and `instance variables-all` for a ClaimsDesk
case calling an in-solution two-decision ClaimRules with the defaults 15000 and Gold, and the plan
that run used. Folder keys and URLs are placeholders. No tenant is touched.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
EVIDENCE = json.loads((HERE / "testdata" / "rule_and_case_run_evidence.json").read_text())
PLAN = json.loads((HERE / "testdata" / "plan.json").read_text())
RULE_TASK = "tHDtjgQMY"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


grader = _load("check_rule_and_case_run_under_test", HERE / "check_rule_and_case_run.py")


def run_check(plan: dict = PLAN, variables_all: dict | None = None) -> str:
    evidence = grader.RunEvidence((variables_all or EVIDENCE["variables_all"])["Data"])
    return grader.check_run(plan, EVIDENCE["debug"]["Data"], evidence)


def _rule_task(plan: dict) -> dict:
    return next(t for n in plan["nodes"] for lane in n["data"].get("tasks") or [] for t in lane if t["id"] == RULE_TASK)


def test_the_recorded_run_passes() -> None:
    assert run_check() == "Classify Claim"


def test_a_literal_default_fails() -> None:
    plan = copy.deepcopy(PLAN)
    next(v for v in plan["variables"]["inputOutputs"] if v["name"] == "team")["default"] = "Specialist"
    with pytest.raises(SystemExit, match="defaults to 'Specialist'"):
        run_check(plan)


def test_a_literal_output_source_fails() -> None:
    plan = copy.deepcopy(PLAN)
    next(o for o in _rule_task(plan)["data"]["outputs"] if o["var"] == "team")["source"] = '="Specialist"'
    with pytest.raises(SystemExit, match="sets team from the rule's result"):
        run_check(plan)


def _set(plan: dict, key: str, name: str, value: str) -> dict:
    next(r for r in _rule_task(plan)["data"][key] if r.get("name") == name or r.get("var") == name)[
        "value" if key == "inputs" else "source"] = value
    return plan


@pytest.mark.parametrize("name, value", [("claimAmount", "15000"), ("policyTier", "Gold"),
                                         ("claimAmount", "=vars.severity")])
def test_an_input_not_mapped_from_its_case_variable_fails(name: str, value: str) -> None:
    with pytest.raises(SystemExit, match=f"input {name}"):
        run_check(_set(copy.deepcopy(PLAN), "inputs", name, value))


@pytest.mark.parametrize("source", ["=vars.team", '="Specialist"', "='Specialist'"])
def test_an_output_from_the_wrong_source_fails(source: str) -> None:
    with pytest.raises(SystemExit, match="sets team from the rule's result"):
        run_check(_set(copy.deepcopy(PLAN), "outputs", "team", source))


def _rename_decision(variables_all: dict, old: str, new: str) -> dict:
    for block in variables_all["Data"]["Variables"]:
        for element in block.get("Elements") or []:
            if element["ElementId"] == RULE_TASK:
                element["Outputs"][new] = element["Outputs"].pop(old)
    return variables_all


def test_a_mixed_case_decision_name_passes() -> None:
    # The prompt fixes the case variables, not the decision names: `Severity` with column `severity` is valid.
    plan = _set(copy.deepcopy(PLAN), "outputs", "severity", "=Severity.severity")
    variables_all = _rename_decision(copy.deepcopy(EVIDENCE["variables_all"]), "severity", "Severity")
    assert run_check(plan, variables_all) == "Classify Claim"


def test_a_whole_decision_source_that_set_the_value_passes() -> None:
    # SKILL.md teaches `=<Field>` for a business rule; the run, not the path shape, decides.
    assert run_check(_set(copy.deepcopy(PLAN), "outputs", "severity", "=severity")) == "Classify Claim"


def test_a_variable_the_run_left_wrong_fails() -> None:
    variables_all = copy.deepcopy(EVIDENCE["variables_all"])
    next(b for b in variables_all["Data"]["Variables"] if b["ParentElementId"] is None)["Globals"]["severity"] = {
        "severity": "High"}
    with pytest.raises(SystemExit, match="severity is .* after the run.*output sources"):
        run_check(_set(copy.deepcopy(PLAN), "outputs", "severity", "=severity"), variables_all)


def test_quoted_property_access_passes() -> None:
    assert run_check(_set(copy.deepcopy(PLAN), "outputs", "team", "=js:team['team']")) == "Classify Claim"


def test_a_rule_task_that_did_not_answer_fails() -> None:
    variables_all = copy.deepcopy(EVIDENCE["variables_all"])
    for block in variables_all["Data"]["Variables"]:
        for element in block.get("Elements") or []:
            if element["ElementId"] == RULE_TASK:
                element["Outputs"]["team"] = {"team": "Standard"}
    with pytest.raises(SystemExit, match="run outputs do not hold 'Specialist'"):
        run_check(variables_all=variables_all)


def test_a_wrong_team_after_the_run_fails() -> None:
    variables_all = copy.deepcopy(EVIDENCE["variables_all"])
    next(b for b in variables_all["Data"]["Variables"] if b["ParentElementId"] is None)["Globals"]["team"] = "Standard"
    with pytest.raises(SystemExit, match="team is 'Standard'"):
        run_check(variables_all=variables_all)


def test_the_wrong_inputs_fail() -> None:
    variables_all = copy.deepcopy(EVIDENCE["variables_all"])
    for block in variables_all["Data"]["Variables"]:
        for element in block.get("Elements") or []:
            if element["ElementId"] == RULE_TASK:
                element["Inputs"]["BusinessRuleArguments"]["policyTier"] = "Silver"
    with pytest.raises(SystemExit, match="policyTier"):
        run_check(variables_all=variables_all)


STUB = """#!/usr/bin/env python3
import json, os, sys
inputs = json.loads(sys.argv[sys.argv.index("--inputs") + 1])
answers = json.loads(os.environ["ANSWERS"])
if "AClaimRulesSolution" in sys.argv[3]:
    sys.exit("graded the stray scaffold")
key = f"{inputs['claimAmount']}|{inputs['policyTier']}"
severity, team = answers[key]
column = os.environ.get("SEVERITY_COLUMN", "severity")
print(json.dumps({"Result": "Success", "Data": {"finalStatus": "Completed", "result": {"decisions": [
    {"decisionName": column, "outputs": {column: severity}},
    {"decisionName": "team", "outputs": {"team": team}}]}}}))
"""


def run_rule_mode(tmp_path: Path, answers: dict, stray: bool = False,
                  severity_column: str = "severity") -> subprocess.CompletedProcess[str]:
    project = tmp_path / "ClaimsDesk" / "ClaimRules"
    project.mkdir(parents=True)
    (project / "project.uiproj").write_text('{"ProjectType": "BusinessRules", "Name": "ClaimRules"}')
    (tmp_path / "ClaimsDesk" / "ClaimsDesk").mkdir()
    (tmp_path / "ClaimsDesk" / "ClaimsDesk" / "caseplan.case").write_text(json.dumps(PLAN))
    if stray:
        # A scaffold left by `uip rules init` outside the solution; sorts before ClaimsDesk.
        (tmp_path / "AClaimRulesSolution" / "ClaimRules").mkdir(parents=True)
        (tmp_path / "AClaimRulesSolution" / "ClaimRules" / "project.uiproj").write_text(
            '{"ProjectType": "BusinessRules", "Name": "ClaimRules"}')
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "uip").write_text(STUB)
    (bin_dir / "uip").chmod(stat.S_IRWXU)
    env = dict(os.environ, PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}", ANSWERS=json.dumps(answers),
               SEVERITY_COLUMN=severity_column)
    completed = subprocess.run([sys.executable, str(HERE / "check_rule_and_case_run.py"), "rule"], cwd=tmp_path,
                               env=env, capture_output=True, text=True, check=False)
    completed.stdout += completed.stderr
    return completed


POLICY = {"15000|Gold": ["High", "Specialist"], "1000|Gold": ["Medium", "Fast track"], "999.99|Gold": ["Low", "Standard"],
          "5000|Silver": ["Medium", "Standard"], "10000|Silver": ["High", "Specialist"]}


def test_a_rule_following_the_policy_passes(tmp_path: Path) -> None:
    result = run_rule_mode(tmp_path, POLICY)
    assert result.returncode == 0, result.stdout


def test_a_rule_that_always_answers_specialist_fails(tmp_path: Path) -> None:
    result = run_rule_mode(tmp_path, {k: ["High", "Specialist"] for k in POLICY})
    assert result.returncode != 0 and "expected 'Medium'" in result.stdout, result.stdout


def test_a_rule_giving_every_medium_claim_fast_track_fails(tmp_path: Path) -> None:
    result = run_rule_mode(tmp_path, {**POLICY, "5000|Silver": ["Medium", "Fast track"]})
    assert result.returncode != 0 and "expected 'Standard'" in result.stdout, result.stdout


def test_a_rule_with_high_above_10000_fails(tmp_path: Path) -> None:
    result = run_rule_mode(tmp_path, {**POLICY, "10000|Silver": ["Medium", "Standard"]})
    assert result.returncode != 0 and "expected 'High'" in result.stdout, result.stdout


def test_the_rule_in_the_cases_solution_is_graded_not_a_stray_scaffold(tmp_path: Path) -> None:
    result = run_rule_mode(tmp_path, POLICY, stray=True)
    assert result.returncode == 0, result.stdout


def test_a_rule_with_a_mixed_case_column_passes(tmp_path: Path) -> None:
    result = run_rule_mode(tmp_path, POLICY, severity_column="Severity")
    assert result.returncode == 0, result.stdout


def test_a_rule_that_does_not_answer_the_defaults_fails(tmp_path: Path) -> None:
    result = run_rule_mode(tmp_path, {**POLICY, "15000|Gold": ["Medium", "Specialist"]})
    assert result.returncode != 0 and "must answer severity 'High'" in result.stdout, result.stdout
