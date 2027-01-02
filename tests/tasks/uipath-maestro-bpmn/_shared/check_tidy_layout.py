#!/usr/bin/env python3
"""Tidy-up must re-lay out the main line left to right, overlap no node shapes, cross no step with a line, and change nothing but the diagram."""

from __future__ import annotations

import os
import sys
from collections import Counter
from itertools import combinations
from xml.etree import ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from _shared.bpmn_check import parse_bpmn, require_di_for_visible_elements, require_sequence_integrity  # noqa: E402
from _shared.edit_check import (  # noqa: E402
    assert_no_orphan_di,
    canonical_ex,
    elements_local,
    fail,
    flow_node_ids,
    flows,
    load_original,
    local,
    shape_bounds,
    shape_centre,
)

# Each node's incoming/outgoing refs restate the sequence flows, which the
# wiring check already compares.
DERIVED_REFS = frozenset({"incoming", "outgoing"})

# The happy path, start to end. Its nodes must run left to right in this order.
MAIN_LINE = (
    "Event_start",
    "enrich",
    "enrich_join",
    "approve",
    "route",
    "markApproved",
    "post",
    "_Implicit_EndEvent",
)

# How far the main line's centres may spread vertically. The fixture spreads
# 697 px (the staircase); `format --relayout` spreads 130 px (one row down after
# the parallel lookups).
MAX_MAIN_LINE_DRIFT = 300.0


def _centre(root: ET.Element, element_id: str) -> tuple[float, float]:
    centre = shape_centre(root, element_id)
    if centre is None:
        fail(f"main-line node {element_id!r} has no diagram shape")
    return centre


def _process_parts(root: ET.Element) -> dict[str, tuple]:
    """Every top-level element of every process, keyed by id, as a canonical view.

    Covers what `flow_node_ids` leaves out: boundary events, sequence-flow
    conditions and names, and the process's own extensionElements (its
    variables). A nested element's change shows up under its sub-process's id.
    Top-level order is ignored; BPMN does not read it.
    """
    parts: dict[str, tuple] = {}
    for process in (el for el in root if local(el.tag) == "process"):
        process_id = process.get("id", "")
        parts[f"process {process_id!r} attributes"] = tuple(sorted(process.attrib.items()))
        unnamed = Counter()
        for child in process:
            if child.get("id"):
                key = repr(child.get("id"))
            else:
                tag = local(child.tag)
                unnamed[tag] += 1
                key = f"{tag} #{unnamed[tag]} of process {process_id!r}"
            parts[key] = canonical_ex(child, DERIVED_REFS)
    return parts


def assert_process_unchanged(original: ET.Element, edited: ET.Element) -> None:
    if flow_node_ids(edited) != flow_node_ids(original):
        fail("the tidy-up added or removed nodes; only the diagram may change")
    wiring = {(source, target) for _id, source, target in flows(original)}
    if {(source, target) for _id, source, target in flows(edited)} != wiring:
        fail("the tidy-up rewired sequence flows; only the diagram may change")
    before, after = _process_parts(original), _process_parts(edited)
    changed = sorted(key for key in before.keys() | after.keys() if before.get(key) != after.get(key))
    if changed:
        fail(f"the tidy-up changed the process, not just the diagram: {', '.join(changed)}")


def assert_main_line_tidy(edited) -> None:
    centres = [(element_id, *_centre(edited, element_id)) for element_id in MAIN_LINE]
    for (left, left_x, _), (right, right_x, _) in zip(centres, centres[1:]):
        if right_x <= left_x:
            fail(f"main line runs backwards: {right!r} (x={right_x:.0f}) is not right of {left!r} (x={left_x:.0f})")
    ys = [y for _id, _x, y in centres]
    drift = max(ys) - min(ys)
    if drift > MAX_MAIN_LINE_DRIFT:
        fail(f"main line still steps down the page: its centres span {drift:.0f} px (limit {MAX_MAIN_LINE_DRIFT:.0f})")


def _overlaps(a: tuple[float, ...], b: tuple[float, ...]) -> bool:
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def _allowed_overlaps(root: ET.Element) -> set[frozenset[str]]:
    """Pairs drawn on top of each other by design: a sub-process and what it contains,
    and a boundary event and the activity it sits on."""
    allowed = set()
    for sub in elements_local(root, "subProcess"):
        for inner in sub.iter():
            if inner is not sub and inner.get("id"):
                allowed.add(frozenset({sub.get("id"), inner.get("id")}))
    for event in elements_local(root, "boundaryEvent"):
        allowed.add(frozenset({event.get("id"), event.get("attachedToRef")}))
    return allowed


def assert_no_overlapping_nodes(edited: ET.Element) -> None:
    nodes = flow_node_ids(edited) | {e.get("id") for e in elements_local(edited, "boundaryEvent")}
    boxes = {n: box for n in sorted(nodes) if (box := shape_bounds(edited, n)) is not None}
    allowed = _allowed_overlaps(edited)
    for (left, left_box), (right, right_box) in combinations(boxes.items(), 2):
        if frozenset({left, right}) not in allowed and _overlaps(left_box, right_box):
            fail(f"{left!r} overlaps {right!r}")


def _waypoints(root: ET.Element) -> dict[str, list[tuple[float, float]]]:
    return {
        edge.get("bpmnElement", ""): [
            (float(p.get("x", 0)), float(p.get("y", 0))) for p in edge if local(p.tag) == "waypoint"
        ]
        for edge in elements_local(root, "BPMNEdge")
    }


def _inside(point: tuple[float, float], box: tuple[float, ...]) -> bool:
    # 2 px in, so a line that runs along a border does not count.
    return box[0] + 2 < point[0] < box[0] + box[2] - 2 and box[1] + 2 < point[1] < box[1] + box[3] - 2


def assert_no_line_crosses_a_step(edited: ET.Element) -> None:
    """The user's own complaint: a line drawn across steps it does not join."""
    lines = _waypoints(edited)
    boxes = {n: box for n in sorted(flow_node_ids(edited)) if (box := shape_bounds(edited, n)) is not None}
    around = {
        inner.get("id"): sub.get("id")
        for sub in elements_local(edited, "subProcess")
        for inner in sub.iter()
        if inner is not sub and inner.get("id")
    }
    host = {event.get("id"): event.get("attachedToRef") for event in elements_local(edited, "boundaryEvent")}
    for flow, source, target in flows(edited):
        own = {source, target, host.get(source), around.get(flow)}
        points = lines.get(flow, [])
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            steps = max(1, int(max(abs(x2 - x1), abs(y2 - y1)) // 4))
            for k in range(steps + 1):
                at = (x1 + (x2 - x1) * k / steps, y1 + (y2 - y1) * k / steps)
                crossed = next((n for n, box in boxes.items() if n not in own and _inside(at, box)), None)
                if crossed:
                    fail(f"the line {flow!r} crosses {crossed!r}, a step it does not join")


def main() -> None:
    _path, edited = parse_bpmn("InvoiceEscalation")
    original = load_original("edit/tidy_layout", "InvoiceEscalation.bpmn")

    assert_process_unchanged(original, edited)
    require_sequence_integrity(edited)
    require_di_for_visible_elements(edited)
    assert_no_orphan_di(edited)
    assert_main_line_tidy(edited)
    assert_no_overlapping_nodes(edited)
    assert_no_line_crosses_a_step(edited)
    print("OK: diagram laid out left to right, nothing overlaps or is crossed, process unchanged")


if __name__ == "__main__":
    main()
