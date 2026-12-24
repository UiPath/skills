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

# uip_auth comes from the reference copy of the Maestro BPMN suite's _setup (the
# task's reference directory is tests/tasks), never the agent-writable workspace.
sys.path.insert(
    0,
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "uipath-maestro-bpmn", "_setup"
    ),
)

from df_workflow import (  # noqa: E402
    by_operation,
    DF_CONNECTOR,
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


# The runtime sends a connector call to `with.endpoint`, so the gate reads that,
# not the configuration: exactly these Data Fabric _V3 reads may run.
SAFE_READS = {
    ("POST", "/v3/QueryEntityRecords/query"),
    ("POST", "/v3/QueryMultipleEntityRecords/query"),
    ("GET", "/v3/GetEntityRecord/read"),
}


# Defense in depth against reading the grader's login from inside the run: the
# CLI process holds it in its environment. Bypassable, so the real boundary
# is that the agent already holds the same login during its own run.
RUNTIME_REACH = re.compile(
    r"\$env\b|process\b|require\s*\(|\bimport\b|\bfetch\b|globalThis|\bglobal\b|constructor"
    r"|\beval\b|Function\s*\(|child_process|XMLHttpRequest|WebSocket|UIPATH_"
)


def executable_text(node, in_script: bool = False):
    """The strings the runtime evaluates: `${...}` expressions and script code.
    `metadata` is skipped: it is descriptive configuration, never executed."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "metadata":
                continue
            if key == "code" and in_script and isinstance(value, str):
                yield value
                continue
            yield from executable_text(value, in_script or key == "script")
    elif isinstance(node, list):
        for value in node:
            yield from executable_text(value, in_script)
    elif isinstance(node, str) and "${" in node:
        yield node


def refuse_unsafe(path: str) -> None:
    """The grader runs with the tenant login. Deny by default: every activity
    with a `call` must be a Data Fabric _V3 read on its endpoint, or the
    workflow is not run. JavaScript, Assign, control flow and Response carry
    no `call` and stay allowed; they run inside the CLI process either way."""
    workflow = load(path)

    def odd_calls(node):
        if isinstance(node, dict):
            if "call" in node and not isinstance(node["call"], str):
                yield node
            for value in node.values():
                yield from odd_calls(value)
        elif isinstance(node, list):
            for value in node:
                yield from odd_calls(value)

    if any(True for _ in odd_calls(workflow.get("do") or [])):
        fail("an activity has a non-string `call`; not running the workflow under the grader login")
    reached = sorted({m.group(0) for text in executable_text(workflow.get("do") or []) for m in RUNTIME_REACH.finditer(text)})
    if reached:
        fail(f"an expression or script reaches the runtime environment ({', '.join(reached)}); not running the workflow under the grader login")
    for act in walk_activities(workflow):
        with_ = act.body.get("with") if isinstance(act.body.get("with"), dict) else {}
        read = (
            act.body.get("call") == "UiPath.IntSvc"
            and with_.get("connector") == DF_CONNECTOR
            and (str(with_.get("method", "")).upper(), with_.get("endpoint")) in SAFE_READS
        )
        if not read:
            fail(
                f"{act.slot}: call={act.body.get('call')!r} endpoint={with_.get('endpoint')!r} is not a Data Fabric"
                " _V3 read; not running the workflow under the grader login"
            )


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
