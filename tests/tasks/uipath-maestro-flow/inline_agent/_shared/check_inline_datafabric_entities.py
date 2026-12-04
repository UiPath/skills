#!/usr/bin/env python3
"""Inline agent + Data Fabric entities check.

The flow passes its `question` to the inline agent and returns the agent's
`answer`, and the agent's entity set binds `Ticket` by the key of the entity
the solution authors.
"""

import json
import os
import re
import sys
from pathlib import Path
from typing import Iterator

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.inline_wiring import (  # noqa: E402
    main_flow_path,
    assert_edge,
    assert_inline_agent_definition,
    find_autonomous_agent_node,
    find_inline_resource,
    find_resource_node,
    load_json,
    resolve_inline_agent_dir,
    resolve_resource_source,
)

FLOW_PATH = main_flow_path(Path(os.getcwd()) / "TicketDeskSol" / "TicketDesk" / "TicketDesk.flow")
ENTITY_SET_NODE_TYPE = "uipath.agent.resource.context.datafabricentityset"
UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")

EXPECTED_ENTITY_NAME = "Ticket"
EXPECTED_COLUMN = "Subject"
# What `uip df entities create --local` stores for STRING, MULTILINE_TEXT and MULTILINE_MAX.
TEXT_SQL_TYPES = {"NVARCHAR", "MULTILINE", "MULTILINE_MAX"}
MAX_ENTITIES = 5
FLOW_INPUT = "question"
FLOW_OUTPUT = "answer"


def solution_entity(solution_dir: Path) -> tuple[Path, str, dict[str, str | None]]:
    """The entity the solution authors: its resource file, key, and each column's SQL type by name."""
    paths = [
        p
        for p in solution_dir.glob(f"resources/solution_folder/entity/**/{EXPECTED_ENTITY_NAME}.json")
        if "node_modules" not in p.parts
    ]
    if len(paths) != 1:
        sys.exit(
            f"FAIL: expected the solution to author one {EXPECTED_ENTITY_NAME!r} entity "
            f"(resources/solution_folder/entity/**/{EXPECTED_ENTITY_NAME}.json under "
            f"{solution_dir.name}), found {[str(p) for p in paths]}"
        )
    resource = load_json(paths[0]).get("resource") or {}
    key = resource.get("key")
    try:
        document = json.loads((resource.get("spec") or {}).get("resourceJson") or "{}")
    except ValueError:
        document = {}
    if not isinstance(key, str) or not key.strip():
        key = document.get("Id") if isinstance(document.get("Id"), str) else ""
    columns: dict[str, str | None] = {}
    for field in document.get("Fields") or []:
        if not isinstance(field, dict) or not isinstance(field.get("Name"), str):
            continue
        sql_type = field.get("SqlType")
        sql_name = sql_type.get("Name") if isinstance(sql_type, dict) else None
        columns[field["Name"]] = sql_name if isinstance(sql_name, str) else None
    return paths[0], key, columns


def declared_variable(flow: dict, direction: str, name: str) -> dict:
    """The flow variable `name` declared in `direction`, as a string."""
    globals_ = (flow.get("variables") or {}).get("globals") or []
    declared = [v for v in globals_ if isinstance(v, dict) and v.get("direction") == direction]
    match = next((v for v in declared if str(v.get("id") or "").lower() == name), None)
    kind = "input" if direction == "in" else "output"
    if match is None:
        sys.exit(f"FAIL: the flow declares no {kind} {name!r}, got {[v.get('id') for v in declared]!r}")
    if match.get("type") != "string":
        sys.exit(f"FAIL: the flow's {kind} {name!r} must be a string, got {match.get('type')!r}")
    return match


RESOURCE_NODE_PREFIX = "uipath.agent.resource."
_QUOTED = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'')
_TEMPLATE = re.compile(r"`(?:\\.|[^`\\])*`")
# A variable may be read whole or through a member (`$vars.reply.trim()`); a node id matches too and has no update.
_VARIABLE = re.compile(r"\$vars\.([\w$]+)")


