"""Unit tests for check_tidy_layout.py.

The checker must tell the two real diagrams apart: the staircase the fixture
holds (what Studio Web's build path produced before the skill named
`format --relayout`) and that same file after `uip maestro bpmn format --relayout`
(`edit/tidy_layout/tidied/`). It must also refuse a tidied file whose process
changed, since a tidy-up only moves shapes.

Run from repo root:
    pytest tests/tasks/uipath-maestro-bpmn/_shared/test_check_tidy_layout.py -v
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

SHARED = Path(__file__).resolve().parent
CHECKER = SHARED / "check_tidy_layout.py"
TASK = SHARED.parent / "edit" / "tidy_layout"
STAIRCASE = TASK / "fixture" / "InvoiceEscalation.bpmn"
TIDIED = TASK / "tidied" / "InvoiceEscalation.bpmn"


def _grade(bpmn_text: str, sandbox: Path) -> subprocess.CompletedProcess:
    (sandbox / "InvoiceEscalation.bpmn").write_text(bpmn_text, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(CHECKER)],
        cwd=sandbox,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_staircase_fixture_fails(tmp_path: Path) -> None:
    result = _grade(STAIRCASE.read_text(encoding="utf-8"), tmp_path)

    assert result.returncode != 0
    assert "runs backwards" in result.stdout + result.stderr


def test_relayout_output_passes(tmp_path: Path) -> None:
    result = _grade(TIDIED.read_text(encoding="utf-8"), tmp_path)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "OK:" in result.stdout


def test_staircase_with_only_the_end_moved_still_fails_on_drift(tmp_path: Path) -> None:
    # Moving the end event to the right fixes the backwards flow but not the
    # staircase: the drift limit must still catch it.
    text = STAIRCASE.read_text(encoding="utf-8")
    end_shape = '<bpmndi:BPMNShape id="S__Implicit_EndEvent" bpmnElement="_Implicit_EndEvent">\n        <dc:Bounds x="512"'
    assert text.count(end_shape) == 1
    result = _grade(text.replace(end_shape, end_shape.replace('x="512"', 'x="1600"')), tmp_path)

    assert result.returncode != 0
    assert "steps down the page" in result.stdout + result.stderr


def test_tidied_file_with_two_overlapping_shapes_fails(tmp_path: Path) -> None:
    # Both tasks sit off the main line, so only the overlap check can catch this.
    text = TIDIED.read_text(encoding="utf-8")
    nudge = '<bpmndi:BPMNShape id="S_nudge" bpmnElement="nudge">\n        <dc:Bounds x="1403" y="192"'
    assert text.count(nudge) == 1
    result = _grade(text.replace(nudge, nudge.replace('x="1403" y="192"', 'x="1003" y="256"')), tmp_path)

    assert result.returncode != 0
    assert "'nudge' overlaps 'poLookup'" in result.stdout + result.stderr


def test_tidied_file_with_a_changed_task_fails(tmp_path: Path) -> None:
    text = TIDIED.read_text(encoding="utf-8")
    assert text.count('name="Post to ledger"') == 1
    result = _grade(text.replace('name="Post to ledger"', 'name="Post to the ledger"'), tmp_path)

    assert result.returncode != 0
    assert "'post'" in result.stdout + result.stderr


@pytest.mark.parametrize(
    "old,new,changed",
    [
        pytest.param(
            '=js:vars.decision == "Approve"</bpmn:conditionExpression>',
            "true</bpmn:conditionExpression>",
            "'Flow_route_markApproved'",
            id="gateway-condition",
        ),
        pytest.param(
            'name="Approved" sourceRef="route"',
            'name="Accepted" sourceRef="route"',
            "'Flow_route_markApproved'",
            id="flow-name",
        ),
        pytest.param(
            'tFormalExpression">P2D</bpmn:timeDuration>',
            'tFormalExpression">PT1M</bpmn:timeDuration>',
            "'approve_onTimer'",
            id="boundary-timer",
        ),
        pytest.param(
            '<uipath:input id="invoiceId" name="Invoice ID"',
            '<uipath:input id="invoiceId" name="Invoice number"',
            "extensionElements #1 of process 'Process_1'",
            id="process-variable",
        ),
    ],
)
def test_tidied_file_with_changed_process_logic_fails(old: str, new: str, changed: str, tmp_path: Path) -> None:
    # Regression: the checker once compared only node ids, wiring and node
    # payloads, so these edits passed as "process unchanged".
    text = TIDIED.read_text(encoding="utf-8")
    assert text.count(old) == 1
    result = _grade(text.replace(old, new), tmp_path)

    assert result.returncode != 0
    output = result.stdout + result.stderr
    assert "changed the process" in output
    assert changed in output


def test_tidied_file_with_reordered_process_elements_passes(tmp_path: Path) -> None:
    # BPMN does not read the order of a process's elements; moving one must not fail.
    text = TIDIED.read_text(encoding="utf-8")
    start = text.index('    <bpmn:boundaryEvent id="approve_onTimer"')
    end = text.index("</bpmn:boundaryEvent>\n", start) + len("</bpmn:boundaryEvent>\n")
    block = text[start:end]
    moved = (text[:start] + text[end:]).replace("  </bpmn:process>", block + "  </bpmn:process>")
    assert moved != text and moved.count(block) == 1
    result = _grade(moved, tmp_path)

    assert result.returncode == 0, result.stdout + result.stderr


def test_task_fixture_is_a_complete_project(tmp_path: Path) -> None:
    # `refresh` needs the init-generated package files beside the .bpmn.
    names = {p.name for p in (TASK / "fixture").iterdir()}

    assert {"InvoiceEscalation.bpmn", "project.uiproj", "entry-points.json", "operate.json"} <= names


def test_a_line_across_a_step_fails(tmp_path: Path) -> None:
    """The complaint in the request: a line drawn over steps it does not join."""
    text = TIDIED.read_text(encoding="utf-8")
    root = ET.fromstring(text)
    box = next(s for s in root.iter() if s.tag.endswith("BPMNShape") and s.get("bpmnElement") == "approve")[0]
    middle = float(box.get("y")) + float(box.get("height")) / 2
    left, right = float(box.get("x")) - 40, float(box.get("x")) + float(box.get("width")) + 40
    edge = re.search(r'<bpmndi:BPMNEdge [^>]*bpmnElement="Flow_post__Implicit_EndEvent"[^>]*>', text)
    assert edge
    end = text.index("</bpmndi:BPMNEdge>", edge.end())
    points = f'<di:waypoint x="{left}" y="{middle}"/><di:waypoint x="{right}" y="{middle}"/>'
    result = _grade(text[: edge.end()] + points + text[end:], tmp_path)

    assert result.returncode != 0
    assert "crosses 'approve'" in result.stdout + result.stderr
