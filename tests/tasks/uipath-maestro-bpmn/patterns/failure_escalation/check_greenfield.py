#!/usr/bin/env python3
"""Grades failure-escalation: an event subprocess that catches centrally,
classifies on the engine-seeded error context, and names every outcome."""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared"))

from bpmn_assertions import BPMN_NS, elements, fail, load_bpmn  # noqa: E402

from _shared.process_run import process_run  # noqa: E402

DI_NS = "http://www.omg.org/spec/BPMN/20100524/DI"
OUTSIDE = ("serviceTask", "sendTask", "callActivity", "businessRuleTask")
BPMN = "PayrollRun/PayrollRun.bpmn"


def flows(root):
    return root.findall(f".//{{{BPMN_NS}}}sequenceFlow")


def elements_named(node, kind: str) -> list:
    return [e for e in node.iter() if e.tag.rsplit("}", 1)[-1] == kind]


def called(node) -> str:
    return " ".join((node.attrib.get("name") or node.attrib["id"]).split())


def written(node) -> set[str]:
    """The variables that ``node`` fills."""
    return {o.attrib["var"] for o in elements_named(node, "output") if o.attrib.get("var")}


def mentions(text: str, names: set[str]) -> bool:
    return any(re.search(rf"\b{re.escape(name)}\b", text) for name in names)


def main() -> None:
    root = load_bpmn(BPMN)
    nets = [s for s in elements(root, "subProcess") if s.attrib.get("triggeredByEvent") == "true"]
    if not nets:
        fail("no event subprocess (triggeredByEvent) — failures are not caught centrally")

    net = nets[0]
    starts = net.findall(f"./{{{BPMN_NS}}}startEvent")
    if len(starts) != 1:
        fail(f"the net has {len(starts)} start events, expected exactly one")
    if starts[0].find(f"./{{{BPMN_NS}}}errorEventDefinition") is None:
        fail("the net's start event carries no errorEventDefinition")

    # Nothing may be attached to individual steps: that is the point of the net.
    if elements(root, "boundaryEvent"):
        fail("error handling was wired onto individual steps as well as centrally")

    # What went wrong decides who is told: the branch reads the error itself, the variable
    # the net keeps it in, or the answer of a step in the net that was given the error.
    knows = {"Error"} | written(starts[0])
    told = False
    for step in net.iter():
        given = " ".join([*(x.text or "" for x in step.iter()), *(v for x in step.iter() for v in x.attrib.values())])
        if step.tag.endswith("Task") and mentions(given, knows):
            told, knows = True, knows | written(step)
    # A step with nothing to connect to yet can't fill its answer: until then nothing does.
    if told:
        knows |= {v.attrib["id"] for v in elements_named(root, "inputOutput")} - written(root)
    conditions = [c.text or "" for c in net.findall(f".//{{{BPMN_NS}}}conditionExpression")]
    if not any(mentions(c, knows) for c in conditions):
        fail(f"no branch depends on what went wrong (conditions: {conditions})")

    net_ends = net.findall(f".//{{{BPMN_NS}}}endEvent")
    if len(net_ends) < 2:
        fail(f"the net has {len(net_ends)} end events, expected one per response")
    unnamed = [e.attrib.get("id") for e in net_ends if not e.attrib.get("name")]
    if unnamed:
        fail(f"unnamed end events in the net {unnamed} — a handled failure reads as a clean run")

    # Let each step of the run fail in turn: it must be caught once and end in one of the net's own outcomes.
    handled = {" ".join(e.attrib["name"].split()) for e in net_ends}
    process = elements(root, "process")[0]
    steps = [n for n in process if n.tag.rsplit("}", 1)[-1] in OUTSIDE]
    if not steps:
        fail("no step of the payroll run leaves the process, so nothing can fail")
    # The request doesn't say how pay is calculated, so a script for it may still be open. It gives nothing yet.
    still_open = {
        "^" + re.escape(called(s)) + "$": "({})"
        for s in elements_named(process, "scriptTask") if not "".join(x.text or "" for x in elements_named(s, "script")).strip()
    }
    for step in steps:
        name = called(step)
        run = process_run(root, steps={"^" + re.escape(name) + "$": "fail('REFUSED')", **still_open})
        if run.get("failed"):
            fail(f"{name!r} fails: {run['failed']}")
        if len(run["ends"]) != 1 or run["ends"][0] not in handled:
            fail(f"{name!r} fails: the run ends at {run['ends']}, not at one of {sorted(handled)}")

    MSG = f"PASS: event subprocess with an error start, a branch on what went wrong, {len(net_ends)} named outcomes"

    if not root.findall(f".//{{{DI_NS}}}BPMNDiagram"):
        fail("no bpmndi:BPMNDiagram — the file will not import")

    print(MSG)


if __name__ == "__main__":
    main()
