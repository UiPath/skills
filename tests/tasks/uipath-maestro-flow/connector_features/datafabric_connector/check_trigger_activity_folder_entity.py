#!/usr/bin/env python3
"""Flow starts on the Data Fabric "Record Created" event for a folder entity
and reads the triggering record with a `_V3` activity on the same entity.

Checks: the grader re-resolves the entity and folder from the tenant and they
match `_setup/picker_entity.json`; the trigger node is the V3 `EntityTriggers_V3`
`CREATED_V3` event with `entityScope: folder` and `folderEntityName` bound to
that entity, and its registration (`Property`) binding row names the same
operation, object and folder entity; a `GetEntityRecord_V3` node reachable from
the trigger picks the same entity the same way and takes its `recordId` from
the trigger's output `Id`; `uip maestro flow validate` passes on that file.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import df_flow_picker as P  # noqa: E402

TRIGGER = ("record-created", "EntityTriggers_V3")
ACTIVITY = ("get-entity-record-by-id", "GetEntityRecord_V3")
ENTITY_FILE = "skill_picker_eval_entity.entity.json"


REGISTERED = {"entityScope", "folderEntityName", "folderEntityName_folderKey"}


def output_id_read(expression, trigger_id):
    """Whether a stored expression is just a read of the trigger's `output.Id`, in dotted or bracket form."""
    text = expression.strip()
    if not text.startswith("=js:"):
        return False
    text = text[len("=js:"):].strip()
    while text.startswith("(") and text.endswith(")"):
        text = text[1:-1].strip()
    member = r"""(?:\.\s*Id|\[\s*(['"])Id\1\s*\])"""
    return re.fullmatch(rf"\$vars\s*\.\s*{re.escape(trigger_id)}\s*\.\s*output\s*{member}", text) is not None


def default_of(row, field):
    value = (row.get("value") or {}).get(field)
    return value.get("defaultValue") if isinstance(value, dict) else None


def registration_errors(trigger, fixture):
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
    names = raw.split(",")
    if len(names) != len(REGISTERED) or set(names) != REGISTERED:
        errors.append(f"registration row TriggerCreateParameters is {raw!r}, not the exact names {sorted(REGISTERED)}")
    wanted = {"entityScope": "folder", "folderEntityName": fixture["name"],
              "folderEntityName_folderKey": fixture["folderKey"]}
    for field, want in wanted.items():
        got = default_of(row, field)
        if str(got).lower() != want.lower():
            errors.append(f"registration row {field} is {got!r}, not {want!r}")
    return errors


def trigger_errors(doc, trigger, fixture):
    errors = []
    event = P.detail(trigger).get("eventType")
    if event != "CREATED_V3":
        errors.append(f"trigger eventType is {event!r}, not 'CREATED_V3'")
    scope = P.param(trigger, "entityScope")
    if scope != "folder":
        errors.append(f"trigger entityScope is {scope!r}, not 'folder'")
    errors += P.picker_errors(doc, trigger, "folderEntityName", fixture)
    return errors + registration_errors(trigger, fixture)


def activity_errors(doc, trigger, activity, fixture):
    errors = []
    scope = P.param(activity, "entityScope")
    if scope != "folder":
        errors.append(f"get-by-id entityScope is {scope!r}, not 'folder'")
    errors += P.picker_errors(doc, activity, "folderEntityName", fixture)
    record_id = str(P.param(activity, "recordId") or "")
    if not output_id_read(record_id, str(trigger.get("id"))):
        errors.append(f"get-by-id recordId is {record_id!r}, not a read of the trigger's output Id (`=js:$vars.{trigger.get('id')}.output.Id`)")
    return errors


def check(doc, fixture):
    triggers = P.find_nodes(doc, P.TRIGGER_PREFIX, *TRIGGER)
    activities = P.find_nodes(doc, P.ACTIVITY_PREFIX, *ACTIVITY)
    if not triggers:
        return [f"no {TRIGGER[0]} trigger node with objectName {TRIGGER[1]}"]
    if not activities:
        return [f"no {ACTIVITY[0]} node with objectName {ACTIVITY[1]}"]
    best = None
    for trigger in triggers:
        errors = trigger_errors(doc, trigger, fixture)
        reach = P.reachable(doc, trigger.get("id"))
        linked = [a for a in activities if a.get("id") in reach]
        if not linked:
            errors.append(f"no {ACTIVITY[1]} node is reachable from trigger {trigger.get('id')!r} through the flow's edges")
        else:
            per_activity = [activity_errors(doc, trigger, a, fixture) for a in linked]
            if all(per_activity):
                errors += per_activity[0]
        if not errors:
            return []
        best = best or errors
    return best


def main():
    fixture = P.load_fixture()
    errors = P.verify_fixture(fixture, P.load_entity_name(HERE / "_setup" / ENTITY_FILE))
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
            print(f"OK: {path} — record-created trigger and get-by-id activity pick {fixture['name']}")
            return 0
        problems += [f"{path}: {e}" for e in errors]
    print("FAIL: " + "\nFAIL: ".join(problems), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
