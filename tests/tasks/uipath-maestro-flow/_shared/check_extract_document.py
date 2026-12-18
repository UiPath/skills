#!/usr/bin/env python3
"""Grade how an Extract document node sits in its flow, from the ``.flow`` JSON.

Usage (from a task's run_command, cwd = sandbox root):
    python3 $REFERENCE_DIR/_shared/check_extract_document.py (--flow-name <NAME> | --flow <PATH>) [--node-id ID] <CHECK> [--only] [VALUE ...]

``--flow-name NAME`` selects the discovered ``NAME.flow``, as in
``flow_contains.py``. ``--flow PATH`` reads that file and discovers nothing:
use it when the task seeds the project at a known path. The node under test is the
``uipath.ixp.extract-document-builder`` node ``--node-id`` names, or the first
one in the flow. Its taxonomy is its ``inputs.schemaDocument``, the document
``nodes schema get`` prints. ``unchanged`` and ``extends`` compare it with the
same node in the ORIGINAL.

Checks:
    fields JSON          each entry of the JSON array claims a field it fits:
                         '[{"name_matches": "date", "type": "ft-date"}, {"name": "Total"}]'
                         "name", "group", "type", "instructions" and "id"
                         must equal the field's name, its group's key, its
                         type, its instructions and its x-uipath-field-id.
                         "name_matches", "group_matches" and
                         "instructions_matches" are case-insensitive regexes
                         searched in the same name, group key and
                         instructions. "repeats" (true or
                         false) says whether the group is a table ("type":
                         "array"). An entry may give any of these keys.
                         Entries claim in order, each
                         taking the first field no earlier entry took. With
                         --only, every field is claimed.
    has-instructions     the overall prompt, every group and every field have
                         instructions (a non-empty prompt or description)
    prompt TEXT          the overall prompt equals TEXT exactly
    group JSON           each entry of the JSON array names a group by its
                         key and what it must be:
                         '[{"key": "Invoice", "description": "One invoice.", "repeats": false}]'
                         "description" must equal the group's description;
                         "repeats" (true or false) says whether it is a table.
    order JSON           names come in the order the JSON object lists them:
                         '{"groups": ["Invoice", "Invoice > Lines"],
                         "fields": {"Invoice": ["Number", "Date", "Total"]}}'
                         "groups" lists group keys; "fields" lists, for a
                         group key, field names in that group. Each listed
                         name must be there, in that order; names a list
                         leaves out may sit anywhere.
    defs [KEY ...]       the six built-in field types, and each KEY, are in
                         $defs; with --only, $defs holds nothing else. Each
                         built-in keeps the "type" (in any order) and
                         "format" extract-document-taxonomy.md gives it,
                         and has no "enum"
    choice JSON          each entry of the JSON array names a field and the
                         Choice that types it:
                         '[{"name": "Tariff", "enum": ["Home", "Shop", null]}]'
                         "name", and "group" when given, pick one field by
                         its name and its group's key. Its $ref must lead to
                         a $defs entry that is not a built-in field type,
                         whose "enum" equals "enum" exactly: the same values
                         in the same order, the closing null included.
                         "title" and "key", when given, must equal the
                         entry's title and its $defs key.
    unchanged ORIGINAL [OLD=NEW ...]
                         the taxonomy equals the one in the ORIGINAL .flow,
                         with each OLD field renamed to NEW (same id, type and
                         instructions): prompt, config, groups, fields, ids
                         and $defs. The order of "required" lists is ignored.
    extends ORIGINAL     every group, field, id, instruction, config value
                         and $defs entry of the taxonomy in the ORIGINAL
                         .flow is still there, unchanged. New groups, new
                         fields, their "required" entries and new $defs
                         entries (a Choice) may be added, and the overall
                         prompt may change.
    copies ORIGINAL SOURCE_ID
                         the taxonomy equals the one on node SOURCE_ID in the
                         ORIGINAL .flow: prompt, groups, fields, types,
                         instructions and $defs. Ids are not compared, and
                         neither is config, the copy of the node's own model
                         settings.
    file-ref [NAME]      the node's inputs.fileRef reads a declared
                         ``direction: in``, ``type: file`` global
                         (``flow validate`` passes a fileRef to an input that
                         was never declared), with id NAME when given
    output NAME          an End node returns the node's result
                         (``$vars.<node id>.output.result.output``) as the
                         flow output NAME
    edge in|out PORT     an edge enters or leaves the node on PORT
    no-other-ixp         no other uipath.ixp.* node: no published model, no
                         processor, no second Extract document node
    processor            the node's inputs.processorKey is a GUID and, when
                         the flow sits in a solution, the solution holds an
                         idpProcessor resource with that key under
                         resources/ (outside one, pack writes it later)
    model-config JSON    each key of the JSON object has that value in the
                         node's inputs.modelConfig:
                         '{"model_version": "gpt-6-luna"}'

Exit 0 and ``OK: ...`` on stdout when the check holds. Otherwise exit 1 and a
``FAIL: ...`` line on stderr naming what was found instead.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flow_check import find_flow_files, flow_file_is_named  # noqa: E402

EXTRACT_NODE_TYPE = "uipath.ixp.extract-document-builder"
IXP_NODE_PREFIX = "uipath.ixp."
# The six field types the node provides, with the "type" and "format" that
# references/extract-document-taxonomy.md (The document) gives them; None: no format.
BUILT_IN_SHAPES = {
    "ft-exact-text": (("string", "null"), "verbatim"),
    "ft-inferred-text": (("string", "null"), None),
    "ft-date": (("string", "null"), "date"),
    "ft-number": (("string", "null"), "decimal"),
    "ft-monetary-quantity": (("string", "null"), "monetary"),
    "ft-boolean": (("boolean", "null"), None),
}
BUILT_IN_TYPES = tuple(BUILT_IN_SHAPES)
EXACT_KEYS = ("name", "group", "type", "instructions", "id")
PATTERN_KEYS = ("name_matches", "group_matches", "instructions_matches")
FIELD_KEYS = {*EXACT_KEYS, *PATTERN_KEYS, "repeats"}
CHOICE_KEYS = {"name", "group", "enum", "title", "key"}
GROUP_KEYS = {"key", "description", "repeats"}
ORDER_KEYS = {"groups", "fields"}
END_NODE_TYPE = "core.control.end"
DEFS_REF = "#/$defs/"
ID_KEYS = ("x-uipath-field-group-id", "x-uipath-field-id", "x-uipath-parent-field-group-id")
MAX_DIFFERENCES = 10
ONLY_CHECKS = ("fields", "defs")
GUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.IGNORECASE)
PROCESSOR_RESOURCE_KIND = "idpprocessor"


def _read_schema_document(node: dict) -> dict:
    return (node.get("inputs") or {}).get("schemaDocument") or {}


def _read_output_schema(node: dict) -> dict:
    return _read_schema_document(node).get("outputSchema") or {}


def _list_groups(node: dict) -> dict:
    return _read_output_schema(node).get("properties") or {}


def _find_field_holder(group: dict) -> dict:
    """The part of a group that holds its fields: the group, or its ``items`` for a table."""
    return group if "properties" in group else group.get("items") or {}


def _list_fields(node: dict) -> list[tuple[str, str, dict]]:
    """``(group, field, spec)`` for every field, in plain and table groups."""
    return [
        (group, name, field)
        for group, spec in _list_groups(node).items()
        for name, field in (_find_field_holder(spec).get("properties") or {}).items()
    ]


def _get_field_type(field: dict) -> str:
    return field.get("$ref", "").rsplit("/", 1)[-1] or "no type"


def _is_repeating(group: dict) -> bool:
    kind = group.get("type")
    return "array" in (kind if isinstance(kind, list) else [kind])


def _fits(want: dict, group: str, name: str, field: dict, repeats: bool) -> bool:
    instructions = field.get("description") or ""
    exact = {
        "name": name,
        "group": group,
        "type": _get_field_type(field),
        "instructions": instructions,
        "id": field.get("x-uipath-field-id"),
    }
    searched = {"name_matches": name, "group_matches": group, "instructions_matches": instructions}
    if any(k in want and want[k] != exact[k] for k in EXACT_KEYS):
        return False
    if "repeats" in want and want["repeats"] != repeats:
        return False
    return not any(k in want and not re.search(want[k], searched[k], re.IGNORECASE) for k in PATTERN_KEYS)


def _describe(group: str, name: str, field: dict) -> str:
    field_id = field.get("x-uipath-field-id") or "none"
    return f"'{group} > {name}' {_get_field_type(field)} id {field_id} {(field.get('description') or '')!r}"


def parse_fields(values: list[str]) -> list[dict]:
    """Read the ``fields`` value; raise ValueError when it is malformed."""
    if len(values) != 1:
        raise ValueError("fields takes one JSON array; quote it")
    try:
        wanted = json.loads(values[0])
    except ValueError as exc:
        raise ValueError(f"fields takes a JSON array ({exc})") from None
    if not isinstance(wanted, list) or not wanted:
        raise ValueError("fields takes a non-empty JSON array")
    for want in wanted:
        if (
            not isinstance(want, dict)
            or not want
            or set(want) - FIELD_KEYS
            or not all(isinstance(v, bool) if k == "repeats" else isinstance(v, str) for k, v in want.items())
        ):
            raise ValueError(
                f"each entry has string {', '.join(sorted(FIELD_KEYS - {'repeats'}))} keys"
                f" and a true/false repeats key, not {json.dumps(want)}"
            )
        for key in PATTERN_KEYS:
            if key in want:
                try:
                    re.compile(want[key])
                except re.error as exc:
                    raise ValueError(f"{key} {want[key]!r} is not a valid pattern ({exc})") from None
    return wanted


def check_fields(_: dict, node: dict, args: argparse.Namespace) -> str | None:
    fields = _list_fields(node)
    groups = _list_groups(node)
    unclaimed = list(range(len(fields)))
    problems = []
    for want in args.wanted:
        claim = next((i for i in unclaimed if _fits(want, *fields[i], _is_repeating(groups[fields[i][0]]))), None)
        if claim is None:
            problems.append(f"no field left fits {json.dumps(want)}")
        else:
            unclaimed.remove(claim)
    if args.only:
        problems += [f"'{fields[i][0]} > {fields[i][1]}' is a field no entry asks for" for i in unclaimed]
    if not problems:
        return None
    found = "; ".join(_describe(*entry) for entry in fields)
    return "; ".join(problems) + f" (the taxonomy has: {found or 'no fields'})"


def check_has_instructions(_: dict, node: dict, __: argparse.Namespace) -> str | None:
    problems = []
    if not _read_schema_document(node).get("prompt"):
        problems.append("the overall prompt is empty")
    problems += [f"group {g!r} has no description" for g, s in _list_groups(node).items() if not s.get("description")]
    problems += [f"field '{g} > {n}' has no description" for g, n, f in _list_fields(node) if not f.get("description")]
    return "; ".join(problems) or None


def _format_name(value: object) -> str:
    return "none" if value is None else json.dumps(value)


def _find_built_in_changes(key: str, entry: object) -> list[str]:
    """How a built-in $defs entry differs from the node's own: its type (in any order), its format, an enum."""
    if not isinstance(entry, dict):
        return [f"$defs {key} is {json.dumps(entry)}, not an object"]
    want_type, want_format = BUILT_IN_SHAPES[key]
    found_type = entry.get("type")
    problems = []
    if sorted(map(str, found_type if isinstance(found_type, list) else [found_type])) != sorted(want_type):
        problems.append(f"$defs {key} has type {json.dumps(found_type)}, not {json.dumps(list(want_type))}")
    if entry.get("format") != want_format:
        problems.append(
            f"$defs {key} has format {_format_name(entry.get('format'))}, not {_format_name(want_format)}"
        )
    if "enum" in entry:
        problems.append(f"$defs {key} has an enum {json.dumps(entry['enum'])}; a built-in field type has none")
    return problems


