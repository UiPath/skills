"""Each change done right, in one or two ways, and then with one thing wrong."""

from __future__ import annotations

import copy
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

TASKS = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(TASKS), str(TASKS / "changes")]

from _change_checks.changes import ASK, CHANGES, RECORD, F, S, judge  # noqa: E402
from _change_checks.check_change import original  # noqa: E402
from _change_checks.kept import nodes, picture  # noqa: E402

NS = {
    "bpmn": "http://www.omg.org/spec/BPMN/20100524/MODEL", "uipath": "http://uipath.org/schema/bpmn", "bpmndi": "http://www.omg.org/spec/BPMN/20100524/DI",
    "dc": "http://www.omg.org/spec/DD/20100524/DC", "di": "http://www.omg.org/spec/DD/20100524/DI", "xsi": "http://www.w3.org/2001/XMLSchema-instance",
}  # fmt: skip


def xml(text: str) -> ET.Element:
    return ET.fromstring(f"<x {' '.join(f'xmlns:{k}={v!r}' for k, v in NS.items())}>{text}</x>")[0]


class Edit:
    def __init__(self, change: str):
        self.change = change
        self.before = original(CHANGES[change][0])
        self.after = copy.deepcopy(self.before)
        self.count = 0

    def _parent(self, i: str) -> ET.Element:
        return next(p for p in self.after.iter() for c in p if c.get("id") == i or c.get("bpmnElement") == i)

    def add(self, i: str, kind: str, name: str = "", inside: str = "", attributes: str = "", at: tuple[int, int] = (0, 0), beside: str = "") -> Edit:
        """A new step, in the same scope as ``beside``."""
        self._parent(beside or next(iter(nodes(self.after)))).append(xml(f'<bpmn:{kind} id="{i}" name="{name}" {attributes}>{inside}</bpmn:{kind}>'))
        plane = next(e for e in self.after.iter() if e.tag.endswith("BPMNPlane"))
        plane.append(xml(f'<bpmndi:BPMNShape id="{i}_di" bpmnElement="{i}"><dc:Bounds x="{at[0]}" y="{at[1]}" width="50" height="50"/></bpmndi:BPMNShape>'))
        return self

    def line(self, a: str, b: str, when: str = "", left: bool = False) -> Edit:
        self.count += 1
        i = f"New_{self.count}"
        condition = f"<bpmn:conditionExpression>{when}</bpmn:conditionExpression>" if when else ""
        self._parent(a).append(xml(f'<bpmn:sequenceFlow id="{i}" sourceRef="{a}" targetRef="{b}">{condition}</bpmn:sequenceFlow>'))
        next(e for e in self.after.iter() if e.tag.endswith("BPMNPlane")).append(xml(f'<bpmndi:BPMNEdge id="{i}_di" bpmnElement="{i}"/>'))
        if left:
            nodes(self.after)[a].set("default", i)
        return self

    def _flow(self, a: str, b: str) -> ET.Element:
        return next(e for e in self.after.iter() if e.get("sourceRef") == a and e.get("targetRef") == b)

    def drop(self, i: str) -> Edit:
        for ref in [i, f"{i}_di"]:
            for p in list(self.after.iter()):
                for c in list(p):
                    if c.get("id") == ref or c.get("bpmnElement") == i:
                        p.remove(c)
        return self

    def cut(self, a: str, b: str) -> Edit:
        return self.drop(self._flow(a, b).get("id"))

    def to(self, a: str, b: str, c: str) -> Edit:
        """The line from ``a`` to ``b`` now goes to ``c``, with its name and condition."""
        self._flow(a, b).set("targetRef", c)
        return self

    def write(self, i: str, old: str, new: str) -> Edit:
        """Replaces a piece of text wherever step, binding or note ``i`` holds it."""
        found = 0
        for e in (e for x in self.after.iter() if x.get("id") == i for e in x.iter()):
            for key, value in e.attrib.items():
                if old in value and key != "id":
                    e.set(key, value.replace(old, new))
                    found += 1
            if old in (e.text or ""):
                e.text = e.text.replace(old, new)
                found += 1
        assert found, f"{old!r} isn't in {i}"
        return self

    def missed(self) -> list[str]:
        return [need for need, met in judge(self.change, self.before, self.after)[0] if not met]

    def changed(self) -> list[str]:
        return judge(self.change, self.before, self.after)[1]


