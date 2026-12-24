#!/usr/bin/env python3
"""Verify smoke_error targets the right entities: Create on NonExistentEntity,
Queries on FlowCodeEvalEntity. Closes the wrong-reason pass where an agent
builds a valid FlowCodeEvalEntity Create + 2 Queries and satisfies the loose
command_executed criteria.

Note: entity-binding check only; topology (parallel branch) is not parsed —
the prompt-driven shape plus entity split already blocks the common wrong-reason
paths. Add topology parsing if a live case slips through."""
import glob, json, sys

from df_entity import entity_name, plain_type
from df_flow_picker import binding_of

CREATE_ENTITY = "NonExistentEntity"
QUERY_ENTITY = "FlowCodeEvalEntity"


def entity_of(doc, node):
    """The entity a node names: a folder-scoped node through the `resource: entity`
    name binding its `folderEntityName` reads, else through `entity_name`."""
    detail = node.get("inputs", {}).get("detail", {}) or {}
    query = detail.get("queryParameters") or {}
    if query.get("entityScope") == "folder":
        b = binding_of(doc, query.get("folderEntityName")) or {}
        if str(b.get("resource", "")).lower() == "entity" and str(b.get("propertyAttribute", "")).lower() == "name":
            return b.get("default")
    return entity_name(detail)


for path in glob.glob("**/*.flow", recursive=True):
    with open(path) as f:
        doc = json.load(f)
    nodes = doc.get("nodes", [])
    error_creates = [n for n in nodes
                     if plain_type(n).endswith(".create-entity-record")
                     and entity_of(doc, n) == CREATE_ENTITY]
    good_queries = [n for n in nodes
                    if plain_type(n).endswith(".query-entity-records")
                    and entity_of(doc, n) == QUERY_ENTITY]

    if not error_creates:
        print(f"FAIL: {path} — no create-entity-record targeting {CREATE_ENTITY!r}",
              file=sys.stderr)
        continue
    if len(good_queries) < 2:
        print(f"FAIL: {path} — expected >=2 query nodes on {QUERY_ENTITY!r}, "
              f"found {len(good_queries)}", file=sys.stderr)
        continue

    print(f"OK: {path} — create on {CREATE_ENTITY}, "
          f"{len(good_queries)} query on {QUERY_ENTITY}")
    sys.exit(0)

print("FAIL: no .flow satisfies the error-path shape", file=sys.stderr)
sys.exit(1)
