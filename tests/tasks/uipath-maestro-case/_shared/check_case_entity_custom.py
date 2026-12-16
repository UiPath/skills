#!/usr/bin/env python3
"""Custom fields and tables on a case entity (MST-20641).

Reads the case entity resource file (``resources/solution_folder/entity/case/<Name>.json``) and,
optionally, the compiled plan the agent left, and checks what each flag asks for:

- ``--field Member.Field=SQLTYPE``: the entity file's member ``Member`` has ``Field``, written the
  way the Case Designer writes a field (every key of its full flag set, ``IsSystemField`` false,
  ``FieldDisplayType`` ``Basic``, not a primary key), with ``SqlType.Name`` ``SQLTYPE``.
- ``--table Member``: the member is a custom table in the Designer's form: no ``EntityType`` or
  ``FolderId`` key, no primary-key field, and a ``CaseCaseId`` link field that is a foreign key to
  ``CaseId`` of ``<Entity>Case``.
- ``--baseline-entity FILE``: add-only. Every member of the starting file is still there, and each
  of its fields is still there with equal content (the file may add fields and members, never drop
  or change one). With ``--same-entity`` the file must equal the starting file (nothing added).
- ``--plan-field Table.Field``: the plan has the table variable ``Table`` (a root variable of
  ``type: "reference"``) whose body schema lists ``Field``.
- ``--baseline-plan FILE``: every stage and task of the starting plan is still there (by name),
  every table variable keeps its id and reference expression, and every write row a task had is
  still on it with equal content, except that its body (the table's field schema) may list fields
  the starting row did not.
- ``--write-table`` / ``--write-action`` / ``--write-field Name=value`` [``--write-stage``]: some
  task (in that stage, when given) has exactly one write row of that action on that table, whose
  ``source`` JSON holds each field with that value (a string also matches the expression that is only
  that literal). On the primary table (``entityType`` ``Case``) the row is ``entitytype`` ``case``;
  on a custom table it is ``entitytype`` ``casemember`` with ``referencekey`` ``CaseCaseId`` and a
  target projected to the member, and a create sets ``CaseCaseId`` to ``=metadata.ExternalId``. The
  target is a ``=datafabric[bindings.`` read. With ``--baseline-plan`` a write row the starting plan
  already had is not counted.

- ``--field-attr Member.Field.Key[.Key]=value``: a key of that field (``SqlType.DecimalPrecision``
  included) has that JSON value.
- ``--source-field Table.Field``, ``--source-table Key``, ``--source-table-field Key.Field``: the
  case's ``.case.ts`` source declares, inside its ``.caseEntity(`` call, the field under
  ``fields.<Table>``, the custom table under ``tables``, or the field in ``tables.<Key>``: the entity
  file must come from a declaration compile merged, never from a hand edit. The source is
  ``--source``, else the one ``*.case.ts`` with a ``.caseEntity(`` call in the plan's project folder
  or its parent (the solution folder); one named after the project wins.

With a plan, no string of it may still read ``vars.<table>`` for a table variable id: such a read has
no value at run time. Exit status is 1 with a ``FAIL:`` line; 0 prints ``PASS:``.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from _shared.check_case_entity import (  # noqa: E402
    all_tasks,
    dump,
    fail,
    label_of,
    load,
    parse_flag_value,
    same_value,
    stages,
    strings,
    table_variables,
    tasks_of,
    write_rows,
)

# The keys the Case Designer writes for a field it creates (and the SDK's `fieldDefinition`).
DESIGNER_FIELD_KEYS = frozenset({
    "Name", "DisplayName", "SqlType", "IsRequired", "IsUnique", "IsPrimaryKey", "IsForeignKey",
    "IsExternalField", "IsHiddenField", "FieldCategoryId", "ReferenceType", "Transformation",
    "IsEncrypted", "Description", "IsSystemField", "FieldDisplayType", "DefaultValue", "IsAttachment",
    "IsRbacEnabled", "IsModelReserved", "ReferenceChoiceSet", "ReferenceEntity", "ReferenceField",
    "ReferenceName",
})
CASE_LINK_FIELD = "CaseCaseId"
DATAFABRIC_PREFIX = "=datafabric[bindings."


def load_entity(path: str, what: str) -> dict:
    """The entity definition (``spec.resourceJson`` parsed) of a case entity resource file."""
    try:
        with open(path, encoding="utf-8") as fh:
            resource = json.load(fh)
        definition = json.loads(resource["resource"]["spec"]["resourceJson"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        fail(f"cannot read the {what} {path!r} as a case entity resource: {exc}")
    if not isinstance(definition, dict) or not isinstance(definition.get("Members"), list):
        fail(f"the {what} {path!r} has no Members list in spec.resourceJson")
    for member in definition["Members"]:
        if not isinstance(member, dict) or not isinstance(member.get("Fields"), list):
            fail(f"the {what} {path!r} has a member that is not an object with a Fields list")
    return definition


def members(definition: dict) -> dict[str, dict]:
    return {str(m.get("Name")): m for m in definition["Members"]}


def fields_of(member: dict) -> dict[str, dict]:
    return {str(f.get("Name")): f for f in member["Fields"] if isinstance(f, dict)}


def member_or_fail(definition: dict, name: str) -> dict:
    found = members(definition)
    if name not in found:
        fail(f"the entity file has no table {name!r}; it has {sorted(found)}")
    return found[name]


def check_field(definition: dict, spec: str) -> str:
    match = re.fullmatch(r"([A-Za-z0-9]+)\.([A-Za-z0-9]+)=([A-Z_]+)", spec)
    if not match:
        fail(f"--field {spec!r} is not Member.Field=SQLTYPE")
    member_name, field_name, sql = match.groups()
    field = fields_of(member_or_fail(definition, member_name)).get(field_name)
    if field is None:
        fail(f"table {member_name!r} of the entity file has no field {field_name!r}; it has "
             f"{sorted(fields_of(member_or_fail(definition, member_name)))}")
    missing = sorted(DESIGNER_FIELD_KEYS - set(field))
    if missing:
        fail(f"field {member_name}.{field_name} is not in the Designer's form: it lacks {missing}")
    if field.get("IsSystemField") is not False or field.get("IsPrimaryKey") is not False \
            or field.get("FieldDisplayType") != "Basic":
        fail(f"field {member_name}.{field_name} is not a plain custom field (IsSystemField, IsPrimaryKey, FieldDisplayType)")
    found = (field.get("SqlType") or {}).get("Name") if isinstance(field.get("SqlType"), dict) else None
    if found != sql:
        fail(f"field {member_name}.{field_name} has SqlType {found!r}, expected {sql!r}")
    return f"{member_name}.{field_name} is a {sql} field in the Designer's form"


def check_table(definition: dict, name: str) -> str:
    member = member_or_fail(definition, name)
    extra = sorted({"EntityType", "FolderId"} & set(member))
    if extra:
        fail(f"table {name!r} carries {extra}; a custom table the Designer makes has neither")
    keys = [f.get("Name") for f in member["Fields"] if isinstance(f, dict) and f.get("IsPrimaryKey") is True]
    if keys:
        fail(f"table {name!r} declares its own primary key {keys}; Data Fabric adds the key of a custom table")
    link = fields_of(member).get(CASE_LINK_FIELD)
    case_table = f"{definition.get('Name')}Case"
    if not isinstance(link, dict) or link.get("IsForeignKey") is not True \
            or (link.get("ReferenceEntity") or {}).get("Name") != case_table \
            or ((link.get("ReferenceField") or {}).get("Definition") or {}).get("Name") != "CaseId":
        fail(f"table {name!r} has no {CASE_LINK_FIELD} field linking it to {case_table}.CaseId as the Designer writes it")
    return f"table {name} is a custom table in the Designer's form, linked to {case_table}"


def check_entity_kept(definition: dict, baseline: dict, same: bool) -> str:
    if same:
        if dump(definition) != dump(baseline):
            now, before = members(definition), members(baseline)
            added = [f"{m}.{f}" for m in now for f in fields_of(now[m]) if m not in before or f not in fields_of(before[m])]
            fail(f"the entity file changed; it must stay as it was (added: {added or 'none; an existing entry was edited'})")
        return "the entity file is unchanged"
    now = members(definition)
    for name, member in members(baseline).items():
        if name not in now:
            fail(f"table {name!r} of the starting entity file is gone; compile must keep every table")
        have = fields_of(now[name])
        for field_name, field in fields_of(member).items():
            if field_name not in have:
                fail(f"field {name}.{field_name} of the starting entity file is gone")
            if dump(have[field_name]) != dump(field):
                fail(f"field {name}.{field_name} of the starting entity file was changed")
        rest = {k: v for k, v in member.items() if k != "Fields"}
        if dump(rest) != dump({k: v for k, v in now[name].items() if k != "Fields"}):
            fail(f"table {name!r} of the starting entity file was changed (a key other than Fields)")
    return "every table and field of the starting entity file is kept as it was"


def body_fields(table: dict) -> set[str]:
    body = table.get("body") if isinstance(table.get("body"), dict) else {}
    schema = body.get("items") if body.get("type") == "array" and isinstance(body.get("items"), dict) else body
    props = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
    return set(props)


def check_plan_field(plan: dict, spec: str) -> str:
    table_id, _, field = spec.partition(".")
    tables = table_variables(plan)
    if table_id not in tables:
        fail(f"the plan has no table variable {table_id!r}; it has {sorted(tables)}")
    if field and field not in body_fields(tables[table_id]):
        fail(f"table variable {table_id!r} does not list {field!r} in its body; it lists {sorted(body_fields(tables[table_id]))}")
    return f"the plan's {table_id} lists {field}" if field else f"the plan has table {table_id}"


def row_key(row: dict) -> str:
    """A write row without its body: the body lists the table's fields, so a declared field grows it."""
    return dump({k: v for k, v in row.items() if k != "body"})