def person(buttons: str, var: str) -> str:
    form = '{"fields": [], "outcomes": [' + ", ".join(f'{{"name": "{b}"}}' for b in buttons.split("|")) + "]}"
    return (
        '<bpmn:extensionElements><uipath:activity><uipath:type value="Actions.HITL"/><uipath:context>'
        f'<uipath:input name="__hitlFormSchema"><![CDATA[{form}]]></uipath:input></uipath:context>'
        '<uipath:input name="HitlTaskArguments" target="bodyField">{"supplier": "=vars.supplierName"}</uipath:input>'
        f'<uipath:output name="decision" source="=Action" var="{var}"/></uipath:activity></bpmn:extensionElements>'
    )


def sets(var: str, value: str) -> str:
    return (
        '<bpmn:extensionElements><uipath:mapping><uipath:type value="BPMN.Variables"/>'
        f'<uipath:output name="{var}" source="=js:&quot;{value}&quot;" var="{var}"/></uipath:mapping></bpmn:extensionElements>'
    )


def timer(kind: str, value: str) -> str:
    return f"<bpmn:timerEventDefinition><bpmn:{kind}>{value}</bpmn:{kind}></bpmn:timerEventDefinition>"


APP = '<bpmn:extensionElements><uipath:tags><uipath:tag key="unboundType">Intsvc.ActivityExecution</uipath:tag></uipath:tags></bpmn:extensionElements>'
REJECT = "Activity_4avcnyj"


def second_yes(limit: str = "&gt; 250000", no: str = REJECT, asks: str = "Approve|Reject") -> Edit:
    e = Edit("second_yes").add("big", "exclusiveGateway", "Over 250,000?").add("cfo", "userTask", "CFO decides", person(asks, "cfoDecision"))
    e.add("cfoYes", "exclusiveGateway", "CFO agrees?").to(S["route"], S["erp"], "big")
    e.line("big", "cfo", f"=js:vars.yearlySpend {limit}").line("big", S["erp"], left=True)
    return e.line("cfo", "cfoYes").line("cfoYes", S["erp"], '=js:vars.cfoDecision == "Approve"').line("cfoYes", no, left=True)


def fewer_buttons(name: str = "No answer in 10 days", time: str = "P10D") -> Edit:
    e = Edit("fewer_buttons").cut(S["route"], S["details"]).cut(S["details"], S["buyer"]).drop(S["details"])
    e.write(S["buyer"], ',{"id":"ask-for-more","name":"Ask for more","type":"string","isPrimary":false,"action":"Continue"}', "")
    return e.write(S["late"], "No answer in 5 days", name).write(S["late"], "P5D", time)


def settings(note: str = "50", shows: str = '"score":"=vars.creditScore",') -> Edit:
    e = Edit("settings").write("b0qwz3", "Shared/Purchasing", "Shared/Finance").write("bp1uu4", "Shared/Purchasing", "Shared/Finance")
    e.write(S["risk"], "score < 40", "score < 50")
    e.write(S["buyer"], '{"supplier":"=vars', "{" + shows + '"supplier":"=vars')
    return e.write(next(x.get("id") for x in e.after.iter() if x.tag.endswith("textAnnotation")), "40", note)


def on_leave(test: str = "iterator[0].item.onLeave") -> Edit:
    e = Edit("on_leave").add("away", "exclusiveGateway", "On leave?", beside=ASK).add("skip", "endEvent", "On leave", beside=ASK)
    e.to("collectCertificate_start", ASK, "away")
    return e.line("away", "skip", f"=js:{test}").line("away", ASK, left=True)


