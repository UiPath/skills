#!/usr/bin/env python3
"""The officer sees the vendor, says yes or no, and that decides what happens.

Both answers are given on the form the process shows, and each must lead to its own
step and end. Whether the answer is kept as the button pressed or as a yes/no value
is the author's choice; a form with no button that says "reject" fails.
"""

from __future__ import annotations

import json
import os
import re
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
from _shared.bpmn_check import (  # noqa: E402
    elements,
    fail,
    has_uipath_extension,
    parse_bpmn,
    require_di_for_visible_elements,
    require_no_private_connector_values,
    require_sequence_integrity,
    tag_case_hint,
)
from _shared.process_run import decide, finished, process_run  # noqa: E402

# Not "Onboard approved vendor", a later step that a person may do too.
PEOPLE = r"complian|review|approv(?!ed)"


def main() -> None:
    path, root = parse_bpmn("VendorApprovalBpmn")
    if not [t for t in elements(root, "userTask") if has_uipath_extension(t, "Actions.HITL")]:
        fail("no step where a person decides (bpmn:userTask with Actions.HITL)" + tag_case_hint(root, "userTask"))

    # The officer's own step may be called "approves or rejects vendor": what counts is what follows it.
    asked = {n for t in elements(root, "userTask") if re.search(PEOPLE, n := t.get("name", ""), re.IGNORECASE)}
    ends = {}
    for yes, wanted, other in ((True, r"onboard", r"reject"), (False, r"reject", r"onboard")):
        case = "the officer approves" if yes else "the officer rejects"
        run = finished(process_run(root, steps=decide(root, PEOPLE, yes)), case)
        shown = json.dumps([v for name, v in run["sent"].items() if re.search(PEOPLE, name, re.IGNORECASE)])
        for detail in ("Acme", "710"):
            if detail not in shown:
                fail(f"the officer does not see the vendor's name and credit score ({detail} is missing)")
        after = " / ".join([*(name for name in run["did"] if name not in asked), *run["ends"]])
        if not re.search(wanted, after, re.IGNORECASE) or re.search(other + r"(?!.*review)", after, re.IGNORECASE):
            fail(f"{case}: the run did {run['did']} and ended at {run['ends']}")
        ends[yes] = run["ends"]
    if ends[True] == ends[False]:
        fail(f"approved and rejected vendors both end at {ends[True]}")

    require_no_private_connector_values(root)
    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    print(f"OK: {path} onboards an approved vendor and rejects the other")


if __name__ == "__main__":
    main()
