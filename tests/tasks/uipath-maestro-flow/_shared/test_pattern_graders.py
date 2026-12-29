"""Each pattern grader passes a correct flow and fails the broken shape it guards.

Fixtures in `testdata/patterns/` are SDK 6.41.1 emits, stripped to nodes, edges,
subflows and variable updates: the pattern shapes as `compile` writes them, plus
the alternative authoring choices a grader must accept (a subflow in the loop
body, a recorded rejection, a var accumulator, an agent before the fan-out, a
do-while turn loop, routing on a transcript classifier). Other accepted shapes
and the broken cases are mutations of a correct fixture, or an emit of the
broken shape.
"""

from __future__ import annotations

import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable

import pytest

SHARED = Path(__file__).resolve().parent
SUITE = SHARED.parent
PATTERNS = SUITE / "patterns"
FIXTURES = SHARED / "testdata" / "patterns"
BROWNFIELD = SUITE / "brownfield" / "fixture" / "BillingDisputeResolution" / "BillingDisputeResolution"


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.flow").read_text(encoding="utf-8"))


def grade(grader: str, flow: dict, tmp_path: Path) -> subprocess.CompletedProcess[str]:
    (tmp_path / "X.flow").write_text(json.dumps(flow))
    return subprocess.run(
        [sys.executable, str(PATTERNS / grader)], cwd=tmp_path, capture_output=True, text=True, check=False
    )


def node(flow: dict, node_id: str) -> dict:
    return next(n for n in flow["nodes"] if n["id"] == node_id)


def edge(flow: dict, source: str, target: str, port: str = "output", target_port: str = "input") -> dict:
    flow["edges"].append({"sourceNodeId": source, "sourcePort": port, "targetNodeId": target, "targetPort": target_port})
    return flow


def retarget(flow: dict, source: str, port: str, target: str, target_port: str = "input") -> dict:
    for e in flow["edges"]:
        if e["sourceNodeId"] == source and e["sourcePort"] == port:
            e["targetNodeId"], e["targetPort"] = target, target_port
    return flow


def add(flow: dict, node_id: str, node_type: str, parent: str | None = None, inputs: dict | None = None) -> dict:
    flow["nodes"].append({"id": node_id, "type": node_type, "inputs": inputs or {}, **({"parentId": parent} if parent else {})})
    return flow


def drop_edges(flow: dict, keep: Callable[[dict], bool]) -> dict:
    flow["edges"] = [e for e in flow["edges"] if keep(e)]
    return flow


# ---------------------------------------------------------------- mutations


def triage_duplicated() -> dict:
    flow = fixture("triage_ai")
    for category in ("billing", "technical", "account"):
        add(flow, f"own_{category}", "core.control.end")
        retarget(flow, "pickCategory", f"outcome-{category}", f"own_{category}")
    return flow


def triage_negated() -> dict:
    """The negated spelling of a correct floor: below 0.7 goes to the person."""
    flow = fixture("triage_negated_inverted")
    gate = next(n for n in flow["nodes"] if n["type"] == "core.logic.decision" and "confidence" in json.dumps(n.get("inputs")))
    gate["inputs"]["expression"] = gate["inputs"]["expression"].replace("< 0.7", ">= 0.7")
    return flow


def triage_guarded() -> dict:
    """A correct floor behind an unrelated numeric guard on the same agent."""
    flow = fixture("triage_ai")
    gate = node(flow, "confidenceFloor")
    gate["inputs"]["expression"] = "$vars.classifyItem.output.reason.length > 0 && " + gate["inputs"]["expression"]
    return flow


def triage_range_checked(correct: bool = True, negated: bool = False) -> dict:
    """A floor that also checks the score is a valid 0..1 value, the range check
    last: `>= 0.7 && <= 1` is confident when true, and when false if the whole
    chain is wrapped in `!( ... )`. The near misses send the confident side to the person."""
    flow = fixture("triage_ai")
    score = "$vars.classifyItem.output.confidence"
    floor = f"Number.isFinite({score}) && {score} >= 0.7 && {score} <= 1"
    node(flow, "confidenceFloor")["inputs"]["expression"] = f"!({floor})" if negated else floor
    if correct != negated:
        for e in flow["edges"]:
            if e["sourceNodeId"] == "confidenceFloor":
                e["sourcePort"] = {"true": "false", "false": "true"}[e["sourcePort"]]
    return flow


def batch_unisolated() -> dict:
    return drop_edges(fixture("batch"), lambda e: e["sourcePort"] != "error")


