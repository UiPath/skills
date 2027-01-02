#!/usr/bin/env python3
"""Email, SMS, both or neither: each combination is run and must notify exactly
those channels, then record the update once and end.

"Neither" is the case that stops a real run: an inclusive split where no path
applies has nowhere to go. The split and its join are also checked in the file,
because the record step must wait for every channel that was chosen, which a run
that does one thing after the other can't show.
"""

from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")))
from _shared.bpmn_check import (  # noqa: E402
    attr,
    elements,
    fail,
    parse_bpmn,
    require_di_for_visible_elements,
    require_sequence_integrity,
)
from _shared.process_run import finished, process_run  # noqa: E402

RECORD = r"record|log"


def main() -> None:
    path, root = parse_bpmn("NotificationFanout")
    flows = elements(root, "sequenceFlow")

    def leaving(node) -> int:
        return sum(attr(f, "sourceRef") == attr(node, "id") for f in flows)

    def arriving(node) -> int:
        return sum(attr(f, "targetRef") == attr(node, "id") for f in flows)

    gateways = elements(root, "inclusiveGateway")
    if not any(leaving(g) >= 2 for g in gateways):
        fail("no inclusive split: email and SMS are chosen independently and go out at the same time")
    if not any(arriving(g) >= 2 and leaving(g) == 1 for g in gateways):
        fail("no inclusive join: the update must wait for every channel that was chosen")
    for kind in ("inclusiveGateway", "exclusiveGateway", "parallelGateway"):
        for gateway in elements(root, kind):
            if arriving(gateway) == 1 and leaving(gateway) == 1:
                fail(f"{kind} {attr(gateway, 'id')} has one way in and one way out, so it does nothing")

    for email in (True, False):
        for sms in (True, False):
            case = f"email {'wanted' if email else 'not wanted'}, SMS {'wanted' if sms else 'not wanted'}"
            did = finished(process_run(root, {"wantsEmail": email, "wantsSms": sms}), case)["did"]
            for channel, called, wanted in (("email", r"e-?mail", email), ("SMS", r"\bsms\b|text message", sms)):
                sent = any(re.search(called, step, re.IGNORECASE) for step in did)
                if sent is not wanted:
                    fail(f"{case}: {channel} was {'sent' if sent else 'not sent'}; the run did {did}")
            if sum(bool(re.search(RECORD, step, re.IGNORECASE)) for step in did) != 1:
                fail(f"{case}: the update must be recorded once; the run did {did}")

    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    print(f"OK: {path} notifies the chosen channels for all four combinations, then records once")


if __name__ == "__main__":
    main()
