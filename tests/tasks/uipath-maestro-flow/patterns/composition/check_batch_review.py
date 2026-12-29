#!/usr/bin/env python3
"""Grades batch-ai composed with ai-decision-human-review: inside one loop body,
an agent decides, a confidence gate auto-applies, a person reviews the rest, both
routes reach one apply step, and a failure or rejection moves on to the next item
instead of ending the run."""

from __future__ import annotations

import functools
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from _shared.flow_graph import CONTINUE_PORT, CONTROL, DECISION, LOOP, SWITCH, fail, load_graph  # noqa: E402

ERROR_PORT = "error"
SCRIPT = "core.action.script"


def moves_on(g, edge, loop: str) -> bool:
    return (edge["targetNodeId"] == loop and edge.get("targetPort") == CONTINUE_PORT) or g.continues(edge["targetNodeId"], loop)


def top_level(items: str) -> list[str]:
    """``items`` split on the commas outside any brackets."""
    parts, depth, start = [], 0, 0
    for i, ch in enumerate(items):
        depth += (ch in "([{") - (ch in ")]}")
        if ch == "," and depth == 0:
            parts.append(items[start:i])
            start = i + 1
    parts.append(items[start:])
    return [p.strip() for p in parts if p.strip()]


WRITE = r"(?:[-+*/%&|^]|\*\*|<<|>>>?|&&|\|\||\?\?)?=(?![=>])"
# The task's "less than 80% sure goes to review": c < 0.8 or c >= 0.8, either operand order.
BAR = r"(?<![\w.])0?\.80*(?![\w.])"


def changes(code: str, name: str) -> bool:
    """``code`` writes to ``name`` other than its ``const`` binding, or hands it to
    ``Object.assign``/``defineProperty``/``Reflect.set``."""
    rest = re.sub(rf"\bconst\s+{re.escape(name)}\s*=", "", code)
    return re.search(
        rf"(?<![\w$.]){re.escape(name)}\s*{WRITE}"
        rf"|\b(?:Object\.(?:assign|defineProperty|defineProperties)|Reflect\.set)\(\s*{re.escape(name)}(?![\w$])",
        rest,
    ) is not None


def at_80(g, gate: str, step: str) -> bool:
    """``gate`` compares ``step``'s confidence with 80%: below it is low, 80% is not."""
    score = rf"\$?{g.subject_pattern(step, gate).pattern}(?:\.output)?\.confidence"
    return re.search(rf"{score}\s*(?:<|>=)\s*{BAR}|{BAR}\s*(?:>|<=)\s*{score}", g.text(gate)) is not None


def passes_confidence(script: str, agent: str) -> bool:
    """``script`` may check the agent's output, then ends in its only ``return``:
    the output itself, a spread of it no later key overrides, or an object whose
    ``confidence`` is the agent's own (``const`` names, nothing writes to one)."""
    code = re.sub(r"/\*.*?\*/|//[^\n]*", "", script, flags=re.S)
    code = re.sub(r"\[\s*['\"]confidence['\"]\s*\]", ".confidence", code)
    out = f"$vars.{agent.rsplit('/', 1)[-1]}.output"

    def bound(value: str) -> list[str]:
        return re.findall(rf"\bconst\s+(\w+)\s*=\s*{re.escape(value)}\s*;", code)

    outputs = {out, *bound(out)}
    scores = {o + ".confidence" for o in outputs} | set(bound(out + ".confidence")) | {
        "confidence" for names, source in re.findall(r"\bconst\s*\{([^}]*)\}\s*=\s*([\w$.]+)\s*;", code)
        if source in outputs and "confidence" in top_level(names)
    }
    end = re.search(r"\breturn\s+(.*)", code.rstrip().removesuffix(";"), re.S)
    one_return = len(re.findall(r"\breturn\b", code)) == 1
    assigns = re.search(rf"\.confidence\s*({WRITE}|\+\+|--)|(\+\+|--|\bdelete)\s*[\w$.]+\.confidence\b", code)
    if not end or not one_return or assigns or any(changes(code, o) for o in outputs):
        return False
    value, decides = end.group(1).rstrip(), False
    if value in outputs:
        return True
    for prop in top_level(value[1:-1]) if value.startswith("{") and value.endswith("}") else []:
        if prop.startswith("..."):
            decides = prop[3:].strip() in outputs
        elif re.match(r"\.?['\"]?confidence['\"]?\s*(:|$)", prop):
            decides = prop.split(":", 1)[-1].strip() in scores
        elif prop.startswith(("[", ".")):  # a computed key may override the confidence
            decides = False
    return decides


