#!/usr/bin/env python3
"""BillingInvoiceLookup: run the workflow against the live BillingDisputeERP
entity, once per messy input, and check what each run returned.

    check_invoice_lookup_run.py <project> run|server-filter

`run` runs three messy forms of two real invoices with `uip api-workflow run`
(a read-only query) and requires `matchedInvoiceNumber` = the cleaned-up
invoice number and `lineItemCount` = that invoice's row count. On the live
tenant MCS-2026-04872 has 8 rows and MCS-2026-05128 has 5, so a hardcoded
answer cannot pass every case.

`server-filter` (advisory) requires the BillingDisputeERP query to filter on
invoiceNumber with an expression built from the input, instead of fetching
the whole entity and filtering in the workflow, which breaks past one page.
"""
import json
import os
import re
import subprocess
import sys

# The reference copy of _setup, next to this file; never the agent-writable workspace.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "_setup"))

from df_workflow import (  # noqa: E402
    by_operation,
    data_fabric_activities,
    derivations,
    walk_activities,
    references_output,
    fail,
    find_workflow,
    is_expression,
    load,
    ok,
)

ENTITY = "BillingDisputeERP"
CASES = [
    ("2026-04872", "MCS-2026-04872", 8, "missing MCS- prefix"),
    ("mcs-2026-05128", "MCS-2026-05128", 5, "wrong casing"),
    ("  MCS-2026-04872 ", "MCS-2026-04872", 8, "surrounding whitespace"),
]


def env() -> dict:
    try:
        from uip_auth import grader_env
    except ImportError:
        return dict(os.environ)
    return grader_env()


def refuse_unsafe(path: str) -> None:
    """The grader runs with the tenant login: run only workflows whose connector
    and HTTP activities are all Data Fabric reads (Query, Query Multiple, Get)."""
    workflow = load(path)
    reads = {id(a.body) for a in data_fabric_activities(workflow) if a.operation in ("query", "query_multiple", "get")}
    for act in walk_activities(workflow):
        if act.body.get("call") in ("UiPath.IntSvc", "UiPath.IntSvcEvent", "UiPath.Http") and id(act.body) not in reads:
            fail(f"{act.slot}: only Data Fabric read activities may run under the grader login; not running the workflow")


def run_case(path: str, raw: str) -> dict:
    proc = subprocess.run(
        ["uip", "api-workflow", "run", path, "--input-arguments", json.dumps({"invoiceNumber": raw}), "--output", "json"],
        capture_output=True,
        text=True,
        timeout=240,
        env=env(),
    )
    try:
        result = json.loads(proc.stdout)
    except ValueError:
        fail(f"run for {raw!r} printed no JSON: {proc.stdout[:200]} {proc.stderr[-200:]}")
    if result.get("Result") != "Success":
        fail(f"run for {raw!r} failed: {result.get('Message')} {result.get('Instructions', '')[:200]}")
    data = result.get("Data")
    return data if isinstance(data, dict) else {}


def main() -> None:
    project, mode = sys.argv[1], sys.argv[2]
    path = find_workflow(project)
    if mode == "server-filter":
        queries = by_operation(data_fabric_activities(load(path)), "query", ENTITY)
        if not queries:
            fail(f"no Query Entity Records on {ENTITY}")
        wf = load(path)
        expr = queries[0].query.get("queryExpression")
        built = [t for t, _, _ in derivations(wf) if re.search(r"invoiceNumber", t)]
        from_input = re.search(r"invoiceNumber", str(expr)) or any(
            references_output(wf, expr, bucket) for t, _, exports in derivations(wf) if t in built for bucket in exports
        ) or any(re.search(rf"variables\??\.{re.escape(v)}\b", str(expr)) for t, sets, _ in derivations(wf) if t in built for v in sets)
        if not (is_expression(expr) and from_input):
            fail(f"query filter {expr!r} is not an invoiceNumber condition computed from the input")
        ok("the query filters invoiceNumber on the server, from the input")
    refuse_unsafe(path)
    problems = []
    for raw, invoice, count, label in CASES:
        data = run_case(path, raw)
        got_invoice, got_count = data.get("matchedInvoiceNumber"), data.get("lineItemCount")
        if got_invoice != invoice or got_count != count:
            problems.append(
                f"{label} ({raw!r}): returned matchedInvoiceNumber={got_invoice!r}, lineItemCount={got_count!r}; want {invoice!r}, {count}"
            )
    if problems:
        fail("; ".join(problems))
    ok("all three messy inputs resolve to the right invoice and row count")


if __name__ == "__main__":
    main()
