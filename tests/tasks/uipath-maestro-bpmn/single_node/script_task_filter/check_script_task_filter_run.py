#!/usr/bin/env python3
"""ScriptTaskFilterDemo: run the process with an `orders` list the grader picks
and assert `largeOrders` holds exactly the rows whose `amount` is at least 100,
in input order. The list always holds 100 itself and a value just under it."""

from __future__ import annotations

import os
import random
import string
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from _shared.bpmn_live import CheckFailure, DebugRetry, debug_evidence, require_clean_run, run_debug  # noqa: E402
from _shared.single_node_live import field, output_values, prepare, report, require_completed_type  # noqa: E402

NAME = "ScriptTaskFilterDemo"
LIVE_RUN_DIR = Path("script-task-filter-live")
THRESHOLD = 100


def pick_inputs(rng: random.Random) -> dict:
    amounts = [THRESHOLD, 99.5, rng.randint(101, 900), rng.randint(1, 99), rng.randint(101, 900)]
    rng.shuffle(amounts)
    ids = rng.sample([f"ord-{c}{rng.randint(10, 99)}" for c in string.ascii_lowercase], len(amounts))
    return {"orders": [{"id": i, "amount": a} for i, a in zip(ids, amounts)]}


def matches(value, expected: list[tuple]) -> bool:
    if not isinstance(value, list) or len(value) != len(expected):
        return False
    return [(field(row, "id"), field(row, "amount")) for row in value] == expected


def main() -> None:
    _bpmn, process, project = prepare(NAME, LIVE_RUN_DIR)
    inputs = pick_inputs(random.SystemRandom())
    # No side effects, so a transient CLI failure may be retried.
    debug_data, instance_id = run_debug(
        project, inputs, LIVE_RUN_DIR / "debug.log", timeout=240, retry=DebugRetry.TRANSIENT
    )
    evidence = debug_evidence(instance_id)
    require_clean_run(debug_data, evidence)
    require_completed_type(debug_data, "ScriptTask")

    expected = [(o["id"], o["amount"]) for o in inputs["orders"] if o["amount"] >= THRESHOLD]
    values = output_values(process, evidence.variables, "largeOrders")
    if not any(matches(v, expected) for v in values):
        raise CheckFailure(report(f"largeOrders should be the rows {expected}", inputs, values))
    print(f"OK: largeOrders = {expected} (instance {instance_id})")


if __name__ == "__main__":
    try:
        main()
    except CheckFailure as error:
        raise SystemExit(f"FAIL: {error}") from error