def check_defs(_: dict, node: dict, args: argparse.Namespace) -> str | None:
    defs = _read_output_schema(node).get("$defs") or {}
    wanted = [*BUILT_IN_TYPES, *(k for k in args.values if k not in BUILT_IN_TYPES)]
    problems = [f"$defs is missing {t} (has: {', '.join(defs) or 'none'})" for t in wanted if t not in defs]
    problems += [p for t in BUILT_IN_TYPES if t in defs for p in _find_built_in_changes(t, defs[t])]
    if args.only:
        listed = " or a listed key" if args.values else ""
        problems += [f"$defs also has {k}, which is not a built-in field type{listed}" for k in defs if k not in wanted]
    return "; ".join(problems) or None


def parse_choices(values: list[str]) -> list[dict]:
    """Read the ``choice`` value; raise ValueError when it is malformed."""
    if len(values) != 1:
        raise ValueError("choice takes one JSON array; quote it")
    try:
        wanted = json.loads(values[0])
    except ValueError as exc:
        raise ValueError(f"choice takes a JSON array ({exc})") from None
    if not isinstance(wanted, list) or not wanted:
        raise ValueError("choice takes a non-empty JSON array")
    for want in wanted:
        if (
            not isinstance(want, dict)
            or set(want) - CHOICE_KEYS
            or not isinstance(want.get("name"), str)
            or not isinstance(want.get("enum"), list)
            or not want["enum"]
            or not all(v is None or isinstance(v, str) for v in want["enum"])
            or not all(isinstance(want[k], str) for k in ("group", "title", "key") if k in want)
        ):
            raise ValueError(
                'each entry has a string "name", a non-empty "enum" array of strings and null,'
                f' and optional string "group", "title" and "key" keys, not {json.dumps(want)}'
            )
    return wanted


