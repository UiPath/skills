#!/usr/bin/env python3
"""Data Fabric wait for "Record Updated" (BPMN): a manually started process
pauses mid-process on the V3 event for the folder entity
`_setup/ensure_folder_entity.py` recorded, then reads the updated record.

Checks performed:
  1. A `bpmn:receiveTask` or `bpmn:intermediateCatchEvent` on
     uipath-uipath-dataservice with objectName `EntityTriggers_V3` and
     operation `UPDATED_V3` — a wait, not a start event.
  2. The process has a start event that is not a connector event trigger, and
     the wait is reachable from it with at least one other node between them.
  3. The wait has `entityScope: folder` and `folderEntityName` as a
     `=bindings.<id>` read of the entity's `resource="entity"` name binding.
  4. A `GetEntityRecord_V3` task reachable from the wait picks the same entity
     the same way and reads its `recordId` from a variable the wait writes.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from _shared.bpmn_check import context_value, elements, fail, parse_bpmn, root_bindings  # noqa: E402
from _shared.df_v3_bpmn import (  # noqa: E402
    CONNECTOR_KEY,
    df_nodes,
    load_fixture,
    output_vars,
    param,
    picker_error,
    reachable,
    reads_var,
    scalar,
    successors,
)

WAIT_TAGS = ("receiveTask", "intermediateCatchEvent")


def is_tag(node, local: str) -> bool:
    return node.tag.rsplit("}", 1)[-1] == local


def main() -> None:
    fixture = load_fixture()
    path, root = parse_bpmn()
    bindings = root_bindings(root)
    waits = [n for n in df_nodes(root, "EntityTriggers_V3", "UPDATED_V3") if any(is_tag(n, t) for t in WAIT_TAGS)]
    if not waits:
        fail(f"{path}: no receiveTask/intermediateCatchEvent waiting on {CONNECTOR_KEY} EntityTriggers_V3 / UPDATED_V3")
    starts = [s.attrib.get("id", "") for s in elements(root, "startEvent") if context_value(s, "connectorKey") != CONNECTOR_KEY]
    if not starts:
        fail(f"{path}: no manual start event — the process must start on its own and wait mid-process")
    reads = df_nodes(root, "GetEntityRecord_V3")

    problems: list[list[str]] = []
    for wait in waits:
        wid = wait.attrib.get("id", "")
        errors = []
        before = [s for s in starts if wid in reachable(root, s)]
        if not before:
            errors.append(f"wait {wid} is not reachable from a manual start")
        elif all(successors(root).get(s, []) == [wid] for s in before):
            errors.append(f"wait {wid} directly follows the start — the process must run a step before it")
        if scalar(param(wait, "entityScope")).lower() != "folder":
            errors.append(f"wait {wid} entityScope is {param(wait, 'entityScope')!r}, not 'folder'")
        err = picker_error(f"wait {wid}", param(wait, "folderEntityName"), bindings, fixture)
        if err:
            errors.append(err)
        after = [r for r in reads if r.attrib.get("id") in reachable(root, wid)]
        if not after:
            errors.append(f"no GetEntityRecord_V3 task follows wait {wid}")
        else:
            per_read = []
            for read in after:
                rid = read.attrib.get("id", "")
                read_errors = []
                if scalar(param(read, "entityScope")).lower() != "folder":
                    read_errors.append(f"get-by-id {rid} entityScope is {param(read, 'entityScope')!r}, not 'folder'")
                err = picker_error(f"get-by-id {rid}", param(read, "folderEntityName"), bindings, fixture)
                if err:
                    read_errors.append(err)
                record_id = param(read, "recordId")
                if not reads_var(record_id, output_vars(wait)):
                    read_errors.append(f"get-by-id {rid} recordId is {record_id!r}, not a read of a variable wait {wid} writes ({sorted(output_vars(wait))})")
                per_read.append(read_errors)
            if all(per_read):
                errors += per_read[0]
        if not errors:
            print(f"OK: {path}: mid-process Record Updated wait and get-by-id pick {fixture['name']}")
            return
        problems.append(errors)
    fail(f"{path}: " + f"\n{path}: ".join(problems[0]))


if __name__ == "__main__":
    main()
