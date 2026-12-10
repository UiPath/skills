#!/usr/bin/env python3
"""OutlookWaitForEmail (BPMN): structural check (no execution).

Ported from Flow
`single_node/outlook_waitfor_email/check_outlook_waitfor_email.py`. The
process must be:

  manual start (bpmn:startEvent, no event definition)
    -> mid-flow bpmn:receiveTask, or bpmn:intermediateCatchEvent with a
       messageEventDefinition, carrying the registry Intsvc.WaitForEvent
       wrapper (Outlook 365 email-received event), filtered to SUBJECT
       CONTAINS "TestWaitFor"
    -> end

`bpmn debug` is intentionally NOT run -- the task only requires the process to
build and validate. Every assertion here is static, read from the `.bpmn`
source (see classic/skills/uipath-maestro-bpmn/references/registry-workflow.md on
`Intsvc.WaitForEvent` / connector-wait enrichment, and its "Wait for connector
event" xmlTemplate in classic/skills/uipath-maestro-bpmn/validator/bpmn-spec.json).

Assertion map (Flow -> BPMN):
  F check_outlook_waitfor_email.py:107      start trigger preserved (core.trigger.*)            -> manual_start_events()
  F check_outlook_waitfor_email.py:114-123  Outlook email-received Wait-for-event node exists    -> wait_for_event_nodes()
  F check_outlook_waitfor_email.py:125-146  subject / Contains / "TestWaitFor" filter           -> has_subject_contains_filter()
  I                                          locate/parse .bpmn                                   -> parse_bpmn()
  T  connectorKey exact match ("uipath-microsoft-outlook365", the same connector-key literal
     Flow's own node-type marker embeds) + a stemmed, case/dash/underscore-insensitive match on
     "email received" across objectName/operation/the node's full input blob. The exact
     enrichment spelling was not confirmed locally -- no Outlook connection exists on this
     machine (see _porting/BATCH1-ADDENDUM.md) -- so this tolerates EMAIL_RECEIVED, email-received, and
     EmailReceived alike; evidence for EMAIL_RECEIVED as the connector's operation code is
     `outlook_trigger_inbox.yaml`'s `uip is triggers describe ... EMAIL_RECEIVED` discovery
     pattern (same connector, sibling Flow task).
  T  filter: a `contains(subject, 'TestWaitFor')` clause in the `target="body"` input's
     `filters.expression`, the only filter the runtime reads (PO.BpmnEngine
     BpmnInputExtensions.GetEventFilters; Studio Web emits the same body). A filter tree or an
     untargeted `filter`/`filterExpression` input is dropped at runtime, so it does not count.
     The folder clause must be `parentFolderId=='<Inbox id>'`, with the Inbox id listed live from the
     wait's bound connection (`connection`/`connectionId`, through its binding), and
     `queryParams.parentFolderId` must carry the same id.
"""

from __future__ import annotations

import json
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.bpmn_check import (  # noqa: E402
    NS,
    all_node_values,
    context_value,
    elements,
    fail,
    has_typed_uipath_extension,
    parse_bpmn,
)
from _shared.check_outlook_trigger_inbox import _bound_connection_value, _resolve_binding  # noqa: E402
from _shared.filter_expression import unmet_clauses  # noqa: E402
from _shared.outlook_inbox import inbox_clause, inbox_folder_ids, start_deadline  # noqa: E402
from _shared.uip_auth import AuthExpired, grader_env  # noqa: E402

BPMN_NS = NS["bpmn"]
EVENT_TYPE = "Intsvc.WaitForEvent"
MESSAGE_EVENT_DEFINITION = "messageEventDefinition"
CONNECTOR_KEY = "uipath-microsoft-outlook365"
FILTER_VALUE = "TestWaitFor"
_EMAIL_RECEIVED_STEM = "emailreceiv"
_JSONSTRING_PREFIX = "=jsonstring:"
_SUBJECT_CONTAINS_RE = re.compile(rf"contains\(subject,'{re.escape(FILTER_VALUE)}'\)")


def _stem(text: str) -> str:
    return re.sub(r"[^a-z]", "", text.lower())


def node_blob(el: ET.Element) -> str:
    return " ".join(all_node_values(el))


def manual_start_events(root: ET.Element) -> list[ET.Element]:
    """bpmn:startEvent with no event-definition child: the closest BPMN analog
    of Flow's `core.trigger.*` marker -- a plain, non-connector start."""
    out = []
    for s in elements(root, "startEvent"):
        if not any(
            child.tag.startswith(f"{{{BPMN_NS}}}") and child.tag.endswith("EventDefinition")
            for child in s
        ):
            out.append(s)
    return out


def _event_definitions(el: ET.Element) -> list[str]:
    return [
        child.tag.split("}")[1] for child in el
        if child.tag.startswith(f"{{{BPMN_NS}}}") and child.tag.endswith("EventDefinition")
    ]


