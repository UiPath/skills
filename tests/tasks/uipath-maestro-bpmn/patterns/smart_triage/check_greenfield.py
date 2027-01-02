#!/usr/bin/env python3
"""Grades smart-triage: a confidence floor whose human fallback rejoins the same
routing point, not a second dispatch path."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared"))

from bpmn_assertions import elements, fail, load_bpmn  # noqa: E402
from bpmn_check import made_of  # noqa: E402
from graph import ids, reachable  # noqa: E402

DI_NS = "http://www.omg.org/spec/BPMN/20100524/DI"
BPMN = "SupportTriage/SupportTriage.bpmn"


def handled_alike(root, conf_gates: list[str], manual_ids: set[str], end_ids: set[str]) -> bool:
    """A person's pick leads to the very steps and ends a confident answer leads to, one end per category."""
    steps = {node for node in reachable(root, set(conf_gates)) if len((reachable(root, node) | {node}) & end_ids) == 1}
    confident = reachable(root, set(conf_gates), blocked=manual_ids) & steps
    return confident == reachable(root, manual_ids) & steps and len(confident & end_ids) >= 3


def main() -> None:
    root = load_bpmn(BPMN)
    gateways = elements(root, "exclusiveGateway")
    if len(gateways) < 2:
        fail(f"expected a confidence gate and a routing gate, found {len(gateways)} exclusive gateways")

    manual = elements(root, "userTask")
    if not manual:
        fail("no userTask — low-confidence items have no human fallback")

    # The fallback must converge on the routing gateway, but not necessarily in
    # one hop — applying the human's chosen category first is a fair adaptation.
    # Walk downstream instead of asserting a direct edge.
    manual_ids = ids(manual)
    gateway_ids = ids(gateways)
    downstream_of_manual = reachable(root, manual_ids)

    from_manual = downstream_of_manual & gateway_ids
    if not from_manual:
        fail(
            "the human fallback never reaches a gateway "
            f"(it reaches {sorted(n for n in downstream_of_manual if n)}) — routing was duplicated"
        )

    # One dispatch point means the confident path converges on the SAME gateway.
    # Without this a human-only routing gateway satisfies the check while the
    # confident items dispatch somewhere else entirely.
    conf_gates = [g for g in gateway_ids if g not in from_manual]
    if not conf_gates:
        fail("could not identify a confidence gate distinct from the routing gateway")

    # The confident branch must reach the router WITHOUT passing through the
    # human task. Plain reachability is satisfied by the fallback's own path,
    # which would let a human-only router pass as the shared dispatch point.
    # Three ways out of one gateway, or "is it Billing? is it Technical?" one after the other.
    end_ids = ids(elements(root, "endEvent"))
    route_candidates = [
        g for g in from_manual
        if len(reachable(root, g, blocked=manual_ids) & end_ids) >= 3
        and any(g in reachable(root, c, blocked=manual_ids) for c in conf_gates)
    ]
    if not route_candidates and not handled_alike(root, conf_gates, manual_ids, end_ids):
        fail(
            "no gateway that leads to all three categories is reached from both the confidence "
            "gate and the human fallback — routing was duplicated rather than shared"
            + made_of(root)
        )

    route_gate = route_candidates[0] if route_candidates else "the same steps and ends"
    ends = elements(root, "endEvent")
    if len(ends) < 3:
        fail(f"expected a recorded outcome per category, found {len(ends)} end events")

    MSG = f"PASS: {len(gateways)} gateways, fallback rejoins {route_gate}, {len(ends)} outcomes"

    if not root.findall(f".//{{{DI_NS}}}BPMNDiagram"):
        fail("no bpmndi:BPMNDiagram — the file will not import")

    print(MSG)


if __name__ == "__main__":
    main()