def on_leave_filtered() -> Edit:
    return Edit("on_leave").write("forEachPerson", "=js:vars.people.list", "=js:vars.people.list.filter(p => !p.onLeave)")


def deadlines(after: tuple[str, str] = ("checkIsAccept", RECORD), late: str = "P35D", again: str = "R/P7D") -> Edit:
    a, b = after
    e = Edit("deadlines").write("onTimeout21Days", "P21D", late).write("onTimeout21Days", "21 days", "5 weeks")
    e.write("every4Days", "R/P4D", again).write("every4Days", "4 days", "week")
    e.add("office", "sendTask", "Tell site office", APP, beside=ASK).to(a, b, "office")
    return e.line("office", b)


def at_once(join: str = "parallelGateway") -> Edit:
    e = Edit("at_once").add("both", "parallelGateway").add("joined", join)
    e.to(F["register"], F["photos"], "both").line("both", F["photos"]).line("both", F["carrier"]).cut(F["photos"], F["carrier"])
    return e.line(F["photos"], "joined").to(F["carrier"], F["assess"], "joined").line("joined", F["assess"])


def more_proof(back: str = "", time: str = "P14D") -> Edit:
    e = Edit("more_proof").add("first", "eventBasedGateway").add("proof", "intermediateCatchEvent", "More proof", "<bpmn:messageEventDefinition/>")
    e.add("late", "intermediateCatchEvent", "14 days", timer("timeDuration", time)).to(F["tell"], F["down"], "first")
    return e.line("first", "proof").line("first", "late").line("proof", back or F["assess"]).line("late", F["down"])


def more_proof_on_a_wait() -> Edit:
    e = Edit("more_proof").add("proof", "receiveTask", "Wait for more proof", APP)
    e.add("late", "boundaryEvent", "14 days", timer("timeDuration", "P2W"), 'attachedToRef="proof"').to(F["tell"], F["down"], "proof")
    return e.line("proof", F["assess"]).line("late", F["down"])


def more_proof_decided_in_a_second_step(var: str = "assessment") -> Edit:
    e = Edit("more_proof").add("again", "userTask", "Assessor looks at new proof", person("Accept|Turn down", var))
    e.add("first", "eventBasedGateway").add("proof", "intermediateCatchEvent", "More proof", "<bpmn:messageEventDefinition/>")
    e.add("late", "intermediateCatchEvent", "14 days", timer("timeDuration", "P14D")).add("agreed", "exclusiveGateway", "Accepted now?")
    e.to(F["tell"], F["down"], "first").line("first", "proof").line("first", "late").line("late", F["down"]).line("proof", "again")
    return e.line("again", "agreed").line("agreed", F["rules"], '=js:vars.assessment == "Accept"').line("agreed", F["down"], left=True)


def drop_and_move() -> Edit:
    e = Edit("drop_and_move").cut(F["settled"], F["survey"]).cut(F["survey"], F["warehouse"]).drop(F["survey"])
    return e.cut(F["warehouse"], F["archive"]).line(F["settled"], F["archive"]).to(F["gw"], F["rules"], F["warehouse"]).line(F["warehouse"], F["rules"])


@pytest.mark.parametrize("edit", [
    second_yes, lambda: second_yes(asks="Yes|No").write("cfo", '"No"', '"Reject"').write("cfo", '"Yes"', '"Approve"'), fewer_buttons, settings, on_leave, on_leave_filtered,
    deadlines, lambda: deadlines((RECORD, "collectCertificate_end"), "P5W", "R/P1W"), at_once, more_proof, more_proof_on_a_wait, more_proof_decided_in_a_second_step,
    drop_and_move,
])  # fmt: skip
def test_right(edit):
    e = edit()
    assert e.missed() == []
    assert e.changed() == []


