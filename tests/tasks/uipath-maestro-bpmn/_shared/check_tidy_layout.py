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
from collections import Counter
from xml.etree import ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from _shared.bpmn_check import parse_bpmn, require_di_for_visible_elements, require_sequence_integrity  # noqa: E402
from _shared.edit_check import (  # noqa: E402
    _bounds,
    _shapes,
    assert_no_orphan_di,
    canonical_ex,
    fail,
    flow_node_ids,
    flows,
    load_original,
    local,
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


def _centre(element_id: str, shapes: dict) -> tuple[float, float]:
    shape = shapes.get(element_id)
    box = _bounds(shape) if shape is not None else None
    if box is None:
        fail(f"main-line node {element_id!r} has no diagram shape")
    x, y, width, height = box
    return x + width / 2, y + height / 2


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