def only_control_between(g, source: str, target: str, blocked, status: bool = False) -> bool:
    """Every step between ``source`` and ``target`` is routing (or, with ``status``,
    a status script), so no route has an apply step of its own before they meet."""
    between = {n for n in g.reachable(source, blocked) if g.reaches(n, target, blocked)} - {target}
    return all(g.type_of(n).startswith(CONTROL) or (status and status_of(g, n) is not None) for n in between)


LITERAL = r"'[^'\\]*'|\"[^\"\\]*\"|-?\d+(?:\.\d+)?|true|false|null"


def same_quotes(literal: str) -> str:
    """``literal`` with a double-quoted string written single-quoted; other types keep their form."""
    return f"'{literal[1:-1]}'" if literal.startswith('"') else literal


@functools.cache
def status_of(g, node_id: str) -> str | None:
    """The literal a script step only returns (``return 'ready';``), when neither its
    id, its label nor that literal names an apply or a placeholder; otherwise None."""
    if g.type_of(node_id) != SCRIPT:
        return None
    code = re.sub(r"/\*.*?\*/|//[^\n]*", "", script_of(g, node_id), flags=re.S)
    found = re.fullmatch(rf"\s*return\s+({LITERAL})\s*;?\s*", code)
    named = json.dumps([node_id, (g.nodes[node_id].get("display") or {}).get("label"), found and found.group(1)])
    if not found or re.search(r"apply|applied|todo|placeholder", named, re.I):
        return None
    return same_quotes(found.group(1))


def after(g, node_id: str, values: frozenset) -> frozenset:
    """``values`` (variable, literal) once ``node_id`` ran: a literal update, or a status
    script's own output, sets the variable; any other write makes the value unknown."""
    known, literal = dict(values), status_of(g, node_id)
    for update in ((g.flow.get("variables") or {}).get("variableUpdates") or {}).get(node_id, []):
        expression = str((update.get("expression") or {}).get("expression", "")).strip()
        if re.fullmatch(LITERAL, expression):
            known[update.get("variableId")] = same_quotes(expression)
        elif literal is not None and expression == f"$vars.{node_id}.output":
            known[update.get("variableId")] = literal
        else:
            known.pop(update.get("variableId"), None)
    return frozenset(known.items())


STATUS_TEST = re.compile(rf"\s*(?:\$vars\.(\w+)\s*([!=]==?)\s*({LITERAL})|({LITERAL})\s*([!=]==?)\s*\$vars\.(\w+))\s*")


def status_port(g, node_id: str, values: frozenset) -> str | None:
    """The port a decision ``$vars.<v> === <literal>`` (``==``, ``!==``, ``!=``,
    either order) takes when ``values`` knows ``<v>``; None when it cannot tell."""
    inputs = g.nodes.get(node_id, {}).get("inputs") or {}
    test = STATUS_TEST.fullmatch(str(inputs.get("expression", ""))) if g.type_of(node_id) == DECISION else None
    if not test:
        return None
    var, op, literal = test.group(1, 2, 3) if test.group(1) else test.group(6, 5, 4)
    known = dict(values)
    if var not in known:
        return None
    return "true" if (known[var] == same_quotes(literal)) == op.startswith("=") else "false"


def status_walk(g, starts, blocked=()) -> set:
    """(node, values) states reachable from ``starts``, following at each decision
    only the port ``status_port`` picks when it can tell."""
    seen, frontier = set(starts), list(starts)
    while frontier:
        node, values = frontier.pop()
        port = status_port(g, node, values)
        for e in g.edges_from(node, port):
            if e.get("targetPort") == CONTINUE_PORT or e["targetNodeId"] in blocked:
                continue
            state = (e["targetNodeId"], after(g, e["targetNodeId"], values))
            if state not in seen:
                seen.add(state)
                frontier.append(state)
    return seen


