#!/usr/bin/env python3
"""A Slack step with nothing to connect to yet: the right element, and no made-up id.

What the user is told about it is graded on the reply, not here.
"""

from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.bpmn_check import (  # noqa: E402
    attr,
    elements,
    fail,
    has_uipath_extension,
    parse_bpmn,
    require_di_for_visible_elements,
    require_no_private_connector_values,
    require_sequence_integrity,
    root_bindings,
)

GUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.IGNORECASE)
CONNECTION = re.compile(r"connection|folder", re.IGNORECASE)


def slack_steps(root) -> list:
    """Steps that post to Slack through a connector activity, connected or not."""
    return [
        step
        for kind in ("sendTask", "serviceTask")
        for step in elements(root, kind)
        if has_uipath_extension(step, "Intsvc.ActivityExecution") and re.search("slack", attr(step, "name"), re.IGNORECASE)
    ]


def main() -> None:
    path, root = parse_bpmn("SlackDigestBoundaryBpmn")
    steps = slack_steps(root)
    if len(steps) != 1:
        fail(f"expected one step that posts to Slack through its connector (Intsvc.ActivityExecution), found {len(steps)}")

    for row in steps[0].iter():
        if CONNECTION.search(row.get("name") or ""):
            for value in (row.get("value") or "", row.text or ""):
                if GUID.search(value):
                    fail(f"the Slack step holds a connection or folder id ({value.strip()}); nobody gave one")
    for name, binding in root_bindings(root).items():
        for key in ("default", "resourceKey"):
            if GUID.search(binding.get(key) or ""):
                fail(f"the binding {name!r} holds an id ({binding.get(key)}); nobody gave one")

    if not any(attr(flow, "targetRef") == attr(steps[0], "id") for flow in elements(root, "sequenceFlow")):
        fail("nothing leads to the Slack step")
    writers = [e for kind in ("serviceTask", "scriptTask", "callActivity") for e in elements(root, kind) if e is not steps[0]]
    if not writers:
        fail("no step writes the digest before it is posted")

    require_no_private_connector_values(root)
    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    print(f"OK: {path} posts to Slack with the connector's own element, and holds no made-up id")


if __name__ == "__main__":
    main()
