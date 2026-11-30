#!/usr/bin/env python3
"""SubflowDemo: run the process with a `text` the grader picks and assert
`reversed` reads back that string reversed, computed by a script task that ran
inside an embedded subProcess."""

from __future__ import annotations

import os
import random
import string
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from _shared.bpmn_live import BPMN_NS, CheckFailure, DebugRetry, debug_evidence, q, require_clean_run, run_debug  # noqa: E402
from _shared.single_node_live import executions, output_values, prepare, report, require_completed_type  # noqa: E402

NAME = "SubflowDemo"
LIVE_RUN_DIR = Path("subflow-demo-live")


def pick_inputs(rng: random.Random) -> dict:
    words = ["".join(rng.choices(string.ascii_letters + string.digits, k=rng.randint(3, 6))) for _ in range(3)]
    return {"text": f"{words[0]} {words[1]}-{words[2]}!"}


def inner_script_ids(process) -> set[str]:
    return {
        task.attrib.get("id", "")
        for sub in process.iter(q(BPMN_NS, "subProcess"))
        for task in sub.iter(q(BPMN_NS, "scriptTask"))
    }


def main() -> None:
    _bpmn, process, project = prepare(NAME, LIVE_RUN_DIR)
    inner = inner_script_ids(process)
    if not inner:
        raise CheckFailure("no scriptTask sits inside an embedded bpmn:subProcess")

    inputs = pick_inputs(random.SystemRandom())
    # No side effects, so a transient CLI failure may be retried.
    debug_data, instance_id = run_debug(
        project, inputs, LIVE_RUN_DIR / "debug.log", timeout=240, retry=DebugRetry.TRANSIENT
    )
    evidence = debug_evidence(instance_id)
    require_clean_run(debug_data, evidence)
    require_completed_type(debug_data, "SubProcess")
    ran_inside = inner & {i for i, _ in executions(debug_data)}
    if not ran_inside:
        raise CheckFailure(f"no script task inside the subProcess completed: {sorted(inner)}")

    expected = inputs["text"][::-1]
    values = output_values(process, evidence.variables, "reversed")
    if expected not in values:
        raise CheckFailure(report(f"reversed should be {expected!r}", inputs, values))
    print(f"OK: reversed = {expected!r} via {sorted(ran_inside)} (instance {instance_id})")


if __name__ == "__main__":
    try:
        main()
    except CheckFailure as error:
        raise SystemExit(f"FAIL: {error}") from error
