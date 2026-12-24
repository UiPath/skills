#!/usr/bin/env python3
"""Create -> Update -> Get -> Delete on FlowCodeEvalEntity. The Update body
carries only `score` (9.0), and Update, Get and Delete read `recordId` from
the Create's output, never a literal Id."""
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
    acts = data_fabric_activities(wf)
    found = {op: by_operation(acts, op, ENTITY) for op in ("create", "update", "get", "delete")}
    missing = [op for op, items in found.items() if not items]
    if missing:
        fail(f"no {', '.join(missing)} activity on {ENTITY}")
    create = found["create"][0]
    update = found["update"][0]
    if set(update.body_params) != {"score"}:
        fail(f"Update bodyParameters keys are {sorted(update.body_params)}, want only ['score']")
    score = update.body_params["score"]
    if not is_expression(score) and as_number(score) != 9:
        fail(f"Update score={score!r}, want 9.0")
    for op in ("update", "get", "delete"):
        a = found[op][0]
        if not references_output(wf, a.query.get("recordId"), create.bucket, a.slot, field="Id"):
            fail(f"{a.slot} recordId={a.query.get('recordId')!r} does not read {create.bucket}'s output")
    ok("Create, partial Update, Get and Delete chained on the created record")


if __name__ == "__main__":
    main()
