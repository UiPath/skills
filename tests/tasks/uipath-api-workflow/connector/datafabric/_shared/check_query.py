#!/usr/bin/env python3
"""Three read-only Query Entity Records activities on FlowCodeEvalEntity:
queries 1 and 2 page one nine-condition OR filter (limit 2, start 0 then 2,
score ascending); query 3 filters active records, score descending, limit 4.
The sort is the body's `_sortFieldName` plus the `isAscending` query
parameter (CEQL `ORDER BY` is ignored by the connector)."""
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

ENTITY = "FlowCodeEvalEntity"
# One marker per condition the prompt asks for; matched case-insensitively.
CONDITIONS = {
    "active": r"\bactive\b",
    "score": r"\bscore\b\s*>=\s*8\.5",
    "viewCount": r"\bviewCount\b\s*>=\s*1000",
    "title": r"\btitle\b\s*=\s*'FilterFixture-Matrix'",
    "description contains": r"\bdescription\b\s+(contains|like)\s+'%?sci-fi%?'",
    "releaseDate": r"\breleaseDate\b\s*<",
    "lastUpdated": r"\blastUpdated\b\s*>=",
    "externalId": r"\bexternalId\b\s*=",
    "description is null": r"\bdescription\b\s+is\s+null",
}


def expression(a) -> str:
    value = a.query.get("queryExpression")
    return value if isinstance(value, str) else ""


def flag(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.lower() in ("true", "false"):
        return value.lower() == "true"
    return None


def main() -> None:
    project = sys.argv[1] if len(sys.argv) > 1 else None
    wf = load(find_workflow(project))
    queries = by_operation(data_fabric_activities(wf), "query", ENTITY)
    if len(queries) != 3:
        fail(f"expected exactly three Query Entity Records on {ENTITY}, found {len(queries)}")

    def full_filter(a) -> bool:
        text = expression(a)
        return (
            all(re.search(p, text, re.IGNORECASE) for p in CONDITIONS.values())
            and re.search(r"\bOR\b", text, re.IGNORECASE) is not None
        )

    paged = [a for a in queries if full_filter(a)]
    if len(paged) != 2:
        missing = {
            name for a in queries for name, p in CONDITIONS.items()
            if not re.search(p, expression(a), re.IGNORECASE)
        }
        fail(f"expected two queries carrying the nine-condition OR filter, found {len(paged)}; conditions missing somewhere: {sorted(missing)}")
    if expression(paged[0]) != expression(paged[1]):
        fail("the two paged queries do not use the same queryExpression")
    pages = sorted((as_number(a.query.get("start")) or 0) for a in paged)
    if pages != [0, 2]:
        fail(f"paged queries start at {pages}, want [0, 2]")
    for a in paged:
        if as_number(a.query.get("limit")) != 2:
            fail(f"{a.slot} limit={a.query.get('limit')!r}, want 2")
        if flag(a.query.get("isAscending")) is not True:
            fail(f"{a.slot} isAscending={a.query.get('isAscending')!r}, want true")
        if a.body_params.get("_sortFieldName") != "score":
            fail(f"{a.slot} _sortFieldName={a.body_params.get('_sortFieldName')!r}, want 'score'")

    third = next(a for a in queries if a not in paged)
    text = expression(third)
    if not re.search(r"\bactive\b\s*=\s*true", text, re.IGNORECASE):
        fail(f"{third.slot} queryExpression {text!r} does not filter active = true")
    if as_number(third.query.get("limit")) != 4:
        fail(f"{third.slot} limit={third.query.get('limit')!r}, want 4")
    if flag(third.query.get("isAscending")) is not False:
        fail(f"{third.slot} isAscending={third.query.get('isAscending')!r}, want false")
    if third.body_params.get("_sortFieldName") != "score":
        fail(f"{third.slot} _sortFieldName={third.body_params.get('_sortFieldName')!r}, want 'score'")
    ok("three score-sorted queries: two pages of the nine-condition filter, one descending active-only")


if __name__ == "__main__":
    main()
