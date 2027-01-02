#!/usr/bin/env python3
"""InvoiceTransaction: does each decision do the right things to the queue?

Grades what ``uip maestro flow validate`` lets through. It reports a missing
required input, but accepts a misspelled optional one, any ``status`` text, and
steps wired to the wrong decision.

``replay_flow.mjs`` follows the flow once per decision, with and without stale
items, evaluating its expressions. Grading what each step receives, rather than
how the flow is written, accepts any design that behaves correctly:

  1. Every decision shows progress, then takes its own action, then deletes the
     stale items, and nothing else touches the queue.
  2. Each step gets the values the caller passed. ``transactionItem`` is the
     whole queue item, never its id.
  3. ``deletedCount`` is what the delete step returned, or 0 if it was skipped.
     The platform refuses an empty list, so a flow may skip the delete then. The
     request does not ask for that, so a flow that does not is accepted too.
  4. No queue step carries an input its definition does not declare.

Not graded: what an error handler does, or an unknown ``decision``.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from _shared.flow_check import find_flow_file  # noqa: E402

REPLAY = Path(__file__).resolve().parents[2] / "_shared" / "replay_flow.mjs"
REPLAY_TIMEOUT_SECONDS = 20

PREFIX = "core.action.queue."
STATUS = PREFIX + "set-transaction-status"
PROGRESS = PREFIX + "set-transaction-progress"
POSTPONE = PREFIX + "postpone-transaction-item"
DELETE = PREFIX + "delete-items"

# A step with an error handler also carries this, whatever its type.
ERROR_HANDLING = "errorHandlingEnabled"
DECLARED_INPUTS = {
    STATUS: {"transactionItem", "status", "errorType", "errorReason", "errorDetails"},
    PROGRESS: {"transactionItem", "progress"},
    POSTPONE: {"transactionItem", "postponeDate", "dueDate"},
    DELETE: {"items"},
}
ACTIONS = {"approve": STATUS, "reject": STATUS, "later": POSTPONE}

PROGRESS_TEXT = "Validating invoice"
TRANSACTION = {"Id": 4101, "RowVersion": "AAAAAAAB", "Status": "InProgress", "OrganizationUnitId": 77}
REJECT_REASON = "The PO number does not match"
RETRY_AT = "2031-03-04T09:30:00.000Z"
STALE_ITEMS = [
    {"Id": 4201, "RowVersion": "AAAAAAAC", "Status": "New", "OrganizationUnitId": 77},
    {"Id": 4202, "RowVersion": "AAAAAAAD", "Status": "New", "OrganizationUnitId": 77},
]
# Not len(STALE_ITEMS): the flow must return the step's own count, not work one out.
DELETED = 7


def _fail(message: str) -> NoReturn:
    sys.exit(f"FAIL: {message}")


def _check_declared_inputs(flow: dict[str, Any]) -> None:
    for node in flow.get("nodes") or []:
        declared = DECLARED_INPUTS.get(node.get("type"))
        if declared is None:
            continue
        unknown = sorted(set(node.get("inputs") or {}) - declared - {ERROR_HANDLING})
        if unknown:
            _fail(
                f"{node.get('id')!r} ({node['type']}) sets {unknown}, which the node "
                f"does not declare; it reads {sorted(declared)}"
            )


def _replay(flow: dict[str, Any], scenarios: list[tuple[str, list[Any]]]) -> list[dict[str, Any]]:
    request = {
        "flow": flow,
        "scenarios": [
            {
                "inputs": {
                    "transaction": TRANSACTION,
                    "decision": decision,
                    "rejectReason": REJECT_REASON,
                    "retryAt": RETRY_AT,
                    "staleItems": stale_items,
                },
                "outputs": {DELETE: DELETED},
            }
            for decision, stale_items in scenarios
        ],
    }
    try:
        result = subprocess.run(
            ["node", str(REPLAY)],
            input=json.dumps(request),
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=REPLAY_TIMEOUT_SECONDS,
            # It runs expressions from the flow under test: pass it no credentials.
            env={"PATH": os.environ.get("PATH", os.defpath)},
        )
    except FileNotFoundError:
        _fail("node is not on PATH, so the flow could not be replayed")
    except subprocess.TimeoutExpired:
        _fail(f"the flow was still running after {REPLAY_TIMEOUT_SECONDS} seconds")
    if result.returncode:
        _fail(f"the flow could not be replayed: {result.stderr.strip()[-500:]}")
    return json.loads(result.stdout)


def _check_step(decision: str, stale_items: list[Any], step: dict[str, Any]) -> None:
    inputs = step["inputs"]
    where = f"{decision}: "
    at = f"on {step['id']!r}"

    if step["type"] == DELETE:
        if inputs.get("items") != stale_items:
            _fail(f"{where}items {at} is not staleItems: {inputs.get('items')!r}")
        return

    if inputs.get("transactionItem") != TRANSACTION:
        _fail(f"{where}transactionItem {at} is not the caller's whole `transaction`: {inputs.get('transactionItem')!r}")

    if step["type"] == PROGRESS:
        if PROGRESS_TEXT not in str(inputs.get("progress")):
            _fail(f"{where}progress {at} is {inputs.get('progress')!r}; expected {PROGRESS_TEXT!r}")
    elif step["type"] == POSTPONE:
        if inputs.get("postponeDate") != RETRY_AT:
            _fail(f"{where}postponeDate {at} is not retryAt: {inputs.get('postponeDate')!r}")
    else:
        _check_status(where, at, inputs, rejected=decision == "reject")


def _check_status(where: str, at: str, inputs: dict[str, Any], *, rejected: bool) -> None:
    expected = "Failed" if rejected else "Successful"
    if inputs.get("status") != expected:
        _fail(f"{where}status {at} is {inputs.get('status')!r}; expected {expected!r}")
    if not rejected:
        return
    if inputs.get("errorType") != "BusinessException":
        _fail(f"{where}errorType {at} is {inputs.get('errorType')!r}; expected 'BusinessException'")
    if REJECT_REASON not in str(inputs.get("errorReason")):
        _fail(f"{where}errorReason {at} does not carry rejectReason: {inputs.get('errorReason')!r}")


def _is_count(value: Any, expected: int) -> bool:
    if isinstance(value, bool):
        return False
    try:
        return float(value) == expected
    except (TypeError, ValueError):
        return False


def _check_trace(decision: str, stale_items: list[Any], trace: dict[str, Any]) -> None:
    if trace.get("error"):
        _fail(f"{decision}: {trace['error']}")

    ran = [step["type"] for step in trace["steps"]]
    expected = [PROGRESS, ACTIONS[decision], DELETE]
    deletes_nothing = not stale_items and ran == expected
    if not stale_items and not deletes_nothing:
        expected = expected[:-1]
    if ran != expected:
        stale = "with" if stale_items else "without"
        _fail(f"{decision}: ran {ran} {stale} stale items; expected {expected}")

    for step in trace["steps"]:
        _check_step(decision, stale_items, step)
    if deletes_nothing:
        return  # The platform refuses the empty list, so nothing after it runs.

    count = (trace["returned"] or {}).get("deletedCount")
    if not _is_count(count, DELETED if stale_items else 0):
        source = "what the delete step returned" if stale_items else "0, since nothing was deleted"
        _fail(f"{decision}: deletedCount is {count!r}; expected {source}")


def main() -> None:
    flow = json.loads(Path(find_flow_file(flow_glob="InvoiceTransaction*.flow")).read_text(encoding="utf-8"))
    _check_declared_inputs(flow)
    scenarios = [(decision, stale) for stale in (STALE_ITEMS, []) for decision in ACTIONS]
    for (decision, stale), trace in zip(scenarios, _replay(flow, scenarios)):
        _check_trace(decision, stale, trace)
    print("OK: each decision takes the right queue steps, with the values the platform reads")


if __name__ == "__main__":
    main()
