#!/usr/bin/env python3
"""Custom fields and tables on a case entity (MST-20641).

Reads the case entity resource file (``resources/solution_folder/entity/case/<Name>.json``) and,
optionally, the compiled plan the agent left, and checks what each flag asks for:

- ``--field Member.Field=SQLTYPE``: the entity file's member ``Member`` has ``Field``, written the
  way the Case Designer writes a field (every key of its full flag set, ``IsSystemField`` false,
  ``FieldDisplayType`` ``Basic``, not a primary key), with ``SqlType.Name`` ``SQLTYPE``.
- ``--table Member``: the member is a custom table as compile writes it: no ``EntityType`` or
  ``FolderId`` key, no primary-key field, and a ``CaseCaseId`` link field that is a foreign key to
  ``CaseId`` of ``<Entity>Case``. A table the Designer made may carry ``EntityType``, ``FolderId``
  and another link field, so never name one here; ``--baseline-entity`` keeps it.
- ``--baseline-entity FILE``: add-only. Every member of the starting file is still there, and each
  of its fields is still there with equal content (the file may add fields and members, never drop
  or change one). With ``--same-entity`` the file must equal the starting file (nothing added).
  With ``--no-extra`` it may add only the fields and tables ``--field`` and ``--table`` name.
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
  file must come from a declaration compile merged, never from a hand edit. The sources are
  ``--source``, else every ``*.case.ts`` under ``--source-root`` (default: the working directory;
  ``node_modules``, ``.git``, ``dist`` and ``.venv`` skipped) with a ``.caseEntity(`` call, outside
  strings and comments, naming the entity file's entity; one of them declaring the item is enough.
  Identifier values are looked up once among the file's top-level declarations. A declaration this
  reader cannot read (an unresolved spread or computed member) fails as "could not read the
  declaration", never as a hand edit.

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
        fail(f"table {name!r} carries {extra}; a custom table compile writes has neither")
    keys = [f.get("Name") for f in member["Fields"] if isinstance(f, dict) and f.get("IsPrimaryKey") is True]
    if keys:
        fail(f"table {name!r} declares its own primary key {keys}; Data Fabric adds the key of a custom table")
    link = fields_of(member).get(CASE_LINK_FIELD)
    case_table = f"{definition.get('Name')}Case"
    if not isinstance(link, dict) or link.get("IsForeignKey") is not True \
            or (link.get("ReferenceEntity") or {}).get("Name") != case_table \
            or ((link.get("ReferenceField") or {}).get("Definition") or {}).get("Name") != "CaseId":
        fail(f"table {name!r} has no {CASE_LINK_FIELD} field linking it to {case_table}.CaseId as compile writes it")
    return f"table {name} is a custom table as compile writes it, linked to {case_table}"


def check_no_extra(definition: dict, baseline: dict, fields: list[str], tables: list[str]) -> str:
    """Every field and table the file gained over the baseline is one a --field or --table names."""
    named = {spec.split("=", 1)[0] for spec in fields}
    now, before = members(definition), members(baseline)
    extra = [f"table {m}" for m in now if m not in before and m not in tables]
    for m, member in now.items():
        kept = fields_of(before[m]) if m in before else {}
        extra += [f"{m}.{f}" for f in fields_of(member)
                  if f not in kept and f"{m}.{f}" not in named and not (m not in before and m in tables)]
    if extra:
        fail(f"the entity file gained {extra}, which the request did not ask for")
    return "the entity file gained only what was asked"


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
#
# A small reader for the `.caseEntity(` call of a TypeScript source, not a parser: brackets are
# balanced with strings and comments skipped, object literals are read one level at a time, and an
# identifier value (`fields: caseFields`, shorthand `{ fields }`, `[...base]`) is looked up once
# among the file's top-level `const` / `let` / `var` declarations. What it cannot read (a spread or
# computed member it cannot resolve) is reported as unreadable, never as a hand edit.

OPEN, CLOSE = "([{", ")]}"
SKIP_DIRS = frozenset({"node_modules", ".git", "dist", ".venv", "venv", "__pycache__"})
IDENT = re.compile(r"[A-Za-z_$][\w$]*")


class Unreadable(Exception):
    """A part of the declaration this reader cannot resolve."""


def skip_literal(text: str, i: int) -> int:
    """The index after the string or comment starting at ``i``, or ``i`` when none starts there."""
    if text.startswith("//", i):
        end = text.find("\n", i)
        return len(text) if end < 0 else end
    if text.startswith("/*", i):
        end = text.find("*/", i + 2)
        return len(text) if end < 0 else end + 2
    if i < len(text) and text[i] in "'\"`":
        quote, j = text[i], i + 1
        while j < len(text) and text[j] != quote:
            j += 2 if text[j] == "\\" else 1
        return j + 1
    return i


def mask(text: str) -> str:
    """``text`` with comments blanked and string contents blanked (quotes kept), same length."""
    out, i = list(text), 0
    while i < len(text):
        j = skip_literal(text, i)
        if j == i:
            i += 1
            continue
        keep_quotes = text[i] in "'\"`"
        for k in range(i, min(j, len(text))):
            if text[k] != "\n" and not (keep_quotes and k in (i, j - 1)):
                out[k] = " "
        i = j
    return "".join(out)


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
    raise Unreadable("an unclosed bracket")


def top_level_items(bracketed: str) -> list[str]:
    """The comma-separated items of ``{...}`` or ``[...]`` at its top level, comments removed."""
    inner, items, depth, start, i = bracketed[1:-1], [], 0, 0, 0
    while i < len(inner):
        j = skip_literal(inner, i)
        if j != i:
            i = j
            continue
        if inner[i] in OPEN:
            depth += 1
        elif inner[i] in CLOSE:
            depth -= 1
        elif inner[i] == "," and depth == 0:
            items.append(inner[start:i])
            start = i + 1
        i += 1
    items.append(inner[start:])
    return [text for text in (strip_comments(item).strip() for item in items) if text]


def strip_comments(text: str) -> str:
    """``text`` without its ``//`` and ``/* */`` comments; strings are kept as written."""
    out, i = [], 0
    while i < len(text):
        j = skip_literal(text, i)
        if j == i:
            out.append(text[i])
            i += 1
            continue
        if text[i] in "'\"`":
            out.append(text[i:j])
        else:
            out.append(" ")
        i = j
    return "".join(out)


