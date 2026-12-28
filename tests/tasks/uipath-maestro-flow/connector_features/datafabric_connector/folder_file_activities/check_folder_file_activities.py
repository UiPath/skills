#!/usr/bin/env python3
"""Flow moves a file between two records of a folder entity with the V3 file
activities, each on the folder-entity picker.

Checks, on one `.flow` file:
  * the grader re-resolves the entity and the folder from the tenant and they
    match `_setup/picker_entity_file.json`;
  * one node each of `DownloadFileFromRecordField_V3`,
    `UploadFileToRecordField_V3` and `DeleteFileFromRecordField_V3` (the
    operation key is `<op>` on GA and `<op>-preview-` on alpha, so
    `detail.objectName` decides), reachable from a manual trigger in the order
    download → upload → delete;
  * every one has `entityScope: folder` and `folderEntityName` bound to the
    entity picker (name + folderKey bindings);
  * every one carries `_fieldName: "attachment"` in `bodyParameters` — the V3
    file field is a body field, where Studio Web reads and writes it;
  * download and delete read `recordId` from the trigger's `sourceRecordId`,
    upload from `targetRecordId` — never a literal;
  * upload's multipart `file` part reads the download node's output;
  * `uip maestro flow validate` passes on that file.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import df_flow_picker as P  # noqa: E402

ENTITY_FILE = "skill_picker_eval_file_entity.entity.json"
FIELD = "attachment"
DOWNLOAD = ("download-file-from-record-field", "DownloadFileFromRecordField_V3")
UPLOAD = ("upload-file-to-record-field", "UploadFileToRecordField_V3")
DELETE = ("delete-file-from-record-field", "DeleteFileFromRecordField_V3")


def reads_input(value, name):
    """True when `value` is an expression reading the trigger input `name`."""
    text = P.unwrap(value)
    return bool(re.search(rf"\$vars\.[\w.]*\b{re.escape(name)}\b", text))


def one_node(doc, op, reach):
    nodes = [n for n in P.find_nodes(doc, P.ACTIVITY_PREFIX, *op) if n.get("id") in reach]
    if len(nodes) != 1:
        return None, f"expected one {op[1]} node reachable from the manual trigger, found {len(nodes)}"
    return nodes[0], None


def node_errors(doc, node, fixture, record_input):
    label = node.get("id")
    errors = []
    scope = P.scalar(P.param(node, "entityScope")).lower()
    if scope != "folder":
        errors.append(f"{label}.entityScope is {P.param(node, 'entityScope')!r}, not 'folder'")
    errors += P.picker_errors(doc, node, "folderEntityName", fixture)
    body = P.detail(node).get("bodyParameters")
    field = P.scalar(body.get("_fieldName")) if isinstance(body, dict) else ""
    if field != FIELD:
        errors.append(f"{label}.bodyParameters._fieldName is {field!r}, not {FIELD!r}")
    if not reads_input(P.param(node, "recordId"), record_input):
        errors.append(f"{label}.recordId is {P.param(node, 'recordId')!r}, not the trigger input {record_input}")
    return errors


def upload_file_errors(upload, download_id):
    parts = P.detail(upload).get("multipartParameters")
    if not isinstance(parts, list):
        return [f"{upload.get('id')} has no multipartParameters list"]
    files = [p for p in parts if isinstance(p, dict) and p.get("name") == "file"]
    if not files:
        return [f"{upload.get('id')} has no multipart `file` part"]
    value = P.unwrap(files[0].get("value"))
    if not re.search(rf"\$vars\.{re.escape(download_id)}\b", value):
        return [f"{upload.get('id')} multipart file is {files[0].get('value')!r}, not the output of {download_id}"]
    return []


def check(doc, fixture):
    starts = [n.get("id") for n in doc.get("nodes") or [] if n.get("type") == P.MANUAL_TRIGGER]
    reach = set().union(*(P.reachable(doc, s) for s in starts)) if starts else set()
    if not reach:
        return [f"no {P.MANUAL_TRIGGER} node"]
    found = {}
    errors = []
    for key, op in (("download", DOWNLOAD), ("upload", UPLOAD), ("delete", DELETE)):
        node, err = one_node(doc, op, reach)
        if err:
            errors.append(err)
        found[key] = node
    if errors:
        return errors
    download, upload, delete = found["download"], found["upload"], found["delete"]
    if upload.get("id") not in P.reachable(doc, download.get("id")):
        errors.append(f"{upload.get('id')} does not run after {download.get('id')}")
    if delete.get("id") not in P.reachable(doc, upload.get("id")):
        errors.append(f"{delete.get('id')} does not run after {upload.get('id')}")
    errors += node_errors(doc, download, fixture, "sourceRecordId")
    errors += node_errors(doc, upload, fixture, "targetRecordId")
    errors += node_errors(doc, delete, fixture, "sourceRecordId")
    errors += upload_file_errors(upload, download.get("id"))
    return errors


def main():
    fixture = P.load_fixture("picker_entity_file.json")
    errors = P.verify_fixture(fixture, P.load_entity_name(HERE.parent / "_setup" / ENTITY_FILE))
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
            print(f"OK: {path} — V3 download/upload/delete on {fixture['name']}.{FIELD} through the folder picker")
            return 0
        problems += [f"{path}: {e}" for e in errors]
    print("FAIL: " + "\nFAIL: ".join(problems), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
