#!/usr/bin/env python3
"""Verify the reference fields of a solution-authored (local) Data Fabric entity.

Usage:
  verify_local_reference_fields.py <EntityName> \
      choice:<field>:<SetName>[:<value>,<value>…] \
      relation:<field>:<TargetEntity>[:<TargetField>] ...

Finds the single .uipx solution under the cwd, then checks:
  - resources/solution_folder/entity/native/<EntityName>.json exists and is
    local (the unassigned-folder sentinel)
  - a `choice:` field carries ReferenceChoiceSet.Name == <SetName>, and the set
    itself is authored at resources/solution_folder/choiceSet/<SetName>.json
    with the listed values, in order, when values are given
  - a `relation:` field carries ReferenceEntity.Name == <TargetEntity>,
    ReferenceField.Name == <TargetField> (default Id), and IsForeignKey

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


def check_choice(root: str, field: dict, spec: list[str]) -> None:
    name, set_name = spec[0], spec[1]
    target = (field.get("ReferenceChoiceSet") or {}).get("Name")
    if not isinstance(target, str) or target.lower() != set_name.lower():
        fail(f"field {name!r} names choice set {target!r}, expected {set_name!r}")
    if field.get("ReferenceEntity") is not None:
        fail(f"field {name!r} carries a ReferenceEntity as well as a choice set")

    resource = read_resource(
        os.path.join(root, "resources", "solution_folder", "choiceSet", f"{set_name}.json"),
        "choice set",
    )
    document = json.loads(resource["spec"]["resourceJson"])
    if document.get("FolderId") != UNASSIGNED_FOLDER_ID:
        fail(f"choice set {set_name!r} has FolderId {document.get('FolderId')!r}, not the local sentinel")
    if len(spec) > 2 and spec[2]:
        want = [v.lower() for v in spec[2].split(",")]
        got = [str(v.get("Name", "")).lower() for v in document.get("Data", [])]
        if got != want:
            fail(f"choice set {set_name!r} holds values {got}, expected {want}")


def check_relation(field: dict, spec: list[str]) -> None:
    name, entity = spec[0], spec[1]
    want_field = spec[2] if len(spec) > 2 and spec[2] else "Id"
    target = (field.get("ReferenceEntity") or {}).get("Name")
    if not isinstance(target, str) or target.lower() != entity.lower():
        fail(f"field {name!r} names entity {target!r}, expected {entity!r}")
    got_field = (field.get("ReferenceField") or {}).get("Name")
    if not isinstance(got_field, str) or got_field.lower() != want_field.lower():
        fail(f"field {name!r} points at field {got_field!r}, expected {want_field!r}")
    if field.get("IsForeignKey") is not True:
        fail(f"field {name!r} is a relationship but IsForeignKey is {field.get('IsForeignKey')!r}")


def main() -> None:
    if len(sys.argv) < 3:
        fail("usage: verify_local_reference_fields.py <EntityName> choice:<field>:<Set>[:v,v] relation:<field>:<Entity>[:<Field>] ...")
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