def batch_synthesis_blind() -> dict:
    flow = fixture("batch")
    node(flow, "synthesize")["inputs"]["agentInputVariables"] = []
    return flow


def chat_no_exit() -> dict:
    return drop_edges(fixture("chat"), lambda e: not (e["sourceNodeId"] == "intakeComplete" and e["targetNodeId"] == "startProcess"))


def chat_no_report() -> dict:
    flow = fixture("chat")
    flow["nodes"] = [n for n in flow["nodes"] if n["id"] != "reportBack"]
    drop_edges(flow, lambda e: "reportBack" not in (e["sourceNodeId"], e["targetNodeId"]))
    return edge(flow, "startProcess", "end")


def panel_chained() -> dict:
    flow = fixture("panel")
    drop_edges(flow, lambda e: not (e["sourceNodeId"] == "start" and e["targetNodeId"] in ("finance", "ops")))
    drop_edges(flow, lambda e: e["sourceNodeId"] not in ("legal", "finance"))
    edge(flow, "legal", "finance", "success")
    return edge(flow, "finance", "ops", "success")


def voice_two_calls() -> dict:
    flow = fixture("voice")
    node(flow, "specialistB")["inputs"]["callContext"]["expression"] = "$vars.other.output.callContext"
    return flow


def voice_blind_router() -> dict:
    flow = fixture("voice")
    for case in node(flow, "routeCall")["inputs"]["cases"]:
        case["expression"] = "$vars.start.output.callContext.type === 'phone'"
    return flow


def review_end_in_body() -> dict:
    flow = add(fixture("batch_review"), "rejectEnd", "core.control.end", parent="processBatch")
    return retarget(flow, "reviewDecision", "outcome-reject", "rejectEnd")


def review_two_applies() -> dict:
    flow = add(fixture("batch_review"), "applyAgain", "core.logic.mock", parent="processBatch")
    retarget(flow, "reviewDecision", "outcome-approve", "applyAgain")
    return edge(flow, "applyAgain", "processBatch", target_port="continue")


def review_two_applies_joined() -> dict:
    """Each route has its own apply step, and both then meet at a shared record step."""
    flow = fixture("batch_review")
    add(flow, "applyAgain", "core.logic.mock", parent="processBatch")
    add(flow, "record", "core.action.script", parent="processBatch")
    retarget(flow, "reviewDecision", "outcome-approve", "applyAgain")
    retarget(flow, "applyDecision", "output", "record")
    edge(flow, "applyAgain", "record")
    return edge(flow, "record", "processBatch", "success", "continue")


def review_check_step(node_type: str, inputs: dict) -> dict:
    """A step after the agent that the gate reads ``confidence`` from."""
    flow = add(fixture("batch_review"), "checkFields", node_type, parent="processBatch", inputs=inputs)
    retarget(flow, "analyzeItem", "success", "checkFields")
    node(flow, "lowConfidence")["inputs"]["expression"] = "$vars.checkFields.output.confidence < 0.8"
    return edge(flow, "checkFields", "lowConfidence")


def review_check_script(script: str) -> dict:
    return review_check_step("core.action.script", {"script": script})


def review_before_check_step() -> dict:
    """Every item goes to the person first; a check script after the review feeds the gate."""
    flow = review_check_step("core.action.script", {"script": CHECK_SCRIPT})
    retarget(flow, "analyzeItem", "success", "reviewDecision")
    return retarget(flow, "reviewDecision", "outcome-approve", "checkFields")


def review_check_script_in_subflow() -> dict:
    """The agent, the check script and the gate inside a subflow the loop calls."""
    outer = review_check_script(CHECK_SCRIPT)
    inner = [n for n in outer["nodes"] if n.get("parentId") == "processBatch"]
    flow = {"nodes": [n for n in outer["nodes"] if n not in inner], "edges": [], "subflows": {"processItem": {
        "nodes": [{"id": "processItemStart", "type": "core.trigger.manual", "inputs": {}}, *({**n, "parentId": None} for n in inner),
                  {"id": "done", "type": "core.control.end", "inputs": {}}],
        "edges": [{**e, "targetNodeId": "done", "targetPort": "input"} if e["targetNodeId"] == "processBatch" else e
                  for e in outer["edges"] if e["sourceNodeId"] != "processBatch"]}}}
    add(flow, "processItem", "core.subflow", parent="processBatch")
    edge(flow["subflows"]["processItem"], "processItemStart", "analyzeItem")
    edge(flow, "start", "processBatch")
    edge(flow, "processBatch", "processItem", "start")
    edge(flow, "processItem", "processBatch", target_port="continue")
    return edge(flow, "processBatch", "end", "success")


