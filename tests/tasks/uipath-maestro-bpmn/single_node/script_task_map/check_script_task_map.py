#!/usr/bin/env python3
"""A few lists are run: every name comes back in capitals and nothing else changes."""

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
        [{"id": "e1", "name": "alice", "team": "ops"}, {"id": "e2", "name": "Bob"}],
        [{"id": "e1", "name": "ALICE", "team": "ops"}, {"id": "e2", "name": "BOB"}],
    ),
    ([{"id": "e3", "name": "josé"}], [{"id": "e3", "name": "JOSÉ"}]),
    ([], []),
)


def main() -> None:
    path, root = parse_bpmn("ScriptTaskMapDemo")
    if not elements(root, "scriptTask"):
        fail("no script step: the process does this work itself")
    for given, wanted in CASES:
        case = f"people {given}"
        got = finished(process_run(root, {"people": given}), case)["outputs"].get("upperPeople")
        if got != wanted:
            fail(f"{case}: expected {wanted}, the process returns {got}")
    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    print(f"OK: {path} returns every name in capitals")


if __name__ == "__main__":
    main()
