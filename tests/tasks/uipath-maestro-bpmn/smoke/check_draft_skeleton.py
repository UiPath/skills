#!/usr/bin/env python3
"""Grade the shape of a process shown before it is built: real control flow, no wiring.

A step is a typed element with nothing bound (the skill's Model step) or a bare
``bpmn:task`` box (a skeleton built by hand, when Model's script cannot run).
A person's quick form, a script and a plain box that sets a value belong to the
drawing, so it may hold them: none of them uses anything on the tenant.

Usage: check_draft_skeleton.py <ProjectName> [--timer-start] [--multi-instance] [--fork-exits-safe]
"""

import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.bpmn_check import (  # noqa: E402
    NS,
    attr,
    elements,
    fail,
    one_or_more,
    parse_bpmn,
    require_di_for_visible_elements,
    require_sequence_integrity,
    root_bindings,
)
from _shared.unwired import bound_input, label, steps, wiring  # noqa: E402


def wiring_payloads(root) -> list:
    """Every uipath:activity payload except an unbound action and an error boundary's capture.

    A decision that routes on the error code reads it from a variable, and the
    builder SDK's onError({ errorVar }) writes that capture on the boundary as
    a bare uipath:Activity payload holding one `=Error` output row and nothing
    else. That is not wiring; any other payload, anywhere, is.
    """
    parents = {child: parent for parent in root.iter() for child in parent}
    bindings = root_bindings(root)
    found = []
    for act in root.iter(f"{{{NS['uipath']}}}activity"):
        ext = parents.get(act)
        owner = parents.get(ext) if ext is not None else None
        kids = list(act)
        types = [k for k in kids if k.tag == f"{{{NS['uipath']}}}type"]
        outputs = [k for k in kids if k.tag == f"{{{NS['uipath']}}}output"]
        capture = (
            ext is not None and ext.tag == f"{{{NS['bpmn']}}}extensionElements"
            and owner is not None and owner.tag == f"{{{NS['bpmn']}}}boundaryEvent"
            and owner.find("bpmn:errorEventDefinition", NS) is not None
            and len(kids) == 2 and len(types) == 1 and len(outputs) == 1
            and attr(types[0], "value") == "uipath:Activity"
            and attr(outputs[0], "name") == "Error" and attr(outputs[0], "source") == "=Error"
            and len(outputs[0]) == 0
        )
        action = len(types) == 1 and attr(types[0], "value") != "uipath:Activity"
        if not capture and not (action and bound_input(act, bindings, draft=True) is None):
            found.append(act)
    return found


def catches_error(scope, boundaries) -> bool:
    """An interrupting error boundary on ``scope``, or an error event sub-process inside it."""
    if any(attr(b, "attachedToRef") == scope.get("id") for b in boundaries):
        return True
    return any(
        start.find("bpmn:errorEventDefinition", NS) is not None and attr(start, "isInterrupting") != "false"
        for sub in scope.findall("bpmn:subProcess", NS) if attr(sub, "triggeredByEvent") == "true"
        for start in sub.findall("bpmn:startEvent", NS)
    )


def stops_early(act, mi, parents, boundaries) -> bool:
    """A sequential per-item box that leaves the remaining items unread.

    Through a completionCondition, an interrupting error boundary on the box, or,
    for a sub-process per item, an error end inside it that the box's boundary or
    a scope around the box catches. An error the item itself handles ends only
    that item.
    """
    cond = mi.find("bpmn:completionCondition", NS)
    if cond is not None and (cond.text or "").strip():
        return True
    if act.tag != f"{{{NS['bpmn']}}}subProcess":
        return any(attr(b, "attachedToRef") == attr(act, "id") for b in boundaries)
    if not any(e.find("bpmn:errorEventDefinition", NS) is not None for e in act.findall("bpmn:endEvent", NS)):
        return False
    if any(attr(b, "attachedToRef") == attr(act, "id") for b in boundaries):
        return True
    scope = parents.get(act)
    while scope is not None:
        if catches_error(scope, boundaries):
            return True
        scope = parents.get(scope)
    return False


