#!/usr/bin/env python3
"""The workflow opens in Studio Web as authored: it lives in a solution, and
every connector activity carries what the designer and the solution need.

    check_studio_web_ready.py <project>

- The project sits in a solution and the `.uipx` lists it.
- Every connector activity (IntSvc / IntSvcEvent) has a GUID
  `metadata.uiPathActivityTypeId` (not the `111d59b7` fallback), the same id in
  `connectionId` and `connectionResourceId`, and an `objectName`.
- `bindings_v2.json` next to the workflow has a Connection binding for each
  connection, and an entity binding for each folder entity picked.
- The solution has the connection's catalogue resource, its debug overwrite
  in `userProfile/*/debug_overwrites.json`, and an entity resource for each
  folder entity picked (`uip api-workflow bindings sync`, then
  `uip solution resources refresh --solution-folder <solution>`).
"""
import glob
import json
import os
import re
import sys

from df_workflow import fail, find_workflow, load, ok, solution_root, walk_activities, _essential

GUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)


def read_json(path: str):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def main() -> None:
    project = sys.argv[1]
    path = find_workflow(project)
    workflow = load(path)
    problems: list[str] = []

    root = solution_root(path)
    if not root:
        fail(f"{path} is not inside a solution (no .uipx above it); Studio Web opens API workflows from a solution")
    uipx = read_json(glob.glob(os.path.join(root, "*.uipx"))[0]) or {}
    rel = os.path.relpath(os.path.join(os.path.dirname(os.path.abspath(path)), "project.uiproj"), root).replace(os.sep, "/")
    if rel not in [p.get("ProjectRelativePath") for p in uipx.get("Projects") or []]:
        problems.append(f"the solution's .uipx does not list {rel}")

    connections: set[str] = set()
    entities: dict[str, str] = {}  # entity GUID -> name
    for act in walk_activities(workflow):
        if act.body.get("call") not in ("UiPath.IntSvc", "UiPath.IntSvcEvent"):
            continue
        meta = act.body.get("metadata") if isinstance(act.body.get("metadata"), dict) else {}
        with_ = act.body.get("with") if isinstance(act.body.get("with"), dict) else {}
        type_id = str(meta.get("uiPathActivityTypeId") or "")
        if not GUID.match(type_id) or type_id.startswith("111d59b7"):
            problems.append(f"{act.slot} metadata.uiPathActivityTypeId={type_id!r} is not the registry GUID")
        conn, conn_res = str(with_.get("connectionId") or ""), str(with_.get("connectionResourceId") or "")
        if not GUID.match(conn) or conn_res != conn:
            problems.append(f"{act.slot} connectionId={conn!r} / connectionResourceId={conn_res!r} are not the same connection GUID")
        else:
            connections.add(conn)
        essential = _essential(act.body)
        if not (essential.get("objectName") or (essential.get("instanceParameters") or {}).get("objectName")):
            problems.append(f"{act.slot} metadata.configuration has no objectName")
        for field, key in (essential.get("savedResourceSelections") or {}).items():
            query = with_.get("queryParameters") if isinstance(with_.get("queryParameters"), dict) else {}
            if str(field).endswith("EntityName") and key:
                entities[str(key)] = str(query.get(field) or field)

    bindings = (read_json(os.path.join(os.path.dirname(path), "bindings_v2.json")) or {}).get("resources") or []
    if not bindings:
        problems.append("no bindings_v2.json next to the workflow (run `uip api-workflow bindings sync`)")
    bound_connections = {row.get("key") for row in bindings if row.get("resource") == "Connection"}
    bound_entities = {row.get("key") for row in bindings if row.get("resource") == "entity"}
    for conn in sorted(connections - bound_connections):
        problems.append(f"bindings_v2.json has no Connection binding for {conn}")
    for key, name in sorted(entities.items()):
        if name not in bound_entities:
            problems.append(f"bindings_v2.json has no entity binding for {name}")

    resources = [read_json(f) or {} for f in glob.glob(os.path.join(root, "resources", "solution_folder", "**", "*.json"), recursive=True)]
    resource_keys = {(r.get("resource") or {}).get("kind"): set() for r in resources}
    for r in resources:
        res = r.get("resource") or {}
        resource_keys.setdefault(res.get("kind"), set()).add(res.get("key"))
    overwrites = " ".join(json.dumps(read_json(f) or {}) for f in glob.glob(os.path.join(root, "userProfile", "*", "debug_overwrites.json")))
    for conn in sorted(connections):
        if conn not in resource_keys.get("connection", set()):
            problems.append(f"the solution has no connection resource for {conn} (run `uip solution resources refresh --solution-folder <solution>`)")
        if conn not in overwrites:
            problems.append(f"no userProfile/*/debug_overwrites.json maps connection {conn}")
    for key, name in sorted(entities.items()):
        if key not in resource_keys.get("entity", set()):
            problems.append(f"the solution has no entity resource for {name} ({key})")

    if problems:
        fail("; ".join(problems))
    ok(f"opens in Studio Web: in a solution, {len(connections)} connection(s) and {len(entities)} folder entit(y/ies) bound and declared")


if __name__ == "__main__":
    main()