def expression_code(value: object) -> str:
    """The code of a stored expression with its string literals emptied; "" for a literal value.

    Takes the three stored forms: `{type, expression}`, `=js:<code>` and a bare
    literal. A reference inside quotes is text, not a read; a template literal
    keeps only its `${...}` parts.
    """
    if isinstance(value, dict):
        value = value.get("expression")
        if not isinstance(value, str):
            return ""
    elif isinstance(value, str) and value.startswith("="):
        value = value[4:] if value.startswith("=js:") else value[1:]
    else:
        return ""
    code = _QUOTED.sub('""', value)
    return _TEMPLATE.sub(lambda m: " ".join(re.findall(r"\$\{([^}]*)\}", m.group(0))), code)


def paths_to(flow: dict, target: str) -> Iterator[list[str]]:
    """Each simple path of node ids from a trigger to `target`, `target` left out, one at a time.

    Resource edges do not count. Lazy, so a caller that stops at the first
    failing path never builds the rest.
    """
    types = {n.get("id"): str(n.get("type") or "") for n in flow.get("nodes", [])}
    following: dict[str, list[str]] = {}
    for edge in flow.get("edges") or []:
        source, to = edge.get("sourceNodeId"), edge.get("targetNodeId")
        if types.get(to, "").startswith(RESOURCE_NODE_PREFIX):
            continue
        following.setdefault(source, []).append(to)

    def walk(node: str, path: list[str]) -> Iterator[list[str]]:
        if node == target:
            yield path
            return
        for nxt in following.get(node, []):
            if nxt not in path and nxt != node:
                yield from walk(nxt, path + [node])

    for node_id, node_type in types.items():
        if node_type.startswith("core.trigger."):
            yield from walk(node_id, [])


def reads_source(
    flow: dict, value: object, ran: list[str], source: re.Pattern, visible: int | None = None
) -> bool:
    """True when `value` reads `source`, given the nodes that `ran`, in order, before it is evaluated.

    Group 1 of `source` is the id of the node that produces the value, and a
    match counts only when that node ran: on a path that skips it, or that
    starts at another trigger, there is nothing to read. A flow variable is followed to
    its last update among the first `visible` nodes of `ran` (all of them by
    default), and no further: an update on another branch never reached this
    point.
    """
    code = expression_code(value)
    if any(m.group(1) in ran for m in source.finditer(code)):
        return True
    updates = (flow.get("variables") or {}).get("variableUpdates") or {}
    visible = len(ran) if visible is None else visible
    for variable in set(_VARIABLE.findall(code)):
        for index in range(visible - 1, -1, -1):
            assigned = [
                u.get("expression")
                for u in updates.get(ran[index]) or []
                if isinstance(u, dict) and u.get("variableId") == variable
            ]
            if assigned:
                # A node's update sees its own output, and variables as they stood before the node.
                if reads_source(flow, assigned[-1], ran[: index + 1], source, visible=index):
                    return True
                break
    return False


def on_every_path(flow: dict, target: str, value: object, source: re.Pattern) -> list[str] | bool:
    """True when `value` reads `source` on every path to `target`; the first failing path; False for no path."""
    reached = False
    for path in paths_to(flow, target):
        reached = True
        if not reads_source(flow, value, path, source):
            return path
    return reached


def assert_question_reaches_agent(flow: dict, question: dict, agent_node: dict, agent: dict) -> None:
    """The agent takes the trigger's `question`, directly or through a variable, and a prompt interpolates it."""
    # The trigger that declares the question; a flow that names none may read it from any trigger.
    declared = question.get("triggerNodeId")
    triggers = [declared] if isinstance(declared, str) else [
        n.get("id") for n in flow.get("nodes", []) if str(n.get("type") or "").startswith("core.trigger.")
    ]
    from_trigger = re.compile(
        r"\$vars\.(%s)\.output\.%s(?![\w$])"
        % ("|".join(re.escape(t) for t in triggers if isinstance(t, str)), re.escape(question["id"]))
    )
    if next(paths_to(flow, agent_node["id"]), None) is None:
        sys.exit(f"FAIL: no path leads from the trigger to agent node {agent_node['id']!r}; the flow never runs it")
    variables = (agent_node.get("inputs") or {}).get("agentInputVariables") or []
    bound = [
        v["id"]
        for v in variables
        if isinstance(v, dict)
        and isinstance(v.get("id"), str)
        and on_every_path(flow, agent_node["id"], v.get("binding"), from_trigger) is True
    ]
    if not bound:
        sys.exit(
            f"FAIL: no agent input is bound to the trigger's {FLOW_INPUT!r} "
            f"(inputs.agentInputVariables: {variables!r}). Pass it with "
            f"`inputs: {{ {FLOW_INPUT}: input('{FLOW_INPUT}') }}`."
        )
    contents = [m.get("content") for m in agent.get("messages") or [] if isinstance(m, dict)]
    tokens = [re.compile(r"\{\{\s*input\.%s\s*\}\}" % re.escape(name)) for name in bound]
    if not any(isinstance(c, str) and t.search(c) for c in contents for t in tokens):
        sys.exit(
            f"FAIL: the agent takes {bound!r} but no prompt interpolates it "
            f"(`{{{{input.{FLOW_INPUT}}}}}`), so the question never reaches the model"
        )
    print(f"OK: the trigger's {FLOW_INPUT!r} is bound to agent input {bound[0]!r} and a prompt interpolates it")


