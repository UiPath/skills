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
- routing one claim per team through the exclusive gateway the task leads to, evaluating each flow's
  condition with node in the gateway's order, sends Specialist to "Specialist review" and Fast track
  and Standard to "Standard handling";
- a DI shape for the task and the package files `uip maestro bpmn refresh` writes.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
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


# One claim per team, as the rule's result for it: the gateway must send each to its end event.
CLAIMS = [
    ({"claimAmount": 25000, "policyTier": "Gold"}, {"severity": {"severity": "High"}, "team": {"team": "Specialist"}},
     SPECIALIST_END),
    ({"claimAmount": 5000, "policyTier": "Gold"}, {"severity": {"severity": "Medium"}, "team": {"team": "Fast track"}},
     STANDARD_END),
    ({"claimAmount": 500, "policyTier": "Silver"}, {"severity": {"severity": "Low"}, "team": {"team": "Standard"}},
     STANDARD_END),
]
# Evaluates [expression, scope] pairs the way the canvas does: plain JS over `vars` (and `result`
# for an output source). vm with a timeout, so an agent-written loop cannot hang the grader.
JS_BATCH = """
const vm = require('vm');
const items = JSON.parse(require('fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(items.map(([expr, scope]) => {
  try {
    const value = vm.runInNewContext('(' + expr + ')', scope, {timeout: 500});
    return {value: value === undefined ? null : value};
  } catch (e) { return {error: String((e && e.message) || e)}; }
})));
"""


def js_eval(items: list[tuple[str, dict]]) -> list[dict]:
    if shutil.which("node") is None:
        fail("node is not on PATH; the gateway's conditions cannot be evaluated")
    try:
        proc = subprocess.run(["node", "-e", JS_BATCH], input=json.dumps(items), capture_output=True, text=True,
                              timeout=60)
    except subprocess.TimeoutExpired:
        fail("evaluating the gateway's conditions timed out")
    if proc.returncode:
        fail(f"node failed evaluating the gateway's conditions: {proc.stderr[-400:]}")
    return json.loads(proc.stdout)


def expression(text: str | None) -> str | None:
    """The JS in a `=js:` or `=` value, or None for a literal."""
    text = (text or "").strip()
    if text.startswith("=js:"):
        return text[4:]
    return text[1:] if text.startswith("=") else None


def typed(value: str | None, kind: str | None) -> object:
    try:
        if kind in ("number", "integer", "double"):
            return float(value)
        if kind == "boolean":
            return str(value).lower() == "true"
        if kind == "json":
            return json.loads(value)
    except (TypeError, ValueError):
        return None
    return value


def claim_vars(root, task, inputs: dict, result: dict) -> dict:
    """`vars` when the gateway runs: declared defaults, the claim's inputs, then the rule task's outputs."""
    declared = declared_variable_elements(root)
    scope = {v.attrib.get("id"): typed(v.attrib.get("default"), v.attrib.get("type")) for v in declared}
    args = next((i for i in mapping_inputs(task) if i.attrib.get("name") == "JobArguments"), None)
    try:
        body = json.loads((args.text or "").strip()) if args is not None else {}
    except ValueError:
        body = {}
    for field, value in inputs.items():
        read = vars_ref(body.get(field)) if isinstance(body, dict) and isinstance(body.get(field), str) else None
        if read:
            scope[read] = value
    rows = [(o.attrib.get("var"), expression(o.attrib.get("source")), o.attrib.get("source"))
            for o in mapping_outputs(task) if o.attrib.get("var")]
    # In order: a later row may read what an earlier one kept.
    for var, js, literal in rows:
        scope[var] = js_eval([(js, {"result": result, "Error": None, "vars": scope})])[0].get("value") if js is not None else literal
    return scope


def reachable_ends(root, start: str) -> set[str]:
    """Names (lowercased) of the end events at or downstream of element `start`."""
    ends = {e.attrib.get("id"): " ".join((e.attrib.get("name") or "").split()).lower() for e in elements(root, "endEvent")}
    return {ends[n] for n in reachable(root, start) | {start} if n in ends}


def assert_gateway(root, task) -> None:
    """Route one claim per team through the gateway and check where each can end.

    The engine takes the first true condition, but UiPath does not define the order
    (docs.uipath.com/maestro/.../gateways). So the route must not depend on it: every flow that
    could be taken for a claim (a true condition, or a non-default flow with none) must reach the
    claim's end event; the default is taken only when none is; nothing and no default fails the
    instance. A condition on the default flow is undefined, so it fails. Steps between the rule
    task and the gateway are assumed not to change the team.
    """
    gateways = {g.attrib.get("id"): g for g in elements(root, "exclusiveGateway")}
    before = reachable(root, task.attrib["id"], blocked=set(gateways)) | {task.attrib["id"]}
    reached = {target for source, target in edges(root) if source in before and target in gateways}
    if len(reached) != 1:
        fail(f"the rule task does not lead to one exclusive gateway (reaches {sorted(reached)})")
    gateway = gateways[reached.pop()]
    flows = {i: f for i, f in ((f.attrib.get("id"), f) for f in elements(root, "sequenceFlow"))
             if f.attrib.get("sourceRef") == gateway.attrib.get("id")}
    default = gateway.attrib.get("default")
    conditions = {i: expression(f.findtext(f"{{{BPMN_NS}}}conditionExpression")) for i, f in flows.items()}
    if default in flows and conditions[default] is not None:
        fail(f"the gateway's default flow {default} carries a condition; how UiPath treats that is undefined")
    tested = [i for i in flows if i != default]

    scopes = [claim_vars(root, task, inputs, result) for inputs, result, _ in CLAIMS]
    answers = iter(js_eval([(conditions[i], {"vars": s}) for s in scopes for i in tested if conditions[i] is not None]))
    for (_, result, expected), scope in zip(CLAIMS, scopes):
        team = result["team"]["team"]
        why = {i: next(answers) if conditions[i] is not None else {"value": True} for i in tested}
        errors = {i: o["error"] for i, o in why.items() if "error" in o}
        if errors:
            fail(f"a {team} claim makes a gateway condition throw: {errors}")
        taken = [i for i, o in why.items() if o.get("value")] or ([default] if default in flows else [])
        if not taken:
            fail(f"a {team} claim takes no gateway flow (no condition is true and there is no default): {why}; "
                 f"vars: {json.dumps(scope)[:600]}")
        for flow_id in taken:
            ends = reachable_ends(root, flows[flow_id].attrib.get("targetRef", ""))
            if ends != {expected}:
                fail(f"a {team} claim can take flow {flow_id} and end at {sorted(ends)}, not {expected!r}; "
                     f"conditions: {[(i, conditions[i], why[i]) for i in tested]}; vars: {json.dumps(scope)[:600]}")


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
