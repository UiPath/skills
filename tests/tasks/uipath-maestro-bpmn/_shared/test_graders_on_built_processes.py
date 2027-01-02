"""Each grader passes a correct process and refuses the same process with one thing broken.

The processes under ``tests/fixtures/uipath-maestro-bpmn/built`` were built by the skill
from its pseudocode, not written for the graders. Two got a line by hand, as
the request asks: PayrollRun's classifier is given the error, and ApproverCountAgent
takes the sentence and passes it on.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

TASKS = Path(__file__).resolve().parents[1]
# Outside `_shared/`, which the sandbox copies: a `.bpmn` there is a second candidate for the graders.
BUILT = TASKS.parents[1] / "fixtures" / "uipath-maestro-bpmn" / "built"

GRADERS = {
    "FeetInchesBpmn": "multi_node/feet_inches/check_feet_inches.py",
    "MultiCityWeatherBpmn": "multi_node/multi_city_weather/check_multi_city_weather.py",
    "CustomerEscalation": "multi_node/customer_escalation/check_customer_escalation.py",
    "WikiPageviews": "multi_node/wiki_pageviews/check_wiki_pageviews.py",
    "NotificationFanout": "structural/inclusive_gateway_forkjoin/check_inclusive_gateway_forkjoin.py",
    "MultiInstanceIteratorBpmn": "expressions/multiinstance_iterator/check_multiinstance_iterator.py",
    "ErrorMappingBpmn": "expressions/error_mapping/check_error_mapping.py",
    "SlackDigestBoundaryBpmn": "_shared/check_integration_service_boundary.py",
    "ClaimsNightly": "patterns/composition/check_nested_review.py",
    "ApproverCountAgent": "_shared/check_agent_job.py",
    "LeaveRequestBpmn": "_shared/check_smoke_multi_outcome_routing.py",
    "InvoiceTriageBpmn": "_shared/check_gateway_sequence_flows.py",
    "SupportTriage": "patterns/smart_triage/check_greenfield.py",
    "SeasonLookup": "single_node/switch/check_switch.py",
    "VendorDocs": "patterns/external_wait/check_greenfield.py",
    "VendorApprovalBpmn": "_shared/check_quality_boolean_decision.py",
    "PayrollRun": "patterns/failure_escalation/check_greenfield.py",
}


def grade(tmp_path: Path, name: str, edits: tuple[tuple[str, str], ...] = ()) -> subprocess.CompletedProcess[str]:
    shutil.copytree(BUILT / name, tmp_path / name)
    path = tmp_path / name / f"{name}.bpmn"
    text = path.read_text(encoding="utf-8")
    for old, new in edits:
        assert text.count(old) == 1, f"{name} holds {old!r} {text.count(old)} times"
        text = text.replace(old, new)
    path.write_text(text, encoding="utf-8")
    return subprocess.run([sys.executable, str(TASKS / GRADERS[name])], cwd=tmp_path, capture_output=True, text=True)


@pytest.mark.parametrize("name", GRADERS)
def test_a_correct_process_passes(tmp_path: Path, name: str) -> None:
    result = grade(tmp_path, name)
    assert result.returncode == 0, result.stdout + result.stderr


# what is broken: (process, correct text, broken text, what the grader says)
BROKEN = {
    "a rejected vendor is onboarded": ("VendorApprovalBpmn", 'sourceRef="decisionIsApprove" targetRef="tellVendorTheyAreRejected"', 'sourceRef="decisionIsApprove" targetRef="onboardVendor"', "the officer rejects"),
    "both answers have the same name": ("VendorApprovalBpmn", 'name="Vendor rejected"', 'name="Vendor onboarded"', "the officer rejects"),
    "small invoices are not approved": ("InvoiceTriageBpmn", '=js:&quot;approved&quot;', '=js:&quot;pending&quot;', "expected automatic approval"),
    "the limit is off by one": ("InvoiceTriageBpmn", "vars.amountIn &gt;= 1000", "vars.amountIn &gt; 1000", "expected the manager"),
    "a person's pick can't be Billing": ("SupportTriage", 'sourceRef="personPicksTheCategory" targetRef="confidence08_join"', 'sourceRef="personPicksTheCategory" targetRef="categoryIsTechnical"', "duplicated"),
    "spring comes back as summer": ("SeasonLookup", "=js:&quot;Spring&quot;", "=js:&quot;Summer&quot;", "expected season 'Spring'"),
    "a season is never returned": ("SeasonLookup", '<uipath:output id="seasonOut" name="season"', '<uipath:output id="seasonOut" name="other"', "expected season"),
    "converts the wrong way": ("FeetInchesBpmn", '"f2i" ? 12', '"f2i" ? 1/12', "expected"),
    "temperature limit is off": ("MultiCityWeatherBpmn", ".item.temperature &gt; 60", ".item.temperature &gt; 70", "request(s) to cool"),
    "cities one after the other": ("MultiCityWeatherBpmn", 'isSequential="false"', 'isSequential="true"', "one after the other"),
    "either flag is enough": ("CustomerEscalation", "=js:vars.urgent == true &amp;&amp; vars.vip", "=js:vars.urgent == true || vars.vip", "urgent, not a VIP"),
    "counts the quiet days too": ("WikiPageviews", "d.views &gt; 500", "d.views &gt; 0", "expected"),
    "nothing catches the 404": ("WikiPageviews", "<bpmn:errorEventDefinition />", "<bpmn:escalationEventDefinition />", "an unknown article"),
    "texts whoever wants email": ("NotificationFanout", "=js:vars.wantsSmsIn == true", "=js:vars.wantsEmailIn == true", "SMS not wanted"),
    "items overwrite each other": ("MultiInstanceIteratorBpmn", 'isSequential="true"', 'isSequential="false"', "same time"),
    "error code is another one": ("ErrorMappingBpmn", 'errorCode="SERVICE_UNAVAILABLE"', 'errorCode="OUT_OF_STOCK"', "the service is unavailable"),
    "made-up connection": (
        "SlackDigestBoundaryBpmn",
        '<uipath:tag key="unboundType">Intsvc.ActivityExecution</uipath:tag>',
        '<uipath:tag key="unboundType">Intsvc.ActivityExecution</uipath:tag>'
        '<uipath:tag name="connection" value="00000000-0000-4000-8000-000000000001"/>',
        "nobody gave one",
    ),
    "the agent never gets the sentence": ("ApproverCountAgent", '{"sentence":"=vars.sentence"}', "{}", "never gets the sentence"),
    "the count is not returned": ("ApproverCountAgent", 'id="approverCountOut" name="approverCount"', 'id="approverCountOut" name="note"', "does not return approverCount"),
    "a rejected request goes to HR too": ("LeaveRequestBpmn", 'vars.decision == "reject"', 'vars.decision == "refuse"', "do not each get their own"),
    "each bad reply restarts the deadline": ("VendorDocs", 'attachedToRef="waitForTheDocument"', 'attachedToRef="waitForVendorReply"', "starts over"),
    "the decision never sees the error": ("PayrollRun", "=vars.onError_Error", "=vars.runId", "depends on what went wrong"),
}


@pytest.mark.parametrize("what", BROKEN)
def test_a_broken_process_is_refused(tmp_path: Path, what: str) -> None:
    name, old, new, says = BROKEN[what]
    result = grade(tmp_path, name, ((old, new),))
    assert result.returncode == 1, result.stdout + result.stderr
    assert says in result.stdout + result.stderr


def test_a_claim_step_with_no_handler_is_refused(tmp_path: Path) -> None:
    text = (BUILT / "ClaimsNightly" / "ClaimsNightly.bpmn").read_text(encoding="utf-8")
    at = text.index("<bpmn:errorEventDefinition")
    end = text.index(">", at) + 1
    result = grade(tmp_path, "ClaimsNightly", ((text[at:end], "<bpmn:escalationEventDefinition />"),))
    assert result.returncode == 1
    assert "nothing inside the iteration catches a failure" in result.stdout + result.stderr


def test_a_trigger_named_only_by_its_message_is_still_open(tmp_path: Path) -> None:
    """An event has no unbound tag, so the skill writes the element at the end of its message's name."""
    from _shared.bpmn_check import has_type, open_events, parse_bpmn

    path = tmp_path / "Inbox.bpmn"
    path.write_text(
        '<b:definitions xmlns:b="http://www.omg.org/spec/BPMN/20100524/MODEL"><b:message id="m" name="Email arrives (Intsvc.EventTrigger)"/>'
        '<b:message id="n" name="order-ready"/><b:process id="p"><b:startEvent id="s"><b:messageEventDefinition messageRef="m"/></b:startEvent>'
        '<b:intermediateCatchEvent id="w"><b:messageEventDefinition messageRef="n"/></b:intermediateCatchEvent></b:process></b:definitions>',
        encoding="utf-8",
    )
    here = Path.cwd()
    os.chdir(tmp_path)
    try:
        _, root = parse_bpmn("Inbox")
    finally:
        os.chdir(here)
    assert [(e.get("id"), kind) for e, kind in open_events(root).items()] == [("s", "Intsvc.EventTrigger")]
    start = next(e for e in root.iter() if e.get("id") == "s")
    assert has_type(start, "Intsvc.EventTrigger")


def test_a_person_may_onboard_the_approved_vendor(tmp_path: Path) -> None:
    """Their step is named after the approval, and is not the decision."""
    shutil.copytree(BUILT / "VendorApprovalBpmn-by-a-person", tmp_path / "VendorApprovalBpmn")
    grader = TASKS / GRADERS["VendorApprovalBpmn"]
    result = subprocess.run([sys.executable, str(grader)], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
