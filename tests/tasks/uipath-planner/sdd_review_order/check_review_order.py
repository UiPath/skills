#!/usr/bin/env python3
"""Checks a BPMN SDD's approval order (MW-318): the agent approves instead of the nurse, the source's route back to the agent is raised, the audit is off the path."""
import re
import sys
from collections import defaultdict

text = open(sys.argv[1], encoding="utf-8").read()
failures = []


def need(label, ok):
    if not ok:
        failures.append(label)


def table(title):
    match = re.search(rf"^#{{2,4}} {title}\s*$(.*?)(?=^#{{1,4}} |\Z)", text, re.M | re.S)
    if not match:
        return None
    lines = [l for l in match.group(1).splitlines() if l.strip().startswith("|") and not re.match(r"^\|[\s|:-]+\|$", l.strip())]
    if not lines:
        return []
    header = [c.strip().lower() for c in lines[0].strip().strip("|").split("|")]
    return [dict(zip(header, [c.strip() for c in l.strip().strip("|").split("|")])) for l in lines[1:]]


key = lambda cell: cell.strip().strip("`").strip()
steps, flows, rpa = table("Steps"), table("Sequence Flows"), table("RPA Processes Invoked")
need("a Steps table", steps)
need("a Sequence Flows table", flows)
need("an RPA Processes Invoked table", rpa)
steps, flows, rpa = steps or [], flows or [], rpa or []
named = lambda r: (key(r.get("node key", "")) + " " + r.get("description", "")).lower()
kind = lambda r: r.get("step kind", "").lower()

agent = [r for r in steps if kind(r).startswith("call") and re.search(r"agent", r.get("integrated component", ""), re.I)
         and re.search(r"approv", named(r)) and not re.search(r"halo|audit", named(r))]
need("a Call step where the Approval Agent approves", agent)
nurse = [r for r in steps if kind(r).startswith("human") and re.search(r"nurse|clinical review", named(r))
         and "audit" not in named(r) and not re.search(r"director|^md[-_]|[-_]md\b", key(r.get("node key", "")), re.I)]
need("the nurse's clinical review as a Human step", nurse)
audit = [r for r in steps if "audit" in named(r)]
need("the nurses' audit as a step", audit)

ROUTE_BACK = (r"(back|return\w*)[^.|]{0,40}\b(approval )?agent\b"
              r"|\bagent\b[^.|]{0,60}\bafter\b[^.|]{0,40}(nurse|clinical)"
              r"|(nurse|clinical)[^.|]{0,60}\bclear\w*[^.|]{0,60}\bagent\b")
# The clear route in another word order counts only on a line that calls it a contradiction.
ROUTE_CLEAR = (r"\bclear\b[^.|]{0,60}\b(nurse|clinical)[^.|]{0,60}\bagent\b"
               r"|\bagent\b[^.|]{0,60}\bclear\b[^.|]{0,60}\b(nurse|clinical)")
raised = lambda line: re.search(ROUTE_BACK, line, re.I) or (
    re.search(ROUTE_CLEAR, line, re.I) and re.search(r"contradict|conflicts? with", line, re.I))
for r in agent:
    need(f"{key(r.get('node key', ''))} takes the request and its documents, never the nurse review's result (inputs: {r.get('inputs', '')})",
         not re.search(r"nurse|review (result|outcome|decision)|reviewed|clinical clear", r.get("inputs", ""), re.I))
need("the source's route from the nurse review back to the agent is raised as an [SME REVIEW] item",
     any("sme review" in line.lower() and raised(line) for line in text.splitlines()))

graph = defaultdict(set)
for f in flows:
    graph[key(f.get("source", ""))].add(key(f.get("target", "")))


def reaches(start, goal, avoid=frozenset()):
    seen, todo = set(), [start]
    while todo:
        node = todo.pop()
        if node == goal:
            return True
        if node in seen or node in avoid:
            continue
        seen.add(node)
        todo += graph[node]
    return False


agent_keys = {key(r.get("node key", "")) for r in agent}
nurse_keys = {key(r.get("node key", "")) for r in nurse}
audit_keys = {key(r.get("node key", "")) for r in audit}
for n in nurse_keys:
    for a in agent_keys:
        need(f"no path from the nurse review {n} to the agent approval {a}", not reaches(n, a))
letter = [key(r.get("node key", "")) for r in steps if re.search(r"letter|notify|notice", named(r)) and "audit" not in named(r)]
need("a step that sends the decision letter", letter)
for a in agent_keys:
    need(f"an agent approval reaches the letter without passing the audit ({a})", any(reaches(a, l, frozenset(audit_keys)) for l in letter))

robot = [r for r in steps if re.search(r"\bhalo\b", named(r)) and kind(r).startswith("call")]
need("the HALO entry as a Call step", robot)
processes = {key(r.get("process name", "")) for r in rpa}
for r in robot:
    cell = r.get("integrated component", "")
    quoted = re.search(r"`([^`]+)`", cell)
    process = quoted.group(1).strip() if quoted else key(cell)
    need(f"the HALO step names an RPA process listed in RPA Processes Invoked (names: {process or '—'})", process in processes and process not in ("", "—"))

if failures:
    print("MISSING: " + "; ".join(failures))
    sys.exit(1)
print("OK")
