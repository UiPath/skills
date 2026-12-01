#!/usr/bin/env python3
"""Flow starts on the Data Fabric "Record Created" event for a folder entity
and reads the triggering record with a `_V3` activity on the same entity.

Checks: the trigger node is `record-created-preview-` with
`entityScope: folder` and `folderEntityName` bound to the entity recorded by
`_setup/ensure_folder_entity.py`; a `get-entity-record-by-id-preview-` node
picks the same entity the same way and has a non-empty `recordId`.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import df_flow_picker as P  # noqa: E402

TRIGGER = P.TRIGGER_PREFIX + "record-created-preview-"
ACTIVITY = P.ACTIVITY_PREFIX + "get-entity-record-by-id-preview-"


def check(doc, fixture):
    nodes = doc.get("nodes") or []
    triggers = [n for n in nodes if n.get("type") == TRIGGER]
    activities = [n for n in nodes if n.get("type") == ACTIVITY]
    if not triggers:
        return [f"no {TRIGGER} node"]
    if not activities:
        return [f"no {ACTIVITY} node"]
    trigger = triggers[0]
    errors = []
    scope = P.param(trigger, "entityScope")
    if scope != "folder":
        errors.append(f"trigger entityScope is {scope!r}, not 'folder'")
    errors += P.picker_errors(doc, trigger, "folderEntityName", fixture)
    activity_errors = [P.picker_errors(doc, a, "folderEntityName", fixture) for a in activities]
    if all(activity_errors):
        errors += activity_errors[0]
    if not any(not e and P.param(a, "recordId") for a, e in zip(activities, activity_errors)):
        errors.append("no get-entity-record-by-id-preview- node on the entity has a non-empty recordId")
    return errors


def main():
    fixture = P.load_fixture()
    flows = list(P.load_flows())
    if not flows:
        print("FAIL: no .flow file found", file=sys.stderr)
        return 1
    problems = []
    for path, doc in flows:
        errors = check(doc, fixture)
        if not errors:
            print(f"OK: {path} — record-created trigger and get-by-id activity pick {fixture['name']}")
            return 0
        problems += [f"{path}: {e}" for e in errors]
    print("FAIL: " + "\nFAIL: ".join(problems), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