def review_status_gate(gate: str = "$vars.status === 'ready'", reject: str = "'skipped'", approve: str = "'ready'",
                       ready_id: str = "markReady", lit: bool = False, ready: str = "'ready'", note: str = "") -> dict:
    """Each route only records a status, and one decision on it leads to the shared apply."""
    flow = fixture("batch_review")
    flow["variables"] = {"variableUpdates": {}}
    for step, literal in ((ready_id, ready), ("markReviewed", approve), ("markSkipped", reject)):
        add(flow, step, "core.action.script", parent="processBatch", inputs={"script": f"return {literal};{note}"})
        flow["variables"]["variableUpdates"][step] = [
            {"variableId": "status", "expression": {"type": "jsExpression", "expression": literal if lit else f"$vars.{step}.output"}}]
        edge(flow, step, "applyIfReady", "success")
    add(flow, "applyIfReady", "core.logic.decision", parent="processBatch", inputs={"expression": gate})
    retarget(flow, "lowConfidence", "false", ready_id)
    retarget(flow, "reviewDecision", "outcome-approve", "markReviewed")
    retarget(flow, "reviewDecision", "outcome-reject", "markSkipped")
    edge(flow, "applyIfReady", "applyDecision", "true")
    return edge(flow, "applyIfReady", "processBatch", "false", "continue")


def review_status_unread() -> dict:
    flow = review_status_gate()
    flow["variables"]["variableUpdates"]["markSkipped"][0]["expression"]["expression"] = "$vars.markReviewed.output"
    return flow


def review_status_no_apply() -> dict:
    """The status gate leads to one more status script instead of the apply step."""
    flow = review_status_gate()
    add(flow, "recordDone", "core.action.script", parent="processBatch", inputs={"script": "return 'done';"})
    retarget(flow, "applyIfReady", "true", "recordDone")
    return edge(flow, "recordDone", "processBatch", "success", "continue")


CHECK_SCRIPT = (
    "const p = $vars.analyzeItem.output; if (!p.decision) throw new Error('no decision'); "
    "return { decision: p.decision, confidence: p.confidence };"
)


def review_check_gate(expression: str, low_port: str = "true") -> dict:
    """The check script's gate with ``expression``; ``low_port`` leads to the review."""
    flow = review_check_script(CHECK_SCRIPT)
    node(flow, "lowConfidence")["inputs"]["expression"] = expression
    for e in flow["edges"]:
        if e["sourceNodeId"] == "lowConfidence":
            e["sourcePort"] = low_port if e["targetNodeId"] == "reviewDecision" else {"true": "false", "false": "true"}[low_port]
    return flow


FORWARD = "const p = $vars.analyzeItem.output; {} return p;"


def triage_without_person() -> dict:
    """Classify and route with the human fallback removed: what the near miss asks for."""
    flow = fixture("triage_ai")
    people = {n["id"] for n in flow["nodes"] if n["type"].startswith("uipath.human-in-the-loop")}
    flow["nodes"] = [n for n in flow["nodes"] if n["id"] not in people]
    return drop_edges(flow, lambda e: e["sourceNodeId"] not in people and e["targetNodeId"] not in people)


def export_gated() -> dict:
    return add(fixture("export"), "gate", "core.logic.decision")


