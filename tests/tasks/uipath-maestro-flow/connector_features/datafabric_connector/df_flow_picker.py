"""Shared helpers for the Data Fabric folder-entity picker Flow checkers.

A picker field compiles to `=bindings.<id>` in the node's connector `detail`;
`<field>_folderKey` reads a second binding. The flow's root `bindings` holds
the pair (`resource: "entity"`, `resourceKey` = the entity key,
`propertyAttribute` `name` / `folderKey`).
"""
import glob
import json
import os

TRIGGER_PREFIX = "uipath.connector.trigger.uipath-uipath-dataservice."
ACTIVITY_PREFIX = "uipath.connector.uipath-uipath-dataservice."
DETAIL_SECTIONS = ("queryParameters", "bodyParameters", "pathParameters", "parameters")


def load_fixture(name="picker_entity.json"):
    with open(os.path.join("_setup", name)) as f:
        return json.load(f)


def load_flows():
    for path in sorted(glob.glob("**/*.flow", recursive=True)):
        with open(path) as f:
            yield path, json.load(f)


def detail(node):
    d = (node.get("inputs") or {}).get("detail")
    return d if isinstance(d, dict) else {}


def param(node, field):
    """Value of `field` in the node's detail sections, or in the detail itself."""
    d = detail(node)
    for section in DETAIL_SECTIONS:
        sub = d.get(section)
        if isinstance(sub, dict) and field in sub:
            return sub[field]
        if isinstance(sub, dict) and isinstance(sub.get("parameters"), dict) and field in sub["parameters"]:
            return sub["parameters"][field]
    return d.get(field)


def binding_of(doc, value):
    """The root binding a `=bindings.<id>` string reads, or None."""
    if not isinstance(value, str) or not value.startswith("=bindings."):
        return None
    ref = value[len("=bindings."):]
    for b in doc.get("bindings") or []:
        if isinstance(b, dict) and ref in (b.get("id"), b.get("name")):
            return b
    return None


def picker_errors(doc, node, field, fixture):
    """Reasons `node.<field>` is not a bound picker on `fixture`'s entity."""
    label = f"{node.get('id')}.{field}"
    value = param(node, field)
    if isinstance(value, dict):
        value = None
    name_binding = binding_of(doc, value)
    if name_binding is None:
        return [f"{label} is {value!r}, not a `=bindings.<id>` read of the {fixture['name']} picker"]
    errors = []
    key = str(fixture["key"]).lower()
    if (
        str(name_binding.get("resource", "")).lower() != "entity"
        or str(name_binding.get("propertyAttribute", "")).lower() != "name"
        or str(name_binding.get("resourceKey", "")).lower() != key
    ):
        errors.append(f"{label} binds {name_binding!r}, not the resource=entity name binding for {fixture['name']} ({fixture['key']})")
    folder_binding = binding_of(doc, param(node, field + "_folderKey"))
    if (
        folder_binding is None
        or str(folder_binding.get("propertyAttribute", "")).lower() != "folderkey"
        or str(folder_binding.get("resourceKey", "")).lower() != key
    ):
        errors.append(f"{label}_folderKey is not a `=bindings.<id>` read of the {fixture['name']} folderKey binding")
    return errors
