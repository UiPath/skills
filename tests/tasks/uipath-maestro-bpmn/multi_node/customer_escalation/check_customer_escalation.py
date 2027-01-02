#!/usr/bin/env python3
"""Four requests are run: only an urgent one from a VIP reaches a person, every other one gets a ticket."""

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
    made_of,
    parse_bpmn,
    require_di_for_visible_elements,
    require_no_private_connector_values,
    require_sequence_integrity,
)
from _shared.process_run import finished, process_run  # noqa: E402

CASES = (
    ("urgent, from a VIP", "URGENT: we cannot log in", "acme.com", True),
    ("an outage, from a VIP", "Outage in the billing system", "acme.com", True),
    ("urgent, not a VIP", "Urgent question", "example.org", False),
    ("not urgent, from a VIP", "How do I change my logo?", "acme.com", False),
    ("neither", "How do I change my logo?", "example.org", False),
)


def main() -> None:
    path, root = parse_bpmn("CustomerEscalation")
    ends = {}
    for case, subject, domain, person in CASES:
        run = finished(process_run(root, {"subject": subject, "senderDomain": domain}), case)
        escalated = any(re.search(r"escalate to specialist", step, re.IGNORECASE) for step in run["did"])
        if escalated is not person:
            fail(f"{case}: a specialist {'does not see it' if person else 'gets it'}; the run did {run['did']}")
        if not person and not run["outputs"].get("ticketId"):
            fail(f"{case}: no ticket id comes back; the process returns {run['outputs']}")
        ends.setdefault(person, set()).update(run["ends"])
    if ends[True] & ends[False]:
        fail(f"escalated and ticketed requests both end at {sorted(ends[True] & ends[False])}")
    if not elements(root, "userTask"):
        fail("the specialist's step is not a person's step (bpmn:userTask)" + made_of(root))

    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    require_no_private_connector_values(root)
    assert_openable_package(path, root)
    print(f"OK: {path} sends urgent VIP requests to a specialist and gives the rest a ticket")


if __name__ == "__main__":
    main()
