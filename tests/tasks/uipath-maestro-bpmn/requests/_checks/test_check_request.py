"""Every request has a process that is right and one that is wrong; the checks tell them apart.

The processes in ``tests/fixtures/uipath-maestro-bpmn/requests`` were built from pseudocode written for the request; those
for ``needs_9`` were written by hand. They hold no diagram, because no check here looks at one.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

TASKS = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(TASKS), str(TASKS / "requests")]

from _checks.check_request import KINDS, judge  # noqa: E402
from _checks.process import Graph, Process, _settled, read_process, size  # noqa: E402
from _checks.requests import REQUESTS  # noqa: E402
from _shared.answers import answer_faults  # noqa: E402
from _shared.loops import loop_faults  # noqa: E402

BUILT = TASKS.parents[1] / "fixtures" / "uipath-maestro-bpmn" / "requests"


def missed(request: str, path: Path) -> list[str]:
    return [f"{kind}: {need}" for kind, need, met in judge(request, path) if not met]


@pytest.mark.parametrize("request_name", REQUESTS)
def test_the_right_process_meets_every_need(request_name: str) -> None:
    assert missed(request_name, BUILT / request_name / "right.bpmn") == []


@pytest.mark.parametrize("request_name", REQUESTS)
def test_the_wrong_process_is_refused(request_name: str) -> None:
    assert len(missed(request_name, BUILT / request_name / "wrong.bpmn")) >= 3


@pytest.mark.parametrize("request_name", REQUESTS)
def test_every_need_can_fail(request_name: str) -> None:
    """A need that every process meets says nothing: some process here, for this request or another, must miss it."""
    needs = {f"{kind}: {need}" for kind, need, _ in judge(request_name, BUILT / request_name / "right.bpmn")}
    for path in sorted(BUILT.glob("*/*.bpmn"), key=lambda p: p.parent.name != request_name):
        needs -= set(missed(request_name, path))
        if not needs:
            return
    assert not needs


@pytest.mark.parametrize("request_name", REQUESTS)
def test_the_eval_exists_and_names_the_process(request_name: str) -> None:
    text = (TASKS / "requests" / request_name / f"{request_name}.yaml").read_text(encoding="utf-8")
    name = REQUESTS[request_name][0]
    assert text.count(name) >= 2, f"{name} is not in the request and its presence check"
    kinds = {kind for kind, _, _ in judge(request_name, BUILT / request_name / "right.bpmn")}
    for flag, kind in KINDS.items():
        assert (f"check_request.py {request_name} --kind {flag}" in text) == (kind in kinds)


def grade(tmp_path: Path, built: str, *args: str) -> list[str]:
    folder = tmp_path / "ShoeReturns"
    folder.mkdir()
    shutil.copy(BUILT / "returns" / built, folder / "ShoeReturns.bpmn")
    command = [sys.executable, str(Path(__file__).with_name("check_request.py")), "returns", *args]
    done = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return done.stdout.splitlines()


def test_the_first_line_is_the_share_that_is_met(tmp_path: Path) -> None:
    lines = grade(tmp_path, "right.bpmn")
    assert lines[0] == "1.000" and lines[-1].endswith(" elements") and len(lines) == 2


def test_what_is_not_met_is_named(tmp_path: Path) -> None:
    lines = grade(tmp_path, "wrong.bpmn", "--kind", "behavior")
    assert 0 <= float(lines[0]) < 1 and lines[1].startswith("not met: ")


def test_a_message_that_names_the_list_is_still_a_message(tmp_path: Path) -> None:
    built = (BUILT / "tools" / "right.bpmn").read_text(encoding="utf-8")
    assert 'name="Email IT desk"' in built
    path = tmp_path / "ToolLoans.bpmn"
    path.write_text(built.replace('name="Email IT desk"', 'name="Email IT desk that the Airtable list failed"'), encoding="utf-8")
    assert [what for _, what, met in judge("tools", path) if not met] == []


def test_two_choices_on_the_same_answer_never_both_run(tmp_path: Path) -> None:
    """ "If approved, send the file" and then "if rejected, tell HR" is as right as one choice with two ways out."""
    need = "b: a no from Ines sends HR an email and nothing to the bank"
    built = BUILT / "payslips" / "right-two-choices.bpmn"
    assert missed("payslips", built) == []
    text = built.read_text(encoding="utf-8")
    approve, reject = 'vars.decision == "approve"', 'vars.decision == "reject"'
    assert text.count(approve) == text.count(reject) == 1
    path = tmp_path / "MonthlyPayslips.bpmn"
    for wrong in (text.replace(approve, 'vars.total != ""'), text.replace(reject, approve)):
        path.write_text(wrong, encoding="utf-8")
        assert missed("payslips", path) == [need]


def test_a_choice_agrees_with_the_one_before_it(tmp_path: Path) -> None:
    need = "b: the email goes out only when all calls failed"
    built = BUILT / "leads" / "right-two-choices.bpmn"
    assert missed("leads", built) == []
    text = built.read_text(encoding="utf-8")
    assert text.count(">=js:vars.talked != true<") == 1
    path = tmp_path / "LeadCalls.bpmn"
    path.write_text(text.replace(">=js:vars.talked != true<", ">=js:vars.calls == 3<"), encoding="utf-8")
    assert missed("leads", path) == [need]


CHOICES = (
    '<bpmn:startEvent id="s"/><bpmn:task id="set"/><bpmn:exclusiveGateway id="x"/><bpmn:task id="yes"/>'
    '<bpmn:task id="then">%s</bpmn:task><bpmn:exclusiveGateway id="y"/><bpmn:task id="no"/><bpmn:endEvent id="e"/>'
)
WRITES = '<bpmn:extensionElements><uipath:output name="a" source="%s" var="a"/></bpmn:extensionElements>'
YES, NO = "=js:vars.a == true", "=js:vars.a != true"


def after_yes(tmp_path: Path, then: str = "", extra: str = "") -> set[str]:
    ways = [("s", "set", ""), ("set", "x", ""), ("x", "yes", YES), ("x", "e", ""), ("yes", "then", ""), ("then", "y", "")]
    ways += [("y", "no", NO), ("y", "e", ""), ("no", "e", "")]
    flows = "".join(
        f'<bpmn:sequenceFlow id="f{i}" sourceRef="{a}" targetRef="{b}">'
        + (f"<bpmn:conditionExpression>{cond}</bpmn:conditionExpression>" if cond else "")
        + "</bpmn:sequenceFlow>"
        for i, (a, b, cond) in enumerate(ways)
    )
    return graph(tmp_path, CHOICES % then + flows + extra).after("yes")


def test_the_opposite_choice_counts_again_once_the_answer_can_change(tmp_path: Path) -> None:
    assert "no" not in after_yes(tmp_path)
    assert "no" not in after_yes(tmp_path, WRITES % "=js:true")
    assert "no" in after_yes(tmp_path, WRITES % "=js:false")
    assert "no" in after_yes(tmp_path, WRITES % "=vars.b")
    meanwhile = '<bpmn:boundaryEvent id="b" attachedToRef="then" cancelActivity="false"><bpmn:timerEventDefinition/></bpmn:boundaryEvent>'
    meanwhile += f'<bpmn:task id="w">{WRITES % "=vars.b"}</bpmn:task><bpmn:sequenceFlow id="g" sourceRef="b" targetRef="w"/>'
    assert "no" in after_yes(tmp_path, extra=meanwhile)


def test_no_way_is_left_once_every_answer_has_its_own(tmp_path: Path) -> None:
    form = '<bpmn:extensionElements><uipath:input>"outcomes":[%s]</uipath:input>%s</bpmn:extensionElements>'
    ways = [("s", "ask", ""), ("ask", "x", ""), ("x", "keep", "%s"), ("x", "back", "%s"), ("x", "lost", "")]

    def lost(buttons: tuple[str, ...], first: str, second: str, source: str = "=Action") -> bool:
        flows = "".join(
            f'<bpmn:sequenceFlow id="f{i}" sourceRef="{a}" targetRef="{b}">'
            + (f"<bpmn:conditionExpression>=js:vars.a == {(first, second)[i - 2]}</bpmn:conditionExpression>" if cond else "")
            + "</bpmn:sequenceFlow>"
            for i, (a, b, cond) in enumerate(ways)
        )
        named = ",".join('{"name":"%s"}' % button for button in buttons)
        task = f'<bpmn:userTask id="ask">{form % (named, WRITES[len("<bpmn:extensionElements>") : -len("</bpmn:extensionElements>")] % source)}</bpmn:userTask>'
        boxes = '<bpmn:startEvent id="s"/><bpmn:exclusiveGateway id="x"/><bpmn:task id="keep"/><bpmn:task id="back"/><bpmn:endEvent id="lost"/>'
        return "lost" in graph(tmp_path, boxes + task + flows).all()

    assert not lost(("keep", "send back"), '"keep"', '"send back"')
    assert lost(("keep", "send back", "ask the supplier"), '"keep"', '"send back"')
    assert lost(("keep", "send back"), '"keep"', '"send back"', source="=result.a")
    assert not lost((), "true", "false", source="=result.a")
    assert lost((), "1", "2", source="=result.a")


def test_an_and_settles_both_sides_and_an_or_neither(tmp_path: Path) -> None:
    both = [("a", "no", True), ("n", "3", True)]
    assert _settled('=js:vars.a == "no" && vars.n == 3') == (both, True)
    assert _settled('=js:vars.a == "no" && vars.n < 3') == ([both[0], ("n", ">=3", False)], True)
    assert _settled('=js:vars.a == "no" && vars.n < vars.m') == (both[:1], False)
    assert _settled("=js:vars.r.n > 1.0") == ([("r.n", ">1", True)], True)
    for cond in ('=js:vars.a == "no" || vars.n == 3', '=js:!(vars.a == "no" && vars.n == 3)', "=js:vars.n < vars.m"):
        assert _settled(cond) == ([], False)


def test_an_event_goes_by_its_message_and_the_handler_it_starts(tmp_path: Path) -> None:
    path = tmp_path / "x.bpmn"
    start = '<bpmn:startEvent id="s" name="%s"><bpmn:messageEventDefinition messageRef="m"/></bpmn:startEvent>'
    body = start % "A new delivery note is put on the DeliveryNotes" + (
        '<bpmn:subProcess id="h" name="The booking is cancelled" triggeredByEvent="true">'
        '<bpmn:startEvent id="c"><bpmn:messageEventDefinition/></bpmn:startEvent></bpmn:subProcess>'
    )
    message = '<bpmn:message id="m" name="a note on the DeliveryNotes queue"/>'
    path.write_text(HEAD + body + TAIL.replace("</bpmn:definitions>", message + "</bpmn:definitions>"), encoding="utf-8")
    q = Process(Graph(path), [], "")
    assert q.start(name="queue") and "cancelled" in q.called_for("c") and "cancelled" not in q.called_for("s")


def test_the_number_goes_back_when_the_office_booked_it_too(tmp_path: Path) -> None:
    text = (BUILT / "pallet" / "right.bpmn").read_text(encoding="utf-8")
    q = read_process(BUILT / "pallet" / "right.bpmn")[0]
    office = next(i for i in q.F("HITL") if re.search("office|phone|call", q.n[i]["name"], re.I))
    old = f'sourceRef="{office}" targetRef="{q.next(office)[0]}"'
    assert text.count(old) == 1
    path = tmp_path / "DamagedPallets.bpmn"
    path.write_text(text.replace(old, f'sourceRef="{office}" targetRef="stops"').replace("</bpmn:process>", '<bpmn:endEvent id="stops"/></bpmn:process>'), encoding="utf-8")
    assert "b: also when the office booked it" in missed("pallet", path)


# the food is bought and the stage stays open, so the number can still change
WAIT_IN_STAGE = (
    'sourceRef="buyTheFood" targetRef="untilFoodBought_end" />',
    'sourceRef="buyTheFood" targetRef="later" /><bpmn:sequenceFlow id="l" sourceRef="later" targetRef="untilFoodBought_end" />'
    '<bpmn:intermediateCatchEvent id="later" name="1 day"><bpmn:timerEventDefinition><bpmn:timeDuration>P1D</bpmn:timeDuration>'
    "</bpmn:timerEventDefinition></bpmn:intermediateCatchEvent>",
)
# another right way to do it, what to break in it, and the need that then goes unmet
OTHER_WAYS = [
    ("catering", "right-record-apart", "<bpmn:script>return true<", "<bpmn:script>return vars.guests &gt; 40<", "b: no change once the food is bought"),
    ("leads", "right-limit-in-script", "vars.calls &gt;= 3", "vars.calls &gt;= 5", "b: three calls at most"),
    ("address", "right-rest-to-person", "bad", "good", "b: only unsure ones go to a person"),
    ("van", "right-two-price-emails", 'name="Email customer that we can&apos;t help"', 'name="Email customer the price"', "b: a no gives another email than the price"),
    ("catering", "right-stage-until-bought", *WAIT_IN_STAGE, "b: no change once the food is bought"),
    ("catering", "right-one-cancellation", "vars.bought == true", "vars.bought != true", "b: cancelling before that is free and ends it"),
    ("catering", "right-button-bought", 'vars.food == "bought"', 'vars.guests == "bought"', "b: no change once the food is bought"),
    ("solar", "right-limit-in-script", "vars.amountIn &gt; vars.limit", "vars.amountIn == vars.limit", "b: the amount is compared with the limit itself, as a size"),
    ("euros", "right-when-it-holds-a-rate", "vars.hasRate == true", "vars.hasRate == false", "b: the last rate is used only then"),
    ("clinic", "right-wait-beside-the-nurse", "vars.nurseDone != true", "vars.nurseDone == true", "b: the doctor is paged after 10 minutes"),
    ("jobad", "right-wish-in-description", "vars.changes", "vars.jobTitle", "d: the agent is told what should change"),
    ("bewerbung", "right-answer-in-stage", 'vars.antwort == "Zusage"', 'vars.antwort != "Absage"', "b: ten days without an answer ends it, with nothing in the calendar"),
]  # fmt: skip


@pytest.mark.parametrize(("request_name", "built", "right", "wrong", "need"), OTHER_WAYS)
def test_another_right_way_is_met_and_its_broken_copy_is_not(
    request_name: str, built: str, right: str, wrong: str, need: str, tmp_path: Path
) -> None:
    path = BUILT / request_name / f"{built}.bpmn"
    assert missed(request_name, path) == []
    text = path.read_text(encoding="utf-8")
    assert right in text
    broken = tmp_path / f"{REQUESTS[request_name][0]}.bpmn"
    broken.write_text(text.replace(right, wrong), encoding="utf-8")
    saved = path.with_suffix(".result.json")
    if saved.exists():
        shutil.copy(saved, broken.with_suffix(".result.json"))
    assert missed(request_name, broken) == [need]


def test_goods_that_go_back_are_no_sap_step_unless_sap_is_named(tmp_path: Path) -> None:
    text = (BUILT / "delivery" / "right.bpmn").read_text(encoding="utf-8")
    old = 'sourceRef="decisionIsSendBack" targetRef="markNoteHandled"'
    assert text.count(old) == 1
    step = (
        '<bpmn:sendTask id="back" name="%s"><bpmn:extensionElements><uipath:activity><uipath:type value="Intsvc.ActivityExecution"/>'
        '</uipath:activity></bpmn:extensionElements></bpmn:sendTask><bpmn:sequenceFlow id="b" sourceRef="back" targetRef="markNoteHandled"/>'
    )
    text = text.replace(old, 'sourceRef="decisionIsSendBack" targetRef="back"').replace("</bpmn:process>", step + "</bpmn:process>")
    path = tmp_path / "DeliveryNotes.bpmn"
    path.write_text(text.replace("%s", "Send goods back"), encoding="utf-8")
    assert missed("delivery", path) == []
    path.write_text(text.replace("%s", "Book the goods back in SAP"), encoding="utf-8")
    assert "b: when SAP is down, the note waits instead of failing, at every SAP step" in missed("delivery", path)


@pytest.mark.parametrize(
    ("request_name", "name", "other"),
    [
        ("bewerbung", "Einmal nachfassen", "Fasse einmal per E-Mail nach"),
        ("bewerbung", "Einmal nachfassen", "Schreibt der Person noch einmal per E-Mail"),
        ("fines", "Look up car owner", "Find who owns the car"),
        ("catering", "Work out buying date", "Accept the order"),
    ],
)
def test_a_step_may_say_it_in_other_words(request_name: str, name: str, other: str, tmp_path: Path) -> None:
    text = (BUILT / request_name / "right.bpmn").read_text(encoding="utf-8")
    assert f'name="{name}"' in text
    path = tmp_path / "Other.bpmn"
    path.write_text(text.replace(f'name="{name}"', f'name="{other}"'), encoding="utf-8")
    assert missed(request_name, path) == []


ANOTHER_WAY = [
    ("portrait", "right-cancel-beside"),
    ("backup", "right-late-goes-on"),
    ("taller", "right-reception-reads"),
    ("euros", "right-when-it-answered"),
    ("euros", "right-when-it-holds-a-rate"),
    ("euros", "right-when-it-is-not-missing"),
    ("unpaid", "right-stopped-from-anywhere"),
    ("press", "right-form-again"),
    ("privacy", "right-deadline-beside"),
    ("kundsvar", "right-looks-every-day"),
    ("customs", "right-turned-down-as-error"),
    ("customs", "right-handed-in-again"),
    ("accounts", "right-closed-after-the-join"),
    ("paint", "right-three-tests-drawn"),
    ("paint", "right-tested-again"),
]


@pytest.mark.parametrize(("request_name", "built"), ANOTHER_WAY)
def test_another_way_to_build_it(request_name: str, built: str) -> None:
    """A cancellation is no reply to the picture; a robot that is late is still waited for, also on the second try."""
    assert missed(request_name, BUILT / request_name / f"{built}.bpmn") == []


TURNED_ROUND = [
    # leaves the loop after a correction that customs hasn't seen
    (
        "customs", "right-handed-in-again", 'vars.resultValue.status == "accepted"', 'vars.resultValue.status != "accepted"',
        "b: nothing is final before the robot handed in the corrected one",
    ),
    # leaves it after the pigment, without another test
    ("paint", "right-tested-again", "vars.tests &gt;= 3", "vars.tests &gt;= 1", "b: above that, pigment and then another test"),
    # saves a rate only when none came
    (
        "euros", "right-when-it-is-not-missing", "(vars.latest == null || vars.latest.length === 0)", "vars.latest != null",
        "b: every new rate is saved",
    ),
    (
        "euros", "right-when-it-is-not-missing", "(vars.latest == null || vars.latest.length === 0)", "!(vars.latest == null)",
        "b: every new rate is saved",
    ),
    (
        "euros", "right-when-it-is-not-missing", "(vars.latest == null || vars.latest.length === 0)", "vars.latest == null &amp;&amp; vars.amount &gt; 100",
        "b: every new rate is saved",
    ),
    (
        "euros", "right-when-it-is-not-missing", "(vars.latest == null || vars.latest.length === 0)", "vars.latest.error == null",
        "b: every new rate is saved",
    ),
]  # fmt: skip


@pytest.mark.parametrize(("request_name", "built", "right", "wrong", "need"), TURNED_ROUND)
def test_a_choice_that_goes_the_wrong_way(tmp_path: Path, request_name: str, built: str, right: str, wrong: str, need: str) -> None:
    text = (BUILT / request_name / f"{built}.bpmn").read_text(encoding="utf-8")
    assert text.count(right) == 1
    path = tmp_path / f"{built}.bpmn"
    path.write_text(text.replace(right, wrong), encoding="utf-8")
    assert need in missed(request_name, path)


def test_only_the_payment_counts_as_the_payment(tmp_path: Path) -> None:
    text, changed = re.subn("payment in Xero", "address change in CRM", (BUILT / "unpaid" / "right-stopped-from-anywhere.bpmn").read_text(encoding="utf-8"), flags=re.I)
    assert changed
    path = tmp_path / "UnpaidInvoices.bpmn"
    path.write_text(text, encoding="utf-8")
    assert "e: waits for the payment itself, or keeps looking for it" in missed("unpaid", path)


def test_the_amount_of_an_open_step_can_stand_in_its_notes(tmp_path: Path) -> None:
    need = "b: a no costs the inspection and nothing is repaired"
    text = (BUILT / "taller" / "right-reception-reads.bpmn").read_text(encoding="utf-8")
    path = tmp_path / "ReparacionCoches.bpmn"
    path.write_text(text.replace("cobra 40 euros de la", "cobra la").replace("Cobra40EurosDe", "CobraLa"), encoding="utf-8")
    assert missed("taller", path) == [need]
    path.with_suffix(".result.json").write_text('{"ask": "Recepción cobra la revisión: a connection (importe 40, moneda EUR)"}', encoding="utf-8")
    assert missed("taller", path) == []


def test_the_notes_of_a_call_can_be_a_task_of_their_own(tmp_path: Path) -> None:
    built = BUILT / "leads" / "right-notes-apart.bpmn"
    assert missed("leads", built) == []
    path = tmp_path / "LeadCalls.bpmn"
    asked = re.compile(r"&quot;direction&quot;:\s*&quot;(output|inOut)&quot;|\"direction\":\s*\"(output|inOut)\"")
    text, changed = asked.subn("&quot;direction&quot;: &quot;input&quot;", built.read_text(encoding="utf-8"))
    assert changed
    path.write_text(text, encoding="utf-8")
    assert missed("leads", path) == ["d: the sales person can write down what was said"]


HEAD = (
    '<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" xmlns:uipath="http://uipath.org/schema/bpmn">'
    '<bpmn:process id="p">'
)
TAIL = "</bpmn:process></bpmn:definitions>"


def graph(tmp_path: Path, body: str, lenient: bool = False) -> Graph:
    path = tmp_path / "x.bpmn"
    path.write_text(HEAD + body + TAIL, encoding="utf-8")
    return Graph(path, lenient=lenient)


def test_a_box_that_names_its_connector_is_that_app(tmp_path: Path) -> None:
    box = '<bpmn:task id="a" name="Send digest (uipath-salesforce-slack / send-message-to-channel, unresolved)"/>'
    assert graph(tmp_path, box).n["a"]["type"] == "Intsvc.ActivityExecution"


def test_a_plain_box_is_no_element_but_still_does_its_work(tmp_path: Path) -> None:
    box = '<bpmn:sendTask id="a" name="Email the customer"/><bpmn:userTask id="b" name="Look at the shoes"/>'
    assert [x["type"] for x in graph(tmp_path, box).n.values()] == [None, None]
    assert [x["type"] for x in graph(tmp_path, box, lenient=True).n.values()] == ["Intsvc.ActivityExecution", "Actions.HITL"]


def test_an_open_step_counts_by_its_name(tmp_path: Path) -> None:
    empty = '<bpmn:extensionElements><uipath:mapping><uipath:type value="BPMN.Variables"/>%s</uipath:mapping></bpmn:extensionElements>'
    names = {
        "key": "Refund through Stripe (uipath-stripe-stripe / create-refund, unresolved)",
        "app": "Refund at Adyen (no Adyen connector set up)",
        "undecided": "Refund the customer (system not decided yet)",
        "sets": "Refund refused",
    }
    sets = empty % '<uipath:output name="x" source="=js:1" var="x"/>'
    box = "".join(f'<bpmn:task id="{i}" name="{name}">{sets}</bpmn:task>' for i, name in names.items())
    box += f'<bpmn:task id="bare" name="Refund">{empty % ""}</bpmn:task>'
    strict, lenient = graph(tmp_path, box), graph(tmp_path, box, lenient=True)
    assert strict.find(r"^Intsvc\.ActivityExecution", "refund") == ["key", "app"]
    assert lenient.find(r"^Intsvc\.ActivityExecution", "refund") == ["key", "app", "undecided", "bare"]


def test_an_event_that_names_its_connector_waits_for_that_app(tmp_path: Path) -> None:
    event = '<bpmn:startEvent id="s" name="New permit (uipath-bamboohr-bamboohr)"><bpmn:messageEventDefinition/></bpmn:startEvent>'
    assert "Wait for connector" in graph(tmp_path, event).n["s"]["name"]


def test_size_counts_boxes_events_and_choices_but_no_joins(tmp_path: Path) -> None:
    body = (
        '<bpmn:startEvent id="s"/><bpmn:exclusiveGateway id="g"/><bpmn:task id="a"/><bpmn:task id="b"/>'
        '<bpmn:exclusiveGateway id="j"/><bpmn:subProcess id="u"><bpmn:task id="c"/></bpmn:subProcess><bpmn:endEvent id="e"/>'
    )
    arrows = ["s g", "g a", "g b", "a j", "b j", "j u", "u e"]
    body += "".join(
        f'<bpmn:sequenceFlow id="f{i}" sourceRef="{x.split()[0]}" targetRef="{x.split()[1]}"/>' for i, x in enumerate(arrows)
    )
    assert size(graph(tmp_path, body)) == 7


def test_the_right_and_the_wrong_process_can_be_read(tmp_path: Path) -> None:
    for path in BUILT.glob("*/*.bpmn"):
        assert size(read_process(path)[0].g) >= 4


def loop(number: int, inner: str = "", own: str = "", one_by_one: bool = False) -> str:
    """A "for each" that sets a total and reads it in its next step."""
    held = f'<bpmn:extensionElements><uipath:variables>{own}</uipath:variables></bpmn:extensionElements>'
    items = f'<bpmn:extensionElements><uipath:loopCharacteristics inputElement="iterator[{number}]"/></bpmn:extensionElements>'
    many = f'<bpmn:multiInstanceLoopCharacteristics isSequential="{str(one_by_one).lower()}">{items}</bpmn:multiInstanceLoopCharacteristics>'
    sets = '<bpmn:extensionElements><uipath:mapping><uipath:output source="=result.response" var="total"/></uipath:mapping></bpmn:extensionElements>'
    steps = f'<bpmn:scriptTask name="Add up">{sets}</bpmn:scriptTask><bpmn:scriptTask name="Use"><bpmn:script>return vars.total</bpmn:script></bpmn:scriptTask>'
    return f'<bpmn:subProcess name="For each order">{held}{many}{steps}{inner}</bpmn:subProcess>'


TOTAL = '<uipath:inputOutput id="total" name="total"/>'


@pytest.mark.parametrize(
    ("body", "fault"),
    [
        (loop(0, own=TOTAL), None),
        (loop(0, one_by_one=True), None),
        (loop(0), "overwrite each other's total"),
        (loop(0, own=TOTAL) + loop(0, own=TOTAL), None),
        (loop(0, own=TOTAL) + loop(1, own=TOTAL), "iterator[1] with 0 loops"),
        (loop(0, own=TOTAL, inner=loop(1, own=TOTAL)), None),
        (loop(0, own=TOTAL, inner=loop(0, own=TOTAL)), "iterator[0] with 1 loops"),
    ],
)
def test_a_loop_that_goes_wrong_when_it_runs(tmp_path: Path, body: str, fault: str | None) -> None:
    path = tmp_path / "x.bpmn"
    path.write_text(HEAD + body + TAIL, encoding="utf-8")
    faults = loop_faults(path)
    assert faults == [] if fault is None else len(faults) == 1 and fault in faults[0]


def then(source: str, own: str = "", resets: str = "", one_by_one: bool = False) -> str:
    """Each item sets ``total``, and a step after the loop reads it."""
    held = f"<bpmn:extensionElements><uipath:variables>{own}</uipath:variables></bpmn:extensionElements>"
    many = f'<bpmn:multiInstanceLoopCharacteristics isSequential="{str(one_by_one).lower()}"/>'
    sets = lambda s: f"<bpmn:extensionElements><uipath:mapping><uipath:output source='{s}' var='total'/></uipath:mapping></bpmn:extensionElements>"  # noqa: E731
    return (
        f'<bpmn:subProcess id="loop" name="For each order">{held}{many}<bpmn:scriptTask id="one">{sets(source)}</bpmn:scriptTask></bpmn:subProcess>'
        f'<bpmn:scriptTask id="next">{resets and sets(resets)}</bpmn:scriptTask>'
        '<bpmn:scriptTask id="use"><bpmn:script>return vars.total</bpmn:script></bpmn:scriptTask>'
        '<bpmn:sequenceFlow sourceRef="loop" targetRef="next" id="f1"/><bpmn:sequenceFlow sourceRef="next" targetRef="use" id="f2"/>'
    )


@pytest.mark.parametrize(
    ("body", "lost"),
    [
        (then("=result.response"), True),
        (then("=js:iterator[0].item.name"), True),
        (then("=js:true"), False),  # whoever writes it last, it is the same
        (then('=js:"some went wrong"'), False),
        (then("=result.response", one_by_one=True), False),
        (then("=result.response", own=TOTAL), False),
        (then("=result.response", resets="=js:0"), False),
    ],
)
def test_what_a_loop_leaves_behind(tmp_path: Path, body: str, lost: bool) -> None:
    path = tmp_path / "x.bpmn"
    path.write_text(HEAD + body + TAIL, encoding="utf-8")
    assert [f for f in loop_faults(path) if "last one left" in f] == loop_faults(path)
    assert bool(loop_faults(path)) == lost


PRESSED = '<uipath:output name="review" source="=Action" var="review"/><uipath:output name="score" source="=score" var="typed"/>'


@pytest.mark.parametrize(("body", "fault"), [
    (PRESSED + '<uipath:output name="total" source="=js:vars.total + vars.review.score" var="total"/>', "review.score holds nothing"),
    (PRESSED + '<uipath:output name="total" source="=js:vars.total + vars.typed" var="total"/>', None),
    (PRESSED + "<bpmn:conditionExpression>=js:vars.review.toLowerCase() == 'yes'</bpmn:conditionExpression>", None),
    (PRESSED.replace('"=Action"', '"=response"') + '<uipath:output name="total" source="=js:vars.review.score" var="total"/>', None),
])  # fmt: skip
def test_a_button_holds_nothing_the_person_typed(tmp_path: Path, body: str, fault: str | None) -> None:
    path = tmp_path / "x.bpmn"
    path.write_text(HEAD + body + TAIL, encoding="utf-8")
    faults = answer_faults(path)
    assert faults == [] if fault is None else len(faults) == 1 and fault in faults[0]


@pytest.mark.parametrize(("name", "advises"), [("Sort message, no medical advice", False), ("Sort message and give medical advice", True)])
def test_an_agent_that_gives_no_advice_may_say_so(tmp_path: Path, name: str, advises: bool) -> None:
    path = tmp_path / "PatientMessages.bpmn"
    path.write_text((BUILT / "clinic" / "right.bpmn").read_text(encoding="utf-8").replace('name="Sort message"', f'name="{name}"'), encoding="utf-8")
    assert ("b: no agent answers the patient" in missed("clinic", path)) is advises