def body_kept(row: dict, before: dict) -> bool:
    """Every field the starting row's body declared is still declared, with the same schema."""
    def props(r: dict) -> dict:
        body = r.get("body") if isinstance(r.get("body"), dict) else {}
        return body.get("properties") if isinstance(body.get("properties"), dict) else {}
    now = props(row)
    return all(name in now and dump(now[name]) == dump(spec) for name, spec in props(before).items())


def check_plan_kept(plan: dict, baseline: dict) -> str:
    now_stages = {label_of(s): {t.get("displayName") for t in tasks_of(s)} for s in stages(plan)}
    for stage in stages(baseline):
        label = label_of(stage)
        if label not in now_stages:
            fail(f"stage {label!r} of the starting plan is gone or renamed")
        for task in tasks_of(stage):
            if task.get("displayName") not in now_stages[label]:
                fail(f"task {task.get('displayName')!r} of stage {label!r} is gone or renamed")
    now_tables = table_variables(plan)
    for table_id, table in table_variables(baseline).items():
        if table_id not in now_tables:
            fail(f"table variable {table_id!r} of the starting plan is gone")
        if (now_tables[table_id].get("reference") or {}).get("expression") != (table.get("reference") or {}).get("expression"):
            fail(f"table variable {table_id!r} reads another expression than in the starting plan")
    current = {t.get("id"): t for t in all_tasks(plan)}
    for task in all_tasks(baseline):
        for row in write_rows(task):
            now = current.get(task.get("id"))
            same = [r for r in write_rows(now or {}) if row_key(r) == row_key(row)]
            if not same or not body_kept(same[0], row):
                fail(f"write row {row.get('name')!r} on task {task.get('displayName')!r} of the starting plan is missing or changed")
    return "the starting plan's stages, tasks, tables and write rows are kept"


