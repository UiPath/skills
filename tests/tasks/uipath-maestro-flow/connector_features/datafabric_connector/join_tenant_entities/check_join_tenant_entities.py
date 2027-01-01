#!/usr/bin/env python3
"""Flow runs the two-entity join `QueryMultipleEntityRecords_V3` on two
tenant-level entities.

Checks, on one `.flow` file: a join node (operation key `query-multiple-entity-
records` on GA, `…-preview-` on alpha, so `detail.objectName` decides) is
reachable from a manual trigger; `entityScope` is `tenant`;
`primaryTenantEntityName` is FlowCodeEvalEntity and `secondaryTenantEntityName`
is ContractRegistry (tenant entities are not solution resources, so literal
names, not bindings); `queryExpression` is exactly
`FlowCodeEvalEntity_title = 'Matrix'`, as Studio Web's filter builder writes
it; `_joinType` is `INNER JOIN` on `title` / `contractTitle`;
`uip maestro flow validate` passes on that file.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import df_flow_picker as P  # noqa: E402

JOIN = ("query-multiple-entity-records", "QueryMultipleEntityRecords_V3")
PRIMARY = "FlowCodeEvalEntity"
SECONDARY = "ContractRegistry"
JOIN_FIELDS = {"_primaryEntityJoinField": "title", "_secondaryEntityJoinField": "contractTitle"}


def check(doc):
    nodes = P.find_nodes(doc, P.ACTIVITY_PREFIX, *JOIN)
    if not nodes:
        return [f"no {JOIN[0]} node with objectName {JOIN[1]}"]
    starts = [n.get("id") for n in doc.get("nodes") or [] if n.get("type") == P.MANUAL_TRIGGER]
    reach = set().union(*(P.reachable(doc, s) for s in starts)) if starts else set()
    linked = [n for n in nodes if n.get("id") in reach]
    if not linked:
        return [f"no {JOIN[1]} node is reachable from a {P.MANUAL_TRIGGER} node through the flow's edges"]
    node = linked[0]
    errors = []
    if P.scalar(P.param(node, "entityScope")).lower() != "tenant":
        errors.append(f"entityScope is {P.param(node, 'entityScope')!r}, not 'tenant'")
    for field, want in (("primaryTenantEntityName", PRIMARY), ("secondaryTenantEntityName", SECONDARY)):
        if P.scalar(P.param(node, field)) != want:
            errors.append(f"{field} is {P.param(node, field)!r}, not {want!r}")
    expression = P.unwrap(P.param(node, "queryExpression"))
    if not re.fullmatch(rf"{PRIMARY}_title\s*=\s*'Matrix'", expression):
        errors.append(f"queryExpression {expression!r} is not `{PRIMARY}_title = 'Matrix'`")
    join_type = " ".join(P.scalar(P.param(node, "_joinType")).upper().split())
    if join_type != "INNER JOIN":
        errors.append(f"_joinType is {P.param(node, '_joinType')!r}, not 'INNER JOIN'")
    for field, want in JOIN_FIELDS.items():
        if P.scalar(P.param(node, field)) != want:
            errors.append(f"{field} is {P.param(node, field)!r}, not {want!r}")
    if errors:
        d = P.detail(node)
        errors.append(
            f"node {node.get('id')} ({node.get('type')}) detail: objectName={d.get('objectName')!r}, "
            f"queryParameters={sorted((d.get('queryParameters') or {}).keys())}, "
            f"bodyParameters={sorted((d.get('bodyParameters') or {}).keys())}")
    return errors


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
            print(f"OK: {path} — tenant join of {PRIMARY} and {SECONDARY}")
            return 0
        problems += [f"{path}: {e}" for e in errors]
    print("FAIL: " + "\nFAIL: ".join(problems), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
