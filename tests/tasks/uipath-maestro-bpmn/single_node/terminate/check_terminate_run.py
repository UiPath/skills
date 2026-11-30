#!/usr/bin/env python3
"""TerminateParallel: run the process once and assert the terminate end event
stopped the whole instance.

Branch B waits 10 minutes before its task, so the run reaches a terminal state
inside this budget only if the terminate end event on branch A ended the
instance. Asserted: the run completed with no incidents, a terminate end event
completed, and no plain end event did (branch B never finished)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from _shared.bpmn_live import BPMN_NS, CheckFailure, DebugRetry, debug_evidence, q, require_clean_run, run_debug  # noqa: E402
from _shared.single_node_live import executions, prepare  # noqa: E402

NAME = "TerminateParallel"
LIVE_RUN_DIR = Path("terminate-parallel-live")


def end_event_ids(process) -> tuple[set[str], set[str]]:
    terminating, plain = set(), set()
    for event in process.iter(q(BPMN_NS, "endEvent")):
        target = terminating if event.find(q(BPMN_NS, "terminateEventDefinition")) is not None else plain
        target.add(event.attrib.get("id", ""))
    return terminating, plain


def main() -> None:
    _bpmn, process, project = prepare(NAME, LIVE_RUN_DIR)
    terminating, plain = end_event_ids(process)
    if not terminating:
        raise CheckFailure("the process has no end event with a terminateEventDefinition")

    # No side effects, so a transient CLI failure may be retried.
    debug_data, instance_id = run_debug(
        project, {}, LIVE_RUN_DIR / "debug.log", timeout=240, retry=DebugRetry.TRANSIENT
    )
    evidence = debug_evidence(instance_id)
    require_clean_run(debug_data, evidence)

    completed = {i for i, _ in executions(debug_data)}
    if not completed & terminating:
        raise CheckFailure(
            f"no terminate end event {sorted(terminating)} completed; completed: {sorted(completed)}"
        )
    finished_plain = completed & plain
    if finished_plain:
        raise CheckFailure(
            f"branch B reached its plain end event {sorted(finished_plain)}: the terminate end event "
            "did not stop the instance before branch B's wait elapsed"
        )
    stopped = [i for i, _ in executions(debug_data, "terminated")]
    print(f"OK: terminate end {sorted(completed & terminating)} ended the run; stopped elements {stopped} (instance {instance_id})")


if __name__ == "__main__":
    try:
        main()
    except CheckFailure as error:
        raise SystemExit(f"FAIL: {error}") from error