def check_choice(_: dict, node: dict, args: argparse.Namespace) -> str | None:
    defs = _read_output_schema(node).get("$defs") or {}
    fields = _list_fields(node)
    problems = []
    for want in args.wanted_choices:
        found = [(g, n, f) for g, n, f in fields if n == want["name"] and want.get("group", g) == g]
        asked = f"'{want['group']} > {want['name']}'" if "group" in want else repr(want["name"])
        if len(found) != 1:
            where = "no field" if not found else f"{len(found)} fields; give its group"
            problems.append(f"{asked} names {where}")
            continue
        group, name, field = found[0]
        ref = field.get("$ref") or ""
        key = ref[len(DEFS_REF):] if ref.startswith(DEFS_REF) else None
        if key not in defs:
            problems.append(f"'{group} > {name}' has $ref {json.dumps(ref or None)}, which names no $defs entry")
            continue
        if key in BUILT_IN_TYPES:
            problems.append(f"'{group} > {name}' is typed {key}, a built-in field type, not a Choice")
            continue
        entry = defs[key]
        if "key" in want and key != want["key"]:
            problems.append(f"'{group} > {name}' uses $defs key {key}, not {want['key']}")
        if "title" in want and entry.get("title") != want["title"]:
            problems.append(f"$defs {key} has title {json.dumps(entry.get('title'))}, not {json.dumps(want['title'])}")
        if entry.get("enum") != want["enum"]:
            problems.append(
                f"$defs {key} has enum {json.dumps(entry.get('enum'))}, not {json.dumps(want['enum'])}"
            )
    return "; ".join(problems) or None


