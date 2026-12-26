#!/usr/bin/env python3
"""Grades composition, not the three shapes individually.

The composition rules under test: the batch keeps the start event and is
outermost, the review shape nests inside the per-item iteration, and a failure
is caught inside the iteration rather than on the whole loop or at process level.
A net there would catch the first bad claim and end the whole run, which is
the mistake this asserts against.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared"))

from bpmn_assertions import BPMN_NS, elements, fail, load_bpmn  # noqa: E402

DI_NS = "http://www.omg.org/spec/BPMN/20100524/DI"
BPMN = "ClaimsNightly/ClaimsNightly.bpmn"


def parents(root):
    """ElementTree has no parent pointers; build the map once."""
    return {child: parent for parent in root.iter() for child in parent}


def ancestors(node, parent_map):
    while node in parent_map:
        node = parent_map[node]
        yield node


WORK = ("serviceTask", "sendTask", "scriptTask", "callActivity", "businessRuleTask", "receiveTask", "task")


def tag(node) -> str:
    return node.tag.rsplit("}", 1)[-1]


def catches_errors(event) -> bool:
    return event.find(f"./{{{BPMN_NS}}}errorEventDefinition") is not None


def handler_inside(container) -> bool:
    """An event subprocess, directly in ``container``, that starts on an error."""
    return any(
        tag(s) == "subProcess"
        and s.attrib.get("triggeredByEvent") == "true"
        and any(tag(e) == "startEvent" and catches_errors(e) for e in s)
        for s in container
    )


def unguarded(container) -> list[str]:
    """The steps in ``container`` whose failure leaves it, by name.

    What runs because a step failed is not held to it: its own failure is a
    second one, on a claim that is already being escalated.
    """
    if handler_inside(container):
        return []
    handlers = [e for e in container if tag(e) == "boundaryEvent" and catches_errors(e)]
    guarded = {e.attrib.get("attachedToRef") for e in handlers}
    flows = [(f.attrib.get("sourceRef"), f.attrib.get("targetRef")) for f in container if tag(f) == "sequenceFlow"]

    def reached(starts: list[str]) -> set[str]:
        seen, queue = set(), list(starts)
        while queue:
            at = queue.pop()
            if at not in seen:
                seen.add(at)
                queue += [t for s, t in flows if s == at]
        return seen

    normal = reached([e.attrib.get("id") for e in container if tag(e) == "startEvent"])
    left = []
    for node in container:
        name = " ".join((node.attrib.get("name") or node.attrib.get("id") or "").split())
        if node.attrib.get("id") in guarded or node.attrib.get("id") not in normal:
            continue
        if tag(node) == "subProcess":
            left += unguarded(node)
        elif tag(node) in WORK:
            left.append(name)
    return left


def main() -> None:
    root = load_bpmn(BPMN)
    parent_map = parents(root)

    # The batch is outermost: a multi-instance container holding the per-item work.
    batches = [
        s for s in elements(root, "subProcess")
        if s.find(f"./{{{BPMN_NS}}}multiInstanceLoopCharacteristics") is not None
    ]
    if not batches:
        fail("no multi-instance subProcess — claims are not isolated per iteration")
    batch = batches[0]
    batch_id = batch.attrib.get("id")

    # The review shape is nested inside the iteration, not run once for the batch.
    inner_gateways = batch.findall(f".//{{{BPMN_NS}}}exclusiveGateway")
    inner_tasks = batch.findall(f".//{{{BPMN_NS}}}userTask")
    if not inner_gateways:
        fail(f"no gateway inside {batch_id} — the confidence decision is not per claim")
    if not inner_tasks:
        fail(f"no userTask inside {batch_id} — the assessor review is not per claim")

    # One bad claim must not end the night. Two builds do that: a handler inside the
    # iteration (an event subprocess sitting directly in it), or an error handler on
    # every part of the claim that does work. A handler on the whole loop, or at
    # process level, stops the claims that are left.
    if handler_inside(batch):
        guard = "a handler inside the iteration"
    else:
        open_steps = unguarded(batch)
        if open_steps:
            fail(
                f"nothing inside the iteration catches a failure of {open_steps} — the first claim "
                "that fails there would end the whole run instead of only that claim"
            )
        guard = "an error handler on every step of the claim"

    # Aggregation happens after the block, once.
    outside = [
        t for t in elements(root, "serviceTask") + elements(root, "scriptTask")
        if batch not in set(ancestors(t, parent_map))
    ]
    if not outside:
        fail("nothing outside the iteration aggregates the results")

    if not root.findall(f".//{{{DI_NS}}}BPMNDiagram"):
        fail("no bpmndi:BPMNDiagram — the file will not import")

    print(
        f"PASS: batch {batch_id} outermost, review nested per item "
        f"({len(inner_gateways)} gateways, {len(inner_tasks)} tasks), "
        f"{guard}"
    )


if __name__ == "__main__":
    main()
