#!/usr/bin/env python3
"""A few lists are run: only orders of 100 or more come back, unchanged and in order."""

from __future__ import annotations

import os
import sys

_d = os.path.dirname(os.path.abspath(__file__))
while _d != os.path.dirname(_d) and not os.path.isdir(os.path.join(_d, "_shared")):
    _d = os.path.dirname(_d)
sys.path.insert(0, _d)

from _shared.bpmn_check import (  # noqa: E402
    elements,
    fail,
    parse_bpmn,
    require_di_for_visible_elements,
    require_sequence_integrity,
)
from _shared.process_run import finished, process_run  # noqa: E402

CASES = (
    (
        [{"id": "a", "amount": 99.99}, {"id": "b", "amount": 100, "customer": "acme"}, {"id": "c", "amount": 2500}],
        [{"id": "b", "amount": 100, "customer": "acme"}, {"id": "c", "amount": 2500}],
    ),
    ([{"id": "a", "amount": 5}], []),
    ([], []),
)


def main() -> None:
    path, root = parse_bpmn("ScriptTaskFilterDemo")
    if not elements(root, "scriptTask"):
        fail("no script step: the process does this work itself")
    for given, wanted in CASES:
        case = f"orders {given}"
        got = finished(process_run(root, {"orders": given}), case)["outputs"].get("largeOrders")
        if got != wanted:
            fail(f"{case}: expected {wanted}, the process returns {got}")
    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    print(f"OK: {path} returns only the large orders")


if __name__ == "__main__":
    main()