def check_prompt(_: dict, node: dict, args: argparse.Namespace) -> str | None:
    found = _read_schema_document(node).get("prompt")
    return None if found == args.values[0] else f"the prompt is {json.dumps(found)}, not {json.dumps(args.values[0])}"


def parse_groups(values: list[str]) -> list[dict]:
    """Read the ``group`` value; raise ValueError when it is malformed."""
    if len(values) != 1:
        raise ValueError("group takes one JSON array; quote it")
    try:
        wanted = json.loads(values[0])
    except ValueError as exc:
        raise ValueError(f"group takes a JSON array ({exc})") from None
    if not isinstance(wanted, list) or not wanted:
        raise ValueError("group takes a non-empty JSON array")
    for want in wanted:
        if (
            not isinstance(want, dict)
            or set(want) - GROUP_KEYS
            or not isinstance(want.get("key"), str)
            or len(want) < 2
            or ("description" in want and not isinstance(want["description"], str))
            or ("repeats" in want and not isinstance(want["repeats"], bool))
        ):
            raise ValueError(
                'each entry has a string "key" and a string "description" or a true/false "repeats",'
                f" not {json.dumps(want)}"
            )
    return wanted


def check_group(_: dict, node: dict, args: argparse.Namespace) -> str | None:
    groups = _list_groups(node)
    problems = []
    for want in args.wanted_groups:
        group = groups.get(want["key"])
        if group is None:
            problems.append(f"no group {json.dumps(want['key'])} (groups: {json.dumps(list(groups))})")
            continue
        if "description" in want and group.get("description") != want["description"]:
            problems.append(
                f"group {json.dumps(want['key'])} has description {json.dumps(group.get('description'))},"
                f" not {json.dumps(want['description'])}"
            )
        if "repeats" in want and _is_repeating(group) != want["repeats"]:
            kind = "is" if _is_repeating(group) else "is not"
            problems.append(f"group {json.dumps(want['key'])} {kind} a table")
    return "; ".join(problems) or None


