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


def sets(ident: str, value: str) -> str:
    return (
        f'<b:task id="{ident}"><b:extensionElements><u:mapping xmlns:u="http://uipath.org/schema/bpmn">'
        f"<u:output name='outcome' source='=js:{value}' var='outcome'/></u:mapping></b:extensionElements></b:task>"
    )


BROKEN = {
    "every nudge restarts the deadline": (race(DAYS), "starts over"),
    "the nudge does not go back to waiting": (race("<b:timeDate>=vars.dueDate</b:timeDate>").replace('sourceRef="nudge" targetRef="g"', 'sourceRef="nudge" targetRef="received"'), "no reminder"),
    "a bad reply is taken too": (race("<b:timeDate>=vars.dueDate</b:timeDate>").replace('sourceRef="ok" targetRef="g"', 'sourceRef="ok" targetRef="received"'), "no good"),
    "no escalation": (race("<b:timeDate>=vars.dueDate</b:timeDate>").replace('<b:sendTask id="escalate"/>', sets("escalate", '"escalated"')), "no escalation"),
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


def way(source: str, target: str, condition: str) -> str:
    return f"<b:sequenceFlow id='{source}_{target}' sourceRef='{source}' targetRef='{target}'><b:conditionExpression>=js:{condition}</b:conditionExpression></b:sequenceFlow>"


def until(overdue: str = '"overdue"', accepted: str = '"accepted"') -> str:
    """Every branch meets again, and the outcome each one sets decides whether the process waits again."""
    return (
        '<b:eventBasedGateway id="g"/>' + catch("reply", "<b:messageEventDefinition/>")
        + catch("nudgeDue", timer("<b:timeDuration>P3D</b:timeDuration>")) + catch("late", timer("<b:timeDate>=vars.dueDate</b:timeDate>"))
        + '<b:sendTask id="nudge"/><b:userTask id="look"/><b:exclusiveGateway id="ok" default="ok_meet"/><b:sendTask id="escalate"/>'
        '<b:exclusiveGateway id="meet"/><b:exclusiveGateway id="again" default="again_g"/><b:exclusiveGateway id="which" default="which_escalate"/>'
        '<b:endEvent id="overdue"/><b:endEvent id="received"/>' + sets("first", '"waiting"') + sets("good", accepted) + sets("gone", overdue)
        + flow("s", "first", "g", "reply", "look", "ok", "meet", "again", "g", "nudgeDue", "nudge", "meet") + flow("good", "meet")
        + flow("g", "late", "gone", "meet") + flow("which", "escalate", "overdue") + way("ok", "good", 'vars.verdict == "accept"')
        + way("again", "which", 'vars.outcome != "waiting"') + way("which", "received", 'vars.outcome == "accepted"')
    )


def test_an_outcome_that_ends_the_repeat_passes(tmp_path: Path) -> None:
    result = grade(tmp_path, until())
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("body, says", [
    (until(overdue='"waiting"'), "nothing ends the wait"),
    (until(overdue='"accepted"'), "no escalation"),
])
def test_an_outcome_that_does_not_end_the_repeat_right_is_refused(tmp_path: Path, body: str, says: str) -> None:
    result = grade(tmp_path, body)
    assert result.returncode == 1, result.stdout
    assert says in result.stdout + result.stderr


def test_a_reply_that_was_never_good_counts_as_known_at_the_deadline(tmp_path: Path) -> None:
    """The deadline sets a flag of its own, and the escalation runs because the reply's flag is still false."""
    flags = until(overdue="true").replace("name='outcome' source='=js:true' var='outcome'", "name='gone' source='=js:true' var='gone'")
    result = grade(tmp_path, flags.replace('vars.outcome != "waiting"', 'vars.outcome == "accepted" || vars.gone == true'))
    assert result.returncode == 0, result.stdout + result.stderr


ERROR_NET = (
    '<b:subProcess id="net" triggeredByEvent="true"><b:startEvent id="caught"><b:errorEventDefinition/></b:startEvent>'
    '<b:{kind} id="escalate"/><b:endEvent id="overdue"/>' + flow("caught", "escalate", "overdue") + "</b:subProcess>"
)


@pytest.mark.parametrize("kind, code", [("serviceTask", 0), ("task", 0), ("intermediateThrowEvent", 1)])
def test_a_deadline_that_raises_an_error_escalates_where_it_is_caught(tmp_path: Path, kind: str, code: int) -> None:
    body = (
        race("<b:timeDate>=vars.dueDate</b:timeDate>")
        .replace('<b:sendTask id="escalate"/>', "").replace('<b:endEvent id="overdue"/>', '<b:endEvent id="missed"><b:errorEventDefinition/></b:endEvent>')
        .replace(flow("g", "late", "escalate", "overdue"), flow("g", "late", "missed"))
    )
    result = grade(tmp_path, body + ERROR_NET.replace("{kind}", kind))
    assert result.returncode == code, result.stdout + result.stderr
    assert code == 0 or "no escalation" in result.stdout + result.stderr


def test_an_escalation_whose_doer_is_still_open_counts(tmp_path: Path) -> None:
    result = grade(tmp_path, race("<b:timeDate>=vars.dueDate</b:timeDate>").replace('<b:sendTask id="escalate"/>', '<b:task id="escalate"/>'))
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("bad_reply_goes_to, code", [("group", 0), ("received", 1)])
def test_a_wait_in_a_group_of_its_own_is_followed_to_what_judges_it(tmp_path: Path, bad_reply_goes_to: str, code: int) -> None:
    body = (
        '<b:subProcess id="group"><b:startEvent id="in"/><b:receiveTask id="reply"/><b:endEvent id="out"/>' + flow("in", "reply", "out") + "</b:subProcess>"
        '<b:boundaryEvent id="nudgeDue" attachedToRef="group" cancelActivity="false">' + timer("<b:timeCycle>R/P3D</b:timeCycle>") + "</b:boundaryEvent>"
        '<b:boundaryEvent id="late" attachedToRef="group">' + timer("<b:timeDate>=vars.dueDate</b:timeDate>") + "</b:boundaryEvent>"
        '<b:sendTask id="nudge"/><b:userTask id="look"/><b:exclusiveGateway id="ok"/><b:sendTask id="escalate"/><b:endEvent id="overdue"/><b:endEvent id="received"/>'
        + flow("s", "group", "look", "ok", "received") + flow("nudgeDue", "nudge") + flow("late", "escalate", "overdue") + flow("ok", bad_reply_goes_to)
    )
    result = grade(tmp_path, body)
    assert result.returncode == code, result.stdout + result.stderr
    assert code == 0 or "no good" in result.stdout + result.stderr


BAD_REPLY_WAITS_AGAIN = (
    '<b:receiveTask id="reply"/><b:boundaryEvent id="nudgeDue" attachedToRef="reply" cancelActivity="false">' + timer("<b:timeCycle>R/P3D</b:timeCycle>") + "</b:boundaryEvent>"
    '<b:boundaryEvent id="late" attachedToRef="reply">' + timer(DAYS) + "</b:boundaryEvent>"
    '<b:sendTask id="nudge"/><b:userTask id="look"/><b:exclusiveGateway id="ok"/><b:sendTask id="escalate"/><b:endEvent id="overdue"/><b:endEvent id="received"/>'
    + flow("s", "reply", "look", "ok", "received") + flow("nudgeDue", "nudge") + flow("late", "escalate", "overdue") + flow("ok", "reply")
)


@pytest.mark.parametrize("body, says", [(race(DAYS), "nudges push it back"), (BAD_REPLY_WAITS_AGAIN, "each reply that is no good pushes it back")])
def test_a_deadline_that_starts_over_says_what_pushes_it_back(tmp_path: Path, body: str, says: str) -> None:
    result = grade(tmp_path, body)
    assert result.returncode == 1 and says in result.stdout + result.stderr, result.stdout + result.stderr
