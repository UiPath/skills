"""Shared helpers for the Data Fabric folder-entity picker Flow checkers.

A picker field compiles to `=bindings.<id>` in the node's connector `detail`;
`<field>_folderKey` reads a second binding. The flow's root `bindings` holds
the pair (`resource: "entity"`, `resourceKey` = the entity key,
`propertyAttribute` `name` / `folderKey`, `default` = the entity name / folder
UUID).

The expected entity and folder come from `_setup/picker_entity*.json`, which
sits in the agent's writable sandbox, so `verify_fixture` re-resolves them
from the tenant at grading time before a checker trusts them.
"""
import glob
import json
import os
import re
import subprocess

TRIGGER_PREFIX = "uipath.connector.trigger.uipath-uipath-dataservice."
ACTIVITY_PREFIX = "uipath.connector.uipath-uipath-dataservice."
DETAIL_SECTIONS = ("queryParameters", "bodyParameters", "pathParameters", "parameters")
FIXTURE_FOLDER = "Shared"
MANUAL_TRIGGER = "core.trigger.manual"


def load_fixture(name="picker_entity.json"):
    with open(os.path.join("_setup", name)) as f:
        return json.load(f)


def load_flows():
    for path in sorted(glob.glob("**/*.flow", recursive=True)):
        with open(path) as f:
            yield path, json.load(f)


def uip_json(*args):
    r = subprocess.run(["uip", *args, "--output", "json"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if r.returncode != 0:
        return None, (r.stderr or r.stdout)[:300].strip()
    try:
        return json.loads(r.stdout), ""
    except ValueError:
        return None, f"non-JSON output: {r.stdout[:200]!r}"


def load_entity_name(definition_path):
    with open(definition_path) as f:
        definition = json.load(f)
    return definition.get("displayName") or definition.get("name")


def verify_fixture(fixture, entity_name):
    """Reasons the sandbox fixture is not what the tenant says `entity_name` in the Shared folder is."""
    folder, err = uip_json("or", "folders", "get", FIXTURE_FOLDER)
    if folder is None:
        return [f"cannot resolve folder {FIXTURE_FOLDER!r} to verify the fixture: {err}"]
    folder_key = ((folder.get("Data") or {}).get("Key") or "").lower()
    listed, err = uip_json("df", "entities", "list", "--include-folders")
    if listed is None:
        return [f"cannot list entities to verify the fixture: {err}"]
    found = [
        e for e in listed.get("Data") or []
        if (e.get("Name") or "").lower() == entity_name.lower() and (e.get("FolderId") or "").lower() == folder_key
    ]
    if len(found) != 1:
        return [f"expected exactly one entity {entity_name!r} in folder {FIXTURE_FOLDER!r}, the tenant has {len(found)}"]
    errors = []
    if fixture.get("name") != entity_name:
        errors.append(f"fixture name {fixture.get('name')!r} is not {entity_name!r}")
    if str(fixture.get("key", "")).lower() != str(found[0].get("Id") or "").lower():
        errors.append(f"fixture key {fixture.get('key')!r} is not the tenant's key for {entity_name!r}")
    if str(fixture.get("folderKey", "")).lower() != folder_key:
        errors.append(f"fixture folderKey {fixture.get('folderKey')!r} is not the {FIXTURE_FOLDER!r} folder's key")
    return errors


def flow_validates(path):
    """None when `uip maestro flow validate` succeeds on `path`, else the reason it did not."""
    data, err = uip_json("maestro", "flow", "validate", path)
    if data is None:
        return f"`uip maestro flow validate` failed: {err}"
    if data.get("Result") != "Success":
        return f"`uip maestro flow validate` reported {data.get('Result')!r}: {str(data.get('Message', ''))[:200]}"
    return None


def find_nodes(doc, type_prefix, stem, object_name):
    """Nodes of the connector type `<prefix><stem>...` whose V3 identity is `object_name`.

    The operation key is `<stem>-preview-` on alpha and `<stem>` on GA, but on
    alpha the bare key is the V2 operation, so `detail.objectName` decides.
    """
    return [
        n for n in doc.get("nodes") or []
        if str(n.get("type", "")).startswith(type_prefix + stem) and detail(n).get("objectName") == object_name
    ]


def reachable(doc, start_id):
    """Ids of `start_id` and every node its edges lead to."""
    out = {}
    for e in doc.get("edges") or []:
        out.setdefault(e.get("sourceNodeId"), []).append(e.get("targetNodeId"))
    seen, todo = {start_id}, [start_id]
    while todo:
        for nxt in out.get(todo.pop(), []):
            if nxt not in seen:
                seen.add(nxt)
                todo.append(nxt)
    return seen


def _enclosed(text, open_ch, close_ch):
    """True when the first `open_ch` closes at the last character."""
    if not (text.startswith(open_ch) and text.endswith(close_ch)):
        return False
    depth = 0
    for i, ch in enumerate(text):
        depth += (ch == open_ch) - (ch == close_ch)
        if depth == 0:
            return i == len(text) - 1
    return False


def unwrap(value):
    """A stored expression without its `=js:` prefix, outer parentheses and backticks."""
    text = str(value if value is not None else "").strip()
    if text.startswith("=js:"):
        text = text[len("=js:"):].strip()
    while True:
        if _enclosed(text, "(", ")"):
            text = text[1:-1].strip()
        elif len(text) > 1 and text[0] == text[-1] == "`" and "`" not in text[1:-1]:
            text = text[1:-1].strip()
        else:
            return text


def scalar(value):
    """`unwrap`, then one pair of surrounding quotes removed."""
    text = unwrap(value)
    if len(text) > 1 and text[0] == text[-1] and text[0] in "'\"":
        text = text[1:-1]
    return text.strip()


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
        or name_binding.get("default") != fixture["name"]
    ):
        errors.append(f"{label} binds {name_binding!r}, not the resource=entity name binding for {fixture['name']} ({fixture['key']})")
    folder_binding = binding_of(doc, param(node, field + "_folderKey"))
    if (
        folder_binding is None
        or str(folder_binding.get("resource", "")).lower() != "entity"
        or str(folder_binding.get("propertyAttribute", "")).lower() != "folderkey"
        or str(folder_binding.get("resourceKey", "")).lower() != key
        or str(folder_binding.get("default", "")).lower() != str(fixture["folderKey"]).lower()
    ):
        errors.append(
            f"{label}_folderKey is not a `=bindings.<id>` read of the resource=entity folderKey binding "
            f"for {fixture['name']} with default {fixture['folderKey']}"
        )
    return errors
