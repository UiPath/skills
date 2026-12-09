#!/usr/bin/env python3
"""Two Create -> Get chains on FlowCodeEvalEntity. C-01 creates
IntegrationCreateTest with all eight fields, reads it back and deletes it.
C-02 creates ExpansionTest and reads it at expansionLevel 1, 2 and 3, then
deletes it. Every Get and Delete reads recordId from its Create's output."""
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
FIELDS = {"title", "description", "score", "viewCount", "active", "releaseDate", "lastUpdated", "externalId"}


def main() -> None:
    project = sys.argv[1] if len(sys.argv) > 1 else None
    wf = load(find_workflow(project))
    acts = data_fabric_activities(wf)
    creates = by_operation(acts, "create", ENTITY)
    first = next((a for a in creates if a.body_params.get("title") == "IntegrationCreateTest"), None)
    second = next((a for a in creates if a.body_params.get("title") == "ExpansionTest"), None)
    if not first or not second:
        fail("missing the IntegrationCreateTest or ExpansionTest Create")
    if not FIELDS <= set(first.body_params):
        fail(f"C-01 Create misses {sorted(FIELDS - set(first.body_params))}")
    if as_number(second.body_params.get("score")) != 5.5:
        fail(f"C-02 Create score={second.body_params.get('score')!r}, want 5.5")

    def reading(op, create):
        return [a for a in by_operation(acts, op, ENTITY) if references_output(wf, a.query.get("recordId"), create.bucket, a.slot, field="Id")]

    gets = [(a.slot, a.query.get("recordId"), a.query.get("expansionLevel")) for a in by_operation(acts, "get", ENTITY)]
    if not reading("get", first):
        fail(f"no Get reads the C-01 record by the Create's output Id ({first.bucket}); Gets seen (slot, recordId, expansionLevel): {gets}")
    levels = {as_number(a.query.get("expansionLevel")) for a in reading("get", second)}
    if not {1, 2, 3} <= levels:
        fail(f"C-02 Gets cover expansionLevel {sorted(l for l in levels if l is not None)}, want 1, 2 and 3; Gets seen (slot, recordId, expansionLevel): {gets}")
    for label, create in (("C-01", first), ("C-02", second)):
        if not reading("delete", create):
            deletes = [(d.slot, d.query.get("recordId")) for d in by_operation(acts, "delete", ENTITY)]
            fail(f"no Delete removes the {label} record by the Create's output Id ({create.bucket}); Deletes seen: {deletes}")
    ok("both Create -> Get chains present; C-02 reads at expansionLevel 1, 2 and 3")


if __name__ == "__main__":
    main()
