#!/usr/bin/env python3
"""ScriptTaskMapDemo: run the process with a `people` list the grader picks and
assert `upperPeople` holds the same rows, in order, with each `name` uppercased."""

from __future__ import annotations

import os
import random
import string
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from _shared.bpmn_live import CheckFailure, DebugRetry, debug_evidence, require_clean_run, run_debug  # noqa: E402
from _shared.single_node_live import field, output_values, prepare, report, require_completed_type  # noqa: E402

NAME = "ScriptTaskMapDemo"
LIVE_RUN_DIR = Path("script-task-map-live")


def pick_inputs(rng: random.Random) -> dict:
    names = ["".join(rng.choices(string.ascii_lowercase, k=rng.randint(4, 8))) for _ in range(3)]
    names[1] = f"{names[1]} {rng.choice(string.ascii_lowercase)}."
    return {"people": [{"name": n} for n in names]}


def matches(value, expected: list[str]) -> bool:
    if not isinstance(value, list) or len(value) != len(expected):
        return False
    return [field(row, "name") for row in value] == expected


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

    expected = [p["name"].upper() for p in inputs["people"]]
    values = output_values(process, evidence.variables, "upperPeople")
    if not any(matches(v, expected) for v in values):
        raise CheckFailure(report(f"upperPeople should list names {expected}", inputs, values))
    print(f"OK: upperPeople = {expected} (instance {instance_id})")


if __name__ == "__main__":
    try:
        main()
    except CheckFailure as error:
        raise SystemExit(f"FAIL: {error}") from error