CASES = [
    ("routing_triage/check_greenfield.py", "triage_ai", lambda: fixture("triage_ai"), 0),
    ("routing_triage/check_greenfield.py", "hybrid", lambda: fixture("hybrid"), 0),
    ("routing_triage/check_greenfield.py", "duplicated dispatch", triage_duplicated, 1),
    ("routing_triage/check_greenfield.py", "no confidence floor", lambda: fixture("triage_no_floor"), 1),
    ("routing_triage/check_greenfield.py", "floor on a flow variable", lambda: fixture("triage_var_floor"), 0),
    ("routing_triage/check_greenfield.py", "inverted floor", lambda: fixture("triage_inverted"), 1),
    ("routing_triage/check_greenfield.py", "null-safe floor", lambda: fixture("triage_nullish_floor"), 0),
    ("routing_triage/check_greenfield.py", "negated, inverted floor", lambda: fixture("triage_negated_inverted"), 1),
    ("routing_triage/check_greenfield.py", "negated floor", triage_negated, 0),
    ("routing_triage/check_greenfield.py", "floor bound in a variable", lambda: fixture("triage_tunable_floor"), 0),
    ("routing_triage/check_greenfield.py", "guard before the floor", triage_guarded, 0),
    ("routing_triage/check_greenfield.py", "floor with a 0..1 range check", triage_range_checked, 0),
    ("routing_triage/check_greenfield.py", "range-checked floor, confident side to the person",
     lambda: triage_range_checked(correct=False), 1),
    ("routing_triage/check_greenfield.py", "negated range-checked floor", lambda: triage_range_checked(negated=True), 0),
    ("routing_triage/check_greenfield.py", "negated range-checked floor, confident side to the person",
     lambda: triage_range_checked(correct=False, negated=True), 1),
    ("routing_triage/check_greenfield.py", "two categories plus unrouted", lambda: fixture("triage_two_categories"), 1),
    ("batch_ai/check_greenfield.py", "batch", lambda: fixture("batch"), 0),
    ("batch_ai/check_greenfield.py", "var accumulator", lambda: fixture("batch_var"), 0),
    ("batch_ai/check_greenfield.py", "results reshaped by a script", lambda: fixture("batch_reshaped_results"), 0),
    ("batch_ai/check_greenfield.py", "unisolated failure", batch_unisolated, 1),
    ("batch_ai/check_greenfield.py", "failure terminates", lambda: fixture("batch_terminate"), 1),
    ("batch_ai/check_greenfield.py", "per-item subflow, one onError", lambda: fixture("batch_sub"), 0),
    ("batch_ai/check_greenfield.py", "synthesis ignores the loop", batch_synthesis_blind, 1),
    ("conversational_intake/check_greenfield.py", "chat back-edge", lambda: fixture("chat"), 0),
    ("conversational_intake/check_greenfield.py", "chat do-while", lambda: fixture("chat_do"), 0),
    ("conversational_intake/check_greenfield.py", "no exit", chat_no_exit, 1),
    ("conversational_intake/check_greenfield.py", "no report", chat_no_report, 1),
    ("parallel_agents/check_greenfield.py", "panel", lambda: fixture("panel"), 0),
    ("parallel_agents/check_greenfield.py", "agent before the fan-out", lambda: fixture("panel_prep"), 0),
    ("parallel_agents/check_greenfield.py", "chained reviewers", panel_chained, 1),
    ("voice_agents/check_greenfield.py", "session reason", lambda: fixture("voice"), 0),
    ("voice_agents/check_greenfield.py", "transcript classifier", lambda: fixture("voice_chain"), 0),
    ("voice_agents/check_greenfield.py", "two calls", voice_two_calls, 1),
    ("voice_agents/check_greenfield.py", "router ignores triage", voice_blind_router, 1),
    ("composition/check_batch_review.py", "batch review", lambda: fixture("batch_review"), 0),
    ("composition/check_batch_review.py", "recorded rejection", lambda: fixture("review_record"), 0),
    ("composition/check_batch_review.py", "approval recorded before the shared apply", lambda: fixture("review_recorded_before_apply"), 0),
    ("composition/check_batch_review.py", "review in a subflow", lambda: fixture("review_sub"), 0),
    ("composition/check_batch_review.py", "nested subflows", lambda: fixture("nested_subflows"), 0),
    ("composition/check_batch_review.py", "rejection still applied", lambda: fixture("reject_applies"), 1),
    ("composition/check_batch_review.py", "rejection applied in a subflow", lambda: fixture("subflow_rejection_applied"), 1),
    ("composition/check_batch_review.py", "End in the body", review_end_in_body, 1),
    ("composition/check_batch_review.py", "apply per route", review_two_applies, 1),
    ("composition/check_batch_review.py", "apply per route, then joined", review_two_applies_joined, 1),
    ("composition/check_batch_review.py", "status scripts, one status gate", review_status_gate, 0),
    ("composition/check_batch_review.py", "status gate, operands reversed", lambda: review_status_gate("'ready' == $vars.status"), 0),
    ("composition/check_batch_review.py", "status gate skips on !==", lambda: review_status_gate("$vars.status !== 'skipped'"), 0),
    ("composition/check_batch_review.py", "status gate skips on !=", lambda: review_status_gate("$vars.status != 'skipped'"), 0),
    ("composition/check_batch_review.py", "status script with a comment", lambda: review_status_gate(note=" // note"), 0),
    ("composition/check_batch_review.py", "status double-quoted", lambda: review_status_gate(ready='"ready"', approve='"ready"'), 0),
    ("composition/check_batch_review.py", "status is a boolean",
     lambda: review_status_gate("$vars.status === true", ready="true", approve="true", reject="false"), 0),
    ("composition/check_batch_review.py", "status is a number",
     lambda: review_status_gate("$vars.status == 1", ready="1", approve="1", reject="0"), 0),
    ("composition/check_batch_review.py", "boolean status, string gate",
     lambda: review_status_gate("$vars.status === 'true'", ready="true", approve="true", reject="false"), 1),
    ("composition/check_batch_review.py", "status script named as a TODO", lambda: review_status_gate(ready_id="todoReady"), 1),
    ("composition/check_batch_review.py", "status script named as a placeholder",
     lambda: review_status_gate(ready_id="placeholderReady"), 1),
    ("composition/check_batch_review.py", "status literal says applied",
     lambda: review_status_gate("$vars.status === 'applied'", ready="'applied'", approve="'applied'"), 1),
    ("composition/check_batch_review.py", "status written as literal updates", lambda: review_status_gate(lit=True), 0),
    ("composition/check_batch_review.py", "literal update: rejection sets ready", lambda: review_status_gate(reject="'ready'", lit=True), 1),
    ("composition/check_batch_review.py", "status gate inverted", lambda: review_status_gate("$vars.status !== 'ready'"), 1),
    ("composition/check_batch_review.py", "status gate always true", lambda: review_status_gate("true"), 1),
    ("composition/check_batch_review.py", "status gate reads another variable", lambda: review_status_gate("$vars.other === 'ready'"), 1),
    ("composition/check_batch_review.py", "rejection records the ready status", lambda: review_status_gate(reject="'ready'"), 1),
    ("composition/check_batch_review.py", "approval records the skipped status", lambda: review_status_gate(approve="'skipped'"), 1),
    ("composition/check_batch_review.py", "status script named as an apply", lambda: review_status_gate(ready_id="applyConfident"), 1),
    ("composition/check_batch_review.py", "rejection's status not read from its output", review_status_unread, 1),
    ("composition/check_batch_review.py", "shared step is only a status script", review_status_no_apply, 1),
    ("composition/check_batch_review.py", "gate reads a check script",
     lambda: review_check_step("core.action.script", {"script": CHECK_SCRIPT}), 0),
    ("composition/check_batch_review.py", "check script in a subflow", review_check_script_in_subflow, 0),
    ("composition/check_batch_review.py", "check script ends with a comment",
     lambda: review_check_script("return $vars.analyzeItem.output; // forwarded"), 0),
    ("composition/check_batch_review.py", "check step does not read the agent",
     lambda: review_check_step("core.action.script", {"script": "return { decision: 'approve', confidence: 0.9 };"}), 1),
    ("composition/check_batch_review.py", "mock between agent and gate only names the agent",
     lambda: review_check_step("core.logic.mock", {"note": "passes on $vars.analyzeItem.output.confidence"}), 1),
    ("composition/check_batch_review.py", "check script after the human task", review_before_check_step, 1),
    ("composition/check_batch_review.py", "check script destructures the confidence",
     lambda: review_check_script("const { decision, confidence } = $vars.analyzeItem.output; return { decision, confidence };"), 0),
    ("composition/check_batch_review.py", "check script passes on the agent's confidence directly",
     lambda: review_check_script("return { decision: $vars.analyzeItem.output.decision, confidence: $vars.analyzeItem.output['confidence'] };"), 0),
    ("composition/check_batch_review.py", "check script reads the label, returns a constant confidence",
     lambda: review_check_script("return { label: $vars.analyzeItem.output.label, confidence: 1 };"), 1),
    ("composition/check_batch_review.py", "check script passes on the loop item's confidence",
     lambda: review_check_script("return { decision: $vars.analyzeItem.output.decision, confidence: $vars.processBatch.currentItem.confidence };"), 1),
    ("composition/check_batch_review.py", "check script names the agent's confidence only in a comment",
     lambda: review_check_script("// passes on $vars.analyzeItem.output.confidence\nreturn { decision: $vars.analyzeItem.output.decision, confidence: 1 };"), 1),
    ("composition/check_batch_review.py", "check script logs the agent's confidence, returns a constant",
     lambda: review_check_script("console.log($vars.analyzeItem.output.confidence); return { confidence: 1 };"), 1),
    ("composition/check_batch_review.py", "check script forwards the agent's whole output",
     lambda: review_check_script("return $vars.analyzeItem.output;"), 0),
    ("composition/check_batch_review.py", "check script spreads the agent's output",
     lambda: review_check_script("const p = $vars.analyzeItem.output; return { ...p, checked: true };"), 0),
    ("composition/check_batch_review.py", "check script binds the agent's confidence to a const",
     lambda: review_check_script("const confidence = $vars.analyzeItem.output.confidence; return { decision: 'approve', confidence };"), 0),
    ("composition/check_batch_review.py", "check script spreads the agent's output, then overrides the confidence",
     lambda: review_check_script("const p = $vars.analyzeItem.output; return { ...p, confidence: 1 };"), 1),
    ("composition/check_batch_review.py", "check script spreads the agent's output, then overrides the confidence by a computed key",
     lambda: review_check_script("const p = $vars.analyzeItem.output; return { ...p, ['confidence']: 1 };"), 1),
    ("composition/check_batch_review.py", "check script spreads the agent's output, then sets a variable computed key",
     lambda: review_check_script("const p = $vars.analyzeItem.output; const k = 'confidence'; return { ...p, [k]: 1 };"), 1),
    ("composition/check_batch_review.py", "check script passes on a misspelled field",
     lambda: review_check_script("const p = $vars.analyzeItem.output; return { ...p, confidence: p.confidenceTypo };"), 1),
    ("composition/check_batch_review.py", "check script moves the cutoff",
     lambda: review_check_script("const p = $vars.analyzeItem.output; return { confidence: p.confidence + 0.3 };"), 1),
    ("composition/check_batch_review.py", "check script overwrites the agent's confidence, returns the output",
     lambda: review_check_script("const p = $vars.analyzeItem.output; p.confidence = 1; return p;"), 1),
    ("composition/check_batch_review.py", "check script changes the confidence with ||=, returns the output",
     lambda: review_check_script(FORWARD.format('p.confidence ||= 1;')), 1),
    ("composition/check_batch_review.py", "check script changes the confidence with ??=, returns the output",
     lambda: review_check_script(FORWARD.format('p.confidence ??= 1;')), 1),
    ("composition/check_batch_review.py", "check script changes the confidence with &&=, returns the output",
     lambda: review_check_script(FORWARD.format('p.confidence &&= 1;')), 1),
    ("composition/check_batch_review.py", "check script changes the confidence with **=, returns the output",
     lambda: review_check_script(FORWARD.format('p.confidence **= 2;')), 1),
    ("composition/check_batch_review.py", "check script changes the confidence with ['confidence'] =, returns the output",
     lambda: review_check_script(FORWARD.format("p['confidence'] = 1;")), 1),
    ("composition/check_batch_review.py", "check script changes the confidence with ++ before, returns the output",
     lambda: review_check_script(FORWARD.format('++p.confidence;')), 1),
    ("composition/check_batch_review.py", "check script changes the confidence with delete, returns the output",
     lambda: review_check_script(FORWARD.format('delete p.confidence;')), 1),
    ("composition/check_batch_review.py", "check script changes the confidence with Object.assign, returns the output",
     lambda: review_check_script(FORWARD.format('Object.assign(p, { confidence: 1 });')), 1),
    ("composition/check_batch_review.py", "check script changes the confidence with Object.defineProperty, returns the output",
     lambda: review_check_script(FORWARD.format("Object.defineProperty(p, 'confidence', { value: 1 });")), 1),
    ("composition/check_batch_review.py", "check script changes the confidence with reassigns the name, returns the output",
     lambda: review_check_script(FORWARD.format("p = { decision: 'approve', confidence: 1 };")), 1),
    ("composition/check_batch_review.py", "check script hands the output to Object.assign, returns a spread",
     lambda: review_check_script("const p = $vars.analyzeItem.output; Object.assign(p, { confidence: 1 }); return { ...p };"), 1),
    ("composition/check_batch_review.py", "check script reads the output's keys, returns the output",
     lambda: review_check_script(FORWARD.format("if (!Object.keys(p).includes('confidence')) throw new Error('x');")), 0),
    ("composition/check_batch_review.py", "check script gate < 0.8", lambda: review_check_gate('$vars.checkFields.output.confidence < 0.8', 'true'), 0),
    ("composition/check_batch_review.py", "check script gate >= 0.8, auto on true", lambda: review_check_gate('$vars.checkFields.output.confidence >= 0.8', 'false'), 0),
    ("composition/check_batch_review.py", "check script gate 0.8 > confidence", lambda: review_check_gate('0.8 > $vars.checkFields.output.confidence', 'true'), 0),
    ("composition/check_batch_review.py", "check script gate < 80 (percent)", lambda: review_check_gate('$vars.checkFields.output.confidence < 80', 'true'), 1),
    ("composition/check_batch_review.py", "check script gate <= 0.8 (80% reviewed)", lambda: review_check_gate('$vars.checkFields.output.confidence <= 0.8', 'true'), 1),
    ("composition/check_batch_review.py", "check script gate > 0.8, auto on true (80% reviewed)", lambda: review_check_gate('$vars.checkFields.output.confidence > 0.8', 'false'), 1),
    ("composition/check_batch_review.py", "check script gate < 0.79 (79% auto)", lambda: review_check_gate('$vars.checkFields.output.confidence < 0.79', 'true'), 1),
    ("composition/check_batch_review.py", "check script gate < 0.81 (81% reviewed)", lambda: review_check_gate('$vars.checkFields.output.confidence < 0.81', 'true'), 1),
    ("composition/check_batch_review.py", "check script gate < 0.5", lambda: review_check_gate('$vars.checkFields.output.confidence < 0.5', 'true'), 1),
    ("no_pattern/check_no_pattern.py", "export", lambda: fixture("export"), 0),
    ("no_pattern/check_no_pattern.py", "retrofitted gate", export_gated, 1),
    ("no_pattern_triage/check_near_miss.py", "classify and route", triage_without_person, 0),
    ("no_pattern_triage/check_near_miss.py", "human fallback added", lambda: fixture("triage_ai"), 1),
]