def _is_string_list(value: object) -> bool:
    return isinstance(value, list) and bool(value) and all(isinstance(v, str) for v in value)


def parse_order(values: list[str]) -> dict:
    """Read the ``order`` value; raise ValueError when it is malformed."""
    if len(values) != 1:
        raise ValueError("order takes one JSON object; quote it")
    try:
        wanted = json.loads(values[0])
    except ValueError as exc:
        raise ValueError(f"order takes a JSON object ({exc})") from None
    if (
        not isinstance(wanted, dict)
        or not wanted
        or set(wanted) - ORDER_KEYS
        or ("groups" in wanted and not _is_string_list(wanted["groups"]))
        or (
            "fields" in wanted
            and not (
                isinstance(wanted["fields"], dict)
                and wanted["fields"]
                and all(_is_string_list(v) for v in wanted["fields"].values())
            )
        )
    ):
        raise ValueError(
            'order takes an object with a "groups" array of group keys and/or a "fields" object'
            f" mapping a group key to an array of field names, not {json.dumps(wanted)}"
        )
    return wanted


def _find_order_problem(what: str, wanted: list[str], found: list[str]) -> str | None:
    missing = [name for name in wanted if name not in found]
    if missing:
        return f"{what} do not include {json.dumps(missing)} (found: {json.dumps(found)})"
    listed = [name for name in found if name in wanted]
    if listed != wanted:
        return f"{what} come in the order {json.dumps(listed)}, not {json.dumps(wanted)}"
    return None


def check_order(_: dict, node: dict, args: argparse.Namespace) -> str | None:
    groups = _list_groups(node)
    problems = []
    if "groups" in args.wanted_order:
        problems.append(_find_order_problem("the groups", args.wanted_order["groups"], list(groups)))
    for key, names in (args.wanted_order.get("fields") or {}).items():
        if key not in groups:
            problems.append(f"no group {json.dumps(key)} (groups: {json.dumps(list(groups))})")
            continue
        fields = list((_find_field_holder(groups[key]).get("properties") or {}).keys())
        problems.append(_find_order_problem(f"the fields of {json.dumps(key)}", names, fields))
    return "; ".join(p for p in problems if p) or None


def check_output(flow: dict, node: dict, args: argparse.Namespace) -> str | None:
    name = args.values[0]
    want = f"$vars.{node.get('id')}.output.result.output"
    found = []
    for end in flow.get("nodes") or []:
        if end.get("type") != END_NODE_TYPE:
            continue
        for key, spec in (end.get("outputs") or {}).items():
            source = (spec or {}).get("source") if isinstance(spec, dict) else None
            expression = source.get("expression") if isinstance(source, dict) else None
            if key == name and expression == want:
                return None
            found.append(f"{key} = {expression}")
    return f"no End node returns {want} as {name} (End outputs: {'; '.join(found) or 'none'})"


def _rename_field(node: dict, old: str, new: str) -> bool:
    """Rename field ``old`` to ``new`` in place, in its group's properties and required list."""
    for spec in _list_groups(node).values():
        holder = _find_field_holder(spec)
        props = holder.get("properties") or {}
        if old in props:
            holder["properties"] = {new if k == old else k: v for k, v in props.items()}
            if isinstance(holder.get("required"), list):
                holder["required"] = [new if k == old else k for k in holder["required"]]
            return True
    return False


