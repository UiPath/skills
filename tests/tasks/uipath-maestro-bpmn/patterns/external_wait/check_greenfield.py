#!/usr/bin/env python3
"""Grades external-wait: the process waits for a reply, nudges while it waits, and
gives up at a deadline that the nudges do not push back.

How the wait is drawn is free: branches of an event-based gateway, timers on the
waiting step or on a group around it, or a timer that starts its own sub-process.
What counts is what the user sees. A deadline that starts over with every nudge
never comes, so it is refused.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_shared"))

from bpmn_assertions import BPMN_NS, fail, load_bpmn  # noqa: E402
from bpmn_check import made_of  # noqa: E402

from _shared.process_run import process_run  # noqa: E402

DI_NS = "http://www.omg.org/spec/BPMN/20100524/DI"
BPMN = "VendorDocs/VendorDocs.bpmn"
SCOPES = ("process", "subProcess")
# a plain bpmn:task that fills a variable only sets a value; one that fills nothing is work whose doer is still open
WORK = ("userTask", "serviceTask", "sendTask", "scriptTask", "businessRuleTask", "callActivity", "subProcess")


def local(el) -> str:
    return el.tag.rsplit("}", 1)[-1]


TEST = re.compile(r"(!?)\s*vars\.(\w+)\s*(?:([!=]==?)\s*(\"[^\"]*\"|'[^']*'|true|false|-?\d+(?:\.\d+)?))?")


def literal(text: str):
    """The fixed value a step sets, as (value,), or None when it is worked out in the run."""
    text = re.sub(r"^=(js:)?", "", text.strip())
    try:
        return (json.loads('"' + text[1:-1] + '"' if text[:1] == text[-1:] == "'" else text),)
    except ValueError:
        return None


def holds(condition: str, known: dict) -> bool | None:
    """Whether a condition is true with the values known so far; None when that can't be told."""
    condition = re.sub(r"^=(js:)?", "", condition.strip())
    for joined, decides in (("||", True), ("&&", False)):
        if joined in condition and "(" not in condition:
            parts = [holds(part, known) for part in condition.split(joined)]
            return decides if decides in parts else None if None in parts else not decides
    found = TEST.fullmatch(condition.strip())
    if not found or found[2] not in known:
        return None
    value, against = known[found[2]], literal(found[4]) if found[4] else None
    if against is None:
        return bool(value) != bool(found[1])
    if found[1]:
        return None
    return (value == against[0]) == (found[3][0] == "=")


class Graph:
    def __init__(self, root) -> None:
        self.by_id = {el.get("id"): el for el in root.iter() if el.get("id")}
        self.parent = {child: el for el in root.iter() for child in el}
        self.out: dict[str, list[str]] = {}
        self.flows: dict[str, list] = {}
        for flow in root.iter(f"{{{BPMN_NS}}}sequenceFlow"):
            self.out.setdefault(flow.get("sourceRef"), []).append(flow.get("targetRef"))
            self.flows.setdefault(flow.get("sourceRef"), []).append(flow)

    def sets(self, node: str, known: dict) -> dict:
        """The values known once ``node`` has run. One it works out is no longer known."""
        rows = [row for row in self.by_id[node].iter() if local(row) == "output" and row.get("var")]
        if not rows:
            return known
        now = dict(known)
        for row in rows:
            fixed = literal(row.get("source") or "") if self.kind(node) == "task" else None
            now.pop(row.get("var"), None)
            if fixed is not None:
                now[row.get("var")] = fixed[0]
        return now

    def ways(self, node: str, known: dict) -> list[str]:
        """Where a run can go from ``node``. "outcome = overdue" decides a later "until outcome is not waiting"."""
        flows = self.flows.get(node, [])
        if self.kind(node) != "exclusiveGateway" or len(flows) < 2:
            return [f.get("targetRef") for f in flows]
        default, open_ = self.by_id[node].get("default"), []
        for flow in flows:
            if flow.get("id") == default:
                continue
            test = flow.find(f"./{{{BPMN_NS}}}conditionExpression")
            true = holds(test.text or "", known) if test is not None else None
            if true is not False:
                open_.append(flow.get("targetRef"))
            if true:
                return open_
        return open_ + [f.get("targetRef") for f in flows if f.get("id") == default]

    def after(self, node: str, without: frozenset[str] = frozenset()) -> set[str]:
        """Every element a run can come to after ``node``, in the same scope."""
        reached: set[str] = set()
        been: set[tuple[str, str]] = set()
        todo = [(node, {})]
        while todo:
            at, known = todo.pop()
            known = self.sets(at, known)
            for to in self.ways(at, known):
                mark = (to, json.dumps(known, sort_keys=True))
                if to not in without and mark not in been:
                    been.add(mark)
                    reached.add(to)
                    todo.append((to, known))
        return reached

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


