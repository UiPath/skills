#!/usr/bin/env python3
"""ScriptTaskFilterDemo: run the process with an `orders` list the grader picks
and assert `largeOrders` holds exactly the rows whose `amount` is at least 100,
unchanged and in input order. The list always holds 100 itself and a value just
under it."""

from __future__ import annotations

import os
import random
import string
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from _shared.bpmn_live import CheckFailure, DebugRetry, require_clean_run, run_debug  # noqa: E402
from _shared.single_node_live import (  # noqa: E402
    end_output, evidence, prepare, report, require_completed_type, same_rows, tenant_calls,
)

NAME = "ScriptTaskFilterDemo"
LIVE_RUN_DIR = Path("script-task-filter-live")
NODES = {"startEvent", "scriptTask", "task", "endEvent"}
THRESHOLD = 100
CUSTOMERS = ("acme", "globex", "initech", "umbrella", "hooli", "stark")


def pick_inputs(rng: random.Random) -> dict:
    amounts = [THRESHOLD, 99.5, rng.randint(101, 900), rng.randint(1, 99), rng.randint(101, 900)]
    rng.shuffle(amounts)
    ids = rng.sample([f"ord-{c}{rng.randint(10, 99)}" for c in string.ascii_lowercase], len(amounts))
    return {"orders": [{"id": i, "amount": a, "customer": rng.choice(CUSTOMERS)} for i, a in zip(ids, amounts)]}


def main() -> None:
    _bpmn, process, project = prepare(NAME, LIVE_RUN_DIR, NODES)
    inputs = pick_inputs(random.SystemRandom())
    with tenant_calls():
        # No side effects, so a transient CLI failure may be retried.
        debug_data, instance_id = run_debug(
            project, inputs, LIVE_RUN_DIR / "debug.log", timeout=240, retry=DebugRetry.TRANSIENT
        )
        found = evidence(instance_id)
    require_clean_run(debug_data, found)
    require_completed_type(debug_data, "ScriptTask")

    expected = [o for o in inputs["orders"] if o["amount"] >= THRESHOLD]
    end, value = end_output(process, debug_data, found.variables, "largeOrders")
    if not same_rows(value, expected):
        raise CheckFailure(report(f"largeOrders should be the rows {expected}", inputs, value))
    print(f"OK: largeOrders = {expected} at end event {end} (instance {instance_id})")


if __name__ == "__main__":
    try:
        main()
    except CheckFailure as error:
        raise SystemExit(f"FAIL: {error}") from error
