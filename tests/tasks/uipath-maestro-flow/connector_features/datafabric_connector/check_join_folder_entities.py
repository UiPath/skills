#!/usr/bin/env python3
"""Flow runs the two-entity join `query-multiple-entity-records-preview-` with
both entities on folder pickers.

Checks: `primaryFolderEntityName` and `secondaryFolderEntityName` are bound to
the entities recorded in `_setup/picker_entity.json` and
`_setup/picker_entity_join.json`; `queryExpression` is the filter the prompt
asks for, `<Primary>_title = 'Matrix'`, as Studio Web's filter builder writes
it (`IS NULL`, `!=` or a dotted field would show no matching condition);
`_joinType`, `_primaryEntityJoinField` and
`_secondaryEntityJoinField` are non-empty.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import df_flow_picker as P  # noqa: E402

JOIN = P.ACTIVITY_PREFIX + "query-multiple-entity-records-preview-"
JOIN_FIELDS = ("_joinType", "_primaryEntityJoinField", "_secondaryEntityJoinField")


def check(doc, primary, secondary):
    nodes = [n for n in doc.get("nodes") or [] if n.get("type") == JOIN]
    if not nodes:
        return [f"no {JOIN} node"]
    node = nodes[0]
    errors = P.picker_errors(doc, node, "primaryFolderEntityName", primary)
    errors += P.picker_errors(doc, node, "secondaryFolderEntityName", secondary)
    expression = str(P.param(node, "queryExpression") or "")
    want = rf"(?<![\w.]){re.escape(primary['name'])}_title\s*=\s*'Matrix'"
    if not re.search(want, expression):
        errors.append(f"queryExpression {expression!r} is not `{primary['name']}_title = 'Matrix'`")
    for field in JOIN_FIELDS:
        value = P.param(node, field)
        if value is None or str(value).strip() == "":
            errors.append(f"{field} is empty")
    return errors


def main():
    primary = P.load_fixture("picker_entity.json")
    secondary = P.load_fixture("picker_entity_join.json")
    flows = list(P.load_flows())
    if not flows:
        print("FAIL: no .flow file found", file=sys.stderr)
        return 1
    problems = []
    for path, doc in flows:
        errors = check(doc, primary, secondary)
        if not errors:
            print(f"OK: {path} — join of {primary['name']} and {secondary['name']} on folder pickers")
            return 0
        problems += [f"{path}: {e}" for e in errors]
    print("FAIL: " + "\nFAIL: ".join(problems), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