def _find_differences(want: object, got: object, path: str = "", grow: bool = False) -> list[str]:
    """Each JSON path where ``got`` differs from ``want``; ``required`` lists compare as sets.

    With ``grow``, ``got`` may add keys to a ``properties`` map (new groups and
    fields) or to ``$defs`` (a new Choice), names to a ``required`` list, or a
    ``required`` list where there was none.
    """
    if isinstance(want, dict) and isinstance(got, dict):
        found = []
        for key in sorted(set(want) | set(got)):
            where = f"{path}.{key}" if path else key
            if key not in got:
                found.append(f"{where} was dropped")
            elif key not in want:
                if not (grow and (path.endswith(("properties", "$defs")) or key == "required")):
                    found.append(f"{where} was added: {json.dumps(got[key])[:80]}")
            else:
                found += _find_differences(want[key], got[key], where, grow)
        return found
    if path.endswith(".required") and isinstance(want, list) and isinstance(got, list):
        if grow:
            lost = sorted(set(map(str, want)) - set(map(str, got)))
            return [f"{path} lost {json.dumps(lost)[:80]}"] if lost else []
        want, got = sorted(map(str, want)), sorted(map(str, got))
    if want == got:
        return []
    return [f"{path} was {json.dumps(want)[:80]}, now {json.dumps(got)[:80]}"]


def _find_extract_node(flow: dict, node_id: str | None = None) -> dict | None:
    """The Extract document node ``node_id`` names, or the first one."""
    return next(
        (
            n
            for n in flow.get("nodes") or []
            if n.get("type") == EXTRACT_NODE_TYPE and node_id in (None, n.get("id"))
        ),
        None,
    )


def _read_extract_node(path: str, node_id: str | None = None) -> dict:
    with open(path, encoding="utf-8") as fh:
        flow = json.load(fh)
    node = _find_extract_node(flow, node_id)
    if node is None:
        named = f" {node_id}" if node_id else ""
        raise SystemExit(f"FAIL: no Extract document node{named} in the original {path}")
    return node


def check_unchanged(_: dict, node: dict, args: argparse.Namespace) -> str | None:
    original, *renames = args.values
    expected = _read_extract_node(original, args.node_id)
    for rename in renames:
        old, new = rename.split("=", 1)
        if not _rename_field(expected, old, new):
            raise SystemExit(f"FAIL: the original taxonomy has no field named {old!r}")
    return _report_differences(_find_differences(_read_schema_document(expected), _read_schema_document(node)))


def check_extends(_: dict, node: dict, args: argparse.Namespace) -> str | None:
    expected = _read_schema_document(_read_extract_node(args.values[0], args.node_id))
    got = _read_schema_document(node)
    return _report_differences(_find_differences(
        {k: v for k, v in expected.items() if k != "prompt"},
        {k: v for k, v in got.items() if k != "prompt"},
        grow=True,
    ))


def _strip_ids(value: object) -> object:
    if isinstance(value, dict):
        return {k: _strip_ids(v) for k, v in value.items() if k not in ID_KEYS}
    if isinstance(value, list):
        return [_strip_ids(v) for v in value]
    return value


def check_copies(_: dict, node: dict, args: argparse.Namespace) -> str | None:
    original, source_id = args.values
    expected = _read_schema_document(_read_extract_node(original, source_id))
    got = _read_schema_document(node)
    return _report_differences(_find_differences(
        _strip_ids({k: expected.get(k) for k in ("prompt", "outputSchema")}),
        _strip_ids({k: got.get(k) for k in ("prompt", "outputSchema")}),
    ))


def _report_differences(found: list[str]) -> str | None:
    if not found:
        return None
    more = f"; and {len(found) - MAX_DIFFERENCES} more" if len(found) > MAX_DIFFERENCES else ""
    return "the taxonomy differs from the original: " + "; ".join(found[:MAX_DIFFERENCES]) + more


def _extract_expression(value: object) -> str:
    """The ``$vars`` expression of a ``=js:`` string or a ``jsExpression`` object."""
    if isinstance(value, dict) and value.get("type") == "jsExpression":
        value = value.get("expression")
    return value.strip().removeprefix("=js:").strip() if isinstance(value, str) else ""


