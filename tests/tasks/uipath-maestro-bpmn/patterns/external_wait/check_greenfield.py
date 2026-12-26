#!/usr/bin/env python3
"""Grades external-wait: the process waits for a reply, nudges while it waits, and
gives up at a deadline that the nudges do not push back.

How the wait is drawn is free: branches of an event-based gateway, timers on the
waiting step or on a group around it, or a timer that starts its own sub-process.
What counts is what the user sees. A deadline that starts over with every nudge
never comes, so it is refused.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared"))

from bpmn_assertions import BPMN_NS, fail, load_bpmn  # noqa: E402

DI_NS = "http://www.omg.org/spec/BPMN/20100524/DI"
BPMN = "VendorDocs/VendorDocs.bpmn"
SCOPES = ("process", "subProcess")
# a plain bpmn:task only sets a value
WORK = ("userTask", "serviceTask", "sendTask", "scriptTask", "businessRuleTask", "callActivity", "subProcess")


def local(el) -> str:
    return el.tag.rsplit("}", 1)[-1]


class Graph:
    def __init__(self, root) -> None:
        self.by_id = {el.get("id"): el for el in root.iter() if el.get("id")}
        self.parent = {child: el for el in root.iter() for child in el}
        self.out: dict[str, list[str]] = {}
        for flow in root.iter(f"{{{BPMN_NS}}}sequenceFlow"):
            self.out.setdefault(flow.get("sourceRef"), []).append(flow.get("targetRef"))

    def after(self, node: str, without: frozenset[str] = frozenset()) -> set[str]:
        """Every element a run can come to after ``node``, in the same scope."""
        seen: set[str] = set()
        todo = [n for n in self.out.get(node, []) if n not in without]
        while todo:
            at = todo.pop()
            if at not in seen:
                seen.add(at)
                todo += [n for n in self.out.get(at, []) if n not in without]
        return seen

    def scopes(self, node: str) -> list[str]:
        """The sub-processes around an element, inside out, then the process."""
        found, el = [], self.parent.get(self.by_id[node])
        while el is not None:
            if local(el) in SCOPES:
                found.append(el.get("id"))
            el = self.parent.get(el)
        return found

    def repeats(self, node: str) -> bool:
        return any(n in self.after(n) for n in [node, *self.scopes(node)])

    def kind(self, node: str) -> str:
        return local(self.by_id[node])

    def name(self, node: str) -> str:
        return self.by_id[node].get("name") or node


def timer_of(el):
    return el.find(f"./{{{BPMN_NS}}}timerEventDefinition")


def starts_over(timer) -> bool:
    """A fixed duration counts from the moment the wait begins; a date, or a time the process works out, does not."""
    if timer.find(f"./{{{BPMN_NS}}}timeDate") is not None:
        return False
    return not any("vars." in (part.text or "") for part in timer)


def replies(root) -> list[str]:
    waits = [el.get("id") for el in root.iter(f"{{{BPMN_NS}}}receiveTask")]
    waits += [
        el.get("id")
        for el in root.iter(f"{{{BPMN_NS}}}intermediateCatchEvent")
        if el.find(f"./{{{BPMN_NS}}}messageEventDefinition") is not None
    ]
    return waits


def timers_on(root, graph: Graph, reply: str) -> list[tuple[str, str, bool]]:
    """Each timer that runs while the process waits: (event, what it runs on, the wait goes on after it)."""
    around = graph.scopes(reply)
    gateways = [n for n, to in graph.out.items() if reply in to and graph.kind(n) == "eventBasedGateway"]
    found = []
    for el in root.iter():
        event = el.get("id")
        if not event or timer_of(el) is None:
            continue
        kind = local(el)
        if kind == "intermediateCatchEvent":
            for gateway in gateways:
                if event in graph.out[gateway]:
                    found.append((event, gateway, reply in graph.after(event)))
        elif kind == "boundaryEvent" and el.get("attachedToRef") in [reply, *around]:
            on = el.get("attachedToRef")
            found.append((event, on, el.get("cancelActivity") == "false" or reply in graph.after(event)))
        elif kind == "startEvent" and graph.parent[el].get("triggeredByEvent") == "true":
            on = graph.scopes(event)[1]
            if on in around:
                found.append((event, on, el.get("isInterrupting") == "false"))
    return found


def works(graph: Graph, nodes: set[str]) -> bool:
    return any(graph.kind(n) in WORK for n in nodes)


def ends_named(graph: Graph, nodes: set[str]) -> set[str]:
    return {graph.name(n) for n in nodes if graph.kind(n) == "endEvent"}


def reply_is_judged(graph: Graph, reply: str, timers: set[str]) -> bool:
    """Something looks at the reply, and one that is no good leads back to waiting."""
    after = graph.after(reply, frozenset(timers | {reply}))
    gates = [n for n in after if graph.kind(n) == "exclusiveGateway"]
    if not works(graph, after):
        return False
    return any(reply in graph.after(g) and any(reply not in graph.after(n) | {n} for n in graph.out.get(g, [])) for g in gates)


def main() -> None:
    root = load_bpmn(BPMN)
    graph = Graph(root)
    waits = replies(root)
    if not waits:
        fail("nothing waits for the vendor's reply")

    timed = [(w, timers_on(root, graph, w)) for w in waits]
    reply, timers = max(timed, key=lambda t: len(t[1]))
    nudges = [t for t in timers if t[2]]
    deadlines = [t for t in timers if not t[2]]
    if not any(works(graph, graph.after(event, frozenset({reply}))) for event, _, _ in nudges):
        fail("no reminder goes out while the process keeps waiting")
    if not deadlines:
        fail(f"nothing ends the wait when the deadline passes; while it waits these run: {[graph.name(e) for e, _, _ in timers]}")
    for event, on, _ in deadlines:
        if graph.repeats(on) and starts_over(timer_of(graph.by_id[event])):
            fail(f"the deadline {graph.name(event)!r} starts over each time the process waits again, so nudges push it back and it may never come")

    if not reply_is_judged(graph, reply, {event for event, _, _ in timers}):
        fail("a reply that is no good does not lead back to waiting, or nothing checks the reply")

    late: set[str] = set()
    for event, _, _ in deadlines:
        late |= graph.after(event)
    if not works(graph, late):
        fail("no escalation runs after the deadline")
    reached = {to for targets in graph.out.values() for to in targets}
    top = {n for n in reached if graph.kind(n) == "endEvent" and local(graph.parent[graph.by_id[n]]) == "process"}
    overdue, received = ends_named(graph, late), ends_named(graph, top - late)
    if not overdue or not received or overdue & received:
        fail(f"the two endings are not told apart: after the deadline {sorted(overdue)}, else {sorted(received)}")

    if not root.findall(f".//{{{DI_NS}}}BPMNDiagram"):
        fail("no bpmndi:BPMNDiagram — the file will not import")

    print(f"PASS: waits for a reply, {len(nudges)} reminder(s), a deadline that holds, endings {sorted(overdue | received)}")


if __name__ == "__main__":
    main()
