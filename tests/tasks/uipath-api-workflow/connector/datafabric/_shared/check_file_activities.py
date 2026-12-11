#!/usr/bin/env python3
"""Download -> Create -> Upload -> Delete File on FlowCodeEvalEntity's `file1`
field. Every file operation names `_fieldName` file1; Download reads a
literal UUID record; Upload and Delete File read `recordId` from the Create's
output; Upload's file comes from the Download's output.

    check_file_activities.py <project> [--folder <_setup file>]

With `--folder`, the entity is the folder entity `ensure_folder_entity.py`
recorded in `_setup/<file>`, and every activity must pick it in folder scope."""
import re
import sys

from df_workflow import (
    as_number,
    folder_scope_problems,
    picker_entity,
    by_operation,
    data_fabric_activities,
    fail,
    find_workflow,
    is_expression,
    load,
    ok,
    references_output,
    response_text,
    slots_inside_try,
)

UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")

ENTITY = "FlowCodeEvalEntity"


def main() -> None:
    project = sys.argv[1] if len(sys.argv) > 1 else None
    folder = picker_entity(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[2] == "--folder" else None
    entity = folder["name"] if folder else ENTITY
    wf = load(find_workflow(project))
    acts = data_fabric_activities(wf)
    ops = {op: by_operation(acts, op, entity) for op in ("download_file", "create", "upload_file", "delete_file")}
    missing = [op for op, items in ops.items() if not items]
    if missing:
        fail(f"no {', '.join(missing)} activity on {entity}")
    download, create, upload, delete = (ops[k][0] for k in ("download_file", "create", "upload_file", "delete_file"))
    if not (download.order < create.order < upload.order < delete.order):
        fail("activities are not in the order Download, Create, Upload, Delete File")
    for a in (download, upload, delete):
        if a.body_params.get("_fieldName") != "file1":
            fail(f"{a.slot} _fieldName={a.body_params.get('_fieldName')!r}, want 'file1'")
    source = download.query.get("recordId")
    if not (isinstance(source, str) and UUID.match(source)):
        fail(f"Download recordId={source!r}, want a literal UUID")
    for a in (upload, delete):
        if not references_output(wf, a.query.get("recordId"), create.bucket, a.slot, field="Id"):
            fail(f"{a.slot} recordId={a.query.get('recordId')!r} does not read {create.bucket}'s output")
    parts = upload.with_.get("multipartParameters")
    candidates = [p.get("value") for p in parts if isinstance(p, dict)] if isinstance(parts, list) else []
    candidates.append(upload.body_params.get("file"))
    if not any(references_output(wf, v, download.bucket, upload.slot) for v in candidates):
        fail(f"Upload's file does not come from {download.bucket}'s output (file values seen: {candidates})")
    if folder:
        problems = [p for a in (download, create, upload, delete) for p in folder_scope_problems(a, folder)]
        if problems:
            fail("; ".join(problems))
    ok("file moved from the downloaded record to the created one, then deleted")


if __name__ == "__main__":
    main()
