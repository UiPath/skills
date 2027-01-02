"""The paper run behaves like the engine where a grader relies on it."""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from _shared.process_run import decide, finished, process_run  # noqa: E402

HEAD = (
    '<b:definitions xmlns:b="http://www.omg.org/spec/BPMN/20100524/MODEL" xmlns:u="http://uipath.org/schema/bpmn">'
    '<b:error id="Err_1" errorCode="REFUSED"/><b:process id="P">'
    '<b:extensionElements><u:variables><u:input id="n" name="n"/><u:input id="list" name="list"/>'
    '<u:output id="out" name="total"/></u:variables></b:extensionElements>'
)


def run(body: str, inputs: dict | None = None, **options) -> dict:
    return process_run(ET.fromstring(f"{HEAD}{body}</b:process></b:definitions>"), inputs, **options)


def flow(source: str, target: str, when: str = "") -> str:
    test = f"<b:conditionExpression>{when}</b:conditionExpression>" if when else ""
    return f'<b:sequenceFlow id="{source}_{target}" sourceRef="{source}" targetRef="{target}">{test}</b:sequenceFlow>'


def script(name: str, code: str, to: str = "out", inner: str = "") -> str:
    return (
        f'<b:scriptTask id="{name}" name="{name}"><b:extensionElements><u:mapping>'
        f'<u:output name="r" source="=result.response" var="{to}"/></u:mapping></b:extensionElements>{inner}'
        f"<b:script>{code}</b:script></b:scriptTask>"
    )


START = '<b:startEvent id="s"/>'
END = '<b:endEvent id="e" name="Done"/>'


def test_a_script_computes_the_output_from_the_input() -> None:
    got = run(START + script("double", "return vars.n * 2") + END + flow("s", "double") + flow("double", "e"), {"n": 4})
    assert got["outputs"] == {"total": 8}
    assert got["ends"] == ["Done"]
    assert got["did"] == ["double"]


def test_an_input_the_process_does_not_take_is_named() -> None:
    assert "takes no input called amount" in run(START + END + flow("s", "e"), {"amount": 1})["failed"]


@pytest.mark.parametrize("code", ["return require('fs')", "return process.env", "console.log(1); return 1", "return fetch('x')"])
def test_a_script_cannot_use_what_the_engine_lacks(code: str) -> None:
    got = run(START + script("work", code) + END + flow("s", "work") + flow("work", "e"))
    assert "nothing catches" in got["failed"]


def branch(default: str = "") -> str:
    return (
        START + f'<b:exclusiveGateway id="g" name="Big?"{default}/><b:endEvent id="big" name="Big"/><b:endEvent id="small" name="Small"/>'
        + flow("s", "g") + flow("g", "big", "=js:vars.n &gt; 10") + flow("g", "small", "" if default else "=js:vars.n &lt; 10")
    )


@pytest.mark.parametrize(("n", "end"), [(11, "Big"), (10, "Small"), (9, "Small")])
def test_a_branch_takes_its_condition_or_the_default(n: int, end: str) -> None:
    assert run(branch(' default="g_small"'), {"n": n})["ends"] == [end]


def test_a_value_no_branch_covers_stops_the_run() -> None:
    assert "no path that applies" in run(branch(), {"n": 10})["failed"]


def test_a_parallel_join_behind_a_choice_waits_forever() -> None:
    body = (
        START + '<b:exclusiveGateway id="g" default="g_b"/><b:task id="a"/><b:task id="b"/><b:parallelGateway id="j" name="Join"/>' + END
        + flow("s", "g") + flow("g", "a", "=js:vars.n &gt; 1") + flow("g", "b") + flow("a", "j") + flow("b", "j") + flow("j", "e")
    )
    assert "waits forever: 1 of 2" in run(body, {"n": 5})["failed"]


def test_a_loop_reads_each_item_and_counts_from_one() -> None:
    loop = (
        '<b:multiInstanceLoopCharacteristics isSequential="true"><b:extensionElements>'
        '<u:loopCharacteristics inputCollection="=js:vars.list" inputElement="iterator[0]"/></b:extensionElements></b:multiInstanceLoopCharacteristics>'
    )
    add = script("add", "return (vars.out || '') + iterator.loopCounter + iterator.item", inner=loop)
    assert run(START + add + END + flow("s", "add") + flow("add", "e"), {"list": ["a", "b"]})["outputs"] == {"total": "1a2b"}
    assert "no list to go through" in run(START + add + END + flow("s", "add") + flow("add", "e"), {"list": 3})["failed"]


CALL = '<b:serviceTask id="call" name="Call bank"/>'
CAUGHT = '<b:boundaryEvent id="x" name="On error" attachedToRef="call"><b:errorEventDefinition errorRef="Err_1"/></b:boundaryEvent><b:endEvent id="h" name="Handled"/>'


def test_an_error_goes_to_the_handler_with_its_code_and_no_other() -> None:
    body = START + CALL + CAUGHT + END + flow("s", "call") + flow("call", "e") + flow("x", "h")
    assert run(body)["ends"] == ["Done"]
    assert run(body, steps={"^Call bank$": "fail('REFUSED')"})["ends"] == ["Handled"]
    assert "nothing catches: OTHER" in run(body, steps={"^Call bank$": "fail('OTHER')"})["failed"]


def test_an_error_handler_for_the_whole_process_ends_the_run_there() -> None:
    net = (
        '<b:subProcess id="net" name="On error" triggeredByEvent="true"><b:startEvent id="ns"><b:errorEventDefinition/></b:startEvent>'
        '<b:endEvent id="ne" name="Escalated"/>' + flow("ns", "ne") + "</b:subProcess>"
    )
    assert run(START + CALL + END + net + flow("s", "call") + flow("call", "e"), steps={"bank": "fail('ANY')"})["ends"] == ["Escalated"]


