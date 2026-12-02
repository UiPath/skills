"""check_business_rule_gate.py passes the reference plan and fails each way a plan can miss the request.

`testdata/plan.json` is the plan `uip maestro case compile` wrote from a `.case.ts` that calls
ClaimRules with `=severity.severity` / `=team.team` and gates Specialist Review on `vars.team`.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).parent
CHECKER = HERE / "check_business_rule_gate.py"
PLAN = (HERE / "testdata" / "plan.json").read_text(encoding="utf-8")


def run(tmp_path: Path, edits: list[tuple[str, str]] = (), rule_edit: tuple[str, str] | None = None,
        plan: bool = True) -> subprocess.CompletedProcess[str]:
    shutil.copytree(HERE / "fixtures" / "ClaimsTriage", tmp_path / "ClaimsTriage")
    text = PLAN
    for old, new in edits:
        assert old in text, old
        text = text.replace(old, new)
    if plan:
        (tmp_path / "ClaimsTriage" / "ClaimsTriage").mkdir()
        (tmp_path / "ClaimsTriage" / "ClaimsTriage" / "caseplan.case").write_text(text, encoding="utf-8")
    if rule_edit:
        dmn = tmp_path / "ClaimsTriage" / "ClaimRules" / "Business rule.dmn"
        dmn.write_text(dmn.read_text(encoding="utf-8").replace(*rule_edit), encoding="utf-8")
    completed = subprocess.run([sys.executable, str(CHECKER)], cwd=tmp_path, capture_output=True, text=True, check=False)
    # `fail` writes to stderr; one stream keeps the asserts simple.
    completed.stdout += completed.stderr
    return completed


def test_reference_plan_passes(tmp_path: Path) -> None:
    result = run(tmp_path)
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("edits, message", [
    # The wrapped form `check` rejects; a decision key read through `result` stores nothing.
    ([('"source": "=team.team"', '"source": "=result.team.team"')], "no output reads the team decision"),
    ([('"source": "=severity.severity"', '"source": "=severity"')], "no output stores the severity decision"),
    ([('=js:vars.team === \\"Specialist\\"', '=js:vars.team === \\"Standard\\"')], "enters on the team being Specialist"),
    ([('=js:vars.team === \\"Specialist\\"', '=js:vars.severity === \\"Specialist\\"')], "enters on the team being Specialist"),
    ([('=js:vars.team === \\"Specialist\\"', '=js:vars.teamLead === \\"Specialist\\"')], "enters on the team being Specialist"),
    # Wrong polarity: the gate opens for every team but Specialist.
    ([('=js:vars.team === \\"Specialist\\"', '=js:vars.team !== \\"Specialist\\"')], "enters on the team being Specialist"),
    ([('=js:vars.team === \\"Specialist\\"', '=js:!(vars.team === \\"Specialist\\")')], "enters on the team being Specialist"),
    # Wrong predecessor: the gate does not wait for Triage, where the rule runs.
    ([('"selected-stage-completed"', '"case-entered"')], "does not wait for the rule stage"),
    ([('"Stage_Dueqsn"\n                  ]', '"Stage_Other"\n                  ]')], "does not wait for the rule stage"),
    # A second entry rule group with no team test admits a Standard claim.
    ([('"conditionExpression": "=js:vars.team === \\"Specialist\\""\n                }\n              ]',
       '"conditionExpression": "=js:vars.team === \\"Specialist\\""\n                }\n              ],\n'
       '              [{"rule": "selected-stage-completed", "id": "Rule_open", "selectedStageIds": ["Stage_Dueqsn"]}]')],
     "admits it without team == Specialist"),
    # Mixed groups: a valid Triage-completed group, plus a case-entered group with the same equality.
    ([('"conditionExpression": "=js:vars.team === \\"Specialist\\""\n                }\n              ]',
       '"conditionExpression": "=js:vars.team === \\"Specialist\\""\n                }\n              ],\n'
       '              [{"rule": "case-entered", "id": "Rule_early", "conditionExpression": "=js:vars.team === \\"Specialist\\""}]')],
     "does not wait for the rule stage"),
    ([('"version": "v3"', '"version": "v2"')], "needs v3"),
    ([('"value": "=vars.policyTier"', '"value": "Gold"')], "input policyTier"),
])
def test_plan_that_misses_the_request_fails(tmp_path: Path, edits: list[tuple[str, str]], message: str) -> None:
    result = run(tmp_path, edits)
    assert result.returncode != 0 and message in result.stdout, result.stdout


def test_reversed_equality_passes(tmp_path: Path) -> None:
    result = run(tmp_path, [('=js:vars.team === \\"Specialist\\"', "=js:('Specialist' == vars.team)")])
    assert result.returncode == 0, result.stdout


def test_edited_rule_fails(tmp_path: Path) -> None:
    result = run(tmp_path, rule_edit=("&quot;Specialist&quot;", "&quot;Expert&quot;"))
    assert result.returncode != 0 and "changed" in result.stdout, result.stdout


def test_no_plan_fails(tmp_path: Path) -> None:
    result = run(tmp_path, plan=False)
    assert result.returncode != 0, result.stdout


def test_claimrules_dmn_twins_are_identical() -> None:
    """The BPMN deployed-run task stages the same ClaimRules policy; the two copies must not drift.

    Same guard as tests/tasks/uipath-planner/_shared/test_shared_twins.py: each solution keeps its
    own project metadata, but a policy change lands in both DMN copies or the duplication is collapsed.
    """
    tasks = HERE.resolve().parents[2]
    case_copy = HERE / "fixtures" / "ClaimsTriage" / "ClaimRules" / "Business rule.dmn"
    bpmn_copy = (tasks / "uipath-maestro-bpmn" / "e2e" / "business_rule_deployed_run" / "fixtures"
                 / "ClaimsRouting" / "ClaimRules" / "Business rule.dmn")
    assert bpmn_copy.is_file(), f"missing twin: {bpmn_copy}"
    assert case_copy.read_bytes() == bpmn_copy.read_bytes(), (
        "ClaimRules `Business rule.dmn` twins have drifted: apply the change to BOTH copies "
        f"({case_copy.parent} and {bpmn_copy.parent})"
    )