def check_write(plan: dict, args: argparse.Namespace, baseline: dict | None = None) -> str:
    tables = table_variables(plan)
    if args.write_table not in tables:
        fail(f"the plan has no table variable {args.write_table!r} to write; it has {sorted(tables)}")
    table = tables[args.write_table]
    reference = table.get("reference") or {}
    custom = str(reference.get("entityType")) == "case"
    member = reference.get("memberName") or args.write_table
    want = {}
    for item in args.write_field:
        name, sep, value = item.partition("=")
        if not sep:
            fail(f"--write-field {item!r} is not Name=value")
        want[name] = parse_flag_value(value)
    scope = [s for s in stages(plan) if not args.write_stage or label_of(s) == args.write_stage]
    if args.write_stage and not scope:
        fail(f"the plan has no stage {args.write_stage!r}")
    # Rows the starting plan already had are not the write asked for.
    kept = {row_key(r) for t in all_tasks(baseline) for r in write_rows(t)} if baseline else set()
    hits = []
    for stage in scope:
        for task in tasks_of(stage):
            for row in write_rows(task):
                target = str(row.get("target", ""))
                # A member write projects the member; a primary-table write ends at the query.
                on_table = target.endswith(f".{member}") if custom else target.endswith('"]')
                if row_key(row) in kept:
                    continue
                if row.get("action") == args.write_action and on_table and target.startswith(DATAFABRIC_PREFIX):
                    hits.append((task, row))
    where = f" in stage {args.write_stage!r}" if args.write_stage else ""
    if len(hits) != 1:
        fail(f"expected exactly one new {args.write_action} row on {args.write_table}{where}, found "
             f"{[(t.get('displayName'), r.get('name')) for t, r in hits]}")
    task, row = hits[0]
    if custom:
        if row.get("entitytype") != "casemember" or row.get("referencekey") != CASE_LINK_FIELD:
            fail(f"the write on {args.write_table} has entitytype {row.get('entitytype')!r} and referencekey "
                 f"{row.get('referencekey')!r}; a custom-table write is casemember / {CASE_LINK_FIELD}")
    elif row.get("entitytype") != "case":
        fail(f"the write on {args.write_table} has entitytype {row.get('entitytype')!r}, expected 'case'")
    try:
        source = json.loads(row.get("source", ""))
    except (TypeError, ValueError):
        fail(f"the write's source is not JSON: {str(row.get('source'))[:80]}")
    if not isinstance(source, dict):
        fail("the write's source is not a JSON object")
    if custom and args.write_action == "create" and source.get(CASE_LINK_FIELD) != "=metadata.ExternalId":
        fail(f"the create does not link the row to the case ({CASE_LINK_FIELD}: =metadata.ExternalId)")
    for name, value in want.items():
        if name not in source or not same_value(source[name], value):
            fail(f"the write sets {name}={json.dumps(source.get(name))}, expected {json.dumps(value)}")
    return f"task {task.get('displayName')!r} {args.write_action}s {args.write_table} with {want}"