@pytest.mark.parametrize(("grader", "label", "build", "want"), CASES, ids=[f"{c[0].split('/')[0]}: {c[1]}" for c in CASES])
def test_grader(grader: str, label: str, build: Callable[[], dict], want: int, tmp_path: Path) -> None:
    result = grade(grader, build(), tmp_path)
    assert (result.returncode != 0) == bool(want), result.stdout + result.stderr


# ---------------------------------------------------------------- brownfield

REVIEW_GATE = "$vars.disputeAnalyst.output.confidence < 0.8"


def reviewed(mutate: Callable[[dict], None] = lambda flow: None) -> dict:
    """The fixture with a review inserted between the auto-resolve route and the credit log."""
    flow = json.loads((BROWNFIELD / "BillingDisputeResolution.flow").read_text(encoding="utf-8"))
    add(flow, "reviewGate", "core.logic.decision", inputs={"expression": REVIEW_GATE})
    add(flow, "reviewAuto", "uipath.human-in-the-loop.quick-form")
    add(flow, "reviewRejected", "core.control.end")
    retarget(flow, "routeByAction", "case-auto", "reviewGate")
    edge(flow, "reviewGate", "logCreditAmount", "false")
    edge(flow, "reviewGate", "reviewAuto", "true")
    edge(flow, "reviewAuto", "logCreditAmount", "outcome-approve")
    edge(flow, "reviewAuto", "reviewRejected", "outcome-reject")
    mutate(flow)
    return flow


