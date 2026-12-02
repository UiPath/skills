#!/usr/bin/env python3
"""ClaimIntake: a businessRuleTask that calls the deployed ClaimRouting rule and routes on its team decision.

ClaimRouting (folder Shared) has two decisions, `severity` and `team`. A v3 rule task's result is
keyed by decision, so the team arrives as `result.team.team`: either an output row with that
source into a variable the gateway reads, the decision `=result.team` and a gateway reading
`<var>.team`, or the whole `=result` row and a gateway reading `<var>.team.team`. A display name
(`Business rule`), the decision read as if it were the column, or the other decision reads nothing. Graded from the compiled `.bpmn`:

- one bpmn:businessRuleTask, `Orchestrator.BusinessRules` v3, not a service task;
- its `name` and `folderPath` bound to `BusinessRule` bindings keyed `Shared.ClaimRouting`;
- its job arguments carry claimAmount and policyTier from two process variables, a number and a string;
- an exclusive gateway with a flow taken when that team value is "Specialist";
- a DI shape for the task and the package files `uip maestro bpmn refresh` writes.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.bpmn_assertions import (  # noqa: E402
    BPMN_NS,
    UIPATH_NS,
    activity_type,
    assert_has_shape,
    assert_package_lifecycle,
    elements,
    fail,
    load_bpmn,
    mapping_inputs,
    mapping_outputs,
    one_element,
)
from _shared.bpmn_check import declared_variable_elements, find_bpmn_file, vars_ref  # noqa: E402

BPMN_NAME = "ClaimIntake"
RULE, FOLDER = "ClaimRouting", "Shared"
RESOURCE_KEY = f"{FOLDER}.{RULE}"
CONTEXT = {"name": RULE, "folderPath": FOLDER}
# The rule's inputs and the type of process variable each must read; a swap reads the wrong type.
INPUTS = {"claimAmount": "number", "policyTier": "string"}


def assert_bindings(root, task) -> None:
    context = {i.attrib.get("name"): i.attrib.get("value", "")
               for i in task.findall(f".//{{{UIPATH_NS}}}context/{{{UIPATH_NS}}}input")}
    if "releaseKey" in context:
        fail("the rule task addresses a process releaseKey; a v3 rule is bound by name and folderPath")
    bindings = {b.attrib.get("id"): b for b in root.iter(f"{{{UIPATH_NS}}}binding")}
    for field, default in CONTEXT.items():
        value = context.get(field, "")
        binding = bindings.get(value.removeprefix("=bindings.")) if value.startswith("=bindings.") else None
        if binding is None:
            fail(f"context {field} is {value!r}, not a declared binding (=bindings.<id>)")
        if (binding.attrib.get("resource"), binding.attrib.get("propertyAttribute")) != ("BusinessRule", field):
            fail(f"binding for {field} must be resource=BusinessRule propertyAttribute={field}")
        if binding.attrib.get("resourceKey") != RESOURCE_KEY:
            fail(f"binding for {field} is keyed {binding.attrib.get('resourceKey')!r}, expected {RESOURCE_KEY!r}")
        if binding.attrib.get("default") != default:
            fail(f"binding for {field} defaults to {binding.attrib.get('default')!r}, expected {default!r}")


def assert_inputs(root, task) -> None:
    args = next((i for i in mapping_inputs(task) if i.attrib.get("name") == "JobArguments"), None)
    try:
        body = json.loads((args.text or "").strip()) if args is not None else {}
    except ValueError:
        body = {}
    types = {v.attrib.get("id"): v.attrib.get("type") for v in declared_variable_elements(root)}
    for field, kind in INPUTS.items():
        value = body.get(field) if isinstance(body, dict) else None
        read = vars_ref(value if isinstance(value, str) else None)
        if read not in types or (types[read] == "string") != (kind == "string"):
            fail(f"the rule's {field} is {value!r}; it must come from a {kind} process variable")


def team_reads(task) -> set[str]:
    """The expressions a gateway can test to read the team decision's team column."""
    reads = set()
    for output in mapping_outputs(task):
        source, var = re.sub(r"\s+", "", output.attrib.get("source", "")), output.attrib.get("var", "")
        if not var:
            continue
        if source == "=result.team.team":
            reads.add(f"vars.{var}")
        elif source == "=result.team":
            reads.add(f"vars.{var}.team")
        elif source == "=result":
            reads.add(f"vars.{var}.team.team")
    return reads


def assert_gateway(root, task) -> None:
    reads = team_reads(task)
    if not reads:
        sources = sorted(o.attrib.get("source", "") for o in mapping_outputs(task))
        fail(f"no output carries the team decision (`=result.team.team`, `=result.team`, or the whole `=result`); sources: {sources}")
    gateways = {g.attrib.get("id") for g in elements(root, "exclusiveGateway")}
    if not gateways:
        fail("the rule's outcome does not route through an exclusive gateway")
    for flow in elements(root, "sequenceFlow"):
        condition = flow.find(f"{{{BPMN_NS}}}conditionExpression")
        text = re.sub(r"\s+", "", (condition.text or "") if condition is not None else "")
        if flow.attrib.get("sourceRef") in gateways and re.search(r"[\"']Specialist[\"']", text) \
                and any(re.search(re.escape(r) + r"(?![\w.])", text) for r in reads):
            return
    fail(f"no gateway flow is taken on the team being Specialist (reading one of {sorted(reads)})")


def main() -> None:
    bpmn = Path(find_bpmn_file(BPMN_NAME))
    root = load_bpmn(str(bpmn))
    task = one_element(root, "businessRuleTask")
    if activity_type(task) != "Orchestrator.BusinessRules":
        fail("the businessRuleTask must carry uipath:activity type Orchestrator.BusinessRules")
    if any(activity_type(s) == "Orchestrator.BusinessRules" for s in elements(root, "serviceTask")):
        fail("Orchestrator.BusinessRules must not be modeled as bpmn:serviceTask")
    type_elem = task.find(f".//{{{UIPATH_NS}}}type")
    if type_elem is None or type_elem.attrib.get("version") != "v3":
        fail("Orchestrator.BusinessRules must be version v3; below v3 the result is not keyed by decision")
    assert_bindings(root, task)
    assert_inputs(root, task)
    assert_gateway(root, task)
    assert_has_shape(root, task.attrib["id"])
    assert_package_lifecycle(bpmn.parent, bpmn.name, one_element(root, "startEvent").attrib["id"])
    print("OK: ClaimRouting v3 rule task bound in Shared, routing on team == Specialist")


if __name__ == "__main__":
    main()
