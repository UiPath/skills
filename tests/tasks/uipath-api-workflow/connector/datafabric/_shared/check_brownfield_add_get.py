#!/usr/bin/env python3
"""Brownfield: the pre_run solution's trigger and Create are left exactly as
they were, and a new Get Entity Record by ID after the Create reads the
created record (recordId from the Create's output) on the same folder entity.

    check_brownfield_add_get.py <project>"""
import glob
import json
import os
import re
import sys

from df_workflow import (
    by_operation,
    data_fabric_activities,
    fail,
    find_workflow,
    is_expression,
    load,
    load_bindings,
    ok,
    picker_entity,
    references_output,
    solution_root,
)


def folder_scoped(a, entity: dict) -> list[str]:
    """Problems with an activity or trigger's folder-entity scope."""
    q = a.query
    problems = []
    if q.get("entityScope") != "folder":
        problems.append(f"{a.slot} entityScope={q.get('entityScope')!r}, want 'folder'")
    if q.get("folderEntityName") != entity["name"]:
        problems.append(f"{a.slot} folderEntityName={q.get('folderEntityName')!r}, want {entity['name']!r}")
    if q.get("folderEntityName_folderKey") != entity["folderKey"]:
        problems.append(f"{a.slot} folderEntityName_folderKey={q.get('folderEntityName_folderKey')!r}, want the folder's key")
    if (a.essential.get("savedResourceSelections") or {}).get("folderEntityName") != entity["key"]:
        problems.append(f"{a.slot} savedResourceSelections does not pick the entity's key")
    return problems


def entity_binding(bindings: list[dict], entity: dict) -> dict | None:
    for row in bindings:
        if row.get("resource") == "entity" and row.get("key") == entity["name"]:
            return row
    return None


def trigger_property(bindings: list[dict]) -> dict | None:
    for row in bindings:
        meta = row.get("metadata") or {}
        if row.get("resource") == "Property" and str(meta.get("ParentResourceKey", "")).startswith("EventTrigger."):
            return row
    return None


def main() -> None:
    project = sys.argv[1]
    entity = picker_entity()
    path = find_workflow(project)
    wf = load(path)
    before = {a.slot: a for a in data_fabric_activities(load(os.path.join(".eval", f"{project}_pre_state.json")))}
    after = {a.slot: a for a in data_fabric_activities(wf)}
    for slot, original in before.items():
        if slot not in after:
            fail(f"existing step {slot} was removed or renamed")
        if json.dumps(after[slot].body, sort_keys=True) != json.dumps(original.body, sort_keys=True):
            fail(f"existing step {slot} was changed; it should stay as it was")
    create = next(a for a in before.values() if a.operation == "create")
    gets = [a for s, a in after.items() if s not in before and a.operation == "get"]
    if not gets:
        fail("no new Get Entity Record by ID")
    get = gets[0]
    problems = folder_scoped(get, entity)
    if not get.is_v3:
        problems.append(f"{get.slot} uses {get.object_name!r}, not GetEntityRecord_V3")
    if get.order < after[create.slot].order:
        problems.append("the new Get runs before the Create")
    if not references_output(wf, get.query.get("recordId"), create.bucket, get.slot, field="Id"):
        problems.append(f"Get recordId={get.query.get('recordId')!r} does not read {create.bucket}'s output")
    if problems:
        fail("; ".join(problems))
    ok("trigger and Create untouched; new folder-scoped Get reads the created record")


if __name__ == "__main__":
    main()
