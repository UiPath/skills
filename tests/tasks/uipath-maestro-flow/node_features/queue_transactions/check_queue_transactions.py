#!/usr/bin/env python3
"""InvoiceTransaction: structural check for the queue transaction nodes.

Grades what ``uip maestro flow validate`` lets through. It reports a missing
required input, but accepts a misspelled optional one and any ``status`` text,
and both reach the platform as a transaction with lost or refused data.

  1. Each of the four node types is present and wired into the flow.
  2. No node carries an input its definition does not declare.
  3. ``transactionItem`` is the whole queue item, never its id.
  4. One path sets ``Successful``; one sets ``Failed`` with
     ``BusinessException`` and the caller's reason. A single step that computes
     the status is accepted when it can produce all three values.
  5. The postpone date and the items to delete come from the caller.
  6. ``deletedCount`` returns the delete step's own output on every path that
     ran the delete. A path that skips it may return anything: the platform
     refuses an empty list, so guarding the delete is correct.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from _shared.flow_check import find_flow_file  # noqa: E402

PREFIX = "core.action.queue."
STATUS = PREFIX + "set-transaction-status"
PROGRESS = PREFIX + "set-transaction-progress"
POSTPONE = PREFIX + "postpone-transaction-item"
DELETE = PREFIX + "delete-items"

DECLARED_INPUTS = {
    STATUS: {"transactionItem", "status", "errorType", "errorReason", "errorDetails"},
    PROGRESS: {"transactionItem", "progress"},
    POSTPONE: {"transactionItem", "postponeDate", "dueDate"},
    DELETE: {"items"},
}


def _fail(message: str) -> NoReturn:
    sys.exit(f"FAIL: {message}")


def _text(value: Any) -> str:
    """The literal or expression text of an input, in either stored form."""
    if isinstance(value, dict) and value.get("type") == "jsExpression":
        return str(value.get("expression", ""))
    return value if isinstance(value, str) else json.dumps(value)


def _reads(value: Any, name: str) -> bool:
    """True when ``value`` is an expression that reads the whole of ``name``."""
    text = _text(value)
    return "$vars" in text and bool(re.search(rf"\b{name}\b(?!\s*\??\.)", text))


def _inputs(node: dict[str, Any]) -> dict[str, Any]:
    return node.get("inputs") or {}


def _nodes_by_type(flow: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    targets = {edge.get("targetNodeId") for edge in flow.get("edges") or []}
    found: dict[str, list[dict[str, Any]]] = {}
    for node_type in DECLARED_INPUTS:
        nodes = [n for n in flow.get("nodes") or [] if n.get("type") == node_type]
        if not nodes:
            seen = sorted({str(n.get("type")) for n in flow.get("nodes") or []})
            _fail(f"no {node_type} node; types seen: {seen}")
        for node in nodes:
            if node.get("id") not in targets:
                _fail(f"{node.get('id')!r} ({node_type}) has no incoming edge")
        found[node_type] = nodes
    return found


def _check_declared_inputs(found: dict[str, list[dict[str, Any]]]) -> None:
    for node_type, nodes in found.items():
        for node in nodes:
            unknown = sorted(set(_inputs(node)) - DECLARED_INPUTS[node_type])
            if unknown:
                _fail(
                    f"{node.get('id')!r} ({node_type}) sets {unknown}, which the node "
                    f"does not declare; it reads {sorted(DECLARED_INPUTS[node_type])}"
                )


def _check_transaction_item(found: dict[str, list[dict[str, Any]]]) -> None:
    for node_type in (STATUS, PROGRESS, POSTPONE):
        for node in found[node_type]:
            value = _inputs(node).get("transactionItem")
            if not _reads(value, "transaction"):
                _fail(
                    f"{node.get('id')!r} transactionItem={value!r} does not pass the "
                    "caller's whole `transaction` object"
                )


def _check_status(nodes: list[dict[str, Any]]) -> None:
    statuses = [(_text(_inputs(n).get("status")), n) for n in nodes]
    if not any("Successful" in text for text, _ in statuses):
        _fail(f"no step sets status Successful; statuses: {[t for t, _ in statuses]}")
    failed = [n for text, n in statuses if "Failed" in text]
    if not failed:
        _fail(f"no step sets status Failed; statuses: {[t for t, _ in statuses]}")
    for text, node in statuses:
        if "$vars" not in text and text not in ("Successful", "Failed"):
            _fail(f"{node.get('id')!r} status={text!r}; only Successful or Failed is accepted")
    for node in failed:
        inputs = _inputs(node)
        if "BusinessException" not in _text(inputs.get("errorType")):
            _fail(f"{node.get('id')!r} errorType={inputs.get('errorType')!r}; expected BusinessException")
        if not _reads(inputs.get("errorReason"), "rejectReason"):
            _fail(f"{node.get('id')!r} errorReason={inputs.get('errorReason')!r} does not carry rejectReason")


def _check_values(found: dict[str, list[dict[str, Any]]]) -> None:
    for node in found[PROGRESS]:
        if "Validating invoice" not in _text(_inputs(node).get("progress")):
            _fail(f"{node.get('id')!r} progress={_inputs(node).get('progress')!r}")
    for node in found[POSTPONE]:
        if not _reads(_inputs(node).get("postponeDate"), "retryAt"):
            _fail(f"{node.get('id')!r} postponeDate={_inputs(node).get('postponeDate')!r} does not carry retryAt")
    for node in found[DELETE]:
        if not _reads(_inputs(node).get("items"), "staleItems"):
            _fail(f"{node.get('id')!r} items={_inputs(node).get('items')!r} does not carry staleItems")


def _reachable(flow: dict[str, Any], start_ids: set[str]) -> set[str]:
    seen: set[str] = set()
    pending = set(start_ids)
    while pending:
        seen |= pending
        pending = {
            str(edge.get("targetNodeId"))
            for edge in flow.get("edges") or []
            if edge.get("sourceNodeId") in pending and edge.get("sourcePort") != "error"
        } - seen
    return seen


def _check_deleted_count(flow: dict[str, Any], delete_nodes: list[dict[str, Any]]) -> None:
    delete_ids = {str(node.get("id")) for node in delete_nodes}
    after_delete = _reachable(flow, delete_ids)
    ends = [
        n
        for n in flow.get("nodes") or []
        if n.get("id") in after_delete and "deletedCount" in (n.get("outputs") or {})
    ]
    if not ends:
        _fail("no end step after the delete returns deletedCount")
    ids = "|".join(re.escape(node_id) for node_id in sorted(delete_ids))
    whole_output = re.compile(rf"\$vars\.(?:{ids})\.output(?!\s*\??\.|\w)")
    for end in ends:
        source = _text((end["outputs"]["deletedCount"] or {}).get("source"))
        if not whole_output.search(source):
            _fail(
                f"deletedCount reads {source!r}; the count is the delete step's whole "
                "output, a number"
            )


def main() -> None:
    flow = json.loads(Path(find_flow_file(flow_glob="InvoiceTransaction*.flow")).read_text(encoding="utf-8"))
    found = _nodes_by_type(flow)
    _check_declared_inputs(found)
    _check_transaction_item(found)
    _check_status(found[STATUS])
    _check_values(found)
    _check_deleted_count(flow, found[DELETE])
    print("OK: progress, status, postpone and delete steps carry the inputs the platform reads")


if __name__ == "__main__":
    main()
