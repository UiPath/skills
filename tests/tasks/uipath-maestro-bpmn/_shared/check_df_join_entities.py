#!/usr/bin/env python3
"""Data Fabric two-entity join (BPMN): a `QueryMultipleEntityRecords_V3` task.

Usage: check_df_join_entities.py tenant|folder

tenant — `entityScope: tenant`, `primaryTenantEntityName` FlowCodeEvalEntity and
  `secondaryTenantEntityName` ContractRegistry as literal names (a tenant entity
  is not a solution resource), INNER JOIN on `title` = `contractTitle`, filter
  `FlowCodeEvalEntity_title = 'Matrix'`.
folder — `entityScope: folder`, `primaryFolderEntityName` /
  `secondaryFolderEntityName` as `=bindings.<id>` reads of the two entities'
  `resource="entity"` name bindings (`_setup/picker_entity.json`,
  `_setup/picker_entity_join.json`), INNER JOIN on `Id` = `Id`, filter
  `<Primary>_title = 'Matrix'`.

The filter is graded exactly as Studio Web's filter builder writes a
two-entity filter (`<Entity>_<field> = 'value'`).
"""

from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from _shared.bpmn_check import fail, parse_bpmn, root_bindings  # noqa: E402
from _shared.df_v3_bpmn import df_nodes, load_fixture, param, picker_error, scalar  # noqa: E402

JOIN = "QueryMultipleEntityRecords_V3"


def node_errors(node, mode: str, bindings) -> list[str]:
    label = node.attrib.get("id", JOIN)
    errors = []
    if scalar(param(node, "entityScope")).lower() != mode:
        errors.append(f"{label} entityScope is {param(node, 'entityScope')!r}, not {mode!r}")
    if mode == "tenant":
        primary_name = "FlowCodeEvalEntity"
        for field, want in (("primaryTenantEntityName", primary_name), ("secondaryTenantEntityName", "ContractRegistry")):
            if scalar(param(node, field)) != want:
                errors.append(f"{label} {field} is {param(node, field)!r}, not {want!r}")
        join_fields = ("title", "contractTitle")
    else:
        primary, secondary = load_fixture("picker_entity.json"), load_fixture("picker_entity_join.json")
        primary_name = primary["name"]
        for field, fixture in (("primaryFolderEntityName", primary), ("secondaryFolderEntityName", secondary)):
            err = picker_error(f"{label} {field}", param(node, field), bindings, fixture)
            if err:
                errors.append(err)
        join_fields = ("Id", "Id")
    expression = scalar(param(node, "queryExpression"))
    if not re.fullmatch(rf"{re.escape(primary_name)}_title\s*=\s*'Matrix'", expression):
        errors.append(f"{label} queryExpression {expression!r} is not `{primary_name}_title = 'Matrix'`")
    join_type = " ".join(scalar(param(node, "_joinType")).upper().split())
    if join_type != "INNER JOIN":
        errors.append(f"{label} _joinType is {param(node, '_joinType')!r}, not 'INNER JOIN'")
    for field, want in zip(("_primaryEntityJoinField", "_secondaryEntityJoinField"), join_fields):
        if scalar(param(node, field)) != want:
            errors.append(f"{label} {field} is {param(node, field)!r}, not {want!r}")
    return errors


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("tenant", "folder"):
        fail("usage: check_df_join_entities.py tenant|folder")
    path, root = parse_bpmn()
    nodes = df_nodes(root, JOIN)
    if not nodes:
        fail(f"{path}: no {JOIN} task on uipath-uipath-dataservice")
    bindings = root_bindings(root)
    results = [node_errors(n, mode, bindings) for n in nodes]
    if all(results):
        fail(f"{path}: " + f"\n{path}: ".join(results[0]))
    print(f"OK: {path}: {mode} two-entity join with INNER JOIN and the filter builder's queryExpression")


if __name__ == "__main__":
    main()