def check_no_raw_reads(plan: dict) -> None:
    ids = list(table_variables(plan))
    for text in strings(plan):
        for table_id in ids:
            if re.search(rf"\bvars\.{re.escape(table_id)}\b", text):
                fail(f"the plan still reads vars.{table_id} ({text[:80]!r}), which has no value at run time")


def check_field_attr(definition: dict, spec: str) -> str:
    path, sep, raw = spec.partition("=")
    parts = path.split(".")
    if not sep or len(parts) < 3:
        fail(f"--field-attr {spec!r} is not Member.Field.Key=value")
    field = fields_of(member_or_fail(definition, parts[0])).get(parts[1])
    if field is None:
        fail(f"table {parts[0]!r} of the entity file has no field {parts[1]!r}")
    value: object = field
    for key in parts[2:]:
        value = value.get(key) if isinstance(value, dict) else None
    want = parse_flag_value(raw)
    if dump(value) != dump(want):
        fail(f"field {parts[0]}.{parts[1]} has {'.'.join(parts[2:])} = {json.dumps(value)}, expected {json.dumps(want)}")
    return f"{parts[0]}.{parts[1]} has {'.'.join(parts[2:])} = {json.dumps(want)}"


# --- the .case.ts source ------------------------------------------------------------------------

OPEN, CLOSE = "([{", ")]}"


