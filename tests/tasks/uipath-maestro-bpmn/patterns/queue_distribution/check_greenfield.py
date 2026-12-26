#!/usr/bin/env python3
"""Grades queue-distribution performer: a queue-triggered start, one item per
instance with no loop, and a distinct transaction status on every path."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared"))

from bpmn_assertions import BPMN_NS, UIPATH_NS, activity_type, elements, fail, load_bpmn  # noqa: E402
from bpmn_check import made_of  # noqa: E402
from graph import ids, reachable  # noqa: E402

DI_NS = "http://www.omg.org/spec/BPMN/20100524/DI"
BPMN = "ClaimWorker/ClaimWorker.bpmn"
TELLS_QUEUE = {"Orchestrator.SetTransactionStatus", "Orchestrator.PostponeTransactionItem"}


def flows(root):
    return root.findall(f".//{{{BPMN_NS}}}sequenceFlow")


def element_of(step) -> str | None:
    """The element a step is for; one with no queue picked yet carries it in a tag."""
    tags = (t.text for t in step.iter(f"{{{UIPATH_NS}}}tag") if t.attrib.get("key") == "unboundType")
    return activity_type(step) or next(tags, None)


def main() -> None:
    root = load_bpmn(BPMN)
    # A step group has a start and an end of its own; only the process's own ones start and end the item.
    own = {el for process in root.iter(f"{{{BPMN_NS}}}process") for el in process}
    starts = [el for el in elements(root, "startEvent") if el in own]
    if len(starts) != 1:
        fail(f"expected exactly one start event as the queue trigger, found {len(starts)}{made_of(root)}")

    start_id = starts[0].attrib.get("id")
    if any(f.attrib.get("targetRef") == start_id for f in flows(root)):
        fail("something flows back into the start event — the performer loops instead of one item per instance")

    gateways = elements(root, "exclusiveGateway")
    if not gateways:
        fail("no exclusive gateway — the item outcome is never branched on")

    step: dict[str, list[str]] = {}
    for f in flows(root):
        step.setdefault(f.attrib.get("sourceRef"), []).append(f.attrib.get("targetRef"))
    decisions = ids(gateways)
    passable = decisions | ids(elements(root, "task"))
    work_ids = ids(elements(root, "serviceTask") + elements(root, "scriptTask") + elements(root, "sendTask"))

    def head(node):
        """What a branch does first, past joins and plain tasks with one way out."""
        seen = set()
        while node in passable and len(step.get(node, [])) == 1 and node not in seen:
            seen.add(node)
            node = step[node][0]
        return node

    def outcomes(gate, seen=()):
        """The branches of a decision. "Succeeded or not" and then "failed or later" are three, as one decision with three ways."""
        heads = []
        for to in step.get(gate, []):
            first = head(to)
            nested = first in decisions and len(step.get(first, [])) > 1 and first not in (gate, *seen)
            heads += outcomes(first, (gate, *seen)) if nested else [first]
        return heads

    # Three branches to three ends is not the mechanism — marking the transaction
    # is. Each branch must pass through its own activity before ending, or the
    # queue is never told what happened to the item. A head that leads back to
    # the gate is a retry loop, not a marking step.
    def marked(gate, heads):
        return {h for h in heads if h in work_ids and gate not in reachable(root, h)}

    # One decision may have the three ways itself. Else the outcomes are spread over
    # decisions in a row, or work that fails takes a way of its own; then each must be marked.
    caught = [head(to) for event in elements(root, "boundaryEvent") for to in step.get(event.attrib.get("id"), [])]
    tellers = {el.attrib.get("id") for el in elements(root, "serviceTask") if element_of(el) in TELLS_QUEUE}
    target = {f.attrib.get("id"): f.attrib.get("targetRef") for f in flows(root)}
    otherwise = {target.get(g.attrib.get("default")) for g in gateways} & ids(elements(root, "endEvent"))
    found = []
    for gate in sorted(decisions):
        direct, spread = [head(to) for to in step.get(gate, [])], outcomes(gate)
        found.append((len(marked(gate, direct)), len(direct), direct, marked(gate, direct)))
        for heads in (spread, spread + caught):
            marks = marked(gate, heads)
            # Once three ways tell the queue, "none of the three" may end the process, as it may in one decision.
            telling = {h for h in marks if h in tellers}
            untold = [h for h in heads if h not in marks]
            whole = not untold or (len(telling) > 2 and len(untold) == 1 and untold[0] in otherwise)
            found.append((len(marks) if whole else min(len(marks), 2), len(heads), heads, marks))
    told, branched, branch_heads, marking = max(found, key=lambda f: f[:2])
    if branched < 3:
        fail(f"the item outcome has {branched} branches, expected succeeded, failed and retry-later{made_of(root)}")

    ends = [el for el in elements(root, "endEvent") if el in own]
    if len(ends) < 3:
        fail(f"expected a distinct ending per outcome, found {len(ends)} end events")

    if told < 3:
        fail(
            f"only {len(marking)} of the {len(branch_heads)} outcome branches start with an activity "
            f"({sorted(marking)}) — the queue is not told the item succeeded, failed or was postponed{made_of(root)}"
        )

    MSG = f"PASS: single queue-triggered start, {branched} outcome branches, {len(ends)} endings, no loop"

    if not root.findall(f".//{{{DI_NS}}}BPMNDiagram"):
        fail("no bpmndi:BPMNDiagram — the file will not import")

    print(MSG)


if __name__ == "__main__":
    main()
