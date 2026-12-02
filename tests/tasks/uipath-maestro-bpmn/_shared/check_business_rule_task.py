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
- the task flows into an exclusive gateway whose flow taken when that team value equals "Specialist"
  ends at "Specialist review", and whose other flow ends at "Standard handling";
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
from _shared.graph import edges, reachable  # noqa: E402

BPMN_NAME = "ClaimIntake"
RULE, FOLDER = "ClaimRouting", "Shared"
RESOURCE_KEY = f"{FOLDER}.{RULE}"
CONTEXT = {"name": RULE, "folderPath": FOLDER}
# The rule's inputs and the process variable types each may read; a swap reads the wrong type.
INPUTS = {"claimAmount": {"number", "integer", "double"}, "policyTier": {"string"}}
SPECIALIST_END, STANDARD_END = "specialist review", "standard handling"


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
    for field, kinds in INPUTS.items():
        value = body.get(field) if isinstance(body, dict) else None
        read = vars_ref(value if isinstance(value, str) else None)
        if types.get(read) not in kinds:
            fail(f"the rule's {field} is {value!r} ({types.get(read)}); it must come from a "
                 f"{'/'.join(sorted(kinds))} process variable")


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


def _unwrap(text: str) -> str:
    """No prefix, whitespace or outer parens; `a?.b` and `a["b"]` read as `a.b`."""
    bare = re.sub(r"\s+", "", text or "").removeprefix("=js:").removeprefix("=")
    bare = re.sub(r"\[([\"'])(\w+)\1\]", r".\2", bare.replace("?.", "."))
    while bare.startswith("(") and bare.endswith(")"):
        bare = bare[1:-1]
    return bare


def _compares(bare: str, reads: set[str], op: str) -> bool:
    lit = r"([\"'])Specialist\1"
    return any(re.fullmatch(rf"{re.escape(r)}{op}{lit}", bare) or re.fullmatch(rf"{lit}{op}{re.escape(r)}", bare)
               for r in reads)


def is_specialist_test(text: str, reads: set[str]) -> bool:
    """`<read> == "Specialist"` (or `===`, either side), nothing else: a `!=` or a negation is not."""
    return _compares(_unwrap(text), reads, "===?")


def is_not_specialist_test(text: str, reads: set[str]) -> bool:
    """The complement: `<read> != "Specialist"` (or `!==`), or `!(<read> == "Specialist")`."""
    bare = _unwrap(text)
    return _compares(bare, reads, "!==?") or (bare.startswith("!") and is_specialist_test(bare[1:], reads))


def reachable_ends(root, start: str) -> set[str]:
    """Names (lowercased) of the end events at or downstream of element `start`."""
    ends = {e.attrib.get("id"): " ".join((e.attrib.get("name") or "").split()).lower() for e in elements(root, "endEvent")}
    return {ends[n] for n in reachable(root, start) | {start} if n in ends}


def assert_gateway(root, task) -> None:
    reads = team_reads(task)
    if not reads:
        sources = sorted(o.attrib.get("source", "") for o in mapping_outputs(task))
        fail(f"no output carries the team decision (`=result.team.team`, `=result.team`, or the whole `=result`); sources: {sources}")
    flows = elements(root, "sequenceFlow")
    gateways = {g.attrib.get("id") for g in elements(root, "exclusiveGateway")}
    # The first exclusive gateway(s) downstream of the rule task; steps in between are allowed.
    before = reachable(root, task.attrib["id"], blocked=gateways) | {task.attrib["id"]}
    reached = {target for source, target in edges(root) if source in before and target in gateways}
    if len(reached) != 1:
        fail(f"the rule task does not lead to one exclusive gateway (reaches {sorted(reached)})")
    gateway = reached.pop()
    default = next(g for g in elements(root, "exclusiveGateway") if g.attrib.get("id") == gateway).attrib.get("default")
    branches = [f for f in flows if f.attrib.get("sourceRef") == gateway]
    seen = [(f.attrib.get("id"), f.findtext(f"{{{BPMN_NS}}}conditionExpression")) for f in branches]

    # Which flow each team takes: an == "Specialist" test, a != "Specialist" test, or the
    # unconditioned default, taken when the tests on the other side do not cover that team.
    def condition(flow) -> str:
        return (flow.findtext(f"{{{BPMN_NS}}}conditionExpression") or "").strip()
    is_default = [f for f in branches if f.attrib.get("id") == default and not condition(f)]
    equal = [f for f in branches if is_specialist_test(condition(f), reads)]
    unequal = [f for f in branches if is_not_specialist_test(condition(f), reads)]
    specialist = equal or (is_default if unequal else [])
    otherwise = unequal or (is_default if equal else [])
    if not specialist:
        fail(f"no gateway flow is taken on the team being Specialist (reading one of {sorted(reads)}); "
             f"gateway {gateway} flows: {seen}")
    if not otherwise:
        fail("no gateway flow is taken when the team is not Specialist (neither the default nor a "
             f"!= \"Specialist\" test); gateway {gateway} flows: {seen}")
    # Only mutually exclusive predicates plus one default, so flow order cannot change the route:
    # any other branch (`=js:true`, a test on another value) could be evaluated first and take a claim.
    unknown = [f for f in branches if f not in equal + unequal + is_default]
    if unknown:
        fail("every gateway flow must test team == / != \"Specialist\" or be the unconditioned default; "
             f"also found {[(f.attrib.get('id'), condition(f)) for f in unknown]}")
    if any(reachable_ends(root, f.attrib.get("targetRef", "")) != {SPECIALIST_END} for f in specialist):
        fail("the Specialist flow does not end at \"Specialist review\" alone")
    rest = [f for f in branches if f not in specialist]
    if any(reachable_ends(root, f.attrib.get("targetRef", "")) != {STANDARD_END} for f in rest):
        fail("the gateway's other flow does not end at \"Standard handling\" alone")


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
