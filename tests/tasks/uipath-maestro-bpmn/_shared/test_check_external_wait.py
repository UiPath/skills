"""The vendor's document: a reply, reminders, and a deadline the reminders do not push back."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

GRADER = Path(__file__).resolve().parents[1] / "patterns" / "external_wait" / "check_greenfield.py"
HEAD = (
    '<b:definitions xmlns:b="http://www.omg.org/spec/BPMN/20100524/MODEL" xmlns:di="http://www.omg.org/spec/BPMN/20100524/DI">'
    '<b:process id="p"><b:startEvent id="s"/>'
)
TAIL = '</b:process><di:BPMNDiagram id="d"/></b:definitions>'
DAYS = "<b:timeDuration>P14D</b:timeDuration>"


def flow(*path: str) -> str:
    return "".join(f'<b:sequenceFlow id="{a}_{b}" sourceRef="{a}" targetRef="{b}"/>' for a, b in zip(path, path[1:]))


def catch(ident: str, inside: str) -> str:
    return f'<b:intermediateCatchEvent id="{ident}">{inside}</b:intermediateCatchEvent>'


def timer(when: str) -> str:
    return f"<b:timerEventDefinition>{when}</b:timerEventDefinition>"


def race(deadline: str) -> str:
    """Reply, reminder and deadline as three branches; the reminder and a bad reply go back to the start of the race."""
    return (
        '<b:eventBasedGateway id="g"/>' + catch("reply", "<b:messageEventDefinition/>")
        + catch("nudgeDue", timer("<b:timeDuration>P3D</b:timeDuration>")) + catch("late", timer(deadline))
        + '<b:sendTask id="nudge"/><b:userTask id="look"/><b:exclusiveGateway id="ok"/><b:sendTask id="escalate"/>'
        '<b:endEvent id="overdue"/><b:endEvent id="received"/>'
        + flow("s", "g", "reply", "look", "ok", "received") + flow("ok", "g", "nudgeDue", "nudge", "g") + flow("g", "late", "escalate", "overdue")
    )


def grade(tmp_path: Path, body: str) -> subprocess.CompletedProcess[str]:
    path = tmp_path / "VendorDocs" / "VendorDocs.bpmn"
    path.parent.mkdir()
    path.write_text(HEAD + body + TAIL, encoding="utf-8")
    return subprocess.run([sys.executable, str(GRADER)], cwd=tmp_path, capture_output=True, text=True)


@pytest.mark.parametrize("deadline", ["<b:timeDate>=vars.dueDate</b:timeDate>", "<b:timeDuration>=js:vars.timeLeft</b:timeDuration>"])
def test_a_race_with_a_deadline_that_holds_passes(tmp_path: Path, deadline: str) -> None:
    result = grade(tmp_path, race(deadline))
    assert result.returncode == 0, result.stdout + result.stderr


BROKEN = {
    "every nudge restarts the deadline": (race(DAYS), "starts over"),
    "the nudge does not go back to waiting": (race("<b:timeDate>=vars.dueDate</b:timeDate>").replace('sourceRef="nudge" targetRef="g"', 'sourceRef="nudge" targetRef="received"'), "no reminder"),
    "a bad reply is taken too": (race("<b:timeDate>=vars.dueDate</b:timeDate>").replace('sourceRef="ok" targetRef="g"', 'sourceRef="ok" targetRef="received"'), "no good"),
    "no escalation": (race("<b:timeDate>=vars.dueDate</b:timeDate>").replace('<b:sendTask id="escalate"/>', '<b:task id="escalate"/>'), "no escalation"),
    "one ending for both": (race("<b:timeDate>=vars.dueDate</b:timeDate>").replace('targetRef="overdue"', 'targetRef="received"'), "not told apart"),
    "no deadline": (race(DAYS).replace('sourceRef="g" targetRef="late"', 'sourceRef="s" targetRef="late"'), "nothing ends the wait"),
}


@pytest.mark.parametrize("what", BROKEN)
def test_a_broken_wait_is_refused(tmp_path: Path, what: str) -> None:
    body, says = BROKEN[what]
    result = grade(tmp_path, body)
    assert result.returncode == 1, result.stdout
    assert says in result.stdout + result.stderr


def test_a_timer_on_the_process_itself_is_a_deadline(tmp_path: Path) -> None:
    body = (
        '<b:receiveTask id="reply"/><b:boundaryEvent id="nudgeDue" attachedToRef="reply" cancelActivity="false">'
        + timer("<b:timeCycle>R/P3D</b:timeCycle>") + '</b:boundaryEvent><b:sendTask id="nudge"/><b:userTask id="look"/>'
        '<b:exclusiveGateway id="ok"/><b:endEvent id="received"/>'
        + flow("s", "reply", "look", "ok", "received") + flow("ok", "reply") + flow("nudgeDue", "nudge")
        + '<b:subProcess id="net" triggeredByEvent="true"><b:startEvent id="late">' + timer(DAYS)
        + '</b:startEvent><b:sendTask id="escalate"/><b:endEvent id="overdue"/>' + flow("late", "escalate", "overdue") + "</b:subProcess>"
    )
    result = grade(tmp_path, body)
    assert result.returncode == 0, result.stdout + result.stderr
