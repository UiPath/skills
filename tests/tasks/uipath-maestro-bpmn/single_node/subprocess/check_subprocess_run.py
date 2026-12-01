#!/usr/bin/env python3
"""SubflowDemo: run the process with a `text` the grader picks and assert
`reversed` reads back that string reversed, computed by a script task that ran
inside an embedded subProcess (its own recorded output is the reversed text)."""

from __future__ import annotations

import os
import random
import string
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from _shared.bpmn_live import (  # noqa: E402
    BPMN_NS, CheckFailure, DebugRetry, element_output_records, q, require_clean_run, run_debug,
)
from _shared.single_node_live import (  # noqa: E402
    end_output, evidence, executions, prepare, report, require_completed_type, tenant_calls,
)

NAME = "SubflowDemo"
LIVE_RUN_DIR = Path("subflow-demo-live")
NODES = {"startEvent", "subProcess", "scriptTask", "task", "endEvent"}


def pick_inputs(rng: random.Random) -> dict:
    words = ["".join(rng.choices(string.ascii_letters + string.digits, k=rng.randint(3, 6))) for _ in range(3)]
    return {"text": f"{words[0]} {words[1]}-{words[2]}!"}


def holds(value, target: str) -> bool:
    if isinstance(value, dict):
        return any(holds(v, target) for v in value.values())
    if isinstance(value, list):
        return any(holds(v, target) for v in value)
    return value == target


def inner_script_ids(process) -> set[str]:
    return {
        task.attrib.get("id", "")
        for sub in process.iter(q(BPMN_NS, "subProcess"))
        for task in sub.iter(q(BPMN_NS, "scriptTask"))
    }


def require_inner_script(process) -> None:
    if not inner_script_ids(process):
        raise CheckFailure("no scriptTask sits inside an embedded bpmn:subProcess")


def main() -> None:
    _bpmn, process, project = prepare(NAME, LIVE_RUN_DIR, NODES, check=require_inner_script)
    inner = inner_script_ids(process)

    inputs = pick_inputs(random.SystemRandom())
    with tenant_calls():
        # No side effects, so a transient CLI failure may be retried.
        debug_data, instance_id = run_debug(
            project, inputs, LIVE_RUN_DIR / "debug.log", timeout=240, retry=DebugRetry.TRANSIENT
        )
        found = evidence(instance_id)
    require_clean_run(debug_data, found)
    require_completed_type(debug_data, "SubProcess")
    ran_inside = sorted(inner & {i for i, _ in executions(debug_data)})
    if not ran_inside:
        raise CheckFailure(f"no script task inside the subProcess completed: {sorted(inner)}")

    expected = inputs["text"][::-1]
    end, value = end_output(process, debug_data, found.variables, "reversed")
    if value != expected:
        raise CheckFailure(report(f"reversed should be {expected!r}", inputs, value))
    recorded = element_output_records(found.variables, tuple(ran_inside))
    if not holds(recorded, expected):
        raise CheckFailure(
            f"the script task inside the subProcess {ran_inside} did not compute the reversed text; "
            f"it recorded {recorded}"
        )
    print(f"OK: reversed = {expected!r} computed by {ran_inside}, returned at {end} (instance {instance_id})")


if __name__ == "__main__":
    try:
        main()
    except CheckFailure as error:
        raise SystemExit(f"FAIL: {error}") from error
