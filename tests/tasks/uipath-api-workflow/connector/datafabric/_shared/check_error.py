#!/usr/bin/env python3
"""The Create on NonExistentEntity sits inside a Try/Catch, and two Queries on
FlowCodeEvalEntity (one for title 'ErrorTestRecord', one unfiltered) sit
outside it, so they run after the failure."""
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


def main() -> None:
    project = sys.argv[1] if len(sys.argv) > 1 else None
    wf = load(find_workflow(project))
    acts = data_fabric_activities(wf)
    inside = slots_inside_try(wf)
    creates = by_operation(acts, "create", "NonExistentEntity")
    if not creates:
        fail("no Create Entity Record on NonExistentEntity")
    if not any(a.slot in inside for a in creates):
        fail("the Create on NonExistentEntity is not inside a Try/Catch")
    queries = [a for a in by_operation(acts, "query", "FlowCodeEvalEntity") if a.slot not in inside]
    if len(queries) < 2:
        fail(f"expected two Queries on FlowCodeEvalEntity outside the Try/Catch, found {len(queries)}")
    exprs = [str(a.query.get("queryExpression") or "") for a in queries]
    if not any(re.search(r"title\s*=\s*'ErrorTestRecord'", e) for e in exprs):
        fail(f"no query filters title = 'ErrorTestRecord' (saw {exprs})")
    if not any(e.strip() == "" for e in exprs):
        fail(f"no unfiltered query (saw {exprs})")
    ok("failing Create isolated in a Try/Catch; both queries run after it")


if __name__ == "__main__":
    main()
