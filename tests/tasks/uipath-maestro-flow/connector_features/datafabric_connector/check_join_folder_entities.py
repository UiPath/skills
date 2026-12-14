#!/usr/bin/env python3
"""Flow runs the two-entity join `QueryMultipleEntityRecords_V3` with both
entities on folder pickers.

Checks: the grader re-resolves both entities and the folder from the tenant and
they match `_setup/picker_entity.json` and `_setup/picker_entity_join.json`;
the join node is reachable from a manual trigger; `primaryFolderEntityName` and
`secondaryFolderEntityName` are bound to those entities; `queryExpression` is
exactly the filter the prompt asks for, `<Primary>_title = 'Matrix'`, as
Studio Web's filter builder writes it (`IS NULL`, `!=`, a dotted field or an
added `OR` would not match); `_joinType` is `INNER JOIN` and both join fields
are `Id`; `uip maestro flow validate` passes on that file.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import df_flow_picker as P  # noqa: E402

JOIN = ("query-multiple-entity-records", "QueryMultipleEntityRecords_V3")
PRIMARY_FILE = "skill_picker_eval_entity.entity.json"
SECONDARY_FILE = "skill_picker_eval_join_entity.entity.json"


def check(doc, primary, secondary):
    nodes = P.find_nodes(doc, P.ACTIVITY_PREFIX, *JOIN)
    if not nodes:
        return [f"no {JOIN[0]} node with objectName {JOIN[1]}"]
    starts = [n.get("id") for n in doc.get("nodes") or [] if n.get("type") == P.MANUAL_TRIGGER]
    reach = set().union(*(P.reachable(doc, s) for s in starts)) if starts else set()
    linked = [n for n in nodes if n.get("id") in reach]
    if not linked:
        return [f"no {JOIN[1]} node is reachable from a {P.MANUAL_TRIGGER} node through the flow's edges"]
    node = linked[0]
    errors = P.picker_errors(doc, node, "primaryFolderEntityName", primary)
    errors += P.picker_errors(doc, node, "secondaryFolderEntityName", secondary)
    expression = P.unwrap(P.param(node, "queryExpression"))
    want = rf"{re.escape(primary['name'])}_title\s*=\s*'Matrix'"
    if not re.fullmatch(want, expression):
        errors.append(f"queryExpression {expression!r} is not `{primary['name']}_title = 'Matrix'`")
    join_type = " ".join(P.scalar(P.param(node, "_joinType")).upper().split())
    if join_type != "INNER JOIN":
        errors.append(f"_joinType is {P.param(node, '_joinType')!r}, not 'INNER JOIN'")
    for field in ("_primaryEntityJoinField", "_secondaryEntityJoinField"):
        if P.scalar(P.param(node, field)) != "Id":
            errors.append(f"{field} is {P.param(node, field)!r}, not 'Id'")
    return errors


def main():
    primary = P.load_fixture("picker_entity.json")
    secondary = P.load_fixture("picker_entity_join.json")
    errors = P.verify_fixture(primary, P.load_entity_name(HERE / "_setup" / PRIMARY_FILE))
    errors += P.verify_fixture(secondary, P.load_entity_name(HERE / "_setup" / SECONDARY_FILE))
    if errors:
        print("FAIL: " + "\nFAIL: ".join(errors), file=sys.stderr)
        return 1
    flows = list(P.load_flows())
    if not flows:
        print("FAIL: no .flow file found", file=sys.stderr)
        return 1
    problems = []
    for path, doc in flows:
        errors = check(doc, primary, secondary)
        if not errors:
            invalid = P.flow_validates(path)
            if invalid:
                problems.append(f"{path}: {invalid}")
                continue
            print(f"OK: {path} — join of {primary['name']} and {secondary['name']} on folder pickers")
            return 0
        problems += [f"{path}: {e}" for e in errors]
    print("FAIL: " + "\nFAIL: ".join(problems), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
