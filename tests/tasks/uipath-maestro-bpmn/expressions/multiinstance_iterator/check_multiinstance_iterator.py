#!/usr/bin/env python3
"""A numbered list: run the process on a few lists and compare what it returns.

Right numbers prove that the loop reads the current item and its position the way
the engine gives them (the position counts from 1). The loop itself must be there,
since the request wants each line as its own step in the run.
"""

from __future__ import annotations

import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")))
from _shared.bpmn_check import (  # noqa: E402
    NS,
    fail,
    made_of,
    parse_bpmn,
    require_di_for_visible_elements,
    require_no_private_connector_values,
    require_sequence_integrity,
)
from _shared.process_run import finished, process_run  # noqa: E402

READS = re.compile(r"\biterator(?:\[[^\]]*\]|\.\w+)+")


def main() -> None:
    path, root = parse_bpmn("MultiInstanceIteratorBpmn")
    markers = root.findall(".//bpmn:multiInstanceLoopCharacteristics", NS)
    if not markers:
        fail("no loop: each line is to be its own step in the run")
    # Items that run at once overwrite what the others added to a shared list.
    if any(m.attrib.get("isSequential") != "true" for m in markers):
        fail("the lines are written at the same time, so they overwrite each other's")
    for items in (["apples", "pears", "plums"], ["tea"], ["a", "a"]):
        case = f"items {items}"
        got = finished(process_run(root, {"items": items}), case)["outputs"].get("lines")
        wanted = [f"{n}. {item}" for n, item in enumerate(items, 1)]
        if got != wanted:
            fail(f"{case}: expected {wanted}, the process returns {got}; it reads {sorted(set(READS.findall(ET.tostring(root, encoding='unicode'))))}{made_of(root)}")
    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    require_no_private_connector_values(root)
    print(f"OK: {path} numbers every line it is given")


if __name__ == "__main__":
    main()
