#!/usr/bin/env python3
"""Scaffold a brownfield API workflow solution on a Data Fabric folder entity.

    scaffold_folder_trigger_solution.py <solution> <project>

Used from a task's `pre_run`, after `ensure_folder_entity.py` has written
`_setup/picker_entity.json`. Builds, with the real CLI, a solution whose
project starts on the Data Fabric "Record Created" trigger for that folder
entity and then creates a record in it:

1. pick a `uipath-uipath-dataservice` connection that answers a ping;
2. `uip solution init` + `uip api-workflow init`;
3. from inside the solution, stub the trigger and CreateEntityRecord_V3 with
   the entity on `--inputs` and `--resource-key folderEntityName=<key>`;
4. `bindings sync`, `solution resources refresh`, `validate`;
5. snapshot the workflow to `.eval/<project>_pre_state.json` for the grader.

Exits non-zero on any infrastructure failure, which fails the pre_run gate.
"""
import json
import os
import subprocess
import sys
import time

from uip_auth import grader_env

CONNECTOR = "uipath-uipath-dataservice"


def uip(*args: str, cwd: str | None = None, timeout: int = 300) -> dict:
    proc = subprocess.run(
        ["uip", *args, "--output", "json"],
        capture_output=True,
        text=True,
        timeout=timeout,
        cwd=cwd,
        env=grader_env(),
    )
    try:
        return json.loads(proc.stdout)
    except ValueError:
        sys.exit(f"`uip {' '.join(args)}` printed no JSON: {proc.stdout[:300]} {proc.stderr[-300:]}")


def pinged_connection() -> str:
    for conn in uip("is", "connections", "list", CONNECTOR, "--all-folders").get("Data") or []:
        if conn.get("Id") and uip("is", "connections", "ping", conn["Id"]).get("Result") == "Success":
            return conn["Id"]
    sys.exit(f"no {CONNECTOR} connection answered a ping")


def type_id(keyword: str, kind: str, want: tuple) -> str:
    """The registry id of `want` (ObjectName, EventOperation). The registry
    answers without some rows now and then, so ask up to three times."""
    found: dict = {}
    for attempt in range(3):
        result = uip(
            "api-workflow", "registry", "resolve", keyword, "--kind", kind, "--limit", "50",
            "--output-filter",
            f"Matches[?ConnectorKey=='{CONNECTOR}' && ends_with(ObjectName, '_V3')]"
            ".{Id: UiPathActivityTypeId, ObjectName: ObjectName, EventOperation: EventOperation}",
        )
        found = {(r["ObjectName"], r.get("EventOperation")): r["Id"] for r in result.get("Data") or []}
        if want in found:
            return found[want]
        time.sleep(5 * (attempt + 1))
    sys.exit(f"registry resolve '{keyword}' --kind {kind} has no {want}; got {sorted(found)}")


def stub(type_id: str, connection: str, inputs: dict, key: str, cwd: str) -> dict:
    result = uip(
        "api-workflow", "registry", "stub", type_id, "--connection-id", connection,
        "--inputs", json.dumps(inputs), "--resource-key", f"folderEntityName={key}", cwd=cwd,
    )
    if result.get("Result") != "Success":
        sys.exit(f"registry stub failed: {result}")
    return result["Data"]


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(f"usage: {sys.argv[0]} <solution> <project>")
    solution, project = sys.argv[1], sys.argv[2]
    with open(os.path.join("_setup", "picker_entity.json"), encoding="utf-8") as fh:
        entity = json.load(fh)
    scope = {
        "entityScope": "folder",
        "folderEntityName": entity["name"],
        "folderEntityName_folderKey": entity["folderKey"],
    }

    if not os.path.isdir(solution):
        if uip("solution", "init", solution).get("Result") != "Success":
            sys.exit("solution init failed")
    project_dir = os.path.join(solution, project)
    if not os.path.isdir(project_dir):
        if uip("api-workflow", "init", project, cwd=solution).get("Result") != "Success":
            sys.exit("api-workflow init failed")

    connection = pinged_connection()
    trigger = stub(
        type_id("entity record", "trigger", ("EntityTriggers_V3", "CREATED_V3")),
        connection, scope, entity["key"], project_dir,
    )
    create = stub(
        type_id("entity record", "activity", ("CreateEntityRecord_V3", None)), connection,
        {**scope, "title": "CreatedFromTrigger"}, entity["key"], project_dir,
    )

    workflow_path = os.path.join(project_dir, "Workflow.json")
    with open(workflow_path, encoding="utf-8") as fh:
        workflow = json.load(fh)
    sequence = workflow["do"][0]
    steps = sequence[next(iter(sequence))]["do"]
    bucket = create["ExportBucketKey"]
    steps[:] = [
        steps[0],
        trigger["Activity"],
        create["Activity"],
        {
            "Response_1": {
                "response": f"${{{{ created: $context.outputs.{bucket}?.content }}}}",
                "markJobAsFailed": False,
                "then": "end",
                "export": {"as": '{ ...$context, outputs: { ...$context?.outputs, "Response_1": $output } }'},
                "metadata": {"activityType": "Response", "displayName": "Response", "fullName": "Response"},
            }
        },
    ]
    with open(workflow_path, "w", encoding="utf-8") as fh:
        json.dump(workflow, fh, indent=2)

    uip("api-workflow", "bindings", "sync", "--workflow", "Workflow.json", cwd=project_dir)
    uip("solution", "resources", "refresh", "--solution-folder", ".", cwd=solution)
    if (uip("api-workflow", "validate", workflow_path).get("Data") or {}).get("Status") != "Valid":
        sys.exit("scaffolded workflow does not validate")

    os.makedirs(".eval", exist_ok=True)
    with open(os.path.join(".eval", f"{project}_pre_state.json"), "w", encoding="utf-8") as fh:
        json.dump(workflow, fh, indent=2)
    print(f"OK: scaffolded {workflow_path} on folder entity {entity['name']}")


if __name__ == "__main__":
    main()