WRONG = [
    (lambda: second_yes(limit="&gt; 25000"), "below the limit nobody else is asked"),
    (lambda: second_yes(limit="&gt;= 250000"), "at exactly 250,000 nobody else is asked"),
    (lambda: second_yes(no="Event_41zmbmv"), "a no from the CFO sets the status like any other rejection"),
    (lambda: second_yes(asks="Done"), "a second person decides, with a way to say no"),
    (lambda: second_yes().write("cfo", "supplierName", "status"), "the CFO sees which supplier it is"),
    (lambda: fewer_buttons(name="No answer in 5 days"), "the deadline isn't still called five days"),
    (lambda: fewer_buttons(time="P5D"), "compliance has ten days"),
    (lambda: Edit("fewer_buttons"), "nothing asks for more details any more"),
    (lambda: settings(note="40"), "the note on the picture says the new limit"),
    (lambda: settings(shows=""), "the buyer sees the credit score"),
    (lambda: on_leave("vars.people.list[0].onLeave"), "someone on leave isn't asked, the others are"),
    (lambda: deadlines(("collectCertificate_start", ASK)), "it comes once, after HR accepted"),
    (lambda: deadlines(again="P7D"), "the reminder comes every week"),
    (lambda: at_once("exclusiveGateway"), "the assessor decides once, when both are there"),
    (lambda: more_proof(back=F["rules"]), "with new proof the assessor decides again"),
    (lambda: more_proof_decided_in_a_second_step("secondAssessment"), "a claim accepted the second time is settled like any other"),
    (lambda: more_proof(time="P10D"), "the customer has 14 days"),
    (lambda: drop_and_move().to(F["gw"], F["warehouse"], F["rules"]), "the warehouse hears it before anything else happens to an accepted claim"),
    (lambda: Edit("second_yes").add("cfo", "userTask", "CFO decides", person("Approve|Reject", "cfoDecision")).to(S["buyer"], S["route"], "cfo").line("cfo", S["route"]),
        "the CFO isn't asked when the buyer said no"),
    (lambda: fewer_buttons().to(S["route"], S["erp"], REJECT), "approve and reject still lead where they did"),
    (lambda: settings().write(S["risk"], "score < 50", "score < 60"), "a score of 55 doesn't"),
    (lambda: on_leave("true"), "with nobody on leave everyone is asked"),
    (lambda: at_once().to(F["register"], "both", F["photos"]), "both come after the claim is registered"),
    (lambda: at_once().to(F["gw"], F["rules"], F["down"]), "an accepted claim still ends as settled"),
    (lambda: at_once().to(F["gw"], F["tell"], F["rules"]), "one that is turned down still ends that way"),
    (lambda: more_proof().to("late", F["down"], F["assess"]), "with no proof the claim stays turned down"),
    (lambda: more_proof().to(F["gw"], F["tell"], "first"), "the customer hears that the claim was turned down"),
    (lambda: more_proof().to(F["gw"], F["rules"], "first"), "a claim accepted at once doesn't wait"),
    (lambda: drop_and_move().to(F["gw"], F["tell"], F["warehouse"]), "a claim that is turned down doesn't release the goods"),
    (lambda: drop_and_move().to(F["rules"], F["due"], F["settled"]), "the claim is still paid, charged, archived and settled"),
    (lambda: drop_and_move().cut(F["due"], F["settled"]), "with nothing due it still finishes"),
]  # fmt: skip


@pytest.mark.parametrize("edit, need", WRONG)
def test_wrong(edit, need):
    assert need in edit().missed()


def test_every_need_is_missed_by_some_process():
    for change, (process, _, needs) in CHANGES.items():
        before = original(process)
        caught = {need for need, met in needs(before, before) if not met} | {need for _, need in WRONG}
        assert {need for need, _ in needs(before, before)} <= caught, change


