#!/usr/bin/env python3
"""Inline agent + Data Fabric entities check.

Validates:
  1. Flow has a `uipath.agent.autonomous` node whose `inputs.source`
     matches the sub-folder UUID of the inline agent under the flow
     project.
  2. Flow has exactly one
     `uipath.agent.resource.context.datafabricentityset` node whose
     `inputs.source` matches the sub-folder name of the entity set
     under `<inline-agent-uuid>/resources/`.
  3. Edge wires agent.context -> entities.input.
  4. That sub-folder's resource.json is the agent's entity set:
       - $resourceType == "context"
       - contextType == "datafabricentityset"
       - entitySet is a list of 1 to 5 entities
       - one entity is named "Ticket" and has a key to bind it by
         (`referenceKey`, or `id` when there is none)
  5. The solution authors that entity: one
     `resources/solution_folder/entity/**/Ticket.json` under the
     solution, with a `Subject` column, whose resource key is the key
     the entity set binds `Ticket` by.
"""

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.inline_wiring import (  # noqa: E402
    main_flow_path,
    assert_edge,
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
MAX_ENTITIES = 5


def solution_entity(solution_dir: Path) -> tuple[Path, str, list[str]]:
    """The entity the solution authors: its resource file, key and column names."""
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
    columns = [f.get("Name") for f in document.get("Fields") or [] if isinstance(f, dict)]
    return paths[0], key, [c for c in columns if isinstance(c, str)]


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
    if EXPECTED_COLUMN.lower() not in [c.lower() for c in columns]:
        sys.exit(
            f"FAIL: the solution's {EXPECTED_ENTITY_NAME!r} entity has no {EXPECTED_COLUMN!r} column, "
            f"got {columns!r} ({entity_path})"
        )
    if binding_key(ticket).lower() != entity_key.lower():
        sys.exit(
            f"FAIL: the entity set binds {EXPECTED_ENTITY_NAME!r} by {binding_key(ticket)!r}, but the "
            f"entity the solution authors has the key {entity_key!r} ({entity_path}). Record the "
            f"solution's entity with `uip maestro registry prepare --entity {EXPECTED_ENTITY_NAME}` "
            "from the Flow project folder."
        )
    print(
        f"OK: the solution authors {EXPECTED_ENTITY_NAME!r} with a {EXPECTED_COLUMN!r} column, "
        f"and the entity set binds it by that entity's key"
    )


if __name__ == "__main__":
    main()
