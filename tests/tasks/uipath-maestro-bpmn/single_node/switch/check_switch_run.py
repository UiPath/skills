#!/usr/bin/env python3
"""SeasonLookup: run the process once per quarter and assert `season` reads back
the matching name each time, that an exclusive gateway decided every run, and
that the four runs finished on four different end events (one branch each)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from _shared.bpmn_live import CheckFailure, DebugRetry, debug_evidence, require_clean_run, run_debug  # noqa: E402
from _shared.single_node_live import executions, output_values, prepare, report, require_completed_type  # noqa: E402

NAME = "SeasonLookup"
LIVE_RUN_DIR = Path("season-lookup-live")
QUARTERS = (1, 2, 3, 4)
SEASONS = {1: "Spring", 2: "Summer", 3: "Fall", 4: "Winter"}


def main() -> None:
    _bpmn, process, project = prepare(NAME, LIVE_RUN_DIR)
    ends: dict[int, list[str]] = {}
    for quarter in QUARTERS:
        inputs = {"quarter": quarter}
        # No side effects, so a transient CLI failure may be retried.
        debug_data, instance_id = run_debug(
            project, inputs, LIVE_RUN_DIR / f"debug-q{quarter}.log", timeout=120, retry=DebugRetry.TRANSIENT
        )
        evidence = debug_evidence(instance_id)
        require_clean_run(debug_data, evidence)
        require_completed_type(debug_data, "ExclusiveGateway")

        values = output_values(process, evidence.variables, "season")
        expected = SEASONS[quarter]
        if not any(isinstance(v, str) and v.strip().casefold() == expected.casefold() for v in values):
            raise CheckFailure(report(f"season should be {expected!r}", inputs, values))
        ends[quarter] = [i for i, t in executions(debug_data) if t == "EndEvent"]
        print(f"OK: quarter {quarter} -> {expected} via {ends[quarter]} (instance {instance_id})")

    distinct = {tuple(e) for e in ends.values()}
    if len(distinct) != len(QUARTERS):
        raise CheckFailure(f"the four quarters did not each finish on their own end event: {ends}")
    print("OK: each quarter finished on a different end event")


if __name__ == "__main__":
    try:
        main()
    except CheckFailure as error:
        raise SystemExit(f"FAIL: {error}") from error
