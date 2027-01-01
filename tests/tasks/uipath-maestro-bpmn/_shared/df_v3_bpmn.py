"""Shared helpers for the BPMN Data Fabric V3 connector checkers (file
activities, two-entity join, wait for an event).

A V3 Data Fabric task is a node whose `uipath:activity`/`uipath:event` context
names connector `uipath-uipath-dataservice` and an objectName ending `_V3`; the
operation key (plain on GA, `-preview-` on alpha) is never graded.
"""

from __future__ import annotations

import json
import os
import re
import xml.etree.ElementTree as ET

from _shared.bpmn_check import (
    NS,
    BodyShapeError,
    body_object,
    context_value,
    declared_variable_elements,
    elements,
    query_parameters,
)

CONNECTOR_KEY = "uipath-uipath-dataservice"
FLOW_NODE_TAGS = (
    "startEvent", "endEvent", "task", "sendTask", "receiveTask", "serviceTask", "scriptTask",
    "userTask", "intermediateCatchEvent", "intermediateThrowEvent", "exclusiveGateway",
    "parallelGateway", "inclusiveGateway", "eventBasedGateway", "subProcess", "callActivity",
)


def load_fixture(name: str = "picker_entity.json") -> dict:
    with open(os.path.join("_setup", name)) as f:
        return json.load(f)


def flow_nodes(root: ET.Element) -> list[ET.Element]:
    return [n for tag in FLOW_NODE_TAGS for n in elements(root, tag)]


def df_nodes(root: ET.Element, object_name: str, operation: str | None = None) -> list[ET.Element]:
    """Every flow node on the Data Fabric connector with ``object_name`` (and ``operation`` when given)."""
    return [
        n for n in flow_nodes(root)
        if context_value(n, "connectorKey") == CONNECTOR_KEY
        and context_value(n, "objectName") == object_name
        and (operation is None or context_value(n, "operation") == operation)
    ]


def successors(root: ET.Element) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for flow in elements(root, "sequenceFlow"):
        out.setdefault(flow.attrib.get("sourceRef", ""), []).append(flow.attrib.get("targetRef", ""))
    return out


def reachable(root: ET.Element, start_id: str) -> set[str]:
    nxt = successors(root)
    seen, todo = {start_id}, [start_id]
    while todo:
        for target in nxt.get(todo.pop(), []):
            if target not in seen:
                seen.add(target)
                todo.append(target)
    return seen


def output_vars(node: ET.Element) -> set[str]:
    """The process variables a node writes its outputs to (``uipath:output var=``)."""
    return {o.attrib["var"] for o in node.iter(f"{{{NS['uipath']}}}output") if o.attrib.get("var")}


def var_ids_named(root: ET.Element, name: str) -> set[str]:
    """The ids a process variable called ``name`` is read by: ``name`` itself plus the id
    of every declared variable whose id or ``name`` attribute is ``name`` (an input's id
    and display name may differ, e.g. id ``sourceId`` named ``sourceRecordId``)."""
    ids = {name}
    for var in declared_variable_elements(root):
        if name in (var.attrib.get("id"), var.attrib.get("name")) and var.attrib.get("id"):
            ids.add(var.attrib["id"])
    # A copy of the input counts as the input: any element that writes a variable
    # (`var=`) from a value naming the input, e.g. a start-event output
    # `name="sourceRecordId" var="sourceRecordIdIn"` or a mapping `=vars.sourceRecordId`.
    changed = True
    while changed:
        changed = False
        for el in root.iter():
            target = el.attrib.get("var")
            if not target or target in ids:
                continue
            sources = [el.attrib.get(k, "") for k in ("name", "source", "value")] + [el.text or ""]
            if any(s.strip() in ids or reads_var(s, ids) for s in sources):
                ids.add(target)
                changed = True
    return ids


def declared_variables(root: ET.Element) -> list[str]:
    """``id (name)`` of every declared variable, for failure messages."""
    return [f"{v.attrib.get('id')} ({v.attrib.get('name')})" for v in declared_variable_elements(root)]


def reads_var(value: str, names: set[str]) -> bool:
    """Whether an expression value reads one of the process variables ``names``."""
    return any(re.search(rf"\bvars\.{re.escape(n)}\b", value or "") for n in names)


def body(node: ET.Element) -> dict:
    try:
        return body_object(node)
    except BodyShapeError:
        return {}


def scalar(value: object) -> str:
    text = str(value if value is not None else "").strip()
    if text.startswith("=js:"):
        text = text[len("=js:"):].strip()
    if len(text) > 1 and text[0] == text[-1] and text[0] in "'\"`":
        text = text[1:-1]
    return text.strip()


def param(node: ET.Element, field: str) -> str:
    """``field`` from the node's query parameters, else its body, else its body's ``parameters``."""
    query = query_parameters(node)
    if field in query:
        return str(query[field])
    data = body(node)
    if field in data:
        return str(data[field])
    nested = data.get("parameters")
    if isinstance(nested, dict) and field in nested:
        return str(nested[field])
    return ""


def picker_error(node_label: str, value: str, bindings: dict[str, dict[str, str]], fixture: dict) -> str | None:
    """Why ``value`` is not a `=bindings.<id>` read of ``fixture``'s `resource="entity"` name binding, or None."""
    picked = bindings.get(value[len("=bindings."):], {}) if value.startswith("=bindings.") else {}
    if (
        picked.get("resource") != "entity"
        or picked.get("propertyAttribute") != "name"
        or picked.get("resourceKey", "").lower() != str(fixture["key"]).lower()
    ):
        return (f"{node_label} folderEntityName is {value!r}, not a read of {fixture['name']}'s "
                f'resource="entity" picker binding')
    return None
