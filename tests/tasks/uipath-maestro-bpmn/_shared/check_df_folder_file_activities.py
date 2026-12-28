#!/usr/bin/env python3
"""Data Fabric folder-entity file activities (BPMN): download → upload → delete
on the `attachment` FILE field of the folder entity
`_setup/ensure_folder_entity.py` recorded in `_setup/picker_entity_file.json`.

Checks performed:
  1. One task each of `DownloadFileFromRecordField_V3`,
     `UploadFileToRecordField_V3` and `DeleteFileFromRecordField_V3` on
     uipath-uipath-dataservice, in sequence-flow order download → upload →
     delete.
  2. Each has `entityScope: folder` and `folderEntityName` as a
     `=bindings.<id>` read of the entity's `resource="entity"` name binding.
  3. Each carries `_fieldName: "attachment"` in its `target="body"` JSON — the
     V3 file field is a body field, where Studio Web reads and writes it.
  4. Download and delete read `recordId` from the `sourceRecordId` process
     variable, upload from `targetRecordId` — never a literal.
  5. Upload's `file` input reads a variable the download task writes.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from _shared.bpmn_check import context_inputs, fail, parse_bpmn, root_bindings  # noqa: E402
from _shared.df_v3_bpmn import (  # noqa: E402
    body,
    declared_variables,
    df_nodes,
    load_fixture,
    output_vars,
    param,
    picker_error,
    reachable,
    reads_var,
    scalar,
    var_ids_named,
)

FIELD = "attachment"
DOWNLOAD, UPLOAD, DELETE = (
    "DownloadFileFromRecordField_V3", "UploadFileToRecordField_V3", "DeleteFileFromRecordField_V3")


def one(path: str, root, object_name: str):
    nodes = df_nodes(root, object_name)
    if len(nodes) != 1:
        fail(f"{path}: expected one {object_name} task, found {len(nodes)}")
    return nodes[0]


def main() -> None:
    fixture = load_fixture("picker_entity_file.json")
    path, root = parse_bpmn()
    bindings = root_bindings(root)
    download, upload, delete = (one(path, root, o) for o in (DOWNLOAD, UPLOAD, DELETE))
    ids = {n: n.attrib.get("id", "") for n in (download, upload, delete)}

    errors = []
    if ids[upload] not in reachable(root, ids[download]):
        errors.append(f"upload {ids[upload]} does not follow download {ids[download]}")
    if ids[delete] not in reachable(root, ids[upload]):
        errors.append(f"delete {ids[delete]} does not follow upload {ids[upload]}")
    for node, source in ((download, "sourceRecordId"), (upload, "targetRecordId"), (delete, "sourceRecordId")):
        label = ids[node]
        if scalar(param(node, "entityScope")).lower() != "folder":
            errors.append(f"{label} entityScope is {param(node, 'entityScope')!r}, not 'folder'")
        err = picker_error(label, param(node, "folderEntityName"), bindings, fixture)
        if err:
            errors.append(err)
        field = scalar(body(node).get("_fieldName"))
        if field != FIELD:
            errors.append(f'{label} target="body" _fieldName is {field!r}, not {FIELD!r}')
        record_id = param(node, "recordId")
        if not reads_var(record_id, var_ids_named(root, source)):
            errors.append(f"{label} recordId is {record_id!r}, not a read of process variable {source} "
                          f"(declared: {declared_variables(root)})")
    file_inputs = [i for i in context_inputs(upload) if i.attrib.get("name") == "file" or i.attrib.get("target") == "file"]
    downloaded = output_vars(download)
    if not any(reads_var(i.attrib.get("value") or i.text or "", downloaded) for i in file_inputs):
        values = [i.attrib.get("value") or i.text for i in file_inputs]
        errors.append(f"upload's file input {values} does not read a variable download writes ({sorted(downloaded)})")
    if errors:
        fail(f"{path}: " + f"\n{path}: ".join(errors))
    print(f"OK: {path}: V3 download → upload → delete on {fixture['name']}.{FIELD} through the folder picker")


if __name__ == "__main__":
    main()
