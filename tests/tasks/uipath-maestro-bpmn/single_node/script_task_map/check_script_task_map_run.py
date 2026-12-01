#!/usr/bin/env python3
"""ScriptTaskMapDemo: run the process with a `people` list the grader picks and
assert `upperPeople` holds the same rows, in order, with each `name` uppercased
and every other field unchanged."""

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

NAME = "ScriptTaskMapDemo"
LIVE_RUN_DIR = Path("script-task-map-live")
NODES = {"startEvent", "scriptTask", "task", "endEvent"}


def pick_inputs(rng: random.Random) -> dict:
    names = ["".join(rng.choices(string.ascii_lowercase, k=rng.randint(4, 8))) for _ in range(3)]
    names[1] = f"{names[1]} {rng.choice(string.ascii_lowercase)}."
    ids = rng.sample([f"emp-{c}{rng.randint(10, 99)}" for c in string.ascii_lowercase], len(names))
    return {"people": [{"id": i, "name": n} for i, n in zip(ids, names)]}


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

    expected = [{**p, "name": p["name"].upper()} for p in inputs["people"]]
    end, value = end_output(process, debug_data, found.variables, "upperPeople")
    if not same_rows(value, expected):
        raise CheckFailure(report(f"upperPeople should be the rows {expected}", inputs, value))
    print(f"OK: upperPeople = {expected} at end event {end} (instance {instance_id})")


if __name__ == "__main__":
    try:
        main()
    except CheckFailure as error:
        raise SystemExit(f"FAIL: {error}") from error
