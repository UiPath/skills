#!/usr/bin/env python3
"""Tidy a process whose diagram came out as a staircase (CA-237).

The fixture is what Studio Web's build path produced before the skill named
`format --relayout`: InvoiceEscalation merged into the init template, so the main
line drops about 650 px after the start event, and the end event stays where the
template drew it, left of the last task, so the final flow runs backwards across
the diagram. `validate` passes on it, and plain `format` leaves it byte-identical.

Asked to tidy it, the agent must lay the diagram out again and change nothing
else: the same nodes, flows and payloads, every element drawn, the main line
running left to right without stepping down the page.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from _shared.bpmn_check import parse_bpmn, require_di_for_visible_elements, require_sequence_integrity  # noqa: E402
from _shared.edit_check import (  # noqa: E402
    _bounds,
    _shapes,
    assert_config_preserved,
    assert_no_orphan_di,
    fail,
    flow_node_ids,
    flows,
    load_original,
)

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


def _centre(element_id: str, shapes: dict) -> tuple[float, float]:
    shape = shapes.get(element_id)
    box = _bounds(shape) if shape is not None else None
    if box is None:
        fail(f"main-line node {element_id!r} has no diagram shape")
    x, y, width, height = box
    return x + width / 2, y + height / 2


def assert_process_unchanged(original, edited) -> None:
    nodes = flow_node_ids(original)
    if flow_node_ids(edited) != nodes:
        fail("the tidy-up added or removed nodes; only the diagram may change")
    wiring = {(source, target) for _id, source, target in flows(original)}
    if {(source, target) for _id, source, target in flows(edited)} != wiring:
        fail("the tidy-up rewired sequence flows; only the diagram may change")
    assert_config_preserved(original, edited, sorted(nodes))


def assert_main_line_tidy(edited) -> None:
    shapes = _shapes(edited)
    centres = [(element_id, *_centre(element_id, shapes)) for element_id in MAIN_LINE]
    for (left, left_x, _), (right, right_x, _) in zip(centres, centres[1:]):
        if right_x <= left_x:
            fail(f"main line runs backwards: {right!r} (x={right_x:.0f}) is not right of {left!r} (x={left_x:.0f})")
    ys = [y for _id, _x, y in centres]
    drift = max(ys) - min(ys)
    if drift > MAX_MAIN_LINE_DRIFT:
        fail(f"main line still steps down the page: its centres span {drift:.0f} px (limit {MAX_MAIN_LINE_DRIFT:.0f})")


def main() -> None:
    _path, edited = parse_bpmn("InvoiceEscalation")
    original = load_original("edit/tidy_layout", "InvoiceEscalation.bpmn")

    assert_process_unchanged(original, edited)
    require_sequence_integrity(edited)
    require_di_for_visible_elements(edited)
    assert_no_orphan_di(edited)
    assert_main_line_tidy(edited)
    print("OK: diagram laid out left to right, process unchanged")


if __name__ == "__main__":
    main()
