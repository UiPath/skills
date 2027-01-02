#!/usr/bin/env python3
"""One Create Entity Record on FlowCodeEvalEntity sends all eight field types
with the right JSON literal shapes (an `${...}` expression passes any type)."""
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


def main() -> None:
    project = sys.argv[1] if len(sys.argv) > 1 else None
    wf = load(find_workflow(project))
    creates = by_operation(data_fabric_activities(wf), "create", ENTITY)
    if len(creates) != 1:
        fail(f"expected exactly one Create Entity Record on {ENTITY}, found {len(creates)}")
    body = creates[0].body_params

    def check(name, test, want):
        value = body.get(name)
        if name not in body:
            return f"{name} missing from bodyParameters"
        if is_expression(value) or test(value):
            return None
        return f"{name}={value!r}, want {want}"

    problems = [
        p
        for p in [
            check("title", lambda v: v == "AllTypesTest-Smoke", "'AllTypesTest-Smoke'"),
            check("description", lambda v: isinstance(v, str) and "sci-fi" in v, "the sci-fi text"),
            check("score", lambda v: as_number(v) == 7.25, "7.25"),
            check("viewCount", lambda v: as_number(v) == 350, "350"),
            check("active", lambda v: v is True or v == "true", "true"),
            check("releaseDate", lambda v: isinstance(v, str) and v.startswith("2024-03-10"), "'2024-03-10'"),
            check("lastUpdated", lambda v: isinstance(v, str) and v.startswith("2024-03-10T09:00"), "'2024-03-10T09:00:00'"),
            check("externalId", lambda v: isinstance(v, str) and bool(UUID.match(v)), "a UUID"),
        ]
        if p
    ]
    if problems:
        fail("; ".join(problems))
    ok("Create Entity Record sends all eight field types")


if __name__ == "__main__":
    main()
