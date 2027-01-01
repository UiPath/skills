#!/usr/bin/env python3
"""Flow starts on the Data Fabric "Record Created" event for a tenant-level
entity and reads the triggering record with a `_V3` activity on the same entity.

Checks, on one `.flow` file: a trigger node (operation key `record-created` on
GA, `record-created-preview-` on alpha, so `detail.objectName` decides) with
objectName `EntityTriggers_V3`, eventType `CREATED_V3`, `entityScope: tenant`
and `tenantEntityName` FlowCodeEvalEntity — a literal, since a tenant entity is
not a solution resource; its registration (`Property`) binding row names the
same operation and entity and registers exactly `entityScope,tenantEntityName`;
a `GetEntityRecord_V3` node reachable from the trigger on the same tenant
entity takes its `recordId` from the trigger's output `Id`;
`uip maestro flow validate` passes on that file.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import df_flow_picker as P  # noqa: E402
from check_trigger_activity_folder_entity import default_of, output_id_read  # noqa: E402

TRIGGER = ("record-created", "EntityTriggers_V3")
ACTIVITY = ("get-entity-record-by-id", "GetEntityRecord_V3")
ENTITY = "FlowCodeEvalEntity"
REGISTERED = {"entityScope", "tenantEntityName"}


def registration_errors(trigger):
    rows = [
        b for b in P.detail(trigger).get("bindings") or []
        if isinstance(b, dict) and str(b.get("resource", "")).lower() == "property" and b.get("key") == "CREATED_V3"
    ]
    if not rows:
        return ["trigger has no CREATED_V3 `Property` registration binding row"]
    row = rows[0]
    meta = row.get("metadata") or {}
    errors = []
    if meta.get("ObjectName") != "EntityTriggers_V3" or meta.get("Operation") != "CREATED_V3":
        errors.append(f"registration row is for {meta.get('ObjectName')!r}/{meta.get('Operation')!r}, not EntityTriggers_V3/CREATED_V3")
    # Orchestrator registers only the names this list holds, split on "," with no trimming.
    raw = str(meta.get("TriggerCreateParameters") or "")
    if set(raw.split(",")) != REGISTERED or len(raw.split(",")) != len(REGISTERED):
        errors.append(f"registration row TriggerCreateParameters is {raw!r}, not the exact names {sorted(REGISTERED)}")
    for field, want in (("entityScope", "tenant"), ("tenantEntityName", ENTITY)):
        got = default_of(row, field)
        if str(got).lower() != want.lower():
            errors.append(f"registration row {field} is {got!r}, not {want!r}")
    return errors


def scope_errors(node, label):
    errors = []
    if P.scalar(P.param(node, "entityScope")).lower() != "tenant":
        errors.append(f"{label} entityScope is {P.param(node, 'entityScope')!r}, not 'tenant'")
    if P.scalar(P.param(node, "tenantEntityName")) != ENTITY:
        errors.append(f"{label} tenantEntityName is {P.param(node, 'tenantEntityName')!r}, not {ENTITY!r}")
    return errors


def check(doc):
    triggers = P.find_nodes(doc, P.TRIGGER_PREFIX, *TRIGGER)
    activities = P.find_nodes(doc, P.ACTIVITY_PREFIX, *ACTIVITY)
    if not triggers:
        return [f"no {TRIGGER[0]} trigger node with objectName {TRIGGER[1]}"]
    if not activities:
        return [f"no {ACTIVITY[0]} node with objectName {ACTIVITY[1]}"]
    best = None
    for trigger in triggers:
        errors = []
        event = P.detail(trigger).get("eventType")
        if event != "CREATED_V3":
            errors.append(f"trigger eventType is {event!r}, not 'CREATED_V3'")
        errors += scope_errors(trigger, "trigger") + registration_errors(trigger)
        linked = [a for a in activities if a.get("id") in P.reachable(doc, trigger.get("id"))]
        if not linked:
            errors.append(f"no {ACTIVITY[1]} node is reachable from trigger {trigger.get('id')!r} through the flow's edges")
        else:
            per_activity = []
            for activity in linked:
                activity_errors = scope_errors(activity, "get-by-id")
                record_id = str(P.param(activity, "recordId") or "")
                if not output_id_read(record_id, str(trigger.get("id"))):
                    activity_errors.append(
                        f"get-by-id recordId is {record_id!r}, not a read of the trigger's output Id "
                        f"(`=js:$vars.{trigger.get('id')}.output.Id`)")
                per_activity.append(activity_errors)
            if all(per_activity):
                errors += per_activity[0]
        if not errors:
            return []
        best = best or errors
    return best


def main():
    flows = list(P.load_flows())
    if not flows:
        print("FAIL: no .flow file found", file=sys.stderr)
        return 1
    problems = []
    for path, doc in flows:
        errors = check(doc)
        if not errors:
            invalid = P.flow_validates(path)
            if invalid:
                problems.append(f"{path}: {invalid}")
                continue
            print(f"OK: {path} — record-created trigger and get-by-id on tenant entity {ENTITY}")
            return 0
        problems += [f"{path}: {e}" for e in errors]
    print("FAIL: " + "\nFAIL: ".join(problems), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