def inverted(flow: dict) -> None:
    node(flow, "reviewGate")["inputs"]["expression"] = "$vars.disputeAnalyst.output.confidence >= 0.8"


def gate_spelled(expression: str) -> Callable[[dict], None]:
    def mutate(flow: dict) -> None:
        node(flow, "reviewGate")["inputs"]["expression"] = expression
    return mutate


def rejection_posts(flow: dict) -> None:
    retarget(flow, "reviewAuto", "outcome-reject", "logCreditAmount")


def rejection_reuses_end(flow: dict) -> None:
    retarget(flow, "reviewAuto", "outcome-reject", "returnRejection")


def gate_bypassed(flow: dict) -> None:
    retarget(flow, "routeByAction", "case-auto", "logCreditAmount")


def posting_duplicated(flow: dict) -> None:
    post = node(flow, "financialPosting")
    flow["nodes"].append({**copy.deepcopy(post), "id": "financialPosting2"})
    retarget(flow, "reviewAuto", "outcome-approve", "financialPosting2")
    edge(flow, "financialPosting2", "resolutionWriter")


@pytest.mark.parametrize(
    ("label", "mutate", "want"),
    [("review inserted", lambda flow: None, 0), ("inverted gate", inverted, 1), ("rejection posts", rejection_posts, 1),
     ("rejection reuses an End", rejection_reuses_end, 1),
     ("threshold 0.80", gate_spelled("$vars.disputeAnalyst.output.confidence < 0.80"), 0),
     ("operands reversed", gate_spelled("0.8 > $vars.disputeAnalyst.output.confidence"), 0),
     ("percent", gate_spelled("$vars.disputeAnalyst.output.confidence * 100 < 80"), 0),
     ("bound in a variable", gate_spelled("$vars.disputeAnalyst.output.confidence < $vars.reviewFloor"), 0),
     ("gate bypassed", gate_bypassed, 1), ("posting duplicated", posting_duplicated, 1)],
)
def test_brownfield_grader(label: str, mutate: Callable[[dict], None], want: int, tmp_path: Path) -> None:
    project = tmp_path / "BillingDisputeResolution"
    shutil.copytree(BROWNFIELD, project)
    (project / "BillingDisputeResolution.flow").write_text(json.dumps(reviewed(mutate)))
    result = subprocess.run(
        [sys.executable, str(PATTERNS / "ai_decision_human_review" / "check_brownfield.py"),
         "--original", str(BROWNFIELD), "--project", str(project)],
        cwd=tmp_path, capture_output=True, text=True, check=False,
    )
    assert (result.returncode != 0) == bool(want), result.stdout + result.stderr