def scripts_after(g, body, agent: str, people) -> list[str]:
    """Script steps in ``body`` reachable from ``agent`` with no human task on the way."""
    return [s for s in g.reachable(agent, blocked=people) if s in body and g.type_of(s) == SCRIPT]


def script_of(g, node_id: str) -> str:
    return str((g.nodes[node_id].get("inputs") or {}).get("script", ""))


def main() -> None:
    g = load_graph()
    reason = "no loop body holds an agent, a confidence gate and a human task together"

    for loop in g.ids(LOOP):
        body = {n for n in g.nodes if g.inside(n, loop)}
        agents = [a for a in g.agents() if a in body]
        people = [p for p in g.hitl() if p in body]
        gated = [
            (a, n) for a in agents for n in g.ids(DECISION, SWITCH) if n in body
            for s in [a] + [
                s for s in scripts_after(g, body, a, people)
                if g.reaches(s, n, blocked=people)
                and passes_confidence(script_of(g, s), a) and at_80(g, n, s)
            ]
            if g.thresholds(n, s) and g.routes_low(n, people, s)
        ]
        rejected = [
            f"{n} reads {s}, which does not return {a}'s confidence unchanged" if not passes_confidence(script_of(g, s), a)
            else f"{n} reads {s}'s confidence but does not send below 80% to review and 80% on"
            for a in agents for n in g.ids(DECISION, SWITCH) if n in body
            for s in scripts_after(g, body, a, people)
            if g.thresholds(n, s)
            and not (passes_confidence(script_of(g, s), a) and at_80(g, n, s))
        ]
        if people and rejected and not gated:
            reason = rejected[0]
        if not (gated and people):
            continue

        agent = gated[0][0]
        gates = [n for a, n in gated if a == agent]
        errors = g.edges_from(agent, ERROR_PORT)
        if not errors or not all(moves_on(g, e, loop) for e in errors):
            fail(f"{agent}'s failure is unwired, leaves the loop, or ends the run: one failed item stops the batch")

        # One apply step both routes reach. A route may record something first,
        # but at least one route must reach it with nothing but routing between,
        # or each route has an apply step of its own. Status scripts may also sit
        # between when, following the literals they set, the confident route and
        # a review outcome still reach that step.
        everywhere = status_walk(g, [(loop, frozenset())])
        confident = {n for n, _ in status_walk(g, [s for s in everywhere if s[0] in gates], people)}
        outcomes_reach = {
            id(e): {n for n, _ in status_walk(g, [(t, after(g, t, v)) for n, v in everywhere if n == p])}
            for p in people for e in g.edges_from(p) if e["sourcePort"] != ERROR_PORT for t in [e["targetNodeId"]]
        }
        shared = [
            n for n in body - set(people) - set(gates) - {agent}
            if not g.type_of(n).startswith(CONTROL)
            and any(g.reaches(gate, n, blocked=people) for gate in gates)
            and any(g.reaches(p, n) for p in people)
            and (any(only_control_between(g, gate, n, people) for gate in gates)
                 or any(only_control_between(g, p, n, ()) for p in people)
                 or (status_of(g, n) is None and n in confident and any(n in r for r in outcomes_reach.values())
                     and any(only_control_between(g, gate, n, people, status=True) for gate in gates)))
        ]
        if not shared:
            fail("no single step in the loop body is reached by both the confident route and the reviewer's approval")

        for p in people:
            outcomes = [e for e in g.edges_from(p) if e["sourcePort"] != ERROR_PORT]
            if not outcomes or not all(moves_on(g, e, loop) for e in outcomes):
                fail(f"a review outcome of {p} leaves the loop or ends the run instead of moving on to the next item")
            skips = [
                e for e in outcomes
                if (e["targetNodeId"] == loop and e.get("targetPort") == CONTINUE_PORT)
                or (e["targetNodeId"] not in shared and not set(shared) & g.reachable(e["targetNodeId"]))
                or not set(shared) & outcomes_reach[id(e)]
            ]
            if not skips:
                fail(f"every review outcome of {p} reaches {shared[0]}: a rejected item is still applied")

        print(f"PASS: loop {loop} decides with {agent}, reviews with {people[0]}, applies at {shared[0]}")
        return

    fail(reason)


if __name__ == "__main__":
    main()
