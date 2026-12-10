#!/usr/bin/env python3
"""SlackChannelTrigger (BPMN): a Slack message-posted start event filtered to one channel.

The process must have a bpmn:startEvent carrying Intsvc.EventTrigger and a
messageEventDefinition for the Slack connector, whose `target="body"` input has a
`filters.expression` that ANDs in `channel_id == 'C0123ABCDEF'` (no `||`, `!` or
`not`). Every such start must do so: one unfiltered Slack start still fires for every channel. The runtime reads only that expression, so a trigger without it fires for
every channel while `validate` still passes. Static check; nothing is run.
"""

from __future__ import annotations

import os
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _shared.bpmn_check import NS, context_value, elements, fail, has_typed_uipath_extension, parse_bpmn  # noqa: E402
from _shared.filter_expression import unmet_clauses  # noqa: E402
from check_outlook_waitfor_email import _filter_expression, _parse_json_value  # noqa: E402

BPMN_NS = NS["bpmn"]
TRIGGER_TYPE = "Intsvc.EventTrigger"
CONNECTOR_KEY = "uipath-salesforce-slack"
CHANNEL = "C0123ABCDEF"
CHANNEL_CLAUSE = f"channel_id=='{CHANNEL}'"


def slack_trigger_starts(root: ET.Element) -> list[ET.Element]:
    return [
        s
        for s in elements(root, "startEvent")
        if has_typed_uipath_extension(s, "event", TRIGGER_TYPE)
        and s.find(f"{{{BPMN_NS}}}messageEventDefinition") is not None
        and context_value(s, "connectorKey") == CONNECTOR_KEY
    ]


def body_expressions(start: ET.Element) -> list[str]:
    out = []
    for inp in start.iter(f"{{{NS['uipath']}}}input"):
        if inp.attrib.get("target") != "body":
            continue
        body = _parse_json_value(inp.attrib.get("value") or inp.text or "")
        if body:
            out.append(_filter_expression(body))
    return out


def selects_channel(start: ET.Element) -> bool:
    return any(not unmet_clauses(expression, [CHANNEL_CLAUSE]) for expression in body_expressions(start))


def main() -> None:
    path, root = parse_bpmn("SlackChannelTrigger")
    starts = slack_trigger_starts(root)
    if not starts:
        fail(f"no bpmn:startEvent with {TRIGGER_TYPE} + messageEventDefinition for connectorKey {CONNECTOR_KEY!r} in {path}")
    if not all(selects_channel(s) for s in starts):
        fail(
            f"a Slack trigger's target=\"body\" input does not enforce {CHANNEL_CLAUSE} in filters.expression: "
            "the runtime reads only that expression, so the trigger would fire for every channel"
        )
    print(f"OK: {path} Slack trigger start filters {CHANNEL_CLAUSE} in filters.expression")


if __name__ == "__main__":
    main()
