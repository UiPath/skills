#!/usr/bin/env python3
"""SeasonLookup: run the process once per quarter and assert `season` reads back
the matching name each time, that an exclusive gateway decided every run, and
that each run finished on exactly one end event, a different one per quarter."""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from _shared.bpmn_live import CheckFailure, DebugRetry, require_clean_run, run_debug  # noqa: E402
from _shared.single_node_live import (  # noqa: E402
    end_output, evidence, prepare, report, require_completed_type, tenant_calls,
)

NAME = "SeasonLookup"
LIVE_RUN_DIR = Path("season-lookup-live")
NODES = {"startEvent", "exclusiveGateway", "task", "scriptTask", "endEvent"}
QUARTERS = (1, 2, 3, 4)
SEASONS = {1: "Spring", 2: "Summer", 3: "Fall", 4: "Winter"}


def main() -> None:
    _bpmn, process, project = prepare(NAME, LIVE_RUN_DIR, NODES)
    ends: dict[int, str] = {}
    for quarter in QUARTERS:
        inputs = {"quarter": quarter}
        with tenant_calls():
            # No side effects, so a transient CLI failure may be retried.
            debug_data, instance_id = run_debug(
                project, inputs, LIVE_RUN_DIR / f"debug-q{quarter}.log", timeout=120, retry=DebugRetry.TRANSIENT
            )
            found = evidence(instance_id)
        require_clean_run(debug_data, found)
        require_completed_type(debug_data, "ExclusiveGateway")

        end, value = end_output(process, debug_data, found.variables, "season")
        expected = SEASONS[quarter]
        if not (isinstance(value, str) and value.strip().casefold() == expected.casefold()):
            raise CheckFailure(report(f"season should be {expected!r}", inputs, value))
        ends[quarter] = end
        print(f"OK: quarter {quarter} -> {expected} via {end} (instance {instance_id})")

    if len(set(ends.values())) != len(QUARTERS):
        raise CheckFailure(f"the four quarters did not each finish on their own end event: {ends}")
    print("OK: each quarter finished on a different end event")


if __name__ == "__main__":
    try:
        main()
    except CheckFailure as error:
        raise SystemExit(f"FAIL: {error}") from error