TYPE_SUFFIX = re.compile(r"\s+(?:as|satisfies)\s+[^,;]*$")


class Source:
    def __init__(self, path: str, text: str) -> None:
        self.path, self.text, self.masked = path, text, mask(text)
        self.consts: dict[str, str] = {}
        decl = re.compile(r"^[ \t]*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*(?::[^=\n]*)?=\s*", re.M)
        for m in decl.finditer(self.masked):
            k = m.end()
            if k < len(text) and text[k] in OPEN:
                self.consts.setdefault(m.group(1), balanced(text, k))
            else:
                end = min([p for p in (self.masked.find(";", k), self.masked.find("\n", k)) if p >= 0] or [len(text)])
                self.consts.setdefault(m.group(1), text[k:end].strip())

    def calls(self) -> list[str]:
        """The argument text, parentheses included, of every `.caseEntity(` call outside strings and comments."""
        out = []
        for m in re.finditer(r"\.caseEntity\s*\(", self.masked):
            out.append(balanced(self.text, m.end() - 1))
        return out

    def resolve(self, value: str, lookups: int = 1) -> str:
        """``value`` as a bracketed literal: an identifier is looked up once among the top-level declarations."""
        value = TYPE_SUFFIX.sub("", value.strip()).strip()
        while value.startswith("(") and value.endswith(")") and balanced(value, 0) == value:
            value = value[1:-1].strip()
        if value[:1] in "[{":
            return balanced(value, 0)
        if IDENT.fullmatch(value) and lookups > 0 and value in self.consts:
            return self.resolve(self.consts[value], lookups - 1)
        raise Unreadable(f"the value {value[:40]!r}")

    def entries(self, obj: str) -> dict[str, str]:
        """The members of an object literal; a spread or computed member is unreadable."""
        found: dict[str, str] = {}
        for item in top_level_items(obj):
            if item.startswith("..."):
                raise Unreadable(f"the spread {item[:40]!r}")
            if IDENT.fullmatch(item):
                found[item] = item  # shorthand `{ fields }`
                continue
            m = re.match(r"(?:([A-Za-z_$][\w$]*)|'([^']*)'|\"([^\"]*)\"|`([^`$]*)`)\s*:", item)
            if not m:
                raise Unreadable(f"the member {item[:40]!r}")
            found[next(g for g in m.groups() if g is not None)] = item[m.end():].strip()
        return found

    def names(self, array: str) -> set[str]:
        """The field names an array literal of field specs declares."""
        out: set[str] = set()
        for item in top_level_items(array):
            if item.startswith("..."):
                out |= self.names(self.resolve(item[3:]))
                continue
            spec = self.entries(self.resolve(item))
            raw = spec.get("name", "")
            m = re.fullmatch(r"(['\"`])([A-Za-z0-9_]+)\1", raw.strip())
            if not m:
                value = self.consts.get(raw.strip(), "") if IDENT.fullmatch(raw.strip()) else ""
                m = re.fullmatch(r"(['\"`])([A-Za-z0-9_]+)\1", value.strip())
            if not m:
                raise Unreadable(f"the field name {raw[:40]!r}")
            out.add(m.group(2))
        return out

    def entity_name(self, call: str) -> str | None:
        first = top_level_items(call)[0] if top_level_items(call) else ""
        m = re.fullmatch(r"(['\"`])([A-Za-z0-9_]+)\1", first)
        if not m and IDENT.fullmatch(first):
            m = re.fullmatch(r"(['\"`])([A-Za-z0-9_]+)\1", self.consts.get(first, ""))
        return m.group(2) if m else None

    def declares(self, call: str, kind: str, key: str, field: str | None) -> bool:
        """Whether the call declares the item; Unreadable when the part that would hold it cannot be read."""
        args = top_level_items(call)
        if len(args) < 2:
            return False
        options = self.entries(self.resolve(args[1]))
        group = "fields" if kind == "field" else "tables"
        if group not in options:
            return False
        members = self.entries(self.resolve(options[group]))
        if key not in members:
            return False
        return field is None or field in self.names(self.resolve(members[key]))


