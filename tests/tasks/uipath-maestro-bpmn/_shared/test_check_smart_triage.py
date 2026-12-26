"""A person's pick has to be handled exactly like a confident answer, whichever way the routing is drawn."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

GRADER = Path(__file__).resolve().parents[1] / "patterns" / "smart_triage" / "check_greenfield.py"
KINDS = ("billing", "technical", "spam")


def flow(*path: str) -> str:
    return "".join(f'<b:sequenceFlow id="{a}_{b}" sourceRef="{a}" targetRef="{b}"/>' for a, b in zip(path, path[1:]))


def two_routers(person_goes_to: tuple[str, ...]) -> str:
    """The confident answer and the person's pick each have a decision of their own."""
    steps = "".join(f'<b:serviceTask id="{k}"/><b:endEvent id="{k}Done"/>' + flow(k, f"{k}Done") + flow("confident", k) for k in KINDS)
    extra = "".join(f'<b:serviceTask id="{k}"/><b:endEvent id="{k}Done"/>' + flow(k, f"{k}Done") for k in person_goes_to if k not in KINDS)
    return (
        '<b:definitions xmlns:b="http://www.omg.org/spec/BPMN/20100524/MODEL" xmlns:di="http://www.omg.org/spec/BPMN/20100524/DI"><b:process id="p">'
        '<b:startEvent id="s"/><b:serviceTask id="classify"/><b:exclusiveGateway id="sure"/><b:exclusiveGateway id="confident"/>'
        '<b:userTask id="person"/><b:exclusiveGateway id="picked"/>' + flow("s", "classify", "sure", "confident") + flow("sure", "person", "picked")
        + steps + extra + "".join(flow("picked", k) for k in person_goes_to) + '</b:process><di:BPMNDiagram id="d"/></b:definitions>'
    )


@pytest.mark.parametrize("person_goes_to, code", [
    (KINDS, 0),
    (("billing2", "technical2", "spam2"), 1),
    (("billing", "technical", "spam2"), 1),
    (("billing", "technical"), 1),
])
def test_a_second_decision_passes_only_when_it_leads_to_the_same_handling(tmp_path: Path, person_goes_to: tuple[str, ...], code: int) -> None:
    path = tmp_path / "SupportTriage" / "SupportTriage.bpmn"
    path.parent.mkdir()
    path.write_text(two_routers(person_goes_to), encoding="utf-8")
    result = subprocess.run([sys.executable, str(GRADER)], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == code, result.stdout + result.stderr
    assert code == 0 or "duplicated" in result.stdout + result.stderr