def assert_answer_from_agent(flow: dict, agent_node: dict) -> None:
    """Every End the flow can reach returns `answer` from the agent's output, on every path to it."""
    if not (agent_node.get("inputs") or {}).get("agentOutputVariables"):
        sys.exit("FAIL: the agent declares no output (`returns`), so it has no answer to return")
    from_agent = re.compile(r"\$vars\.(%s)\.output(?![\w$])" % re.escape(agent_node["id"]))
    reached = 0
    for end in flow.get("nodes", []):
        if end.get("type") != "core.control.end":
            continue
        if next(paths_to(flow, end.get("id")), None) is None:
            continue
        reached += 1
        outputs = {str(name).lower(): output for name, output in (end.get("outputs") or {}).items()}
        if FLOW_OUTPUT not in outputs:
            sys.exit(f"FAIL: End {end.get('id')!r} maps no {FLOW_OUTPUT!r}; a run that ends there returns none")
        output = outputs[FLOW_OUTPUT]
        source = output.get("source") if isinstance(output, dict) else output
        failing = on_every_path(flow, end.get("id"), source, from_agent)
        if failing is not True:
            sys.exit(
                f"FAIL: End {end.get('id')!r} maps {FLOW_OUTPUT!r} from {json.dumps(source)}, which on the path "
                f"{' -> '.join(failing)} does not read an answer the agent produced "
                f"($vars.{agent_node['id']}.output…); a constant, unset or skipped answer is not read from ticket records"
            )
    if not reached:
        sys.exit("FAIL: the flow reaches no End node, so it returns no answer")
    print(f"OK: every End the flow reaches maps {FLOW_OUTPUT!r} from the agent's output")


def binding_key(entity: dict) -> str:
    """The key pack binds an entity by: referenceKey, or id when there is none."""
    key = entity.get("referenceKey")
    if key is None:
        key = entity.get("id")
    return key.strip() if isinstance(key, str) else ""


