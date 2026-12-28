#!/usr/bin/env python3
"""Flow waits mid-flow for the Data Fabric "Record Updated" event on a folder
entity, then reads the updated record with a `_V3` activity.

Checks, on one `.flow` file:
  * the grader re-resolves the entity and folder from the tenant and they match
    `_setup/picker_entity.json`;
  * a wait node — type `uipath.connector.event.uipath-uipath-dataservice.
    record-updated…` (plain on GA, `-preview-` on alpha, so `detail.objectName`
    decides), objectName `EntityTriggers_V3`, eventType `UPDATED_V3` — sits
    mid-flow: reachable from a manual trigger with at least one other step
    between them, so it is not the flow's start;
  * the wait has `entityScope: folder`, `folderEntityName` bound to the entity
    picker, and an `UPDATED_V3` `Property` registration row naming that entity;
  * a `GetEntityRecord_V3` node reachable from the wait picks the same entity
    the same way and takes its `recordId` from the wait's output `Id`;
  * `uip maestro flow validate` passes on that file.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import df_flow_picker as P  # noqa: E402
from check_trigger_activity_folder_entity import default_of, output_id_read  # noqa: E402

EVENT_PREFIX = "uipath.connector.event.uipath-uipath-dataservice."
WAIT = ("record-updated", "EntityTriggers_V3")
ACTIVITY = ("get-entity-record-by-id", "GetEntityRecord_V3")
ENTITY_FILE = "skill_picker_eval_entity.entity.json"


def registration_errors(wait, fixture):
    rows = [
        b for b in P.detail(wait).get("bindings") or []
        if isinstance(b, dict) and str(b.get("resource", "")).lower() == "property" and b.get("key") == "UPDATED_V3"
    ]
    if not rows:
        return [f"wait {wait.get('id')} has no UPDATED_V3 `Property` registration binding row"]
    row = rows[0]
    meta = row.get("metadata") or {}
    errors = []
    if meta.get("ObjectName") != "EntityTriggers_V3" or meta.get("Operation") != "UPDATED_V3":
        errors.append(f"registration row is for {meta.get('ObjectName')!r}/{meta.get('Operation')!r}, not EntityTriggers_V3/UPDATED_V3")
    for field, want in (("entityScope", "folder"), ("folderEntityName", fixture["name"])):
        got = default_of(row, field)
        if str(got).lower() != want.lower():
            errors.append(f"registration row {field} is {got!r}, not {want!r}")
    return errors


def mid_flow_errors(doc, wait):
    starts = [n.get("id") for n in doc.get("nodes") or [] if n.get("type") == P.MANUAL_TRIGGER]
    if not starts:
        return [f"no {P.MANUAL_TRIGGER} node — the flow must start manually and wait mid-flow"]
    wait_id = wait.get("id")
    for start in starts:
        if wait_id not in P.reachable(doc, start):
            continue
        direct = {e.get("targetNodeId") for e in doc.get("edges") or [] if e.get("sourceNodeId") == start}
        if wait_id in direct and len(direct) == 1:
            return [f"wait {wait_id} directly follows the manual trigger — the flow must run a step before it"]
        return []
    return [f"wait {wait_id} is not reachable from a {P.MANUAL_TRIGGER} node"]


def wait_errors(doc, wait, fixture):
    errors = []
    event = P.detail(wait).get("eventType")
    if event != "UPDATED_V3":
        errors.append(f"wait eventType is {event!r}, not 'UPDATED_V3'")
    if P.scalar(P.param(wait, "entityScope")).lower() != "folder":
        errors.append(f"wait entityScope is {P.param(wait, 'entityScope')!r}, not 'folder'")
    errors += P.picker_errors(doc, wait, "folderEntityName", fixture)
    return errors + registration_errors(wait, fixture) + mid_flow_errors(doc, wait)


def activity_errors(doc, wait, activity, fixture):
    errors = []
    if P.scalar(P.param(activity, "entityScope")).lower() != "folder":
        errors.append(f"get-by-id entityScope is {P.param(activity, 'entityScope')!r}, not 'folder'")
    errors += P.picker_errors(doc, activity, "folderEntityName", fixture)
    record_id = str(P.param(activity, "recordId") or "")
    if not output_id_read(record_id, str(wait.get("id"))):
        errors.append(f"get-by-id recordId is {record_id!r}, not a read of the wait's output Id (`=js:$vars.{wait.get('id')}.output.Id`)")
    return errors


def check(doc, fixture):
    waits = P.find_nodes(doc, EVENT_PREFIX, *WAIT)
    activities = P.find_nodes(doc, P.ACTIVITY_PREFIX, *ACTIVITY)
    if not waits:
        return [f"no {EVENT_PREFIX}{WAIT[0]} wait node with objectName {WAIT[1]}"]
    if not activities:
        return [f"no {ACTIVITY[0]} node with objectName {ACTIVITY[1]}"]
    best = None
    for wait in waits:
        errors = wait_errors(doc, wait, fixture)
        linked = [a for a in activities if a.get("id") in P.reachable(doc, wait.get("id"))]
        if not linked:
            errors.append(f"no {ACTIVITY[1]} node is reachable from wait {wait.get('id')!r} through the flow's edges")
        else:
            per_activity = [activity_errors(doc, wait, a, fixture) for a in linked]
            if all(per_activity):
                errors += per_activity[0]
        if not errors:
            return []
        best = best or errors
    return best


def main():
    fixture = P.load_fixture()
    errors = P.verify_fixture(fixture, P.load_entity_name(HERE.parent / "_setup" / ENTITY_FILE))
    if errors:
        print("FAIL: " + "\nFAIL: ".join(errors), file=sys.stderr)
        return 1
    flows = list(P.load_flows())
    if not flows:
        print("FAIL: no .flow file found", file=sys.stderr)
        return 1
    problems = []
    for path, doc in flows:
        errors = check(doc, fixture)
        if not errors:
            invalid = P.flow_validates(path)
            if invalid:
                problems.append(f"{path}: {invalid}")
                continue
            print(f"OK: {path} — mid-flow record-updated wait and get-by-id pick {fixture['name']}")
            return 0
        problems += [f"{path}: {e}" for e in errors]
    print("FAIL: " + "\nFAIL: ".join(problems), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
