#!/usr/bin/env python3
"""The process is run ninety times: every face comes up, nothing else does, and the end matches the roll."""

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

ROLLS = 90


def main() -> None:
    path, root = parse_bpmn("DiceRollerBpmn")
    seen = set()
    for _ in range(ROLLS):
        run = finished(process_run(root), "a roll")
        roll = run["outputs"].get("roll")
        if roll not in range(1, 7) or isinstance(roll, (bool, float)):
            fail(f"a roll of {roll!r} is not on a six-sided die")
        wanted = "high" if roll >= 4 else "low"
        if not any(wanted in end.lower() for end in run["ends"]):
            fail(f"a roll of {roll} is {wanted}, but the run ends at {run['ends']}")
        seen.add(roll)
    # Ninety fair rolls miss one of the six faces about once in two million runs.
    if seen != set(range(1, 7)):
        fail(f"{ROLLS} rolls only gave {sorted(seen)}")

    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    require_no_private_connector_values(root)
    print(f"OK: {path} rolls a fair die and ends high or low to match")


if __name__ == "__main__":
    main()
