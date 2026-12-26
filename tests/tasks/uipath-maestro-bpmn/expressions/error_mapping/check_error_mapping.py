#!/usr/bin/env python3
"""The stock service answers, is unavailable, or fails some other way: each one is
run, and each must reach its own end.

How the error is told apart (a handler for that code, a condition on the caught
error, an error mapping) is up to the author.
"""

from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")))
from _shared.bpmn_check import (  # noqa: E402
    fail,
    parse_bpmn,
    require_di_for_visible_elements,
    require_no_private_connector_values,
    require_sequence_integrity,
)
from _shared.process_run import finished, process_run  # noqa: E402

CALL = r"stock|service"
CASES = {
    "the service answers": ("({})", r"done|complete|stock"),
    "the service is unavailable": ("fail('SERVICE_UNAVAILABLE')", r"later|unavailable"),
    "the service fails another way": ("fail('BAD_REQUEST')", r"fail|error"),
}


def main() -> None:
    path, root = parse_bpmn("ErrorMappingBpmn")
    seen: dict[str, str] = {}
    for case, (answer, wanted) in CASES.items():
        run = finished(process_run(root, steps={CALL: answer}), case)
        if len(run["ends"]) != 1:
            fail(f"{case}: expected one end, the run reached {run['ends']}")
        end = run["ends"][0]
        if not re.search(wanted, end, re.IGNORECASE):
            fail(f"{case}: the run ends at {end!r}")
        if end in seen:
            fail(f"{case} ends at {end!r}, the same as when {seen[end]}")
        seen[end] = case
    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    require_no_private_connector_values(root)
    print(f"OK: {path} ends in its own way for each outcome: {', '.join(seen)}")


if __name__ == "__main__":
    main()