def require_multi_instance(root) -> None:
    """One sequential multi-instance box that stops early, one parallel one."""
    parents = {child: parent for parent in root.iter() for child in parent}
    boundaries = [
        b for b in elements(root, "boundaryEvent")
        if b.find("bpmn:errorEventDefinition", NS) is not None and attr(b, "cancelActivity") != "false"
    ]
    seq_stop = par = False
    for act in root.iter():
        mi = act.find("bpmn:multiInstanceLoopCharacteristics", NS)
        if mi is None:
            continue
        loop = mi.find("bpmn:extensionElements/uipath:loopCharacteristics", NS)
        if loop is None or not attr(loop, "inputCollection"):
            fail("a multi-instance marker has no uipath:loopCharacteristics inputCollection")
        if attr(mi, "isSequential") == "true":
            seq_stop |= stops_early(act, mi, parents, boundaries)
        else:
            par = True
    if not seq_stop:
        fail("expected a sequential multi-instance box that stops early (a completionCondition, or an error that "
             "leaves the loop)")
    if not par:
        fail("expected a parallel multi-instance box (one run per item, all at once)")


def require_fork_exits_safe(root, flows) -> None:
    """No path out of a joined parallel fork may stall its join.

    A parallel join waits for one token on each of its incoming flows. Each
    branch the fork opens is checked on its own:

    - A plain end event the branch can reach, by sequence flow or through an
      interrupting boundary, swallows the branch's token. Terminate and error
      end events end the instance, so they are safe.
    - An interrupting boundary path must merge back onto its own branch: if it
      reaches the join through a sibling branch or as an extra join input, the
      branch's own join input never delivers.
    - A non-interrupting boundary path adds a token while the branch's own
      token still reaches the join, so it may end separately, but it must not
      add a join input that only delivers when it fires.
    - A fork with more than one incoming flow waits for all of them, so a
      loop back into the fork itself stalls; every branch must close at the
      same join, and that join may have no more inputs than the fork has
      branches, or a branch's second flow into it never delivers.
    - A branch owns the nodes it reaches before the join. Any flow, a
      decision arm included, that runs into a sibling branch's nodes or past
      the join skips the branch's own join input. Join cardinality cannot see
      this: a decompiled `.goto('record')` from a rejection arm into the
      sibling branch leaves the join with as many inputs as the fork has
      outputs, yet the join waits forever.

    Nested fork/join pairs are tracked by depth.
    """
    succ: dict[str, list[str]] = {}
    incoming: dict[str, int] = {}
    for f in flows:
        succ.setdefault(attr(f, "sourceRef"), []).append(attr(f, "targetRef"))
        incoming[attr(f, "targetRef")] = incoming.get(attr(f, "targetRef"), 0) + 1
    interrupting: dict[str, list[str]] = {}
    non_interrupting: dict[str, list[str]] = {}
    for b in elements(root, "boundaryEvent"):
        kind = non_interrupting if attr(b, "cancelActivity") == "false" else interrupting
        kind.setdefault(attr(b, "attachedToRef"), []).append(attr(b, "id"))
    parallels = elements(root, "parallelGateway")
    joins = {attr(g, "id") for g in parallels if incoming.get(attr(g, "id"), 0) > 1}
    forks = [attr(g, "id") for g in parallels if len(succ.get(attr(g, "id"), [])) > 1]
    if not forks or not joins:
        fail("expected a parallel fork and join (the packing steps run in parallel)")
    plain_ends = {
        attr(e, "id") for e in elements(root, "endEvent")
        if e.find("bpmn:terminateEventDefinition", NS) is None
        and e.find("bpmn:errorEventDefinition", NS) is None
    }
    safe_ends = {attr(e, "id") for e in elements(root, "endEvent")} - plain_ends
    pred: dict[str, list[str]] = {}
    for src, targets in succ.items():
        for t in targets:
            pred.setdefault(t, []).append(src)
    for on, bids in interrupting.items():
        for b in bids:
            pred.setdefault(b, []).append(on)
    fork_set = set(forks)
    cap = len(forks) + 1

    def walk(stack, with_boundaries: bool):
        seen: set[tuple[str, int]] = set()
        entries: set[str] = set()  # sources whose flow closes the walk at its join
        closed: set[str] = set()  # the join(s) that close the walk
        while stack:
            node, depth, src = stack.pop()
            if node in joins:
                depth -= 1
                if depth == 0:
                    entries.add(src)
                    closed.add(node)
                    continue
            if (node, depth) in seen:
                continue
            seen.add((node, depth))
            if node in fork_set:
                depth = min(depth + 1, cap)
            nxt = list(succ.get(node, []))
            if with_boundaries:
                nxt += interrupting.get(node, [])
            stack.extend((n, depth, node) for n in nxt)
        return seen, entries, closed

    def feeds(closed, region):
        """Nodes in region with a path to one of the closing joins."""
        seen: set[str] = set()
        stack = list(closed)
        while stack:
            node = stack.pop()
            for p in pred.get(node, []):
                if p in region and p not in seen:
                    seen.add(p)
                    stack.append(p)
        return seen

    def beyond(starts, fork):
        """Nodes reachable after the join, stopping at the fork.

        A flow straight back into the fork fails on its own (the fork then
        waits for every incoming flow); stopping here only keeps that loop
        from marking the fork's own branches as past the join.
        """
        seen: set[str] = set()
        stack = list(starts)
        while stack:
            node = stack.pop()
            if node in seen or node == fork:
                continue
            seen.add(node)
            stack.extend(succ.get(node, []) + interrupting.get(node, []) + non_interrupting.get(node, []))
        return seen

    for fork in forks:
        if incoming.get(fork, 0) > 1:
            fail(f"parallel fork {fork} has {incoming[fork]} incoming flows and waits for all of them; "
                 "an extra flow into the fork, such as a loop-back or an unended handler, must go through a box before the fork, not into the fork itself")
        branches = []
        for first in succ[fork]:
            normal, own, _ = walk([(first, 1, fork)], False)
            branches.append((first, {n for n, _ in normal}, own))
        if not any(own for _, _, own in branches):
            continue
        regions = []
        for first, normal, own in branches:
            full, entries, closed = walk([(first, 1, fork)], True)
            region = {n for n, _ in full}
            past = sorted(region & (beyond(closed, fork) - closed) - safe_ends)
            if past:
                fail(f"branch {first} of fork {fork} runs past the join to {past} without passing it, so its "
                     "own join input never delivers; end that path with a terminate end event or keep it on "
                     "its own branch")
            stuck = sorted(region & plain_ends)
            if stuck:
                fail(f"a path out of parallel fork {fork} stops at plain end event(s) {stuck} while the join "
                     "waits; end it with a terminate end event or merge it back onto its own branch")
            foreign = sorted(entries - own)
            if foreign:
                fail(f"an error or timer path on branch {first} of fork {fork} reaches the join through {foreign} "
                     "instead of its own branch, so its own join input never delivers; merge it onto its own "
                     "branch before the join")
            for node, depth in sorted(full):
                for b in non_interrupting.get(node, []):
                    _, extra, _ = walk([(b, depth, node)], True)
                    added = sorted(extra - own)
                    if added:
                        fail(f"a non-interrupting path from {b} on fork {fork} feeds the join through {added}, "
                             "an input that only delivers when it fires; end it separately or merge it onto "
                             "its own branch")
            regions.append((first, region, closed))
        closing = set().union(*(c for _, _, c in regions))
        if len(closing) > 1:
            fail(f"branches of fork {fork} close at different joins {sorted(closing)}; a branch that reaches "
                 "another fork's join leaves its own join input undelivered")
        for join in closing:
            if incoming.get(join, 0) > len(succ[fork]):
                fail(f"join {join} has {incoming[join]} inputs but fork {fork} opens {len(succ[fork])} branches; "
                     "a branch with two flows into the join stalls it")
        for i, (first, region, closed) in enumerate(regions):
            for other, other_region, _ in regions[i + 1:]:
                shared = sorted(region & other_region & feeds(closed, region))
                if shared:
                    fail(f"branches {first} and {other} of fork {fork} both reach {shared} before the join; "
                         "a flow into a sibling branch skips its own join input, so the join waits forever. "
                         "Keep each branch's flows on its own branch or route them to the join")