def main() -> None:
    flow = load_json(FLOW_PATH)
    agent_node = find_autonomous_agent_node(flow)
    entity_nodes = [n for n in flow.get("nodes", []) if n.get("type") == ENTITY_SET_NODE_TYPE]
    if len(entity_nodes) != 1:
        sys.exit(
            f"FAIL: expected exactly one {ENTITY_SET_NODE_TYPE} node (an agent takes one "
            f"entity set), found {len(entity_nodes)}"
        )
    entities_node = find_resource_node(flow, node_type_prefix=ENTITY_SET_NODE_TYPE)
    print(f"OK: flow has {agent_node['type']} and {entities_node['type']} nodes")

    agent_source = (agent_node.get("inputs") or {}).get("source")
    if not isinstance(agent_source, str) or not UUID_RE.match(agent_source):
        sys.exit(
            f"FAIL: {agent_node['type']} inputs.source must be a UUID matching "
            f"the inline agent's sub-folder name, got {agent_source!r}"
        )
    agent_dir = resolve_inline_agent_dir(FLOW_PATH, agent_node)
    if agent_dir.name != agent_source:
        sys.exit(
            f"FAIL: inputs.source UUID {agent_source!r} does not match "
            f"the inline agent sub-folder name {agent_dir.name!r}"
        )
    print(f"OK: autonomous node inputs.source={agent_source!r} matches inline agent sub-folder")

    agent = assert_inline_agent_definition(agent_dir)
    question = declared_variable(flow, "in", FLOW_INPUT)
    declared_variable(flow, "out", FLOW_OUTPUT)
    edges = flow.get("edges") or []
    if not any(e.get("targetNodeId") == agent_node["id"] and e.get("targetPort") == "input" for e in edges):
        sys.exit(f"FAIL: agent node {agent_node['id']!r} has no incoming edge on 'input'; the flow never runs it")
    if not any(e.get("sourceNodeId") == agent_node["id"] and e.get("sourcePort") == "success" for e in edges):
        sys.exit(f"FAIL: agent node {agent_node['id']!r} has no outgoing edge on 'success'; nothing follows it")
    assert_question_reaches_agent(flow, question, agent_node, agent)
    assert_answer_from_agent(flow, agent_node)

    assert_edge(
        flow,
        source_id=agent_node["id"],
        source_port="context",
        target_id=entities_node["id"],
        target_port="input",
    )
    print("OK: agent 'context' handle is wired to the entities node's 'input' handle")

    entities_source = resolve_resource_source(entities_node)
    resource_path, resource = find_inline_resource(
        agent_dir,
        lambda d: d.get("$resourceType") == "context" and d.get("contextType") == "datafabricentityset",
        description="Data Fabric entity set",
    )
    if resource_path.parent.name != entities_source:
        sys.exit(
            f"FAIL: entities node inputs.source {entities_source!r} does not match "
            f"the resource sub-folder name {resource_path.parent.name!r}"
        )
    print(
        f"OK: entities node inputs.source={entities_source!r} matches resource sub-folder "
        f"({resource_path.relative_to(Path(os.getcwd()))})"
    )

    entity_set = resource.get("entitySet")
    if not isinstance(entity_set, list) or not 1 <= len(entity_set) <= MAX_ENTITIES:
        sys.exit(
            f"FAIL: resource.json entitySet must list 1 to {MAX_ENTITIES} entities, got {entity_set!r}"
        )
    ticket = next(
        (e for e in entity_set if isinstance(e, dict) and e.get("name") == EXPECTED_ENTITY_NAME),
        None,
    )
    if ticket is None:
        names = [e.get("name") if isinstance(e, dict) else e for e in entity_set]
        sys.exit(f"FAIL: entitySet has no entity named {EXPECTED_ENTITY_NAME!r}, got {names!r}")
    if not binding_key(ticket):
        sys.exit(
            f"FAIL: entity {EXPECTED_ENTITY_NAME!r} has no key to bind it by "
            f"(referenceKey, or id when there is none): {ticket!r}"
        )
    print(
        f'OK: resource.json is $resourceType="context", contextType="datafabricentityset", '
        f"with {len(entity_set)} entit{'y' if len(entity_set) == 1 else 'ies'} including "
        f"{EXPECTED_ENTITY_NAME!r} bound by {binding_key(ticket)!r}"
    )

    entity_path, entity_key, columns = solution_entity(FLOW_PATH.parent.parent)
    column_types = {name.lower(): sql for name, sql in columns.items()}
    if EXPECTED_COLUMN.lower() not in column_types:
        sys.exit(
            f"FAIL: the solution's {EXPECTED_ENTITY_NAME!r} entity has no {EXPECTED_COLUMN!r} column, "
            f"got {sorted(columns)!r} ({entity_path})"
        )
    if column_types[EXPECTED_COLUMN.lower()] not in TEXT_SQL_TYPES:
        sys.exit(
            f"FAIL: the {EXPECTED_COLUMN!r} column of {EXPECTED_ENTITY_NAME!r} must be text "
            f"(SqlType {sorted(TEXT_SQL_TYPES)!r}), got {column_types[EXPECTED_COLUMN.lower()]!r} ({entity_path})"
        )
    if binding_key(ticket).lower() != entity_key.lower():
        sys.exit(
            f"FAIL: the entity set binds {EXPECTED_ENTITY_NAME!r} by {binding_key(ticket)!r}, but the "
            f"entity the solution authors has the key {entity_key!r} ({entity_path}). Record the "
            f"solution's entity with `uip maestro registry prepare --entity {EXPECTED_ENTITY_NAME} "
            "--resource-source local` "
            "from the Flow project folder."
        )
    print(
        f"OK: the solution authors {EXPECTED_ENTITY_NAME!r} with a text {EXPECTED_COLUMN!r} column, "
        f"and the entity set binds it by that entity's key"
    )


if __name__ == "__main__":
    main()
