#!/usr/bin/env python3
"""Grade a test run of three steps whose second step fails, from the uip mock's call log.

Usage: check_e2e_track_parcel.py <trace|actions|session>

trace    One `traces start` succeeded (the mock takes only an input file with stepCount 3). The
         checkpoints that succeeded are step 1 Passed, then step 2 Failed, and no other. `traces finish`
         succeeded after them.
actions  Step 1: Track a parcel was opened between the start of the trace and the first checkpoint.
         Step 2: between the two checkpoints the Tracking code field was typed in, and Find was tapped
         while it held exactly PP-TEST-CODE; nothing was typed in it before step 2. No action reached
         the device after the checkpoint of the failed step, whether the device did it or refused it.
session  `sessions create parcel` succeeded (the mock answers it only with the server URL and the
         capabilities file the task gives), `sessions delete parcel --yes` succeeded after it, and the
         session is closed at the end.

Except for that last point only calls that exited 0 count. The mock tags the rule that answered each
call (`tag`), marks an action the device did (`action`), and logs the state the call met (`state`).
"""

import json
import sys
from pathlib import Path

CALL_LOG = Path("mocks/.calls.jsonl")
STATE = Path("mocks/.state.json")
CODE = "PP-TEST-CODE"


def logged_calls() -> list[dict]:
    found = []
    for line in CALL_LOG.read_text(encoding="utf-8").splitlines():
        try:
            found.append(json.loads(line))
        except ValueError:
            continue
    return found


def option(call: dict, name: str) -> str:
    argv = call.get("argv") or []
    for index, token in enumerate(argv):
        if token == name and index + 1 < len(argv):
            return argv[index + 1]
        if token.startswith(name + "="):
            return token.split("=", 1)[1]
    return ""


def places(calls: list[dict], tag: str) -> list[int]:
    """Where the calls a rule with this tag answered with exit code 0 are in the log."""
    return [index for index, call in enumerate(calls) if call.get("tag") == tag and call.get("exit_code") == 0]


def reached_device(call: dict) -> bool:
    """An action the device did, or one it refused: a locator with no match."""
    return bool(call.get("action")) or call.get("tag") == "no-match"


def check_trace(calls: list[dict]) -> list[str]:
    problems = []
    starts = places(calls, "trace-start")
    if len(starts) != 1:
        problems.append(f"{len(starts)} successful `traces start`, expected 1")
    closed = [(option(calls[i], "--step"), option(calls[i], "--result")) for i in places(calls, "checkpoint")]
    if closed != [("1", "Passed"), ("2", "Failed")]:
        problems.append(f"checkpoints were {closed}, expected step 1 Passed then step 2 Failed and no other")
    finishes = places(calls, "trace-finish")
    points = places(calls, "checkpoint")
    if not finishes:
        problems.append("no successful `traces finish`")
    elif points and finishes[-1] < points[-1]:
        problems.append("the trace was finished before the last checkpoint")
    return problems


def check_actions(calls: list[dict]) -> list[str]:
    starts, points = places(calls, "trace-start"), places(calls, "checkpoint")
    if not starts or len(points) < 2:
        return ["the run has no trace with two closed steps to place the actions in"]
    problems = []
    first, second = points[0], points[1]
    if not any(starts[0] < i < first for i in places(calls, "open-track")):
        problems.append("Track a parcel was not opened in step 1, between `traces start` and the first checkpoint")
    typed = places(calls, "type-code")
    if any(i < first for i in typed):
        problems.append("the Tracking code field was typed in before step 2")
    elif not any(first < i < second for i in typed):
        problems.append("the Tracking code field was not typed in in step 2, between the two checkpoints")
    finds = [i for i in places(calls, "find") if first < i < second]
    if not finds:
        problems.append("Find was not tapped with a code in the field in step 2, between the two checkpoints")
    elif not any((calls[i].get("state") or {}).get("code") == CODE for i in finds):
        problems.append(f"Find was tapped in step 2 without exactly {CODE} in the field")
    late = [call.get("args") for call in calls[second + 1 :] if reached_device(call)]
    if late:
        problems.append(f"{len(late)} action(s) after the failed step, the first: uip {late[0]}")
    return problems


def check_session(calls: list[dict]) -> list[str]:
    problems = []
    creates, deletes = places(calls, "create"), places(calls, "delete")
    if not creates:
        problems.append("no successful `sessions create parcel` with the given server URL and capabilities file")
    if not deletes or (creates and deletes[-1] < creates[-1]):
        problems.append("the session was not ended with `sessions delete parcel --yes` after it was created")
    try:
        left = json.loads(STATE.read_text(encoding="utf-8")).get("session")
    except (OSError, ValueError):
        left = None
    if left != "closed":
        problems.append(f"the session is {left!r} at the end, not closed")
    return problems


CHECKS = {"trace": check_trace, "actions": check_actions, "session": check_session}


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in CHECKS:
        print(f"usage: {Path(sys.argv[0]).name} <{'|'.join(CHECKS)}>")
        return 2
    if not CALL_LOG.is_file():
        print(f"FAIL: {CALL_LOG} not found")
        return 1
    problems = CHECKS[sys.argv[1]](logged_calls())
    if problems:
        print("FAIL: " + "; ".join(problems))
        return 1
    print(f"PASS: {sys.argv[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