def check_file_ref(flow: dict, node: dict, args: argparse.Namespace) -> str | None:
    wanted = args.values[0] if args.values else None
    declared = [
        f"$vars.{v.get('triggerNodeId')}.output.{v.get('id')}"
        for v in (flow.get("variables") or {}).get("globals") or []
        if v.get("direction") == "in" and v.get("type") == "file" and wanted in (None, v.get("id"))
    ]
    file_ref = (node.get("inputs") or {}).get("fileRef")
    if _extract_expression(file_ref) in declared:
        return None
    return (
        f"fileRef is {json.dumps(file_ref)}, which reads no declared file input"
        f"{f' named {wanted}' if wanted else ''} (matching file inputs: {', '.join(declared) or 'none'})"
    )


def check_edge(flow: dict, node: dict, args: argparse.Namespace) -> str | None:
    direction, port = args.values
    end = "target" if direction == "in" else "source"
    edges = flow.get("edges") or []
    if any(e.get(f"{end}NodeId") == node["id"] and e.get(f"{end}Port") == port for e in edges):
        return None
    found = ", ".join(
        f"{e.get('sourceNodeId')}:{e.get('sourcePort')} -> {e.get('targetNodeId')}:{e.get('targetPort')}"
        for e in edges
    )
    side = "into" if direction == "in" else "out of"
    return f"no edge {side} {node['id']}:{port} (edges: {found or 'none'})"


def check_no_other_ixp(flow: dict, node: dict, _: argparse.Namespace) -> str | None:
    others = [
        f"{n.get('id')} ({n.get('type')})"
        for n in flow.get("nodes") or []
        if (n.get("type") or "").startswith(IXP_NODE_PREFIX) and n is not node
    ]
    return f"other uipath.ixp.* nodes: {', '.join(others)}" if others else None


def _find_solution_dir(flow_path: str) -> str | None:
    directory = os.path.dirname(os.path.abspath(flow_path))
    while True:
        if any(name.endswith(".uipx") for name in os.listdir(directory)):
            return directory
        parent = os.path.dirname(directory)
        if parent == directory:
            return None
        directory = parent


def _list_processor_keys(solution_dir: str) -> list[str]:
    """Keys of the idpProcessor resources, matched on ``kind`` as the CLI does: the
    file's path comes from the processor's name and type, and the platform moves
    wrong-cased files, so only the resource header identifies it."""
    keys = []
    for root, _, names in os.walk(os.path.join(solution_dir, "resources")):
        for name in names:
            if not name.endswith(".json"):
                continue
            try:
                with open(os.path.join(root, name), encoding="utf-8") as fh:
                    resource = json.load(fh).get("resource") or {}
            except (OSError, ValueError, AttributeError):
                continue
            if str(resource.get("kind", "")).lower() == PROCESSOR_RESOURCE_KIND:
                keys.append(str(resource.get("key")))
    return keys


def check_processor(_: dict, node: dict, args: argparse.Namespace) -> str | None:
    key = (node.get("inputs") or {}).get("processorKey")
    if not isinstance(key, str) or not GUID.fullmatch(key):
        return f"inputs.processorKey is {json.dumps(key)}, not a GUID"
    solution_dir = _find_solution_dir(args.flow_path)
    if solution_dir is None:
        return None
    keys = _list_processor_keys(solution_dir)
    if key in keys:
        return None
    return (
        f"no idpProcessor resource under {os.path.join(solution_dir, 'resources')} has key {key} "
        f"(idpProcessor keys: {', '.join(keys) or 'none'})"
    )


def parse_model_settings(values: list[str]) -> dict:
    if len(values) != 1:
        raise ValueError("model-config takes: JSON")
    try:
        wanted = json.loads(values[0])
    except ValueError as exc:
        raise ValueError(f"model-config JSON does not parse: {exc}") from exc
    if not isinstance(wanted, dict) or len(wanted) == 0:
        raise ValueError("model-config JSON must be a non-empty object of settings")
    return wanted


def check_model_config(_: dict, node: dict, args: argparse.Namespace) -> str | None:
    found = (node.get("inputs") or {}).get("modelConfig") or {}
    wrong = [
        f"{key} is {json.dumps(found.get(key))}, not {json.dumps(value)}"
        for key, value in args.wanted_settings.items()
        if found.get(key) != value
    ]
    return f"inputs.modelConfig: {'; '.join(wrong)}" if len(wrong) > 0 else None


