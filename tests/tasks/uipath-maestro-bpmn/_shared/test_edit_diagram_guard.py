"""The add/remove/move/update node graders refuse a re-laid-out diagram.

None of these tasks asks for a tidy-up, so `format --relayout` (or moving shapes
by hand) must fail them, while a correct edit passes. Each `testdata/edit_diagram_guard`
file is a passing agent output from a nightly run; `Onboarding.swapped.bpmn` is a
correct reorder in which the two tasks swapped places on the canvas.

The re-layout here is simulated: every shape the fixture drew moves by a different
offset, the way `uip maestro bpmn format --relayout` moves them on these fixtures.

Run from repo root:
    pytest tests/tasks/uipath-maestro-bpmn/_shared/test_edit_diagram_guard.py -v
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

SHARED = Path(__file__).resolve().parent
TESTDATA = SHARED / "testdata" / "edit_diagram_guard"

# (grader, agent output, ids of the fixture's shapes the simulated re-layout moves)
CASES = [
    pytest.param("check_add_node.py", "OrderIntake.bpmn", ("Start_1", "Task_Validate", "Task_Notify", "End_1"), id="add_node"),
    pytest.param("check_remove_node.py", "ShipmentReview.bpmn", ("Start_1", "Task_Fetch", "Task_Route", "End_1"), id="remove_node"),
    pytest.param("check_move_node.py", "Onboarding.bpmn", ("Start_1", "End_1"), id="move_node"),
    pytest.param("check_move_node.py", "Onboarding.swapped.bpmn", ("Start_1", "End_1"), id="move_node_swapped"),
    pytest.param("check_update_node.py", "RiskScoring.bpmn", ("Start_1", "Task_Score", "Task_Format", "End_1"), id="update_node"),
]


def _grade(grader: str, bpmn_name: str, text: str, sandbox: Path) -> subprocess.CompletedProcess:
    target = bpmn_name.replace(".swapped", "")
    (sandbox / target).write_text(text, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(SHARED / grader)],
        cwd=sandbox,
        capture_output=True,
        text=True,
        timeout=60,
    )


def _relayout(text: str, element_ids: tuple[str, ...]) -> str:
    """Move each named shape by its own offset, as an independent re-layout does."""
    for step, element_id in enumerate(element_ids, start=1):
        pattern = re.compile(rf'(bpmnElement="{element_id}">\s*<dc:Bounds x=")(\d+(?:\.\d+)?)(" y=")(\d+(?:\.\d+)?)')
        match = pattern.search(text)
        assert match, f"no shape for {element_id!r} in the test data"
        x, y = float(match.group(2)) + 20 * step, float(match.group(4)) + 100
        text = text[: match.start()] + f"{match.group(1)}{x:g}{match.group(3)}{y:g}" + text[match.end():]
    return text


@pytest.mark.parametrize("grader,bpmn_name,moved", CASES)
def test_correct_edit_passes(grader: str, bpmn_name: str, moved: tuple[str, ...], tmp_path: Path) -> None:
    result = _grade(grader, bpmn_name, (TESTDATA / bpmn_name).read_text(encoding="utf-8"), tmp_path)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "OK:" in result.stdout


@pytest.mark.parametrize("grader,bpmn_name,moved", CASES)
def test_relayout_fails(grader: str, bpmn_name: str, moved: tuple[str, ...], tmp_path: Path) -> None:
    text = _relayout((TESTDATA / bpmn_name).read_text(encoding="utf-8"), moved)
    result = _grade(grader, bpmn_name, text, tmp_path)

    assert result.returncode != 0
    assert "re-laid out independently" in result.stdout + result.stderr
