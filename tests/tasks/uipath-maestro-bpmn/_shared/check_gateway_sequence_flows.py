#!/usr/bin/env python3
"""Invoices on both sides of the limit are run: the right check, then both follow-ups, then one end."""

from __future__ import annotations

import os
import re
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
    require_no_private_connector_values,
    require_sequence_integrity,
)
from _shared.process_run import finished, process_run  # noqa: E402

CASES = ((250, False), (999.99, False), (1000, True), (50000, True))


def main() -> None:
    path, root = parse_bpmn("InvoiceTriageBpmn")
    for amount, person in CASES:
        case = f"an invoice of {amount}"
        run = finished(process_run(root, {"invoiceId": "INV-1", "amount": amount}), case)
        did = run["did"]

        def step(about: str) -> list[int]:
            return [i for i, name in enumerate(did) if re.search(about, name, re.IGNORECASE)]

        intake, manager, auto = step(r"record|intake"), step(r"manager|review"), step(r"auto")
        if not auto and not manager and any(re.search(r"approv", str(v), re.IGNORECASE) for v in run["vars"].values()):
            # a step that only sets the decision to approved is the automatic approval, whatever it is called
            auto = step(r"decision|status|outcome|approv")
        notify, archive = step(r"notif|tell|email|inform"), step(r"archiv")
        if bool(manager) is not person or bool(auto) is person:
            fail(f"{case}: expected {'the manager' if person else 'automatic approval'}, the run did {did}")
        if len(notify) != 1 or len(archive) != 1:
            fail(f"{case}: the requester is told once and the decision archived once; the run did {did}")
        if not intake or not intake[0] < (manager or auto)[0] < min(notify[0], archive[0]):
            fail(f"{case}: record it, decide, then the two follow-ups; the run did {did}")
        if len(run["ends"]) != 1:
            fail(f"{case}: both follow-ups lead to one end, the run reached {run['ends']}")
    # A run that does one thing after the other can't show that the follow-ups go out together.
    if not elements(root, "parallelGateway"):
        fail("the two follow-ups are not started at the same time")

    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    require_no_private_connector_values(root)
    print(f"OK: {path} decides on the amount, then runs both follow-ups before its one end")


if __name__ == "__main__":
    main()
