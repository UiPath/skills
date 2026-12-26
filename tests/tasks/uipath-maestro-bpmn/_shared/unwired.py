"""Tell a step that only has its shape from one that is wired.

A new process is modelled first and wired second. After modelling, each step is
one of these, and none of them can run yet:

- a bare ``bpmn:task`` box (a skeleton built by hand);
- a typed task with no payload, tagged ``unboundType`` when it stands for an action;
- an action whose resource is blank or ``UNBOUND``;
- a script task with no script.

A draft may also hold what the drawing itself says (``wiring(..., draft=True)``):
a person's quick form with the values it shows, a script, and a plain box that sets a value.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from _shared.bpmn_check import NS, resolved_values, root_bindings

STEP_TAGS = ("task", "serviceTask", "sendTask", "receiveTask", "scriptTask", "userTask",
             "businessRuleTask", "manualTask", "callActivity")
UNBOUND = "unbound"
# Inputs that name what an action calls. A folder alone names nothing.
RESOURCE_INPUTS = {"name", "queueName", "url"}
# Actions that do nothing until they name the process, agent, rule or queue they use.
CALLS = re.compile(r"Orchestrator\.(Start|Execute|BusinessRules|CreateQueueItem|CreateAndWait|BulkAdd|GetTransactionItem|GetQueueItems)")
# What a quick form shows the person; it names no app or resource.
FORM_INPUTS = {"__hitlFormSchema", "__hitlInputBindings", "HitlTaskArguments"}


def _q(tag: str) -> str:
    prefix, local = tag.split(":")
    return f"{{{NS[prefix]}}}{local}"


def steps(root: ET.Element) -> list[ET.Element]:
    """Every activity except a sub-process, which only groups steps."""
    tags = {_q(f"bpmn:{t}") for t in STEP_TAGS}
    return [el for el in root.iter() if el.tag in tags]


def called(inp: ET.Element, bindings: dict[str, dict[str, str]]) -> set[str]:
    """What an input that names a resource names, in lower case; empty for any other input."""
    if inp.get("name") not in RESOURCE_INPUTS:
        return set()
    value = (inp.get("value") or inp.text or "").strip()
    return resolved_values(value, bindings) - ({value.lower()} if value.startswith("=bindings.") else {""})


def names_resource(inp: ET.Element) -> bool:
    return inp.get("name") in RESOURCE_INPUTS | {"releaseKey"} and bool((inp.get("value") or inp.text or "").strip())


def bound_input(activity: ET.Element, bindings: dict[str, dict[str, str]], draft: bool = False) -> str | None:
    """The input that ties an action to a resource or to process data, or None."""
    types = [t.get("value") for t in activity.findall("uipath:type", NS)]
    form = FORM_INPUTS if draft and types == ["Actions.HITL"] else set()
    # What an open step is to be given is known before what it calls: that alone connects nothing.
    if any(called(inp, bindings) == {UNBOUND} for inp in activity.iter(_q("uipath:input"))):
        return None
    if any(CALLS.match(t or "") for t in types) and not any(names_resource(inp) for inp in activity.iter(_q("uipath:input"))):
        return None
    for inp in activity.iter(_q("uipath:input")):
        name = inp.get("name") or ""
        value = (inp.get("value") or inp.text or "").strip()
        if name in form:
            continue
        if "vars." in value:
            return name
        if name == "folderPath" or not (name in RESOURCE_INPUTS or value.startswith("=bindings.")):
            continue
        if value.startswith("=bindings."):
            values = resolved_values(value, bindings) - {value.lower()}
        else:
            values = {value.lower()} - {""}
        if values - {UNBOUND}:
            return name
    return None


def wiring(root: ET.Element, step: ET.Element, draft: bool = False) -> str | None:
    """What makes ``step`` more than its shape, or None when it is unwired.

    With ``draft``, a quick form, a script and a value set in a plain box are part of the shape:
    each says what the request says, and nothing on the tenant is used.
    """
    if any((s.text or "").strip() for s in step.findall("bpmn:script", NS)):
        return None if draft else "a script"
    ext = step.find("bpmn:extensionElements", NS)
    if ext is None:
        return None
    bindings = root_bindings(root)
    for activity in ext.iter(_q("uipath:activity")):
        bound = bound_input(activity, bindings, draft)
        if bound is not None:
            return f"the input {bound!r}"
    if draft and step.tag == _q("bpmn:task"):
        return None
    # A blank script task keeps its two standard output rows; any other step's rows assign a value.
    if step.tag != _q("bpmn:scriptTask") and ext.find(".//uipath:mapping//uipath:output", NS) is not None:
        return "an assignment"
    return None


def label(step: ET.Element) -> str:
    return step.get("name") or step.get("id") or "?"
