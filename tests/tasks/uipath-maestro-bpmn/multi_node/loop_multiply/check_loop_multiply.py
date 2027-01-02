#!/usr/bin/env python3
"""A few lists are run and must return their product, from a loop that keeps the running total safe."""

from __future__ import annotations

import os
import sys

_d = os.path.dirname(os.path.abspath(__file__))
while _d != os.path.dirname(_d) and not os.path.isdir(os.path.join(_d, "_shared")):
    _d = os.path.dirname(_d)
sys.path.insert(0, _d)

from _shared.bpmn_check import (  # noqa: E402
    NS,
    fail,
    parse_bpmn,
    require_di_for_visible_elements,
    require_no_private_connector_values,
    require_sequence_integrity,
)
from _shared.process_run import finished, process_run  # noqa: E402


def main() -> None:
    path, root = parse_bpmn("LoopMultiplyBpmn")

    # Items handled at the same time would overwrite each other's running total. A run
    # that does one thing after the other can't show that, so the file has to.
    markers = root.findall(".//bpmn:multiInstanceLoopCharacteristics", NS)
    if not markers:
        fail("no loop: each number is to be its own step in the run")
    if not any(m.attrib.get("isSequential") == "true" for m in markers):
        fail("the loop handles the numbers at the same time, so they overwrite each other's product")

    for numbers, wanted in (([13, 15, 17], 3315), ([4], 4), ([2, 0, 9], 0)):
        case = f"numbers {numbers}"
        got = finished(process_run(root, {"numbers": numbers}), case)["outputs"].get("product")
        if got != wanted:
            fail(f"{case}: expected {wanted}, the process returns {got!r}")

    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    require_no_private_connector_values(root)
    print(f"OK: {path} multiplies every list tried, one number at a time")


if __name__ == "__main__":
    main()