# ---------------------------------------------------------------- canvas finish

CANVAS = SUITE / "patterns" / "canvas_finish" / "fixture" / "SupportTriage" / "SupportTriage"
ENDPOINTS = {"handleBilling": "https://billing.example.test/tickets",
             "handleTechnical": "https://support.example.test/tickets",
             "handleAccount": "https://accounts.example.test/requests"}


def finished(project: Path, keep: str = "", connection: str = "") -> None:
    """Finish the canvas pattern by hand: real HTTP steps, a real prompt, the item wired in."""
    flow_path = project / "SupportTriage.flow"
    flow = json.loads(flow_path.read_text(encoding="utf-8"))
    for step, url in ENDPOINTS.items():
        if step != keep:
            n = node(flow, step)
            n["type"], n["inputs"] = "core.action.http", {"url": url, "method": "POST"}
    agent = node(flow, "classifyItem")
    agent["inputs"]["agentInputVariables"] = [{"id": "subject", "binding": "=js:$vars.start.output.subject"}]
    # What managed HTTP compiles in; resourceKey is empty unless a connection is named.
    flow["bindings"] = [
        {"id": "b-http", "name": "uipath-uipath-http connection", "resource": "connection", "resourceKey": connection,
         "default": "ImplicitConnection", "propertyAttribute": "ConnectionId"},
        {"id": "b-folder", "name": "FolderKey", "resource": "connection", "resourceKey": connection, "propertyAttribute": "FolderKey"},
    ]
    flow_path.write_text(json.dumps(flow))
    sidecar = project / agent["inputs"]["source"] / "agent.json"
    sidecar.write_text(sidecar.read_text(encoding="utf-8").replace("PLACEHOLDER - replace with your classification instructions.", "Classify the support email."))


