#!/usr/bin/env python3
"""A Record Updated trigger and a Create Entity Record, both on the folder
entity `ensure_folder_entity.py` recorded, inside a solution with the package
files regenerated: the trigger's EventTrigger and Property bindings (with
FieldReferences to the entity binding), the folder-scoped `entity` binding,
and the entity resource in the solution.

    check_folder_trigger_activity.py <project>"""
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
    acts = data_fabric_activities(load(path))
    triggers = by_operation(acts, "trigger_updated", entity["name"])
    creates = by_operation(acts, "create", entity["name"])
    if not triggers or not creates:
        fail(f"missing the Record Updated trigger or the Create on {entity['name']}")
    trigger, create = triggers[0], creates[0]
    problems = folder_scoped(trigger, entity) + folder_scoped(create, entity)
    if trigger.object_name != "EntityTriggers_V3":
        problems.append(f"trigger object {trigger.object_name!r}, want EntityTriggers_V3")
    if create.body_params.get("title") != "FolderTriggerTest":
        problems.append(f"title={create.body_params.get('title')!r}, want 'FolderTriggerTest'")

    bindings = load_bindings(path)
    if not any(r.get("resource") == "EventTrigger" for r in bindings):
        problems.append("bindings_v2.json has no EventTrigger entry")
    row = entity_binding(bindings, entity)
    if not row or (row.get("value") or {}).get("folderKey", {}).get("defaultValue") != entity["folderKey"]:
        problems.append("bindings_v2.json has no folder-scoped entity binding for the entity")
    prop = trigger_property(bindings)
    meta = (prop or {}).get("metadata") or {}
    created = set(str(meta.get("TriggerCreateParameters", "")).split(","))
    if not {"entityScope", "folderEntityName", "folderEntityName_folderKey"} <= created:
        problems.append(f"trigger Property TriggerCreateParameters={meta.get('TriggerCreateParameters')!r} misses the entity fields")
    try:
        refs = json.loads(meta.get("FieldReferences") or "{}")
    except ValueError:
        refs = {}
    if (refs.get("folderEntityName") or {}).get("resourceKey") != f"entity.{entity['name']}":
        problems.append("trigger Property has no FieldReferences tying folderEntityName to the entity binding")
    root = solution_root(path)
    if not root or not glob.glob(os.path.join(root, "resources", "**", "entity", "**", f"{entity['name']}.json"), recursive=True):
        problems.append("the solution declares no entity resource for the entity")
    if problems:
        fail("; ".join(problems))
    ok("folder trigger and Create, bindings with FieldReferences, entity resource in the solution")


if __name__ == "__main__":
    main()