def find_sources(root: str, entity: str) -> list[tuple[Source, str]]:
    """Every `.caseEntity(` call naming ``entity`` (or a name this reader cannot read) in a .case.ts under ``root``."""
    found = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            if not name.endswith(".case.ts"):
                continue
            path = os.path.join(folder, name)
            try:
                with open(path, encoding="utf-8") as fh:
                    source = Source(path, fh.read())
                calls = source.calls()
            except (OSError, UnicodeDecodeError, Unreadable):
                continue
            for call in calls:
                if source.entity_name(call) in (entity, None):
                    found.append((source, call))
    return found


def check_source(args: argparse.Namespace, entity: str) -> list[str]:
    if args.source:
        with open(args.source, encoding="utf-8") as fh:
            source = Source(args.source, fh.read())
        sources = [(source, call) for call in source.calls()]
    else:
        sources = find_sources(args.source_root or os.getcwd(), entity)
    if not sources:
        fail(f"no .case.ts under {args.source or args.source_root or os.getcwd()!r} has a .caseEntity({entity!r}) call; "
             f"the entity file must come from a declaration compile merged, never from a hand edit")
    wanted = ([("field", *s.split(".", 1)) for s in args.source_field]
              + [("table", key, None) for key in args.source_table]
              + [("table", *s.split(".", 1)) for s in args.source_table_field])
    passed = []
    for kind, key, field in wanted:
        what = (f"fields.{key} {field}" if kind == "field" else f"tables.{key}" + (f" {field}" if field else ""))
        unreadable = []
        hit = None
        for source, call in sources:
            try:
                if source.declares(call, kind, key, field):
                    hit = source
                    break
            except Unreadable as exc:
                unreadable.append(f"{os.path.relpath(source.path)} ({exc})")
        if hit:
            passed.append(f"{os.path.basename(hit.path)} declares {what}")
        elif unreadable:
            fail(f"could not read the declaration of {what}: {'; '.join(unreadable)}")
        else:
            fail(f"no .caseEntity({entity!r}) call declares {what} "
                 f"(read {[os.path.relpath(s.path) for s, _ in sources]}); the entity file must come from a "
                 f"declaration compile merged, never from a hand edit")
    return passed


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--entity-file", required=True)
    ap.add_argument("--baseline-entity")
    ap.add_argument("--same-entity", action="store_true", help="with --baseline-entity: nothing may be added")
    ap.add_argument("--no-extra", action="store_true",
                    help="with --baseline-entity: only the fields and tables --field and --table name may be added")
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
    ap.add_argument("--source", help="the .case.ts source; default: searched for under --source-root")
    ap.add_argument("--source-root", help="where to search for the .case.ts source; default: the working directory")
    ap.add_argument("--source-field", action="append", default=[], metavar="Table.Field")
    ap.add_argument("--source-table", action="append", default=[], metavar="Key")
    ap.add_argument("--source-table-field", action="append", default=[], metavar="Key.Field")
    args = ap.parse_args(argv)
    if args.same_entity and not args.baseline_entity:
        ap.error("--same-entity needs --baseline-entity")
    if args.no_extra and not args.baseline_entity:
        ap.error("--no-extra needs --baseline-entity")
    if bool(args.write_table) != bool(args.write_action):
        ap.error("--write-table and --write-action go together")
    if (args.write_field or args.write_stage) and not args.write_table:
        ap.error("--write-field and --write-stage need --write-table and --write-action")
    if (args.plan_field or args.baseline_plan or args.write_table) and not args.plan:
        ap.error("--plan-field, --baseline-plan and the write flags need --plan")

    definition = load_entity(args.entity_file, "entity file")
    passed = []
    if args.baseline_entity:
        baseline_entity = load_entity(args.baseline_entity, "starting entity file")
        passed.append(check_entity_kept(definition, baseline_entity, args.same_entity))
        if args.no_extra:
            passed.append(check_no_extra(definition, baseline_entity, args.field, args.table))
    passed += [check_field(definition, spec) for spec in args.field]
    passed += [check_table(definition, name) for name in args.table]
    passed += [check_field_attr(definition, spec) for spec in args.field_attr]
    if args.source_field or args.source_table or args.source_table_field:
        passed += check_source(args, str(definition.get("Name")))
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