@pytest.mark.parametrize("damage, fault", [
    (lambda e: e.write(S["buyer"], "Expected spend per year", "Spend"), "'Buyer decides' is set up differently: __hitlFormSchema"),
    (lambda e: e.cut("Activity_dy9yzuk", "Activity_wxxzcxt"), "the line from 'Mark as active' to 'Send welcome message' is gone"),
    (lambda e: e.write("Flow_ovw4x7a", '"high"', '"medium"'), "the line from 'High risk?' to 'Compliance reviews supplier' has another name or condition"),
    (lambda e: e.drop("reminders"), "the variable 'reminders' is gone or different"),
    (lambda e: e.write("bp1uu4", "Shared/Purchasing", "Shared"), "the connection or resource 'folderPath' is gone or different"),
    (lambda e: e.line(S["compliance"], S["erp"]), "a line from 'Compliance reviews supplier' to 'Create supplier in ERP' is new"),
    (lambda e: e.drop(next(x.get("id") for x in e.after.iter() if x.tag.endswith("textAnnotation"))), "a note on the picture is gone or different"),
])  # fmt: skip
def test_what_nobody_asked_for(damage, fault):
    assert fault in damage(second_yes()).changed()


def test_a_deadline_built_anew_is_still_that_deadline():
    e = deadlines()
    for x in e.after.iter():
        for key in ("id", "sourceRef", "bpmnElement"):
            if x.get(key) == "onTimeout21Days":
                x.set(key, "somethingElse")
    assert e.missed() == [] and e.changed() == []


def test_the_assessor_may_see_the_new_proof():
    def shown(direction: str = "input") -> Edit:
        field = f'{{"id":"proof","label":"Proof","type":"string","direction":"{direction}","binding":"vars.proof"}}'
        e = more_proof().write(F["assess"], '{"claim":"=vars', '{"proof":"=vars.proof","claim":"=vars')
        return e.write(F["assess"], '"binding":"vars.carrierAtFault"}', '"binding":"vars.carrierAtFault"},' + field)

    wrong = "'Assessor decides on claim' is set up differently: __hitlFormSchema"
    assert shown().changed() == []
    assert shown("output").changed() == [wrong]
    assert shown().write(F["assess"], '"name":"Turn down"', '"name":"No"').changed() == [wrong]
    assert shown().write(F["assess"], '"damage":"=vars.damage",', "").changed() != []


def test_a_new_choice_that_only_sits_in_between_changes_nothing():
    e = second_yes(no="join").add("join", "exclusiveGateway").to(S["route"], REJECT, "join").line("join", REJECT)
    assert e.missed() == [] and e.changed() == []
    e.to("join", REJECT, "Event_41zmbmv")
    assert "the line from 'Gateway_m3hx5hs' to 'Mark as rejected' is gone" in e.changed()


def test_an_end_without_a_name_may_be_built_anew():
    e = deadlines().add("again_end", "endEvent", beside=ASK).to("remindPerson", "every4DaysDone", "again_end").drop("every4DaysDone")
    assert e.missed() == [] and e.changed() == []
    e.cut("remindPerson", "again_end")
    assert e.changed() == ["the line from 'Remind person' to 'every4DaysDone' is gone"]


def shapes(root: ET.Element):
    return [s for s in root.iter() if s.tag.endswith("BPMNShape")]


@pytest.mark.parametrize("process", ["SupplierOnboarding", "TrainingRenewals", "FreightClaims"])
def test_picture(process):
    before = original(process)
    assert all(met for _, met in picture(before, before))

    def broken(change) -> list[str]:
        after = copy.deepcopy(before)
        change(after)
        return [need.split(" (")[0].split(":")[0] for need, met in picture(before, after) if not met]

    def pile(root):
        for s in shapes(root):
            s[0].set("x", "10")
            s[0].set("y", "10")

    def bare(root):
        for s in shapes(root):
            for key in [k for k in s.attrib if "color" in k]:
                del s.attrib[key]

    def undrawn(root):
        plane = next(e for e in root.iter() if e.tag.endswith("BPMNPlane"))
        plane.remove(shapes(root)[0])

    assert broken(pile) == ["nothing is drawn on top of something else", "the boxes that stay keep their places among each other"]
    assert broken(undrawn) == ["every step and line is on the picture"]
    if process != "TrainingRenewals":
        assert broken(bare) == ["the colours the user gave are kept"]