def skip_literal(text: str, i: int) -> int:
    """The index after the string or comment starting at ``i``, or ``i`` when none starts there."""
    if text.startswith("//", i):
        end = text.find("\n", i)
        return len(text) if end < 0 else end
    if text.startswith("/*", i):
        end = text.find("*/", i + 2)
        return len(text) if end < 0 else end + 2
    if text[i] in "'\"`":
        quote, j = text[i], i + 1
        while j < len(text) and text[j] != quote:
            j += 2 if text[j] == "\\" else 1
        return j + 1
    return i


def balanced(text: str, start: int) -> str:
    """The bracketed text starting at ``text[start]`` (an opening bracket), brackets included."""
    depth, i = 0, start
    while i < len(text):
        j = skip_literal(text, i)
        if j != i:
            i = j
            continue
        if text[i] in OPEN:
            depth += 1
        elif text[i] in CLOSE:
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
        i += 1
    fail("the .caseEntity( call in the source is not closed")


def object_entries(obj: str) -> dict[str, str]:
    """The top-level ``key: value`` texts of an object literal ``{ ... }``."""
    entries: dict[str, str] = {}
    i = 1
    key_re = re.compile(r"\s*(?:([A-Za-z_$][\w$]*)|'([^']*)'|\"([^\"]*)\")\s*:")
    while i < len(obj) - 1:
        j = skip_literal(obj, i) if obj[i] in "/" else i
        if j != i:
            i = j
            continue
        match = key_re.match(obj, i)
        if not match:
            i += 1
            continue
        key = next(g for g in match.groups() if g is not None)
        k = match.end()
        while k < len(obj) and obj[k].isspace():
            k += 1
        if obj[k] in OPEN:
            value = balanced(obj, k)
            k += len(value)
        else:
            end = k
            while end < len(obj) - 1 and obj[end] not in ",}":
                end = skip_literal(obj, end) if obj[end] in "'\"`/" else end + 1
            value = obj[k:end].strip()
            k = end
        entries[key] = value
        while k < len(obj) and obj[k] not in ",}":
            k += 1
        i = k + 1
    return entries


def declared_names(array: str) -> set[str]:
    return {m.group(2) for m in re.finditer(r"\bname\s*:\s*(['\"`])([A-Za-z0-9_]+)\1", array)}


def find_source(args: argparse.Namespace) -> str:
    if args.source:
        return args.source
    if not args.plan:
        fail("--source-* needs --source or --plan to find the .case.ts source")
    project = os.path.dirname(os.path.abspath(args.plan))
    folders = [os.path.dirname(project), project]
    candidates = []
    for folder in folders:
        for name in sorted(os.listdir(folder)):
            path = os.path.join(folder, name)
            if name.endswith(".case.ts") and os.path.isfile(path):
                with open(path, encoding="utf-8") as fh:
                    if ".caseEntity(" in fh.read():
                        candidates.append(path)
    named = [c for c in candidates if os.path.basename(c) == f"{os.path.basename(project)}.case.ts"]
    if named:
        return named[0]
    if len(candidates) == 1:
        return candidates[0]
    fail(f"expected one .case.ts with a .caseEntity( call beside or in {os.path.basename(project)}/, found {candidates}")


