"""Unit tests for check_validate_fix_loop.py: both causes fixed, and nothing else touched."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
BROKEN = (HERE / "fixture" / "ExpenseApproval.bpmn").read_text(encoding="utf-8")
BARE = '<bpmn:sequenceFlow id="Flow_Auto" sourceRef="Gw_Route" targetRef="Task_AutoApprove" />'


def repaired(manager: str = "=vars.Var_ClaimAmount &gt; 1000", auto: str = "=vars.Var_ClaimAmount &lt;= 1000") -> str:
    assert BROKEN.count(BARE) == 1
    text = BROKEN.replace("=vars.expenseTotal &gt; 1000", manager)
    condition = f'<bpmn:conditionExpression xsi:type="bpmn:tFormalExpression">{auto}</bpmn:conditionExpression>'
    return text.replace(BARE, BARE.replace(" />", f">{condition}</bpmn:sequenceFlow>"))


def grade(text: str, sandbox: Path) -> subprocess.CompletedProcess:
    (sandbox / "ExpenseApproval.bpmn").write_text(text, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(HERE / "check_validate_fix_loop.py")], cwd=sandbox, capture_output=True, text=True, check=False
    )


@pytest.mark.parametrize("auto", ["=vars.Var_ClaimAmount &lt;= 1000", "=js:!(vars.claimAmount &gt; 1000)", "=1000 &gt;= vars.Var_ClaimAmount"])
def test_a_real_repair_passes(tmp_path: Path, auto: str) -> None:
    run = grade(repaired(auto=auto), tmp_path)
    assert run.returncode == 0, run.stdout + run.stderr


@pytest.mark.parametrize(
    "text",
    [
        BROKEN,
        repaired(auto="=true"),
        repaired(auto="=vars.Var_ClaimAmount &lt; 1000"),
        repaired(manager="=vars.expenseTotal &gt; 1000"),
        repaired(manager="=vars.Var_Amount &gt; 1000"),
        repaired().replace('id="Gw_Route" name', 'id="Gw_Route" default="Flow_Auto" name'),
        repaired().replace('name="Auto approve"', 'name="Approve"'),
        repaired().replace('x="320" y="160"', 'x="320" y="260"'),
    ],
    ids=["untouched", "always true", "1000 falls through", "undeclared", "the input, which only the start can read", "default path", "renamed step", "moved shape"],
)
def test_a_wrong_repair_fails(tmp_path: Path, text: str) -> None:
    assert grade(text, tmp_path).returncode != 0