def finish_grade(tmp_path: Path, prepare: Callable[[Path], None]) -> subprocess.CompletedProcess[str]:
    project = tmp_path / "SupportTriage"
    shutil.copytree(CANVAS, project)
    prepare(project)
    return subprocess.run(
        [sys.executable, str(PATTERNS / "canvas_finish" / "check_canvas_finish.py"), "--project", str(project)],
        cwd=tmp_path, capture_output=True, text=True, check=False,
    )


@pytest.mark.parametrize(
    ("label", "prepare", "want"),
    [("as the canvas inserted it", lambda project: None, 1),
     ("finished", finished, 0),
     ("one mock left", lambda project: finished(project, keep="handleAccount"), 1),
     ("HTTP through a real connection", lambda project: finished(project, connection="3f6c1d0e-conn"), 1)],
)
def test_canvas_finish_grader(label: str, prepare: Callable[[Path], None], want: int, tmp_path: Path) -> None:
    result = finish_grade(tmp_path, prepare)
    assert (result.returncode != 0) == bool(want), result.stdout + result.stderr


def test_canvas_fixture_keeps_the_triage_shape(tmp_path: Path) -> None:
    result = grade("routing_triage/check_greenfield.py", json.loads((CANVAS / "SupportTriage.flow").read_text(encoding="utf-8")), tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
