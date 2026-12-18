#!/usr/bin/env python3
"""Two projects, one per trigger (an API workflow holds one trigger).
The Record Created project triggers on ContractRegistry (tenant) with a
dueDate < 2026-08-04 filter and queries ContractRegistry with the same filter
(limit 100). The Record Updated project triggers on the folder entity
`ensure_folder_entity.py` recorded, then Gets and Deletes the record by the
trigger's Id. Each trigger's Property binding registers its entity fields.

    check_trigger_lifecycle.py <created-project> <updated-project>"""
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
    created_project, updated_project = sys.argv[1], sys.argv[2]
    entity = picker_entity()
    problems = []

    path = find_workflow(created_project)
    wf = load(path)
    acts = data_fabric_activities(wf)
    triggers = by_operation(acts, "trigger_created", "ContractRegistry")
    queries = by_operation(acts, "query", "ContractRegistry")
    if not triggers or not queries:
        fail(f"{created_project}: missing the Record Created trigger or the Query on ContractRegistry")
    trigger, query = triggers[0], queries[0]
    if trigger.query.get("entityScope") != "tenant":
        problems.append(f"{created_project}: trigger entityScope={trigger.query.get('entityScope')!r}, want 'tenant'")
    filt = str(trigger.with_.get("filterExpression") or "")
    if not (re.search(r"dueDate", filt) and "<" in filt and "2026-08-04" in filt):
        problems.append(f"{created_project}: trigger filterExpression {filt!r} does not filter dueDate < 2026-08-04")
    expr = str(query.query.get("queryExpression") or "")
    if not re.search(r"dueDate\s*<\s*'?2026-08-04", expr):
        problems.append(f"{created_project}: query {expr!r} does not filter dueDate < 2026-08-04")
    if str(query.query.get("limit")) not in ("100", "100.0"):
        problems.append(f"{created_project}: query limit={query.query.get('limit')!r}, want 100")
    meta = ((trigger_property(load_bindings(path)) or {}).get("metadata")) or {}
    if not {"entityScope", "tenantEntityName"} <= set(str(meta.get("TriggerCreateParameters", "")).split(",")):
        problems.append(f"{created_project}: trigger Property does not register entityScope and tenantEntityName")

    path = find_workflow(updated_project)
    wf = load(path)
    acts = data_fabric_activities(wf)
    triggers = by_operation(acts, "trigger_updated", entity["name"])
    gets = by_operation(acts, "get", entity["name"])
    deletes = by_operation(acts, "delete", entity["name"])
    if not (triggers and gets and deletes):
        fail(f"{updated_project}: missing the Record Updated trigger, Get or Delete on {entity['name']}")
    trigger = triggers[0]
    problems += [f"{updated_project}: {p}" for p in folder_scoped(trigger, entity)]
    for a in (gets[0], deletes[0]):
        if not references_output(wf, a.query.get("recordId"), trigger.bucket, a.slot, field="Id"):
            problems.append(f"{updated_project}: {a.slot} recordId={a.query.get('recordId')!r} does not read the trigger's output")
    meta = ((trigger_property(load_bindings(path)) or {}).get("metadata")) or {}
    if not {"entityScope", "folderEntityName"} <= set(str(meta.get("TriggerCreateParameters", "")).split(",")):
        problems.append(f"{updated_project}: trigger Property does not register the folder entity")
    if problems:
        fail("; ".join(problems))
    ok("both triggers keep their entity; filters, query and record-by-trigger-Id steps are wired")


if __name__ == "__main__":
    main()
