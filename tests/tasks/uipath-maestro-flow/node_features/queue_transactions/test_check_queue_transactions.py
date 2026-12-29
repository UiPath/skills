"""Unit tests for check_queue_transactions.py. They need ``node``, but no CLI or tenant."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

import pytest

CHECKER = Path(__file__).resolve().parent / "check_queue_transactions.py"
QUEUE = "core.action.queue."
INPUT = "$vars.start.output."
Flow = dict[str, Any]
Edit = Callable[[Flow], None]


def _js(expression: str) -> dict[str, str]:
    return {"type": "jsExpression", "expression": expression, "fieldType": "object"}


ITEM = _js(INPUT + "transaction")
STEPS: dict[str, tuple[str, dict[str, Any]]] = {
    "progress": ("set-transaction-progress", {"transactionItem": ITEM, "progress": "Validating invoice"}),
    "approve": ("set-transaction-status", {"transactionItem": ITEM, "status": "Successful"}),
    "reject": (
        "set-transaction-status",
        {
            "transactionItem": ITEM,
            "status": "Failed",
            "errorType": "BusinessException",
            "errorReason": _js(INPUT + "rejectReason"),
        },
    ),
    "later": ("postpone-transaction-item", {"transactionItem": ITEM, "postponeDate": f"=js:{INPUT}retryAt"}),
    "cleanup": ("delete-items", {"items": _js(INPUT + "staleItems")}),
}


def _edge(source: str, port: str, target: str) -> dict[str, str]:
    return {"sourceNodeId": source, "sourcePort": port, "targetNodeId": target, "targetPort": "input"}


def _end(node_id: str, count: Any) -> dict[str, Any]:
    return {"id": node_id, "type": "core.control.end", "outputs": {"deletedCount": {"source": count}}}


def _flow() -> Flow:
    decisions = ("approve", "reject", "later")
    cases = [{"id": d, "expression": f"{INPUT}decision === '{d}'"} for d in decisions]
    return {
        "nodes": [
            {"id": "start", "type": "core.trigger.manual"},
            {"id": "decide", "type": "core.logic.switch", "inputs": {"cases": cases, "hasDefault": False}},
            *(
                {"id": node_id, "type": QUEUE + suffix, "inputs": copy.deepcopy(inputs)}
                for node_id, (suffix, inputs) in STEPS.items()
            ),
            _end("end", _js("$vars.cleanup.output")),
        ],
        "edges": [
            _edge("start", "output", "progress"),
            _edge("progress", "success", "decide"),
            *(_edge("decide", f"case-{d}", d) for d in decisions),
            *(_edge(d, "success", "cleanup") for d in decisions),
            _edge("cleanup", "success", "end"),
        ],
    }


def _run(tmp_path: Path, flow: Flow) -> subprocess.CompletedProcess[str]:
    project = tmp_path / "InvoiceTransaction" / "InvoiceTransaction"
    project.mkdir(parents=True)
    (project / "InvoiceTransaction.flow").write_text(json.dumps(flow), encoding="utf-8")
    (project / "project.uiproj").write_text(json.dumps({"ProjectType": "Flow"}), encoding="utf-8")
    return subprocess.run([sys.executable, str(CHECKER)], cwd=tmp_path, capture_output=True, text=True)


def _node(flow: Flow, node_id: str) -> dict[str, Any]:
    return next(n for n in flow["nodes"] if n["id"] == node_id)


def _set(node_id: str, name: str, value: Any) -> Edit:
    def edit(flow: Flow) -> None:
        _node(flow, node_id)["inputs"][name] = value

    return edit


def _return_count(expression: str) -> Edit:
    def edit(flow: Flow) -> None:
        _node(flow, "end")["outputs"]["deletedCount"]["source"] = _js(expression)

    return edit


def _lead(source: str, port: str, target: str | None) -> Edit:
    """Point one port at ``target``, or at nothing."""

    def edit(flow: Flow) -> None:
        kept = [e for e in flow["edges"] if (e["sourceNodeId"], e["sourcePort"]) != (source, port)]
        flow["edges"] = kept + ([_edge(source, port, target)] if target else [])

    return edit


def _all(*edits: Edit) -> Edit:
    def edit(flow: Flow) -> None:
        for each in edits:
            each(flow)

    return edit


def _add(node: dict[str, Any]) -> Edit:
    return lambda flow: flow["nodes"].append(node)


def _guard_delete(skipped_count: Any) -> Edit:
    guard = {"id": "hasStale", "type": "core.logic.decision", "inputs": {"expression": f"{INPUT}staleItems.length > 0"}}
    return _all(
        _add(guard),
        _add(_end("skipped", skipped_count)),
        *(_lead(d, "success", "hasStale") for d in ("approve", "reject", "later")),
        _lead("hasStale", "true", "cleanup"),
        _lead("hasStale", "false", "skipped"),
    )


def _script(code: str) -> Edit:
    return _all(
        _add({"id": "count", "type": "core.action.script", "inputs": {"script": code}}),
        _lead("cleanup", "success", "count"),
        _lead("count", "success", "end"),
        _return_count("$vars.count.output"),
    )


FILTER = "core.action.transform.filter"


# How the SDK compiles `transform({ collection: input('staleItems'), operations: [{ type: 'filter', ... }] })`.
def _delete_filtered(
    *rules: dict[str, Any],
    node_type: str = FILTER,
    operation: str = "and",
    collection: str = INPUT + "staleItems",
    op_type: str = "filter",
) -> Edit:
    config = {"operation": operation, "filters": list(rules)}
    inputs = {"collection": collection, "operations": [{"id": "op1", "type": op_type, "config": config}]}
    return _all(
        _add({"id": "fresh", "type": node_type, "inputs": inputs}),
        *(_lead(d, "success", "fresh") for d in ("approve", "reject", "later")),
        _lead("fresh", "output", "cleanup"),
        _set("cleanup", "items", _js("$vars.fresh.output")),
    )


def _rule(field: str, condition: str, value: Any) -> dict[str, Any]:
    return {"id": "f1", "field": field, "condition": condition, "value": value}


NEW = _rule("Status", "equals", "New")


def _guard_filtered_delete(flow: Flow) -> None:
    guard = {"id": "anyFresh", "type": "core.logic.decision", "inputs": {"expression": "$vars.fresh.output.length > 0"}}
    _all(
        _delete_filtered(NEW),
        _add(guard),
        _add(_end("skipped", "0")),
        _lead("fresh", "output", "anyFresh"),
        _lead("anyFresh", "true", "cleanup"),
        _lead("anyFresh", "false", "skipped"),
    )(flow)


# How the SDK compiles `.var('deleted', types.number, 0)` with `{ updates: { deleted: out('cleanup') } }`.
def _count_in_variable(flow: Flow) -> None:
    flow["variables"] = {
        "globals": [
            {"id": "staleItems", "direction": "in", "type": "array", "triggerNodeId": "start"},
            {"id": "deleted", "direction": "inout", "type": "number", "defaultValue": 0},
        ],
        "variableUpdates": {"cleanup": [{"variableId": "deleted", "expression": _js("$vars.cleanup.output")}]},
    }


NO_STALE = INPUT + "staleItems.length === 0"
APPROVED = INPUT + "decision === 'approve'"
COMPUTED_STATUS = _all(
    _lead("decide", "case-approve", "reject"),
    _set("reject", "status", _js(f"{APPROVED} ? 'Successful' : 'Failed'")),
    _set("reject", "errorType", _js(f"{APPROVED} ? '' : 'BusinessException'")),
)
HANDLERS = [
    _all(
        _set(node_id, "errorHandlingEnabled", True),
        _add({"id": "failed", "type": "core.logic.terminate"}),
        _lead(node_id, "error", "failed"),
    )
    for node_id in STEPS
]


@pytest.mark.parametrize(
    "edit",
    [
        pytest.param(_all(), id="plain"),
        pytest.param(COMPUTED_STATUS, id="one step computes the status"),
        pytest.param(_guard_delete("0"), id="empty delete skipped"),
        pytest.param(
            _set("cleanup", "items", _js(INPUT + "staleItems.filter((i) => i.Status === 'New')")),
            id="only New items deleted",
        ),
        pytest.param(_delete_filtered(NEW), id="Filter step keeps New items"),
        pytest.param(_delete_filtered(NEW, node_type="core.action.transform"), id="Transform step keeps New items"),
        pytest.param(_guard_filtered_delete, id="Filter step, then the empty delete skipped"),
        pytest.param(
            _delete_filtered(NEW, _rule("Status", "not_equals", "InProgress")), id="Filter step where every rule holds"
        ),
        pytest.param(
            _delete_filtered(_rule("Status", "equals", "Abandoned"), NEW, operation="or"),
            id="Filter step where one rule holds",
        ),
        pytest.param(
            _all(
                _guard_delete("0"),
                _lead("hasStale", "false", "end"),
                _count_in_variable,
                _return_count("$vars.deleted"),
            ),
            id="count kept in a variable that defaults to 0",
        ),
        pytest.param(_script("return $vars.cleanup.output ?? 0;"), id="count passed through a script"),
        pytest.param(
            _all(_guard_delete("0"), _lead("hasStale", "false", "end"), _return_count("$vars.cleanup.output ?? 0")),
            id="one end reads a delete that may not have run",
        ),
        pytest.param(_set("reject", "errorReason", _js(f"`Rejected: ${{{INPUT}rejectReason}}`")), id="reason prefixed"),
        *(pytest.param(edit, id=f"handler on {node_id}") for node_id, edit in zip(STEPS, HANDLERS)),
    ],
)
def test_accepts_a_correct_flow(tmp_path: Path, edit: Edit) -> None:
    flow = _flow()
    edit(flow)
    result = _run(tmp_path, flow)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    ("edit", "message"),
    [
        (_set("reject", "reason", "x"), "does not declare"),
        (_set("approve", "transactionItem", _js(INPUT + "transaction.Id")), "whole `transaction`"),
        (_set("approve", "transactionItem", _js(INPUT + "transaction['Id']")), "whole `transaction`"),
        (_set("approve", "transactionItem", "transaction"), "whole `transaction`"),
        (_set("progress", "progress", "Validating"), "Validating invoice"),
        (_set("approve", "status", "Success"), "approve: status"),
        (_set("reject", "errorType", "Business"), "expected 'BusinessException'"),
        (_set("reject", "errorReason", "rejected"), "does not carry rejectReason"),
        (_set("later", "postponeDate", "2027-01-01T00:00:00Z"), "is not retryAt"),
        (_set("cleanup", "items", []), "is not staleItems"),
        (
            _set("reject", "status", _js(f"{NO_STALE} ? 'Successful' : 'Failed'")),
            "reject: status",
        ),
        (
            _set("cleanup", "items", _js(f"{NO_STALE} ? [{INPUT}transaction] : {INPUT}staleItems")),
            "is not staleItems",
        ),
        (_delete_filtered(_rule("Status", "equals", "InProgress")), "is not staleItems"),
        (_delete_filtered(_rule("Status", "not_equals", "New")), "is not staleItems"),
        (_delete_filtered(_rule("status", "equals", "New")), "is not staleItems"),
        (_delete_filtered(NEW, _rule("Id", "equals", 4201)), "is not staleItems"),
        (_delete_filtered(NEW, collection=INPUT + "stale"), "is not staleItems"),
        (_return_count("$vars.cleanup.output.deletedCount"), "deletedCount"),
        (_return_count(INPUT + "staleItems.length"), "deletedCount"),
    ],
)
def test_rejects_an_input_or_output_the_platform_would_misread(tmp_path: Path, edit: Edit, message: str) -> None:
    flow = _flow()
    edit(flow)
    result = _run(tmp_path, flow)
    assert result.returncode != 0
    assert message in result.stderr


@pytest.mark.parametrize(
    ("edit", "message"),
    [
        pytest.param(
            _all(_lead("decide", "case-approve", "reject"), _lead("decide", "case-reject", "approve")),
            "approve: status",
            id="approve and reject swapped",
        ),
        pytest.param(
            _all(
                _lead("progress", "success", "approve"),
                _lead("approve", "success", "reject"),
                _lead("reject", "success", "later"),
            ),
            "approve: ran",
            id="no decision, every action in sequence",
        ),
        pytest.param(_lead("reject", "success", "end"), "reject: ran", id="delete only on some paths"),
        pytest.param(_lead("decide", "case-later", None), "later: ran", id="a decision that leads nowhere"),
        pytest.param(_lead("start", "output", "decide"), "approve: ran", id="progress never shown"),
        pytest.param(
            _all(
                _lead("start", "output", "decide"),
                *(_lead(d, "success", "progress") for d in ("approve", "reject", "later")),
                _lead("progress", "success", "cleanup"),
            ),
            "approve: ran",
            id="progress shown after the decision",
        ),
        pytest.param(
            _all(
                _lead("progress", "success", "cleanup"),
                _lead("cleanup", "success", "decide"),
                *(_lead(d, "success", "end") for d in ("approve", "reject", "later")),
            ),
            "approve: ran",
            id="delete before the decision",
        ),
        pytest.param(_lead("cleanup", "success", None), "deletedCount", id="no end after the delete"),
        pytest.param(_guard_delete("5"), "deletedCount", id="wrong count when nothing was deleted"),
        pytest.param(
            _all(_guard_delete("0"), _lead("hasStale", "true", "skipped"), _lead("hasStale", "false", "cleanup")),
            "approve: ran",
            id="delete guard inverted",
        ),
    ],
)
def test_rejects_the_right_steps_in_the_wrong_places(tmp_path: Path, edit: Edit, message: str) -> None:
    flow = _flow()
    edit(flow)
    result = _run(tmp_path, flow)
    assert result.returncode != 0
    assert message in result.stderr


@pytest.mark.parametrize(
    ("edit", "message"),
    [
        pytest.param(
            _all(_add({"id": "call", "type": "core.action.http"}), _lead("progress", "success", "call")),
            "cannot follow core.action.http",
            id="unknown step",
        ),
        pytest.param(
            lambda flow: flow["edges"].append(_edge("start", "output", "decide")), "parallel", id="parallel branches"
        ),
        pytest.param(_lead("cleanup", "success", "progress"), "loops", id="endless loop"),
        pytest.param(_script("return missing.value;"), "missing is not defined", id="expression that throws"),
        pytest.param(
            _delete_filtered(NEW, node_type="core.action.transform", op_type="map"),
            "cannot follow a map operation",
            id="Transform operation other than a filter",
        ),
        pytest.param(
            _delete_filtered(_rule("Status", "contains", "New")), "cannot follow 'contains'", id="unknown condition"
        ),
        pytest.param(_delete_filtered(_rule("Status", "equals", None)), "has no value", id="rule without a value"),
        pytest.param(_delete_filtered(), "has no rules", id="filter without rules"),
        pytest.param(
            _delete_filtered(_rule("Id", "equals", "4201")), "compares a number with a string", id="mixed types"
        ),
        pytest.param(
            _delete_filtered(NEW, collection=f"=js:{INPUT}staleItems"), "not a plain path", id="collection expression"
        ),
    ],
)
def test_fails_on_what_it_cannot_follow(tmp_path: Path, edit: Edit, message: str) -> None:
    flow = _flow()
    edit(flow)
    result = _run(tmp_path, flow)
    assert result.returncode != 0
    assert message in result.stderr
