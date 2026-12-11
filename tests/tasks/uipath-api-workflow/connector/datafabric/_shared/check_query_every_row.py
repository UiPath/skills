#!/usr/bin/env python3
"""A read of every FlowCodeEvalEntity record pages instead of making one capped query.

    check_query_every_row.py <project> paged|sorted

A query returns at most `limit` records and `limit` stops at 1000, so one query
silently drops every record past the first page. `paged` passes when a
QueryEntityRecords_V3 on FlowCodeEvalEntity sits inside a ForEach / DoWhile
body, takes `start` from an `${...}` expression, and sets `limit` to a literal
from 1 to 1000 or an expression, and the Response returns `activeCount`.
`sorted` also requires that query to set `_sortFieldName`, or pages can repeat
or skip records.
"""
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
    response_text,
    slots_inside_loop,
)

ENTITY = "FlowCodeEvalEntity"


def main() -> None:
    project, mode = sys.argv[1], sys.argv[2]
    wf = load(find_workflow(project))
    queries = by_operation(data_fabric_activities(wf), "query", ENTITY)
    if not queries:
        fail(f"no Query Entity Records on {ENTITY}")
    looped = [a for a in queries if a.slot in slots_inside_loop(wf)]
    if not looped:
        fail("no query on the entity runs inside a loop, so it reads one page at most")
    problems = []
    for a in looped:
        start, limit = a.query.get("start"), a.query.get("limit")
        issues = []
        if not is_expression(start):
            issues.append(f"start={start!r} is not an expression, so every pass reads the same page")
        number = as_number(limit)
        if not is_expression(limit) and not (number is not None and 1 <= number <= 1000):
            issues.append(f"limit={limit!r} is not 1-1000 or an expression")
        if mode == "sorted" and not a.body_params.get("_sortFieldName"):
            issues.append("sets no _sortFieldName, so pages can repeat or skip records")
        if not issues:
            break
        problems.append(f"{a.slot}: " + "; ".join(issues))
    else:
        fail(" | ".join(problems))
    response = response_text(wf)
    if "activeCount" not in response:
        fail("the Response does not return activeCount")
    if re.search(r"activeCount[\"']?\s*:\s*-?\d+(\.\d+)?\s*[,}]", response):
        fail(f"the Response returns activeCount as a literal, not counted from the pages: {response[:200]}")
    ok(f"{a.slot} pages the entity" + (" in a stable order" if mode == "sorted" else ""))


if __name__ == "__main__":
    main()
