#!/usr/bin/env python3
"""Grades queue-distribution performer: a queue-triggered start, one item per
instance with no loop, and a distinct transaction status on every path."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared"))

from bpmn_assertions import BPMN_NS, UIPATH_NS, elements, fail, load_bpmn  # noqa: E402
from bpmn_check import root_bindings  # noqa: E402
from graph import ids, reachable  # noqa: E402

DI_NS = "http://www.omg.org/spec/BPMN/20100524/DI"
BPMN = "ClaimWorker/ClaimWorker.bpmn"
QUEUE = "ClaimsQueue"


def flows(root):
    return root.findall(f".//{{{BPMN_NS}}}sequenceFlow")


def start_queue(root, start) -> str:
    """The queue name a run reads: `queueName`, else `name`, through its binding's value."""
    context = {
        i.attrib.get("name"): (i.attrib.get("value") or i.text or "").strip()
        for i in start.findall(f".//{{{UIPATH_NS}}}context/{{{UIPATH_NS}}}input")
    }
    value = context.get("queueName") or context.get("name") or ""
    for read in ("=bindings.", "=js:bindings."):
        if value.startswith(read):
            return root_bindings(root).get(value[len(read):], {}).get("default", "")
    return value


def main() -> None:
    root = load_bpmn(BPMN)
    starts = elements(root, "startEvent")
    if len(starts) != 1:
        fail(f"expected exactly one start event as the queue trigger, found {len(starts)}")
    start_type = starts[0].find(f".//{{{UIPATH_NS}}}type")
    if start_type is None or start_type.attrib.get("value") != "Orchestrator.QueueItemAdded":
        fail("the start event is not Orchestrator.QueueItemAdded — no queue item can start the process")
    queue = start_queue(root, starts[0])
    if queue != QUEUE:
        fail(f"the start event reads queue {queue!r}, expected {QUEUE!r}")

    start_id = starts[0].attrib.get("id")
    if any(f.attrib.get("targetRef") == start_id for f in flows(root)):
        fail("something flows back into the start event — the performer loops instead of one item per instance")

    gateways = elements(root, "exclusiveGateway")
    if not gateways:
        fail("no exclusive gateway — the item outcome is never branched on")

    branched = max(
        len([f for f in flows(root) if f.attrib.get("sourceRef") == g.attrib.get("id")])
        for g in gateways
    )
    if branched < 3:
        fail(f"outcome gateway has {branched} branches, expected succeeded, failed and retry-later")

    ends = elements(root, "endEvent")
    if len(ends) < 3:
        fail(f"expected a distinct ending per outcome, found {len(ends)} end events")

    # Three branches to three ends is not the mechanism — marking the transaction
    # is. Each branch must pass through its own activity before ending, or the
    # queue is never told what happened to the item. The walk from each branch
    # passes through joins and plain tasks with one outgoing flow; a head that
    # leads back to the gate is a retry loop, not a marking step.
    gate = max(
        gateways, key=lambda g: len([f for f in flows(root) if f.attrib.get("sourceRef") == g.attrib.get("id")])
    ).attrib.get("id")
    work_ids = ids(elements(root, "serviceTask") + elements(root, "scriptTask") + elements(root, "sendTask"))
    step = {}
    for f in flows(root):
        step.setdefault(f.attrib.get("sourceRef"), []).append(f.attrib.get("targetRef"))
    passable = ids(gateways + elements(root, "task"))

    def head(node):
        seen = set()
        while node in passable and len(step.get(node, [])) == 1 and node not in seen:
            seen.add(node)
            node = step[node][0]
        return node

    branch_heads = [head(t) for t in step.get(gate, [])]
    marking = {h for h in branch_heads if h in work_ids and gate not in reachable(root, h)}
    if len(marking) < 3:
        fail(
            f"only {len(marking)} of the {len(branch_heads)} outcome branches start with an activity "
            f"({sorted(marking)}) — the queue is not told the item succeeded, failed or was postponed"
        )

    MSG = f"PASS: single queue-triggered start, {branched} outcome branches, {len(ends)} endings, no loop"

    if not root.findall(f".//{{{DI_NS}}}BPMNDiagram"):
        fail("no bpmndi:BPMNDiagram — the file will not import")

    print(MSG)


if __name__ == "__main__":
    main()
