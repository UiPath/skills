#!/usr/bin/env python3
"""Every operation is run with real numbers, returns the right result, and has its own step."""

from __future__ import annotations

import os
import sys

_d = os.path.dirname(os.path.abspath(__file__))
while _d != os.path.dirname(_d) and not os.path.isdir(os.path.join(_d, "_shared")):
    _d = os.path.dirname(_d)
sys.path.insert(0, _d)

from _shared.bpmn_check import (  # noqa: E402
    fail,
    parse_bpmn,
    require_di_for_visible_elements,
    require_no_private_connector_values,
    require_sequence_integrity,
)
from _shared.process_run import finished, process_run  # noqa: E402

CASES = (("add", 12, 5, 17), ("subtract", 12, 5, 7), ("multiply", 12, 5, 60), ("divide", 12, 5, 2.4))


def main() -> None:
    path, root = parse_bpmn("CalculatorBpmn")
    paths = set()
    for operator, a, b, wanted in CASES:
        case = f"{a} {operator} {b}"
        run = finished(process_run(root, {"operandA": a, "operandB": b, "operator": operator}), case)
        got = run["outputs"].get("result")
        if not isinstance(got, (int, float)) or abs(got - wanted) > 1e-9:
            fail(f"{case}: expected {wanted}, the process returns {got!r}")
        paths.add(tuple(run["did"]))
    if len(paths) < len(CASES):
        fail("the operations share a step; each is to be its own step on its own path")

    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    require_no_private_connector_values(root)
    print(f"OK: {path} calculates all four operations, each on its own path")


if __name__ == "__main__":
    main()
