#!/usr/bin/env python3
"""ContractRegistry lifecycle: a Create with all six fields, a dueDate filter
and a contractTitle IS NULL filter (limit 100 each), an Update whose
contractTitle comes from a variable set by a non-literal expression, a Get
whose recordId comes from the Update's output, and a Response that maps the
Create, Update and Get outputs."""
import re
import sys

from df_workflow import (
    as_number,
    by_operation,
    data_fabric_activities,
    fail,
    find_workflow,
    is_expression,
    load,
    ok,
    references_output,
    response_text,
    slots_inside_try,
)

UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")

ENTITY = "ContractRegistry"
FIELDS = {"contractTitle", "status", "priority", "dueDate", "value", "isUrgent"}


def main() -> None:
    project = sys.argv[1] if len(sys.argv) > 1 else None
    wf = load(find_workflow(project))
    acts = data_fabric_activities(wf)
    creates, queries = by_operation(acts, "create", ENTITY), by_operation(acts, "query", ENTITY)
    updates, gets = by_operation(acts, "update", ENTITY), by_operation(acts, "get", ENTITY)
    if not (creates and updates and gets):
        fail("missing a Create, Update or Get on ContractRegistry")
    create, update, get = creates[0], updates[0], gets[0]
    empty = [f for f in FIELDS if create.body_params.get(f) in (None, "")]
    if empty:
        fail(f"Create leaves {sorted(empty)} empty")

    def query_with(pattern):
        return [a for a in queries if re.search(pattern, str(a.query.get("queryExpression") or ""), re.IGNORECASE)]

    for label, pattern in (("dueDate < 2026-08-04", r"dueDate\s*<\s*'?2026-08-04"), ("contractTitle IS NULL", r"contractTitle\s+is\s+null")):
        matches = query_with(pattern)
        if not matches:
            fail(f"no Query filters {label}")
        if not any(as_number(a.query.get("limit")) == 100 for a in matches):
            fail(f"the {label} Query does not set limit 100")

    title = update.body_params.get("contractTitle")
    variable = re.search(r"variables\??\.(\w+)", str(title)) if is_expression(title) else None
    if not variable:
        fail(f"Update contractTitle={title!r} does not read a variable")
    if not references_output(wf, update.query.get("recordId"), create.bucket, update.slot, field="Id"):
        fail("Update recordId does not read the Create's output")
    if not references_output(wf, get.query.get("recordId"), update.bucket, get.slot, field="Id"):
        fail(f"Get recordId={get.query.get('recordId')!r} does not read the Update's output")
    text = response_text(wf)
    mapped = [a.slot for a in (create, update, get) if a.bucket and a.bucket in text]
    if len(mapped) < 3:
        fail(f"the Response maps only {mapped}; want the Create, Update and Get outputs")
    ok("ContractRegistry create, filters, variable update, Get by update Id and outputs")


if __name__ == "__main__":
    main()