CHECKS = {
    "fields": check_fields,
    "has-instructions": check_has_instructions,
    "prompt": check_prompt,
    "group": check_group,
    "order": check_order,
    "output": check_output,
    "defs": check_defs,
    "choice": check_choice,
    "unchanged": check_unchanged,
    "extends": check_extends,
    "copies": check_copies,
    "file-ref": check_file_ref,
    "edge": check_edge,
    "no-other-ixp": check_no_other_ixp,
    "processor": check_processor,
    "model-config": check_model_config,
}


def _find_usage_error(args: argparse.Namespace) -> str | None:
    if args.only and args.check not in ONLY_CHECKS:
        return f"--only applies to {' and '.join(ONLY_CHECKS)}, not {args.check}"
    if args.check == "fields":
        try:
            args.wanted = parse_fields(args.values)
        except ValueError as exc:
            return str(exc)
    elif args.check == "choice":
        try:
            args.wanted_choices = parse_choices(args.values)
        except ValueError as exc:
            return str(exc)
    elif args.check == "group":
        try:
            args.wanted_groups = parse_groups(args.values)
        except ValueError as exc:
            return str(exc)
    elif args.check == "order":
        try:
            args.wanted_order = parse_order(args.values)
        except ValueError as exc:
            return str(exc)
    elif args.check == "prompt":
        if len(args.values) != 1:
            return "prompt takes: TEXT; quote it"
    elif args.check == "output":
        if len(args.values) != 1:
            return "output takes: NAME"
    elif args.check == "file-ref":
        if len(args.values) > 1:
            return "file-ref takes: [NAME]"
    elif args.check == "edge":
        if len(args.values) != 2 or args.values[0] not in ("in", "out"):
            return "edge takes: in|out PORT"
    elif args.check == "unchanged":
        if not args.values or not all(re.fullmatch(r"[^=]+=[^=]+", v) for v in args.values[1:]):
            return "unchanged takes: ORIGINAL [OLD=NEW ...]"
    elif args.check == "extends":
        if len(args.values) != 1:
            return "extends takes: ORIGINAL"
    elif args.check == "copies":
        if len(args.values) != 2:
            return "copies takes: ORIGINAL SOURCE_ID"
    elif args.check == "model-config":
        try:
            args.wanted_settings = parse_model_settings(args.values)
        except ValueError as exc:
            return str(exc)
    elif args.check == "defs":
        if len(set(args.values)) != len(args.values):
            return "defs takes: [KEY ...], each key once"
    elif args.values:
        return f"{args.check} takes no values"
    return None


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument("--flow-name", help="flow name, without .flow")
    which.add_argument("--flow", help="path to the .flow file; skips discovery")
    parser.add_argument("--node-id", help="the Extract document node under test; the first one when omitted")
    parser.add_argument("--only", action="store_true", help="fields, defs: and nothing else")
    parser.add_argument("check", choices=sorted(CHECKS))
    parser.add_argument("values", nargs="*")
    args = parser.parse_args(argv)

    usage = _find_usage_error(args)
    if usage:
        print(f"FAIL: {usage}", file=sys.stderr)
        return 2
    try:
        if args.flow:
            if not os.path.isfile(args.flow):
                raise SystemExit(f"FAIL: no .flow file at {args.flow}")
            paths = [args.flow]
        else:
            paths = [p for p in find_flow_files() if flow_file_is_named(p, args.flow_name)]
        if not paths:
            raise SystemExit(f"FAIL: no discovered .flow file is named {args.flow_name}.flow")
        args.flow_path = paths[0]
        with open(args.flow_path, encoding="utf-8") as fh:
            flow = json.load(fh)
        node = _find_extract_node(flow, args.node_id)
        if node is None:
            found = ", ".join(f"{n.get('id')} ({n.get('type', '?')})" for n in flow.get("nodes") or []) or "none"
            named = f" {args.node_id}" if args.node_id else ""
            raise SystemExit(f"FAIL: no Extract document node{named} in {paths[0]} (nodes: {found})")
        problem = CHECKS[args.check](flow, node, args)
    except SystemExit as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if problem:
        print(f"FAIL: {args.check}: {problem}", file=sys.stderr)
        return 1
    print(f"OK: {args.check}{' --only' if args.only else ''} {' '.join(args.values)}".rstrip())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
