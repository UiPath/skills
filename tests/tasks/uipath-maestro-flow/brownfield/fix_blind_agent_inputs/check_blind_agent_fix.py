#!/usr/bin/env python3
"""The "blind agent" fix: the inline agent receives values, not placeholder names.

Fixture: the Delivery-note triage flow from the PACT GT2 journey run
(2026-11-23, PACT-1821 / PACT-1822), rebuilt in its run-8/run-10 state. The
flow node binds six inputs, but the agent sidecar's `inputSchema.properties` is
empty, so the runtime substitutes none of the `{{input.*}}` placeholders. The
model gets "Promised date: input.normalize__output__promisedDate", answers
"Unable to assess", and the run still finishes Successful.

Graded offline: the fixture's extractor, Outlook connection and folder exist
only on the tenant the journey ran on, so a live run cannot reach the agent.

`inputs` (the fix reaches the model):
1. Every placeholder in the agent node's prompts resolves to an input id:
   `{{input.X}}` is X, `{{ $vars.a.b.c }}` is `a__b__c` (how the canvas and the
   SDK name a flow-syntax reference).
2. Each such id is bound in the node's `agentInputVariables` AND declared in
   the sidecar `inputSchema.properties`. An undeclared one reaches the model as
   literal text, which is the reported bug.
3. Every bound input is declared in the sidecar: the two sources agree.
4. The prompts still read the facts the risk depends on: today, the promised
   date (normalize output) and the weather. Deleting the placeholders makes
   `flow validate` pass too (its message offers it), but leaves the agent
   judging nothing.

`input-types` (the next run does not fail input validation):
The agent runtime validates the delivered values against `inputSchema` before
the model runs (run 11: "Input validation failed … weather__output__body
Input should be a valid string … input_type=dict",
AGENT_STARTUP.INPUT_VALIDATION_ERROR). So every input whose source type is
known must be declared with it: `$vars.<node>.output` has the producing node's
output type (normalize, location and the weather call give objects),
`$vars.weather.output.body` is the HTTP response object, JSON.stringify gives
text. `uip agent refresh` derives `string` for a field-inside-output reference,
which is how run 11 got there. An object is declared `x-uipath-type: object`
(what the working flow uses) or `type: object`. A declared but UNTYPED property
(`{}`) accepts any value and passes: it is what `uip maestro flow compile`
itself writes for whole-output and field references. An undeclared input
fails. Inputs whose source type the flow does not state (a field read off an
untyped object) are not judged.

Usage (cwd = sandbox root):
    python3 check_blind_agent_fix.py inputs --project DeliveryTriage/Flow
    python3 check_blind_agent_fix.py input-types --project DeliveryTriage/Flow

Exit 0 on pass; exit 1 with one `FAIL:` line per problem.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

AGENT_TYPE = "uipath.agent.autonomous"
PLACEHOLDER = re.compile(r"\{\{\s*(.+?)\s*\}\}")
WEATHER_REF = "$vars.weather.output"
ROLES = {
    "today": lambda expr, derived: "$vars.today.output" in expr,
    "promised date": lambda expr, derived: "$vars.normalize.output" in expr,
    "weather": lambda expr, derived: WEATHER_REF in expr or any(f"$vars.{n}.output" in expr for n in derived),
}


def load_project(project: Path) -> tuple[dict, dict, dict]:
    flows = sorted(project.glob("*.flow"))
    if len(flows) != 1:
        sys.exit(f"FAIL: expected one .flow in {project}, found {[f.name for f in flows]}")
    flow = json.loads(flows[0].read_text(encoding="utf-8"))
    agents = [n for n in flow.get("nodes", []) if n.get("type") == AGENT_TYPE]
    if len(agents) != 1:
        sys.exit(f"FAIL: expected one {AGENT_TYPE} node, found {[n.get('id') for n in agents]}")
    node = agents[0]
    source = node.get("inputs", {}).get("source")
    sidecar_path = project / str(source) / "agent.json"
    if not sidecar_path.is_file():
        sys.exit(f"FAIL: agent node {node['id']!r} points at {sidecar_path}, which does not exist")
    return flow, node, json.loads(sidecar_path.read_text(encoding="utf-8"))


def placeholder_id(expr: str) -> str | None:
    if expr.startswith("input."):
        return expr[len("input."):]
    if expr.startswith("$vars."):
        return expr[len("$vars."):].replace("?.", ".").replace(".", "__")
    return None


def expression(binding: object) -> str:
    text = str(binding or "")
    return text[len("=js:"):] if text.startswith("=js:") else text


def weather_derived(flow: dict, agent_id: str) -> set[str]:
    """Nodes whose configuration reads the weather response (e.g. a stringify script)."""
    return {
        n["id"] for n in flow.get("nodes", [])
        if n.get("id") not in (agent_id, "weather") and WEATHER_REF in json.dumps(n.get("inputs", {}))
    }


def effective_prompts(node: dict, sidecar: dict) -> dict[str, str]:
    """The prompts the runtime uses: the node's when it carries any, else the sidecar's.

    A prompt string on the node wins and the sidecar's messages are not read.
    `uip agent refresh --inline-in-flow` "shellifies" the node (strips its
    prompts), and then only the sidecar's messages are left.
    """
    inputs = node.get("inputs", {})
    on_node = {f: str(inputs[f]) for f in ("systemPrompt", "userPrompt") if inputs.get(f)}
    if on_node:
        return on_node
    roles = {"system": "systemPrompt", "user": "userPrompt"}
    return {
        roles[m["role"]]: str(m.get("content") or "")
        for m in sidecar.get("messages") or [] if m.get("role") in roles
    }


def referenced(node: dict, sidecar: dict) -> tuple[dict[str, str], list[str]]:
    ids: dict[str, str] = {}
    failures = []
    for field, text in effective_prompts(node, sidecar).items():
        for expr in PLACEHOLDER.findall(text):
            pid = placeholder_id(expr)
            if pid is None:
                failures.append(f"{field} placeholder {{{{{expr}}}}} is neither {{{{input.<id>}}}} nor {{{{ $vars.<path> }}}}")
            else:
                ids[pid] = expr
    return ids, failures


def check_inputs(project: Path) -> list[str]:
    flow, node, sidecar = load_project(project)
    bound = {v.get("id"): expression(v.get("binding")) for v in node.get("inputs", {}).get("agentInputVariables") or []}
    declared = set((sidecar.get("inputSchema") or {}).get("properties") or {})
    ids, failures = referenced(node, sidecar)

    for pid, expr in sorted(ids.items()):
        if pid not in bound:
            failures.append(f"prompt reads {{{{{expr}}}}} but the node binds no input {pid!r}")
        if pid not in declared:
            failures.append(
                f"prompt reads {{{{{expr}}}}} but agent.json inputSchema does not declare {pid!r}: "
                "it reaches the model as literal text"
            )
    for vid in sorted(set(bound) - declared):
        failures.append(f"node binds input {vid!r} that agent.json inputSchema does not declare")

    derived = weather_derived(flow, node["id"])
    used = [bound[i] for i in ids if i in bound]
    for role, matches in ROLES.items():
        if not any(matches(expr, derived) for expr in used):
            failures.append(f"no prompt placeholder carries the {role} any more")
    return failures


def source_type(expr: str, flow: dict) -> str | None:
    if "JSON.stringify(" in expr:
        return "string"
    if re.fullmatch(r"\$vars\.weather\.output(\.body)?", expr.strip()):
        return "object"
    m = re.fullmatch(r"\$vars\.([A-Za-z0-9_]+)\.output", expr.strip())
    if m:
        producer = next((n for n in flow.get("nodes", []) if n.get("id") == m.group(1)), None)
        out = ((producer or {}).get("outputs") or {}).get("output") or {}
        return out.get("type")
    return None


def declared_type(prop: dict) -> str | None:
    if prop.get("x-uipath-type") == "object" or prop.get("type") == "object":
        return "object"
    return prop.get("type")


def check_input_types(project: Path) -> list[str]:
    flow, node, sidecar = load_project(project)
    bound = {v.get("id"): expression(v.get("binding")) for v in node.get("inputs", {}).get("agentInputVariables") or []}
    props = (sidecar.get("inputSchema") or {}).get("properties") or {}
    ids, failures = referenced(node, sidecar)
    derived = weather_derived(flow, node["id"])
    if not any(i in bound and ROLES["weather"](bound[i], derived) for i in ids):
        failures.append("no prompt placeholder carries the weather")
    for iid in sorted(i for i in ids if i in bound):
        arrives = source_type(bound[iid], flow)
        if arrives is None:
            continue
        if iid not in props:
            failures.append(f"agent.json does not declare input {iid!r}, which receives {arrives} ({bound[iid]})")
            continue
        expects = declared_type(props[iid])
        if expects is not None and arrives != expects:
            failures.append(
                f"input {iid!r} receives {arrives} ({bound[iid]}) but agent.json declares {expects}: "
                "the run fails input validation"
            )
    return failures


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("aspect", choices=("inputs", "input-types"))
    parser.add_argument("--project", required=True, type=Path)
    args = parser.parse_args()
    failures = (check_inputs if args.aspect == "inputs" else check_input_types)(args.project)
    for f in failures:
        print(f"FAIL: {f}")
    if failures:
        sys.exit(1)
    print(f"OK: {args.aspect}")


if __name__ == "__main__":
    main()