def main() -> None:
    name = sys.argv[1]
    path, root = parse_bpmn(name)

    boxes = steps(root)
    # Two per-item boxes are a whole multi-instance request; others need three.
    min_boxes = 2 if "--multi-instance" in sys.argv else 3
    if len(boxes) < min_boxes:
        fail(f"expected at least {min_boxes} steps in {path}, found {len(boxes)}")
    for box in boxes:
        wired = wiring(root, box, draft=True)
        if wired:
            fail(f"step {label(box)!r} is wired ({wired}); the user asked to see the shape before it is built")
    if wiring_payloads(root):
        fail("an event or step carries a wired uipath:activity payload; the user asked to see the shape first")

    flows = one_or_more(root, "sequenceFlow")
    # A per-item shape needs no decision; every other shape routes on one.
    if "--multi-instance" not in sys.argv:
        # Only the fork-exits shape ("picking, packing, or both") may use an
        # inclusive gateway; every branching exclusive gateway needs a default.
        exclusive = elements(root, "exclusiveGateway")
        inclusive = elements(root, "inclusiveGateway") if "--fork-exits-safe" in sys.argv else []
        if not exclusive and not inclusive:
            fail("missing a bpmn:exclusiveGateway" + (" or bpmn:inclusiveGateway" if "--fork-exits-safe" in sys.argv else ""))
        out: dict[str, int] = {}
        for f in flows:
            out[attr(f, "sourceRef")] = out.get(attr(f, "sourceRef"), 0) + 1
        for g in exclusive:
            if out.get(attr(g, "id"), 0) > 1 and not attr(g, "default"):
                fail(f"exclusive gateway {attr(g, 'id')} branches without a default sequence flow")
        if not any(f.find("bpmn:conditionExpression", NS) is not None for f in flows):
            fail("no sequence flow carries a condition")
    require_sequence_integrity(root)
    require_di_for_visible_elements(root)

    if not os.path.isfile(os.path.join(os.path.dirname(path), "project.uiproj")):
        fail(f"project.uiproj missing beside {path}")

    if "--timer-start" in sys.argv:
        starts = one_or_more(root, "startEvent")
        if not any(s.find("bpmn:timerEventDefinition", NS) is not None for s in starts):
            fail("expected a timer start event (bpmn:timerEventDefinition on a startEvent)")

    if "--multi-instance" in sys.argv:
        require_multi_instance(root)
    if "--fork-exits-safe" in sys.argv:
        require_fork_exits_safe(root, flows)

    uip = shutil.which("uip")
    if not uip:
        fail("uip not found on PATH; cannot validate the skeleton")
    res = subprocess.run([uip, "maestro", "bpmn", "validate", path, "--output", "json"],
                         capture_output=True, text=True, timeout=45)
    try:
        data = json.loads(res.stdout).get("Data") or {}
    except ValueError:
        data = {}
    status = data.get("Status") or data.get("status")
    if status != "Valid":
        fail(f"uip maestro bpmn validate did not report Valid (exit {res.returncode}): {res.stdout[:400]}")

    print(f"OK: {path} is a validated shape with {len(boxes)} steps and no wiring")


if __name__ == "__main__":
    main()
