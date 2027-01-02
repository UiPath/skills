#!/usr/bin/env python3
"""Structural check for the dedicated CreateAndWaitForQueueItem node eval.

Grades that the synchronous queue wrapper `Orchestrator.CreateAndWaitForQueueItem`
is hosted on a bpmn:serviceTask (NOT the fire-and-forget sendTask that carries
`Orchestrator.CreateQueueItem`), puts the transaction the process was started
with in the queue, captures an output, and that the result is returned.
Uses the shared bpmn_assertions activity-type / mapping helpers (stdlib ET).
"""

from __future__ import annotations

import os
import sys

_d = os.path.dirname(os.path.abspath(__file__))
while _d != os.path.dirname(_d) and not os.path.isdir(os.path.join(_d, "_shared")):
    _d = os.path.dirname(_d)
sys.path.insert(0, _d)

from _shared.bpmn_assertions import activity_type, mapping_outputs  # noqa: E402
from _shared.bpmn_check import (  # noqa: E402
    fail,
    parse_bpmn,
    require_di_for_visible_elements,
    require_no_private_connector_values,
    require_sequence_integrity,
)
from _shared.process_run import require_handover  # noqa: E402

TYPE = "Orchestrator.CreateAndWaitForQueueItem"


def elements_ci(root, local_name: str) -> list:
    """Find BPMN elements by local name, case-insensitively — the skill docs use
    both camelCase and PascalCase element names, so accept either."""
    target = local_name.lower()
    return [el for el in root.iter() if el.tag.rsplit("}", 1)[-1].lower() == target]


def main() -> None:
    path, root = parse_bpmn("QueueCreateAndWaitBpmn")

    hosts = [t for t in elements_ci(root, "serviceTask") if activity_type(t) == TYPE]
    if not hosts:
        fail(f"missing bpmn:serviceTask with {TYPE}")

    # Wrong-host guard: the synchronous wait wrapper must not sit on a
    # fire-and-forget sendTask or any other host.
    for kind in (
        "sendTask",
        "task",
        "callActivity",
        "userTask",
        "businessRuleTask",
        "receiveTask",
        "scriptTask",
    ):
        offenders = [e for e in elements_ci(root, kind) if activity_type(e) == TYPE]
        if offenders:
            fail(f"{TYPE} must be on bpmn:serviceTask (synchronous wait), found on bpmn:{kind}")

    task = hosts[0]
    require_handover(root, task, takes="transactionId", returns="paymentResult")
    if not mapping_outputs(task):
        fail(f"{TYPE} serviceTask must capture at least one output (processed item)")

    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    require_no_private_connector_values(root)
    print(f"OK: {path} hosts {TYPE} on a serviceTask with bound input and captured output")


if __name__ == "__main__":
    main()
