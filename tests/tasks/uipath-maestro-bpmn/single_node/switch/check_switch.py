#!/usr/bin/env python3
"""One decision with a path for each quarter: run the four quarters and look at the season and the end of each."""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
from _shared.bpmn_check import (  # noqa: E402
    attr,
    elements,
    fail,
    made_of,
    one_or_more,
    parse_bpmn,
    require_di_for_visible_elements,
    require_sequence_integrity,
)
from _shared.process_run import finished, process_run  # noqa: E402

SEASONS = {1: "Spring", 2: "Summer", 3: "Fall", 4: "Winter"}


def main() -> None:
    path, root = parse_bpmn("SeasonLookup")

    if not elements(root, "startEvent"):
        fail("no start event")
    if not elements(root, "endEvent"):
        fail("no end event")

    flows = elements(root, "sequenceFlow")
    ways = {attr(g, "id"): [f for f in flows if attr(f, "sourceRef") == attr(g, "id")] for g in one_or_more(root, "exclusiveGateway")}
    decision = next((g for g, out in ways.items() if len(out) >= 4), None)
    if decision is None:
        fail(f"no one decision has a path for each quarter; paths out of each: { {g: len(out) for g, out in ways.items()} }")

    # What happens to a quarter that isn't 1 to 4 is the author's choice: an end of its own, an error, or the last path.
    ends: dict[str, int] = {}
    for quarter, season in SEASONS.items():
        run = finished(process_run(root, {"quarter": quarter}), f"quarter {quarter}")
        got = run["outputs"].get("season")
        if got != season:
            fail(f"quarter {quarter}: expected season {season!r}, the process returns {run['outputs']}{made_of(root)}")
        if len(run["ends"]) != 1 or run["ends"][0] in ends:
            fail(f"quarter {quarter} ends at {run['ends']}, which is not an end of its own")
        ends[run["ends"][0]] = quarter

    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    print(f"OK: {path} takes one decision, and each quarter returns its season at its own end")


if __name__ == "__main__":
    main()
