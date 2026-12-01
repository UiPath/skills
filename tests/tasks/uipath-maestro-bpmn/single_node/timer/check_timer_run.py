#!/usr/bin/env python3
"""TimerWait: run the process once and assert the timer really waited.

The prompt asks for a 20-second timer. Asserted: the timer's duration parses to
20 seconds, the run completed with no incidents, the timer catch event completed
in it, and its own StartedAt -> CompletedAt spans the duration, less 1s for the
gap between the engine arming the timer and stamping the execution's StartedAt."""

from __future__ import annotations

import os
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from _shared.bpmn_live import BPMN_NS, CheckFailure, DebugRetry, get_ci, q, require_clean_run, run_debug  # noqa: E402
from _shared.single_node_live import evidence, prepare, tenant_calls  # noqa: E402

NAME = "TimerWait"
LIVE_RUN_DIR = Path("timer-wait-live")
NODES = {"startEvent", "intermediateCatchEvent", "endEvent"}
EXPECTED_SECONDS = 20
TOLERANCE_SECONDS = 1.0
DURATION = re.compile(
    r"^P(?:(?P<d>\d+(?:\.\d+)?)D)?(?:T(?:(?P<h>\d+(?:\.\d+)?)H)?(?:(?P<m>\d+(?:\.\d+)?)M)?(?:(?P<s>\d+(?:\.\d+)?)S)?)?$"
)


def duration_seconds(text: str) -> float | None:
    match = DURATION.match(text.strip().lstrip("=@"))
    if not match or not any(match.groupdict().values()):
        return None
    parts = {k: float(v) if v else 0.0 for k, v in match.groupdict().items()}
    return parts["d"] * 86400 + parts["h"] * 3600 + parts["m"] * 60 + parts["s"]


def timers(process) -> dict[str, str]:
    """Intermediate timer catch event id -> its timeDuration text."""
    found = {}
    for event in process.iter(q(BPMN_NS, "intermediateCatchEvent")):
        duration = event.find(f"{q(BPMN_NS, 'timerEventDefinition')}/{q(BPMN_NS, 'timeDuration')}")
        if duration is not None:
            found[event.attrib.get("id", "")] = (duration.text or "").strip()
    return found


def timestamp(execution: dict, key: str) -> datetime:
    value = get_ci(execution, key)
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00")) if value else None
    except ValueError:
        parsed = None
    if parsed is None or parsed.tzinfo is None:
        raise CheckFailure(f"timer execution {get_ci(execution, 'ElementId')!r} has no UTC {key}: {value!r}")
    return parsed


def main() -> None:
    _bpmn, process, project = prepare(NAME, LIVE_RUN_DIR, NODES)
    found = timers(process)
    if len(found) != 1:
        raise CheckFailure(f"expected one intermediate timer catch event with a timeDuration, found {found}")
    timer_id, text = next(iter(found.items()))
    seconds = duration_seconds(text)
    if seconds != EXPECTED_SECONDS:
        raise CheckFailure(f"timer {timer_id} waits {text!r}; the task asks for {EXPECTED_SECONDS} seconds (PT20S)")

    with tenant_calls():
        # No side effects, so a transient CLI failure may be retried.
        debug_data, instance_id = run_debug(
            project, {}, LIVE_RUN_DIR / "debug.log", timeout=240, retry=DebugRetry.TRANSIENT
        )
        found_evidence = evidence(instance_id)
    require_clean_run(debug_data, found_evidence)

    runs = [
        item for item in get_ci(debug_data, "ElementExecutions", []) or []
        if isinstance(item, dict) and get_ci(item, "ElementId") == timer_id
        and str(get_ci(item, "Status") or "").casefold() == "completed"
    ]
    if not runs:
        raise CheckFailure(f"timer {timer_id} did not complete in the run")
    waited = (timestamp(runs[0], "CompletedAt") - timestamp(runs[0], "StartedAt")).total_seconds()
    if waited < seconds - TOLERANCE_SECONDS:
        raise CheckFailure(f"timer {timer_id} completed after {waited:.1f}s, shorter than its {seconds:.0f}s duration")
    print(f"OK: timer {timer_id} waited {waited:.1f}s for {text} (instance {instance_id})")


if __name__ == "__main__":
    try:
        main()
    except CheckFailure as error:
        raise SystemExit(f"FAIL: {error}") from error
