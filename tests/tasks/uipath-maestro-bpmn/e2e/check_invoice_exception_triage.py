#!/usr/bin/env python3
"""A small and a large invoice are run: only the large one reaches a person, and each has its own end."""

from __future__ import annotations

import os
import re
import sys

_d = os.path.dirname(os.path.abspath(__file__))
while _d != os.path.dirname(_d) and not os.path.isdir(os.path.join(_d, "_shared")):
    _d = os.path.dirname(_d)
sys.path.insert(0, _d)

from _shared.bpmn_assertions import assert_openable_package  # noqa: E402
from _shared.bpmn_check import (  # noqa: E402
    elements,
    fail,
    parse_bpmn,
    require_di_for_visible_elements,
    require_no_private_connector_values,
    require_sequence_integrity,
)
from _shared.process_run import finished, process_run  # noqa: E402

CASES = ((120, False), (9999.99, False), (10000, True), (250000, True))


def main() -> None:
    path, root = parse_bpmn("InvoiceExceptionTriage")
    ends = {True: set(), False: set()}
    for amount, person in CASES:
        case = f"an invoice of {amount}"
        run = finished(process_run(root, {"invoiceId": "INV-1", "amount": amount}), case)
        reviewed = any(re.search(r"review", step, re.IGNORECASE) for step in run["did"])
        if reviewed is not person:
            fail(f"{case}: a person {'does not review it' if person else 'reviews it'}; the run did {run['did']}")
        if len(run["ends"]) != 1:
            fail(f"{case}: expected one end, the run reached {run['ends']}")
        ends[person].update(run["ends"])
    if ends[True] & ends[False]:
        fail(f"reviewed and approved invoices both end at {sorted(ends[True] & ends[False])}")
    if not elements(root, "userTask"):
        fail("the review is not a person's step (bpmn:userTask)")

    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    require_no_private_connector_values(root)
    assert_openable_package(path, root)
    print(f"OK: {path} sends only high-risk invoices to a person")


if __name__ == "__main__":
    main()