def entity_declaration(source: str) -> dict[str, str]:
    try:
        with open(source, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        fail(f"cannot read the source {source!r}: {exc}")
    at = text.find(".caseEntity(")
    if at < 0:
        fail(f"the source {source!r} has no .caseEntity( call")
    call = balanced(text, at + len(".caseEntity"))
    brace = call.find("{")
    if brace < 0:
        return {}
    return object_entries(balanced(call, brace))


def check_source(args: argparse.Namespace) -> list[str]:
    source = find_source(args)
    declaration = entity_declaration(source)
    fields = object_entries(declaration["fields"]) if declaration.get("fields", "").startswith("{") else {}
    tables = object_entries(declaration["tables"]) if declaration.get("tables", "").startswith("{") else {}
    where = os.path.basename(source)
    passed = []
    for spec in args.source_field:
        table, _, field = spec.partition(".")
        if field not in declared_names(fields.get(table, "")):
            fail(f"{where} does not declare {field!r} under fields.{table} of its .caseEntity( call; "
                 f"the entity file must come from a declaration, never a hand edit")
        passed.append(f"{where} declares fields.{table} {field}")
    for key in args.source_table:
        if key not in tables:
            fail(f"{where} does not declare table {key!r} under tables of its .caseEntity( call (it has {sorted(tables)})")
        passed.append(f"{where} declares table {key}")
    for spec in args.source_table_field:
        key, _, field = spec.partition(".")
        if field not in declared_names(tables.get(key, "")):
            fail(f"{where} does not declare {field!r} in tables.{key} of its .caseEntity( call")
        passed.append(f"{where} declares tables.{key} {field}")
    return passed


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--entity-file", required=True)
    ap.add_argument("--baseline-entity")
    ap.add_argument("--same-entity", action="store_true", help="with --baseline-entity: nothing may be added")
    ap.add_argument("--field", action="append", default=[], metavar="Member.Field=SQLTYPE")
    ap.add_argument("--table", action="append", default=[], metavar="Member")
    ap.add_argument("--plan")
    ap.add_argument("--baseline-plan")
    ap.add_argument("--plan-field", action="append", default=[], metavar="Table.Field")
    ap.add_argument("--write-table")
    ap.add_argument("--write-action", choices=["create", "update"])
    ap.add_argument("--write-field", action="append", default=[], metavar="Name=value")
    ap.add_argument("--write-stage")
    ap.add_argument("--field-attr", action="append", default=[], metavar="Member.Field.Key=value")
    ap.add_argument("--source", help="the .case.ts source; default: found from --plan")
    ap.add_argument("--source-field", action="append", default=[], metavar="Table.Field")
    ap.add_argument("--source-table", action="append", default=[], metavar="Key")
    ap.add_argument("--source-table-field", action="append", default=[], metavar="Key.Field")
    args = ap.parse_args(argv)
    if args.same_entity and not args.baseline_entity:
        ap.error("--same-entity needs --baseline-entity")
    if bool(args.write_table) != bool(args.write_action):
        ap.error("--write-table and --write-action go together")
    if (args.write_field or args.write_stage) and not args.write_table:
        ap.error("--write-field and --write-stage need --write-table and --write-action")
    if (args.plan_field or args.baseline_plan or args.write_table) and not args.plan:
        ap.error("--plan-field, --baseline-plan and the write flags need --plan")

    definition = load_entity(args.entity_file, "entity file")
    passed = []
    if args.baseline_entity:
        passed.append(check_entity_kept(definition, load_entity(args.baseline_entity, "starting entity file"), args.same_entity))
    passed += [check_field(definition, spec) for spec in args.field]
    passed += [check_table(definition, name) for name in args.table]
    passed += [check_field_attr(definition, spec) for spec in args.field_attr]
    if args.source_field or args.source_table or args.source_table_field:
        passed += check_source(args)
    if args.plan:
        plan = load(args.plan, "plan")
        check_no_raw_reads(plan)
        baseline = load(args.baseline_plan, "starting plan") if args.baseline_plan else None
        if baseline:
            passed.append(check_plan_kept(plan, baseline))
        passed += [check_plan_field(plan, spec) for spec in args.plan_field]
        if args.write_table:
            passed.append(check_write(plan, args, baseline))
    if not passed:
        ap.error("name what to check")
    print("PASS: " + "; ".join(passed))


if __name__ == "__main__":
    try:
        main()
    except (AttributeError, IndexError, KeyError, TypeError) as exc:
        sys.exit(f"FAIL: a file is not shaped as expected ({type(exc).__name__}: {exc})")
