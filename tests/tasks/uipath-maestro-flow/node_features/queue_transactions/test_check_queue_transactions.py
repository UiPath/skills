"""Unit tests for check_queue_transactions.py — purely structural, no CLI."""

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


def _js(expression: str) -> dict[str, str]:
    return {"type": "jsExpression", "expression": expression, "fieldType": "object"}


ITEM = _js("$vars.start.output.transaction")
INPUTS: dict[str, tuple[str, dict[str, Any]]] = {
    "progress": ("set-transaction-progress", {"transactionItem": ITEM, "progress": "Validating invoice"}),
    "approve": ("set-transaction-status", {"transactionItem": ITEM, "status": "Successful"}),
    "reject": (
        "set-transaction-status",
        {
            "transactionItem": ITEM,
            "status": "Failed",
            "errorType": "BusinessException",
            "errorReason": _js("$vars.start.output.rejectReason"),
        },
    ),
    "later": (
        "postpone-transaction-item",
        {"transactionItem": ITEM, "postponeDate": "=js:$vars.start.output.retryAt"},
    ),
    "cleanup": ("delete-items", {"items": _js("$vars.start.output.staleItems")}),
}


def _flow() -> dict[str, Any]:
    nodes = [
        {"id": node_id, "type": QUEUE + suffix, "inputs": copy.deepcopy(inputs)}
        for node_id, (suffix, inputs) in INPUTS.items()
    ]
    end = {
        "id": "end",
        "type": "core.control.end",
        "outputs": {"deletedCount": {"source": _js("$vars.cleanup.output")}},
    }
    return {
        "nodes": [*nodes, end],
        "edges": [
            *({"sourceNodeId": "start", "targetNodeId": n["id"]} for n in nodes),
            {"sourceNodeId": "cleanup", "targetNodeId": "end"},
        ],
    }


def _run(tmp_path: Path, flow: dict[str, Any]) -> subprocess.CompletedProcess[str]:
    project = tmp_path / "InvoiceTransaction" / "InvoiceTransaction"
    project.mkdir(parents=True)
    (project / "InvoiceTransaction.flow").write_text(json.dumps(flow), encoding="utf-8")
    (project / "project.uiproj").write_text(json.dumps({"ProjectType": "Flow"}), encoding="utf-8")
    return subprocess.run([sys.executable, str(CHECKER)], cwd=tmp_path, capture_output=True, text=True)


def _set(node_id: str, name: str, value: Any) -> Callable[[dict[str, Any]], None]:
    def edit(flow: dict[str, Any]) -> None:
        next(n for n in flow["nodes"] if n["id"] == node_id)["inputs"][name] = value

    return edit


def _drop(node_id: str) -> Callable[[dict[str, Any]], None]:
    def edit(flow: dict[str, Any]) -> None:
        flow["nodes"] = [n for n in flow["nodes"] if n["id"] != node_id]

    return edit


def _return_count(expression: str) -> Callable[[dict[str, Any]], None]:
    def edit(flow: dict[str, Any]) -> None:
        flow["nodes"][-1]["outputs"]["deletedCount"]["source"] = _js(expression)

    return edit


def test_accepts_a_correct_flow(tmp_path: Path) -> None:
    result = _run(tmp_path, _flow())
    assert result.returncode == 0, result.stderr


def test_accepts_one_step_that_computes_the_status(tmp_path: Path) -> None:
    flow = _flow()
    _drop("approve")(flow)
    decided = "$vars.start.output.decision === 'approve'"
    _set("reject", "status", _js(f"{decided} ? 'Successful' : 'Failed'"))(flow)
    _set("reject", "errorType", _js(f"{decided} ? '' : 'BusinessException'"))(flow)
    result = _run(tmp_path, flow)
    assert result.returncode == 0, result.stderr


def test_accepts_a_path_that_skips_an_empty_delete(tmp_path: Path) -> None:
    flow = _flow()
    skipped = {"id": "endSkipped", "type": "core.control.end", "outputs": {"deletedCount": {"source": "0"}}}
    flow["nodes"].insert(0, skipped)
    flow["edges"].append({"sourceNodeId": "start", "targetNodeId": "endSkipped"})
    result = _run(tmp_path, flow)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    ("edit", "message"),
    [
        (_drop("later"), "no core.action.queue.postpone-transaction-item node"),
        (_drop("approve"), "no step sets status Successful"),
        (_set("reject", "reason", "x"), "does not declare"),
        (_set("approve", "transactionItem", _js("$vars.start.output.transaction.Id")), "whole `transaction`"),
        (_set("approve", "transactionItem", "transaction"), "whole `transaction`"),
        (_set("approve", "status", "Success"), "Successful"),
        (_set("reject", "errorType", "Business"), "expected BusinessException"),
        (_set("reject", "errorReason", "rejected"), "does not carry rejectReason"),
        (_set("later", "postponeDate", "2027-01-01T00:00:00Z"), "does not carry retryAt"),
        (_set("cleanup", "items", []), "does not carry staleItems"),
        (_return_count("$vars.cleanup.output.deletedCount"), "whole output"),
        (_return_count("$vars.start.output.staleItems.length"), "whole output"),
    ],
)
def test_rejects_a_flow_the_platform_would_misread(
    tmp_path: Path, edit: Callable[[dict[str, Any]], None], message: str
) -> None:
    flow = _flow()
    edit(flow)
    result = _run(tmp_path, flow)
    assert result.returncode != 0
    assert message in result.stderr


def test_rejects_an_unwired_step(tmp_path: Path) -> None:
    flow = _flow()
    flow["edges"] = [e for e in flow["edges"] if e["targetNodeId"] != "cleanup"]
    result = _run(tmp_path, flow)
    assert result.returncode != 0
    assert "no incoming edge" in result.stderr
