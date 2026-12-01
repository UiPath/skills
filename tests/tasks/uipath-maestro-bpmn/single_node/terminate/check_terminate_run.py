#!/usr/bin/env python3
"""TerminateParallel: run the process once and assert the terminate end event
stopped the whole instance while branch B was still waiting.

Branch B waits 10 minutes on a timer before its task, so the run reaches a
terminal state inside this budget only if the terminate end event on branch A
ended the instance. Asserted: the process forks from a parallel gateway with one
timer on the other branch; the run completed with no incidents, the parallel
gateway and a terminate end event completed, no plain end event did, and the
timer was terminated mid-wait."""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from _shared.bpmn_live import BPMN_NS, CheckFailure, DebugRetry, q, require_clean_run, run_debug  # noqa: E402
from _shared.single_node_live import evidence, executions, prepare, require_completed_type, tenant_calls  # noqa: E402

NAME = "TerminateParallel"
LIVE_RUN_DIR = Path("terminate-parallel-live")
NODES = {"startEvent", "parallelGateway", "intermediateCatchEvent", "task", "scriptTask", "endEvent"}


def end_event_ids(process) -> tuple[set[str], set[str]]:
    terminating, plain = set(), set()
    for event in process.iter(q(BPMN_NS, "endEvent")):
        target = terminating if event.find(q(BPMN_NS, "terminateEventDefinition")) is not None else plain
        target.add(event.attrib.get("id", ""))
    return terminating, plain


def timer_ids(process) -> set[str]:
    return {
        event.attrib.get("id", "")
        for event in process.iter(q(BPMN_NS, "intermediateCatchEvent"))
        if event.find(q(BPMN_NS, "timerEventDefinition")) is not None
    }


def main() -> None:
    _bpmn, process, project = prepare(NAME, LIVE_RUN_DIR, NODES)
    terminating, plain = end_event_ids(process)
    if not terminating:
        raise CheckFailure("the process has no end event with a terminateEventDefinition")
    if process.find(f".//{q(BPMN_NS, 'parallelGateway')}") is None:
        raise CheckFailure("the branches do not fork from a bpmn:parallelGateway")
    timers = timer_ids(process)
    if len(timers) != 1:
        raise CheckFailure(f"expected one intermediate timer catch event on branch B, found {sorted(timers)}")

    with tenant_calls():
        # No side effects, so a transient CLI failure may be retried.
        debug_data, instance_id = run_debug(
            project, {}, LIVE_RUN_DIR / "debug.log", timeout=240, retry=DebugRetry.TRANSIENT
        )
        found = evidence(instance_id)
    require_clean_run(debug_data, found)
    require_completed_type(debug_data, "ParallelGateway")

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
    stopped = {i for i, _ in executions(debug_data, "terminated")}
    if not stopped & timers:
        raise CheckFailure(
            f"branch B's timer {sorted(timers)} was not terminated mid-wait; terminated elements: {sorted(stopped)}"
        )
    print(f"OK: terminate end {sorted(completed & terminating)} stopped timer {sorted(stopped & timers)} (instance {instance_id})")


if __name__ == "__main__":
    try:
        main()
    except CheckFailure as error:
        raise SystemExit(f"FAIL: {error}") from error
