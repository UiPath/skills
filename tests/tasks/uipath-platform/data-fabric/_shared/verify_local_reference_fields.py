#!/usr/bin/env python3
"""Verify the reference fields of a solution-authored (local) Data Fabric entity.

Usage:
  verify_local_reference_fields.py <EntityName> \
      choice:<field>[:<value>,<value>…] \
      relation:<field>:<TargetEntity>[:<TargetField>] ...

Finds the single .uipx solution under the cwd, then checks:
  - resources/solution_folder/entity/native/<EntityName>.json exists and is
    local (the unassigned-folder sentinel)
  - a `choice:` field names some choice set, and that set is authored into the
    same solution with the listed values, in order, when values are given. The
    set's name is read off the field, never asserted: nothing tells the agent
    what to call it.
  - a `relation:` field carries ReferenceEntity.Name == <TargetEntity>,
    ReferenceField.Definition.Name == <TargetField> (any field the CLI bound when
    none is given: the skill lets the agent pick the target's display field), and
    IsForeignKey

Names are compared case-insensitively, as the CLI resolves them.
Exits 0 on success, 1 with a reason on the first failed check.
"""

import glob
import json
import os
import sys

UNASSIGNED_FOLDER_ID = "99999999-9999-9999-9999-999999999999"


def fail(msg: str) -> None:
    print(f"FAIL: {msg}")
    sys.exit(1)


def solution_root() -> str:
    found = [p for p in glob.glob("**/*.uipx", recursive=True) if "node_modules" not in p]
    if len(found) != 1:
        fail(f"expected exactly one .uipx under {os.getcwd()}, found {found}")
    return os.path.dirname(found[0]) or "."


def read_resource(path: str, what: str) -> dict:
    if not os.path.isfile(path):
        fail(f"no {what} resource at {path}")
    return json.load(open(path))["resource"]


def choice_set_resource(root: str, set_name: str) -> dict:
    """The solution's choice set of that name, found by the name it carries.

    The filename need not match it, so the directory is read rather than a path
    built — the same way the CLI keys a choice set on `resource.name`.
    """
    directory = os.path.join(root, "resources", "solution_folder", "choiceSet")
    found = sorted(glob.glob(os.path.join(directory, "*.json")))
    for path in found:
        try:
            resource = json.load(open(path)).get("resource") or {}
        except (ValueError, OSError):
            continue
        if str(resource.get("name", "")).lower() == set_name.lower():
            return resource
    fail(
        f"no choice set named {set_name!r} under {directory} "
        f"(holds: {[os.path.basename(p) for p in found]})"
    )


def check_choice(root: str, field: dict, spec: list[str]) -> None:
    name = spec[0]
    set_name = (field.get("ReferenceChoiceSet") or {}).get("Name")
    if not isinstance(set_name, str) or not set_name:
        fail(f"field {name!r} names no choice set: ReferenceChoiceSet.Name is {set_name!r}")
    if field.get("ReferenceEntity") is not None:
        fail(f"field {name!r} carries a ReferenceEntity as well as a choice set")

    resource = choice_set_resource(root, set_name)
    document = json.loads(resource["spec"]["resourceJson"])
    if document.get("FolderId") != UNASSIGNED_FOLDER_ID:
        fail(f"choice set {set_name!r} has FolderId {document.get('FolderId')!r}, not the local sentinel")
    if len(spec) > 1 and spec[1]:
        want = [v.lower() for v in spec[1].split(",")]
        got = [str(v.get("Name", "")).lower() for v in document.get("Data", [])]
        if got != want:
            fail(f"choice set {set_name!r} holds values {got}, expected {want}")


def check_relation(field: dict, spec: list[str]) -> None:
    name, entity = spec[0], spec[1]
    want_field = spec[2] if len(spec) > 2 and spec[2] else None
    target = (field.get("ReferenceEntity") or {}).get("Name")
    if not isinstance(target, str) or target.lower() != entity.lower():
        fail(f"field {name!r} names entity {target!r}, expected {entity!r}")
    # The CLI writes, validates and binds the target field as ReferenceField.Definition.Name.
    got_field = ((field.get("ReferenceField") or {}).get("Definition") or {}).get("Name")
    if not isinstance(got_field, str) or not got_field.strip() or (want_field and got_field.lower() != want_field.lower()):
        fail(f"field {name!r} points at field {got_field!r}, expected {want_field or 'a field of ' + entity!r}")
    if field.get("IsForeignKey") is not True:
        fail(f"field {name!r} is a relationship but IsForeignKey is {field.get('IsForeignKey')!r}")


def main() -> None:
    if len(sys.argv) < 3:
        fail("usage: verify_local_reference_fields.py <EntityName> choice:<field>[:v,v] relation:<field>:<Entity>[:<Field>] ...")
    name, specs = sys.argv[1], sys.argv[2:]
    root = solution_root()

    resource = read_resource(
        os.path.join(root, "resources", "solution_folder", "entity", "native", f"{name}.json"),
        "local entity",
    )
    entity = json.loads(resource["spec"]["resourceJson"])
    if entity.get("FolderId") != UNASSIGNED_FOLDER_ID:
        fail(f"entity {name!r} has FolderId {entity.get('FolderId')!r}, not the local sentinel")

    fields = {f["Name"].lower(): f for f in entity.get("Fields", []) if not f.get("IsSystemField")}
    for spec in specs:
        kind, _, rest = spec.partition(":")
        parts = rest.split(":")
        field = fields.get(parts[0].lower())
        if field is None:
            fail(f"entity {name!r} has no field {parts[0]!r} (has: {sorted(fields)})")
        if kind == "choice":
            check_choice(root, field, parts)
        elif kind == "relation":
            check_relation(field, parts)
        else:
            fail(f"unknown spec kind {kind!r} in {spec!r}")

    print(f"OK: {name} carries {len(specs)} reference field(s) bound by name")


if __name__ == "__main__":
    main()
