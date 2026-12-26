#!/usr/bin/env python3
"""A few lists are run and each department must come back with its number of people."""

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
        [
            {"name": "ana", "department": "ops"},
            {"name": "ben", "department": "sales"},
            {"name": "cam", "department": "ops"},
        ],
        {"ops": 2, "sales": 1},
    ),
    ([{"name": "dee", "department": "legal"}], {"legal": 1}),
    ([], {}),
)


def main() -> None:
    path, root = parse_bpmn("ScriptTaskGroupByDemo")
    if not elements(root, "scriptTask"):
        fail("no script step: the process does this work itself")
    for given, wanted in CASES:
        case = f"employees {given}"
        got = finished(process_run(root, {"employees": given}), case)["outputs"].get("departmentCounts")
        if got != wanted:
            fail(f"{case}: expected {wanted}, the process returns {got}")
    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    print(f"OK: {path} counts the people in each department")


if __name__ == "__main__":
    main()
