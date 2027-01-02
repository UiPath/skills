"""Unit tests for check_guarded_update.py. They need ``node``, but no CLI or tenant."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_guarded_update as checker  # noqa: E402

START = "$vars.start.output."
ROWS = "$vars.find.output.results"
BY_NUMBER = {"fieldName": "InvoiceNumber", "operator": "=", "value": "=js:vars.start.output.invoiceNumber"}
NOT_PAID = {"fieldName": "Status", "operator": "!=", "value": "Paid"}
PICK = f"const unpaid = {ROWS}.filter((r) => r.Status !== 'Paid');"
KEEP = f"return {{ id: {ROWS}[0]?.Id, vendor: {ROWS}[0]?.Vendor, count: {ROWS}.length }};"
SET = {"Status": "Paid", "PaidBy": f"=js:{START}paidBy", "PaidOn": "=js:new Date().toISOString()"}


def _query(*filters: dict[str, Any], single: bool = False, limit: int | None = 100) -> dict[str, Any]:
    return {
        "single": single,
        "filterGroup": {"logicalOperator": 0, "queryFilters": list(filters)},
        "limit": None if single else limit,
    }


def _flow(
    *,
    record_id: str,
    vendor: str,
    script: str | None = None,
    guard: str | None = None,
    values: dict[str, str] = SET,
    entity: str = checker.ENTITY,
) -> dict[str, Any]:
    """start -> find -> [keep] -> [guard] -> pay -> end."""
    updates = [{"field": field, "value": value} for field, value in values.items()]
    config = {"entityName": entity, "recordSource": "byId", "recordId": f"=js:{record_id}", "fieldUpdates": updates}
    source = {"type": "jsExpression", "expression": vendor}
    nodes = [
        {"id": "start", "type": "core.trigger.manual"},
        {"id": "find", "type": checker.READ},
        *([{"id": "keep", "type": "core.action.script", "inputs": {"script": script}}] if script else []),
        *([{"id": "guard", "type": "core.logic.decision", "inputs": {"expression": guard}}] if guard else []),
        {"id": "pay", "type": "core.datafabric.update", "inputs": {"entityConfig": config}},
        {"id": "end", "type": "core.control.end", "outputs": {"vendor": {"source": source}}},
    ]
    ids = [node["id"] for node in nodes]
    edges = [
        {"sourceNodeId": source_id, "sourcePort": "true" if source_id == "guard" else "output", "targetNodeId": target_id}
        for source_id, target_id in zip(ids, ids[1:])
    ]
    return {"nodes": nodes, "edges": edges}


KEPT = {"record_id": "$vars.keep.output.id", "vendor": "$vars.keep.output.vendor"}
ONE_KEPT = "$vars.keep.output.count === 1"


@pytest.mark.parametrize(
    ("flow", "query"),
    [
        pytest.param(_flow(script=KEEP, guard=ONE_KEPT, **KEPT), _query(BY_NUMBER, NOT_PAID), id="both filters, one row"),
        pytest.param(
            _flow(script=KEEP, guard=f"{ROWS}.length === 1", **KEPT),
            _query(BY_NUMBER, NOT_PAID, limit=2),
            id="limit 2 still shows a second row",
        ),
        pytest.param(
            _flow(
                script=f"{PICK} if (unpaid.length !== 1) throw new Error('stop');"
                " return { id: unpaid[0].Id, vendor: unpaid[0].Vendor };",
                **KEPT,
            ),
            _query(BY_NUMBER),
            id="paid rows dropped in a script that stops the flow",
        ),
        pytest.param(
            _flow(
                record_id="$vars.find.output.Id",
                vendor="$vars.find.output.Vendor",
                guard="Boolean($vars.find.output.Id) && $vars.find.output.Status !== 'Paid'",
            ),
            _query(BY_NUMBER, single=True),
            id="single read by number, status checked after it",
        ),
        pytest.param(
            _flow(script=KEEP, guard=ONE_KEPT, **KEPT),
            _query(BY_NUMBER, {"fieldName": "Status", "operator": "in", "valueList": ["Open", "Approved"]}),
            id="unpaid statuses listed with in",
        ),
        pytest.param(
            _flow(script=KEEP, guard=ONE_KEPT, **KEPT),
            _query(
                {**BY_NUMBER, "value": "=vars.start.output.invoiceNumber"},
                NOT_PAID,
                {"fieldName": "InvoiceNumber", "operator": "startswith", "value": "INV-"},
                {"fieldName": "InvoiceNumber", "operator": "endswith", "value": "1001"},
            ),
            id="reference without js, startswith and endswith",
        ),
    ],
)
def test_accepts_a_correct_flow(flow: dict[str, Any], query: dict[str, Any]) -> None:
    checker.grade(flow, {"find": query})


@pytest.mark.parametrize(
    ("flow", "query", "message"),
    [
        pytest.param(
            _flow(script=KEEP, guard="$vars.keep.output.count > 0", **KEPT),
            _query(BY_NUMBER, NOT_PAID),
            r"two unpaid invoices: updated \['open-1'\]",
            id="takes the first of several",
        ),
        pytest.param(
            _flow(script=KEEP, guard=ONE_KEPT, **KEPT),
            _query(BY_NUMBER, NOT_PAID, limit=1),
            r"two unpaid invoices: updated \['open-1'\]",
            id="limit 1 hides the second row",
        ),
        pytest.param(
            _flow(record_id="$vars.find.output.Id", vendor="$vars.find.output.Vendor", guard="!!$vars.find.output.Id"),
            _query(BY_NUMBER, single=True),
            r"paid already: updated \['paid-1'\]",
            id="packed single read lost the status filter",
        ),
        pytest.param(
            _flow(record_id=f"{ROWS}[0].Id", vendor=f"{ROWS}[0].Vendor", guard=f"{ROWS}.length === 1"),
            _query(BY_NUMBER, NOT_PAID),
            "returned vendor None after the update",
            id="vendor read again after the update",
        ),
        pytest.param(
            _flow(script=KEEP, guard=ONE_KEPT, **KEPT),
            _query(NOT_PAID),
            r"one unpaid invoice: updated \[\]",
            id="number filter missing",
        ),
        pytest.param(
            _flow(script=KEEP, guard="false", **KEPT),
            _query(BY_NUMBER, NOT_PAID),
            r"one unpaid invoice: updated \[\]",
            id="never writes",
        ),
        pytest.param(
            _flow(script=KEEP, guard=ONE_KEPT, values={**SET, "Status": "Closed"}, **KEPT),
            _query(BY_NUMBER, NOT_PAID),
            "expected Status 'Paid'",
            id="wrong status",
        ),
        pytest.param(
            _flow(script=KEEP, guard=ONE_KEPT, values={**SET, "Vendor": "x"}, **KEPT),
            _query(BY_NUMBER, NOT_PAID),
            "also wrote",
            id="writes another column",
        ),
        pytest.param(
            _flow(script=KEEP, guard=ONE_KEPT, **KEPT),
            _query(BY_NUMBER, {**NOT_PAID, "operator": "sounds like"}),
            "cannot follow the 'sounds like' filter",
            id="unknown operator",
        ),
        pytest.param(
            _flow(script=KEEP, guard=ONE_KEPT, values={**SET, "PaidOn": "2020-01-01"}, **KEPT),
            _query(BY_NUMBER, NOT_PAID),
            "PaidOn the current time",
            id="fixed date",
        ),
        pytest.param(
            _flow(script=KEEP, guard=ONE_KEPT, entity="Invoices", **KEPT),
            _query(BY_NUMBER, NOT_PAID),
            "writes to Invoices",
            id="writes to another entity",
        ),
    ],
)
def test_rejects_a_wrong_flow(flow: dict[str, Any], query: dict[str, Any], message: str) -> None:
    with pytest.raises(SystemExit, match=message):
        checker.grade(flow, {"find": query})


def _bpmn(kind: str, entity: str = checker.ENTITY) -> str:
    body = json.dumps({"filterGroup": _query(BY_NUMBER)["filterGroup"]})
    payload = json.dumps({"entity": f'=datafabric.{entity}["{kind}:{body}"]'})
    return (
        '<d:definitions xmlns:d="http://www.omg.org/spec/BPMN/20100524/MODEL" xmlns:u="http://uipath.org/schema/bpmn">'
        f'<d:task id="find"><d:extensionElements><u:mapping><u:input name="body"><![CDATA[{payload}]]></u:input>'
        "</u:mapping></d:extensionElements></d:task></d:definitions>"
    )


@pytest.mark.parametrize(("kind", "single"), [("qes", True), ("qem", False)])
def test_reads_the_packed_query(kind: str, single: bool) -> None:
    query = checker.packed_queries(_bpmn(kind))["find"]
    assert query == {**_query(BY_NUMBER, single=True), "single": single}


def test_reads_a_value_the_packer_moved_into_a_variable() -> None:
    moved = {"fieldName": "Vendor", "operator": "=", "value": "=vars.__qesVal_find_0"}
    listed = {"fieldName": "Status", "operator": "in", "valueList": ["=vars.__qesVal_find_1_0", "Open"]}
    body = json.dumps({"filterGroup": _query(moved, listed)["filterGroup"]})
    payload = json.dumps({"entity": f'=datafabric.{checker.ENTITY}["qem:{body}"]'})
    variables = "".join(
        f'<u:inputOutput id="__qesVal_find_{n}" default="{text}" internal="true"/>'
        for n, text in [("0", "Blue Yonder"), ("1_0", "On hold")]
    )
    bpmn = (
        '<d:definitions xmlns:d="http://www.omg.org/spec/BPMN/20100524/MODEL" xmlns:u="http://uipath.org/schema/bpmn">'
        f'{variables}<d:task id="find"><u:input name="body"><![CDATA[{payload}]]></u:input></d:task></d:definitions>'
    )
    filters = checker.packed_queries(bpmn)["find"]["filterGroup"]["queryFilters"]
    assert filters == [{**moved, "value": "Blue Yonder"}, {**listed, "valueList": ["On hold", "Open"]}]


def test_rejects_another_entity() -> None:
    with pytest.raises(SystemExit, match="reads Orders"):
        checker.packed_queries(_bpmn("qem", "Orders"))