def _wait_hosts(root: ET.Element) -> list[ET.Element]:
    catches = [
        e for e in elements(root, "intermediateCatchEvent")
        if _event_definitions(e) == [MESSAGE_EVENT_DEFINITION]
    ]
    return [*elements(root, "receiveTask"), *catches]


def wait_for_event_nodes(root: ET.Element) -> list[ET.Element]:
    """Registry Intsvc.WaitForEvent placements (receiveTask, or message
    intermediateCatchEvent) bound to the Outlook 365 connector, for its
    email-received event."""
    out = []
    for task in _wait_hosts(root):
        if not has_typed_uipath_extension(task, "event", EVENT_TYPE):
            continue
        if context_value(task, "connectorKey") != CONNECTOR_KEY:
            continue
        candidates = [
            context_value(task, "objectName"),
            context_value(task, "operation"),
            node_blob(task),
        ]
        if any(_EMAIL_RECEIVED_STEM in _stem(c) for c in candidates if c):
            out.append(task)
    return out


def _parse_json_value(value: str):
    if not isinstance(value, str):
        return None
    text = value[len(_JSONSTRING_PREFIX):] if value.lower().startswith(_JSONSTRING_PREFIX) else value
    text = text.strip()
    if not text.startswith("{"):
        return None
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _filter_expression(body: dict) -> str:
    filters = body.get("filters")
    if isinstance(filters, dict):
        filters = filters.get("expression")
    return filters if isinstance(filters, str) else ""


def _has_positive_subject_clause(expression: str) -> bool:
    return not unmet_clauses(expression, [_SUBJECT_CONTAINS_RE])


def _is_inbox_scoped(body: dict, expression: str, inbox_ids: list[str]) -> bool:
    params = body.get("queryParams")
    folder_id = params.get("parentFolderId") if isinstance(params, dict) else None
    if not isinstance(folder_id, str) or folder_id.strip() not in inbox_ids:
        return False
    return not unmet_clauses(expression, [inbox_clause([folder_id.strip()])])


def has_subject_contains_filter(task: ET.Element, inbox_ids: list[str]) -> bool:
    for inp in task.iter(f"{{{NS['uipath']}}}input"):
        if inp.attrib.get("target") != "body":
            continue
        body = _parse_json_value(inp.attrib.get("value") or inp.text or "")
        if not body:
            continue
        expression = _filter_expression(body)
        if _has_positive_subject_clause(expression) and _is_inbox_scoped(body, expression, inbox_ids):
            return True
    return False


def live_inbox_ids(root: ET.Element, task: ET.Element, deadline: float) -> list[str]:
    bound = _bound_connection_value(task)
    try:
        env = grader_env()
    except AuthExpired as exc:
        fail(str(exc))
    return inbox_folder_ids(_resolve_binding(root, bound) if bound else "", env, deadline=deadline)


def unfiltered_waits(root: ET.Element, waits: list[ET.Element], deadline: float) -> list[ET.Element]:
    """Waits that lack the subject and live Inbox filter; the Inbox is listed once per bound connection."""
    inbox_ids: dict[str, list[str]] = {}
    out = []
    for task in waits:
        bound = _bound_connection_value(task) or ""
        if bound not in inbox_ids:
            inbox_ids[bound] = live_inbox_ids(root, task, deadline)
        if not has_subject_contains_filter(task, inbox_ids[bound]):
            out.append(task)
    return out


def main() -> None:
    deadline = start_deadline()
    path, root = parse_bpmn("OutlookWaitForEmail")

    if not manual_start_events(root):
        fail(
            "no manual bpmn:startEvent (no event definition) -- the Wait-for-event "
            "node must be added mid-flow, not replace the process's manual start"
        )

    event_nodes = wait_for_event_nodes(root)
    if not event_nodes:
        fail(
            "no bpmn:receiveTask or message bpmn:intermediateCatchEvent carrying "
            f"{EVENT_TYPE} bound to connectorKey "
            f"{CONNECTOR_KEY!r} for the email-received event (a boundaryEvent is "
            "not a mid-flow wait)"
        )

    unfiltered = unfiltered_waits(root, event_nodes, deadline)
    if unfiltered:
        ids = ", ".join(str(task.attrib.get("id")) for task in unfiltered)
        fail(
            f"Outlook email-received wait(s) {ids}: the target=\"body\" input "
            f"lacks a filters.expression clause contains(subject, {FILTER_VALUE!r}) "
            "ANDed with parentFolderId == the live Inbox folder id, also set in queryParams.parentFolderId"
        )

    print(
        f"OK: {path} keeps a manual start; mid-flow Outlook email-received "
        f"waits filter the live Inbox folder and subject Contains {FILTER_VALUE!r}"
    )


if __name__ == "__main__":
    main()
