#!/usr/bin/env python3
"""Create -> Update -> Query -> Delete on the folder entity
`ensure_folder_entity.py` recorded in `_setup/folder_eval_entity.json`.

    check_folder_records.py <project>

Every activity picks the entity in folder scope (name, folder key and the
picker's resource key). The Create sets title FolderRecord and score 5; the
Update sends only score 9 to the created record; the Query filters score at
least 9, sorted by score descending; the Delete removes the created record.
"""
import re
import sys

from df_workflow import (
    as_number,
    by_operation,
    data_fabric_activities,
    fail,
    find_workflow,
    folder_scope_problems,
    is_expression,
    load,
    ok,
    picker_entity,
    references_output,
)


def main() -> None:
    project = sys.argv[1]
    entity = picker_entity("folder_eval_entity.json")
    wf = load(find_workflow(project))
    acts = data_fabric_activities(wf)
    found = {op: by_operation(acts, op, entity["name"]) for op in ("create", "update", "query", "delete")}
    missing = [op for op, items in found.items() if not items]
    if missing:
        fail(f"no {', '.join(missing)} activity on {entity['name']}")
    create, update, query, delete = (found[op][0] for op in ("create", "update", "query", "delete"))
    problems = [p for a in (create, update, query, delete) for p in folder_scope_problems(a, entity)]
    body = create.body_params
    if body.get("title") != "FolderRecord" or (not is_expression(body.get("score")) and as_number(body.get("score")) != 5):
        problems.append(f"Create body {body!r}, want title 'FolderRecord' and score 5")
    if set(update.body_params) != {"score"}:
        problems.append(f"Update body keys {sorted(update.body_params)}, want only ['score']")
    elif not is_expression(update.body_params["score"]) and as_number(update.body_params["score"]) != 9:
        problems.append(f"Update score={update.body_params['score']!r}, want 9")
    for a in (update, delete):
        if not references_output(wf, a.query.get("recordId"), create.bucket, a.slot, field="Id"):
            problems.append(f"{a.slot} recordId={a.query.get('recordId')!r} does not read the Create's output")
    expr = str(query.query.get("queryExpression") or "")
    if not re.search(r"\bscore\b\s*>=\s*9", expr):
        problems.append(f"Query expression {expr!r} does not filter score >= 9")
    if query.body_params.get("_sortFieldName") != "score" or str(query.query.get("isAscending")).lower() != "false":
        problems.append(
            f"Query sort _sortFieldName={query.body_params.get('_sortFieldName')!r} isAscending={query.query.get('isAscending')!r}, want score descending"
        )
    if problems:
        fail("; ".join(problems))
    ok("folder Create, partial Update, sorted Query and Delete, all on the picked folder entity")


if __name__ == "__main__":
    main()