def is_work(graph: Graph, node: str) -> bool:
    if graph.kind(node) == "task":
        return not any(local(row) == "output" for row in graph.by_id[node].iter())
    return graph.kind(node) in WORK


def works(graph: Graph, nodes: set[str]) -> bool:
    return any(is_work(graph, n) for n in nodes)


def when_late(root, graph: Graph, event: str) -> tuple[list[str], set[str]] | None:
    """Run the process with the deadline coming first: the work done from then on, and where it ends.

    None when the paper run can't show it, as for a timer that starts a sub-process of its own.
    """
    name = " ".join(graph.name(event).split())
    run = process_run(root, fire=(f"^{re.escape(name)}$",))
    if run.get("failed") or name not in run["visited"] or not run["ends"]:
        return None
    then = run["visited"][run["visited"].index(name) + 1 :]
    does = {" ".join(graph.name(n).split()) for n in graph.by_id if is_work(graph, n) and graph.kind(n) != "subProcess"}
    return [step for step in then if step in does], set(run["ends"])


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
        seen = [f"{graph.name(e)} ({'the wait goes on' if on else 'the wait ends'})" for e, _, on in timers]
        fail(f"no reminder goes out while the process keeps waiting; timers while it waits: {seen}{made_of(root)}")
    if not deadlines:
        fail(f"nothing ends the wait when the deadline passes; while it waits these run: {[graph.name(e) for e, _, _ in timers]}")
    for event, on, _ in deadlines:
        if graph.repeats(on) and starts_over(timer_of(graph.by_id[event])):
            nudged = any(graph.after(n, frozenset({reply})) & {on, *graph.scopes(on)[:-1]} for n, at, _ in nudges if at != on)
            nudged = nudged or any(on in graph.after(n, frozenset({reply})) for n, _, _ in nudges)
            why = "nudges push it back" if nudged else "each reply that is no good pushes it back, though the deadline is for an acceptable one,"
            fail(f"the deadline {graph.name(event)!r} starts over each time the process waits again, so {why} and it may never come{made_of(root)}")

    # a wait with its own timers may sit in a group of its own: then what follows the group judges the reply
    judged_after = [reply, *(s for s in graph.scopes(reply) if graph.kind(s) == "subProcess")]
    if not any(reply_is_judged(graph, at, {event for event, _, _ in timers}) for at in judged_after):
        fail("a reply that is no good does not lead back to waiting, or nothing checks the reply")

    late: set[str] = set()
    for event, _, _ in deadlines:
        late |= graph.after(event)
    runs = [when_late(root, graph, event) for event, _, _ in deadlines]
    ran = all(runs)
    if not (any(did for did, _ in runs) if ran else works(graph, late)):
        fail(f"no escalation runs after the deadline; what can come after it: {sorted(f'{graph.name(n)} ({graph.kind(n)})' for n in late)}{made_of(root)}")
    reached = {to for targets in graph.out.values() for to in targets}
    top = {n for n in reached if graph.kind(n) == "endEvent" and local(graph.parent[graph.by_id[n]]) == "process"}
    overdue, received = ends_named(graph, late), ends_named(graph, top - late)
    if ran:
        overdue = set().union(*(ends for _, ends in runs))
        received = {" ".join(name.split()) for name in ends_named(graph, top)} - overdue
    if not overdue or not received or overdue & received:
        fail(f"the two endings are not told apart: after the deadline {sorted(overdue)}, else {sorted(received)}")

    if not root.findall(f".//{{{DI_NS}}}BPMNDiagram"):
        fail("no bpmndi:BPMNDiagram — the file will not import")

    print(f"PASS: waits for a reply, {len(nudges)} reminder(s), a deadline that holds, endings {sorted(overdue | received)}")


if __name__ == "__main__":
    main()