def test_a_timer_that_stops_the_step_wins_when_it_fires() -> None:
    late = '<b:boundaryEvent id="x" name="2 days" attachedToRef="call"><b:timerEventDefinition/></b:boundaryEvent><b:endEvent id="h" name="Overdue"/>'
    body = START + CALL + late + END + flow("s", "call") + flow("call", "e") + flow("x", "h")
    assert run(body)["ends"] == ["Done"]
    assert run(body, fire=("2 days",))["ends"] == ["Overdue"]
    assert run(body.replace("attachedToRef", 'cancelActivity="false" attachedToRef'), fire=("2 days",))["ends"] == ["Overdue", "Done"]


def test_a_run_that_never_ends_is_stopped() -> None:
    assert "does not end" in run(START + '<b:task id="a"/>' + flow("s", "a") + flow("a", "a"))["failed"]


@pytest.mark.parametrize("read, kept", [("JSON.parse(vars.caught).code", "REFUSED"), ("vars.caught.code", None)])
def test_a_handler_for_the_whole_process_gets_the_error_as_text(read: str, kept: str | None) -> None:
    net = (
        '<b:subProcess id="net" name="On error" triggeredByEvent="true"><b:startEvent id="ns"><b:extensionElements><u:mapping>'
        '<u:output name="Error" source="=Error" var="caught"/></u:mapping></b:extensionElements><b:errorEventDefinition/></b:startEvent>'
        + script("tell", f"return {read}") + '<b:endEvent id="ne" name="Escalated"/>' + flow("ns", "tell") + flow("tell", "ne") + "</b:subProcess>"
    )
    got = run(START + CALL + END + net + flow("s", "call") + flow("call", "e"), steps={"bank": "fail('REFUSED')"})
    assert got["ends"] == ["Escalated"], got
    assert got["outputs"] == {"total": kept}


def person(*buttons: str) -> ET.Element:
    form = ",".join(f'{{"id":"{b.lower()}","name":"{b}"}}' for b in buttons)
    return ET.fromstring(
        f'{HEAD}{START}<b:userTask id="t" name="Manager approves"><b:extensionElements><u:activity>'
        f'<u:input name="__hitlFormSchema">{{"fields":[],"outcomes":[{form}]}}</u:input>'
        '<u:output name="Action" source="=result.Action" var="out"/></u:activity></b:extensionElements></b:userTask>'
        f'{END}{flow("s", "t")}{flow("t", "e")}</b:process></b:definitions>'
    )


def test_a_person_answers_with_the_button_that_says_it() -> None:
    root = person("Approve", "Reject")
    assert process_run(root, steps=decide(root, "manager", True))["outputs"] == {"total": "Approve"}
    assert process_run(root, steps=decide(root, "manager", False))["outputs"] == {"total": "Reject"}


def test_a_person_nobody_answers_for_presses_the_first_button() -> None:
    assert process_run(person("Reject", "Approve"))["outputs"] == {"total": "Reject"}
    assert process_run(person())["outputs"] == {"total": "Done"}


def test_an_open_script_can_be_answered() -> None:
    root = ET.fromstring(f'{HEAD}{START}<b:scriptTask id="t" name="Calculate pay"/>{END}{flow("s", "t")}{flow("t", "e")}</b:process></b:definitions>')
    assert "has no script" in process_run(root)["failed"]
    assert process_run(root, steps={"calculate pay": "({})"})["ends"] == ["Done"]


def test_a_field_left_empty_does_not_stop_the_run() -> None:
    text = ET.tostring(person("Approve"), encoding="unicode")
    text = text.replace('"fields":[]', '"fields":[{"id":"comment","type":"string","direction":"output"}]').replace("=result.Action", "=comment")
    root = ET.fromstring(text)
    assert process_run(root)["outputs"] == {"total": ""}
    assert process_run(root, steps={"manager": "({Action: 'Approve', comment: 'ok'})"})["outputs"] == {"total": "ok"}
    with pytest.raises(SystemExit):
        finished(process_run(ET.fromstring(text.replace('"id":"comment"', '"id":"remark"'))), "a field the form does not have")


def test_a_form_without_a_way_to_say_no_fails() -> None:
    with pytest.raises(SystemExit, match="no way to say no"):
        decide(person("Approve", "Other"), "manager", False)


def test_finished_names_the_case_that_stopped() -> None:
    with pytest.raises(SystemExit, match="a small order: it stopped"):
        finished({"failed": "it stopped"}, "a small order")


def reads_response(kind: str) -> str:
    return START + (
        f'<b:serviceTask id="get" name="Get"><b:extensionElements><u:activity><u:type value="{kind}"/>'
        '<u:output name="r" source="=response.body" var="out"/></u:activity></b:extensionElements></b:serviceTask>'
    ) + END + flow("s", "get") + flow("get", "e")


@pytest.mark.parametrize("kind", ["Intsvc.UnifiedHttpRequest", "Intsvc.ActivityExecution"])
def test_a_call_no_grader_answers_gives_an_empty_response(kind: str) -> None:
    assert run(reads_response(kind))["ends"] == ["Done"]
    assert run(reads_response(kind), steps={"^Get$": "({response: {body: 7}})"})["outputs"] == {"total": 7}


def test_a_robot_gives_no_response_to_read() -> None:
    assert "response is not defined" in run(reads_response("Orchestrator.StartJob"))["failed"]
