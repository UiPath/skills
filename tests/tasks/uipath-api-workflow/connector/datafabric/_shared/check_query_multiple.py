#!/usr/bin/env python3
"""A joined query of two folder entities with QueryMultipleEntityRecords_V3.

    check_query_multiple.py <project>

Primary entity: the one `ensure_folder_entity.py` recorded in
`_setup/picker_entity.json`; secondary: the one in
`_setup/picker_entity_join.json`. Both are picked in folder scope (name,
folder key, resource key); the join is INNER JOIN on Id and Id; the filter
names the primary's title as `<Primary>_title = 'Matrix'`, the form Studio
Web's filter builder writes.
"""
import re
import sys

from df_workflow import (
    data_fabric_activities,
    fail,
    find_workflow,
    folder_scope_problems,
    load,
    ok,
    picker_entity,
)


def main() -> None:
    project = sys.argv[1]
    primary, secondary = picker_entity(), picker_entity("picker_entity_join.json")
    wf = load(find_workflow(project))
    joins = [a for a in data_fabric_activities(wf) if a.operation == "query_multiple"]
    if len(joins) != 1:
        fail(f"{len(joins)} QueryMultipleEntityRecords activities, want exactly one")
    join = joins[0]
    problems = []
    if not join.is_v3:
        problems.append(f"{join.slot} uses {join.object_name!r}, not QueryMultipleEntityRecords_V3")
    problems += folder_scope_problems(join, primary, "primaryFolderEntityName")
    problems += folder_scope_problems(join, secondary, "secondaryFolderEntityName")
    problems = [p for p in problems if "entityScope=" not in p] + (
        [f"{join.slot} entityScope={join.query.get('entityScope')!r}, want 'folder'"] if join.query.get("entityScope") != "folder" else []
    )
    body = join.body_params
    if str(body.get("_joinType", "")).upper() != "INNER JOIN":
        problems.append(f"_joinType={body.get('_joinType')!r}, want 'INNER JOIN'")
    if body.get("_primaryEntityJoinField") != "Id" or body.get("_secondaryEntityJoinField") != "Id":
        problems.append(
            f"join fields {body.get('_primaryEntityJoinField')!r} / {body.get('_secondaryEntityJoinField')!r}, want Id / Id"
        )
    expr = str(join.query.get("queryExpression") or "")
    title = rf"{re.escape(primary['name'])}_title\s*=\s*'Matrix'"
    join_eq = (
        rf"(?:{re.escape(primary['name'])}_Id\s*=\s*{re.escape(secondary['name'])}_Id"
        rf"|{re.escape(secondary['name'])}_Id\s*=\s*{re.escape(primary['name'])}_Id)"
    )
    conjuncts = [c.strip().strip("()").strip() for c in re.split(r"\bAND\b", expr.strip().strip("()"), flags=re.IGNORECASE)]
    if (
        sum(bool(re.fullmatch(title, c)) for c in conjuncts) != 1
        or not all(re.fullmatch(title, c) or re.fullmatch(join_eq, c) for c in conjuncts)
    ):
        problems.append(f"queryExpression {expr!r} is not {primary['name']}_title = 'Matrix' (optionally AND-ed with the Id join equality)")
    if problems:
        fail("; ".join(problems))
    ok("joined query picks both folder entities, INNER JOIN on Id, filter on the primary's title")


if __name__ == "__main__":
    main()
