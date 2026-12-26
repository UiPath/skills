#!/usr/bin/env python3
"""Each conversion is run and must return the right number, in three separate steps."""

from __future__ import annotations

import os
import re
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


def main() -> None:
    path, root = parse_bpmn("FeetInchesBpmn")
    for direction, given, wanted in (("f2i", 5, "60"), ("i2f", 30, "2.5"), ("y2f", 4, "12")):
        case = f"{given} {direction}"
        run = finished(process_run(root, {"value": given, "direction": direction}), case)
        got = str(run["outputs"].get("result"))
        if not re.search(rf"(?<![\d.]){re.escape(wanted)}(?:\.0+)?(?![\d.]*\d)", got):
            fail(f"{case}: expected {wanted}, the process returns {got!r}")
        if len(run["did"]) < 3:
            fail(f"{case}: reading, converting and writing out are to be three steps; the run did {run['did']}")

    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    require_no_private_connector_values(root)
    print(f"OK: {path} converts all three ways, in separate steps")


if __name__ == "__main__":
    main()
