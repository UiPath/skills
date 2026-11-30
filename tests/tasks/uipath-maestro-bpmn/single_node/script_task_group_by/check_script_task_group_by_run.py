#!/usr/bin/env python3
"""ScriptTaskGroupByDemo: run the process with an `employees` list the grader
picks and assert `departmentCounts` maps each department to its head count.

Department names differ beyond letter case because variables-all re-cases
object keys (`ops` reads back `Ops`)."""

from __future__ import annotations

import os
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from _shared.bpmn_live import CheckFailure, DebugRetry, debug_evidence, require_clean_run, run_debug  # noqa: E402
from _shared.single_node_live import output_values, prepare, report, require_completed_type  # noqa: E402

NAME = "ScriptTaskGroupByDemo"
LIVE_RUN_DIR = Path("script-task-group-by-live")
DEPARTMENTS = ("finance", "legal", "ops", "sales", "support", "research")
PEOPLE = ("ana", "ben", "chen", "dara", "eli", "fay", "gus", "hana", "ivo")


def pick_inputs(rng: random.Random) -> dict:
    departments = rng.sample(DEPARTMENTS, 3)
    counts = rng.sample((1, 2, 3, 4), 3)
    rows = [d for d, n in zip(departments, counts) for _ in range(n)]
    rng.shuffle(rows)
    return {"employees": [{"name": rng.choice(PEOPLE), "department": d} for d in rows]}


def matches(value, expected: dict[str, int]) -> bool:
    if not isinstance(value, dict):
        return False
    got = {str(k).casefold(): v for k, v in value.items()}
    return set(got) == set(expected) and all(
        type(got[k]) in (int, float) and got[k] == n for k, n in expected.items()
    )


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

    expected = dict(Counter(e["department"] for e in inputs["employees"]))
    values = output_values(process, evidence.variables, "departmentCounts")
    if not any(matches(v, expected) for v in values):
        raise CheckFailure(report(f"departmentCounts should be {expected}", inputs, values))
    print(f"OK: departmentCounts = {expected} (instance {instance_id})")


if __name__ == "__main__":
    try:
        main()
    except CheckFailure as error:
        raise SystemExit(f"FAIL: {error}") from error
