#!/usr/bin/env python3
"""Behaviour: the deployed process, run from the seeded folder, returns the team the in-solution ClaimRules decides.

Runs three claims drawn now, after the agent stopped, one per team (amount and tier random within
each class), so a process that hard-codes a team or mishandles any one outcome fails. Starts
the process deployed in `<parentFolderPath>/<folderName>` with claimAmount and policyTier, and
requires each run to complete cleanly with the process output `team` equal to what ClaimRules
decides. In the BPMN that instance ran there must be exactly one
businessRuleTask, `Orchestrator.BusinessRules` v3 bound to ClaimRules, and its run's Outputs must
hold that team: the rule, not a script or a literal, answered.

ClaimRules: severity Low below 1000, Medium from 1000 below 10000, High from 10000; team
Specialist for High, Fast track for Medium on a Gold policy, Standard otherwise.
"""

from __future__ import annotations

import json
import os
import random
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))

from _shared.bpmn_assertions import activity_type  # noqa: E402
from _shared.bpmn_live import (  # noqa: E402
    BPMN_NS,
    UIPATH_NS,
    CheckFailure,
    debug_evidence,
    element_output_records,
    fetch_asset,
    named_values,
    norm_value,
    require_clean_run,
    run_deployed,
)

RULE = "ClaimRules"
# One claim per team, every evaluation; amounts are drawn within each class when the grader runs.
CLAIMS = [
    ((10000, 50000), ("Gold", "Silver", "Bronze"), "Specialist"),
    ((1000, 9999), ("Gold",), "Fast track"),
    ((1000, 9999), ("Silver", "Bronze"), "Standard"),
]


def draw(amounts: tuple[int, int], tiers: tuple[str, ...]) -> dict:
    pick = random.SystemRandom()
    return {"claimAmount": pick.randint(*amounts), "policyTier": pick.choice(tiers)}


def resolve(task: ET.Element, bindings: dict, field: str) -> tuple[str, str | None]:
    """(value, resourceKey) of the task's own `field` context: a BusinessRule binding, or a literal."""
    value = next((i.attrib.get("value", "") for i in task.findall(f".//{{{UIPATH_NS}}}context/{{{UIPATH_NS}}}input")
                  if i.attrib.get("name") == field), "")
    if not value.startswith("=bindings."):
        return value, None
    binding = bindings.get(value.removeprefix("=bindings."))
    if binding is None or (binding.attrib.get("resource"), binding.attrib.get("propertyAttribute")) != ("BusinessRule", field):
        raise CheckFailure(f"the rule task's {field} is {value!r}, not a BusinessRule {field} binding")
    return binding.attrib.get("default", ""), binding.attrib.get("resourceKey")


def rule_task(root: ET.Element, folder_path: str) -> str:
    """The id of the one v3 business rule task whose own name/folder pair resolves to the staged ClaimRules.

    The staged rule is deployed with the solution into `folder_path`; the skill binds a deployed rule by
    that folder, and `solution_folder` resolves to it at run time. Any other folder holds a different rule.
    """
    tasks = root.findall(f".//{{{BPMN_NS}}}businessRuleTask")
    if len(tasks) != 1 or activity_type(tasks[0]) != "Orchestrator.BusinessRules":
        raise CheckFailure(f"expected one Orchestrator.BusinessRules businessRuleTask, found {len(tasks)}")
    task = tasks[0]
    version = task.find(f".//{{{UIPATH_NS}}}type")
    if version is None or version.attrib.get("version") != "v3":
        raise CheckFailure("the rule task is not v3; an in-solution rule needs v3")
    bindings = {b.attrib.get("id"): b for b in root.iter(f"{{{UIPATH_NS}}}binding")}
    name, name_key = resolve(task, bindings, "name")
    if name_key is None:
        raise CheckFailure(f"the rule task's name is {name!r}, not a BusinessRule name binding")
    if name != RULE:
        raise CheckFailure(f"the rule task's own binding names {name!r}, not {RULE}")
    folder, folder_key = resolve(task, bindings, "folderPath")
    folders = {folder_path, "solution_folder"}
    if folder not in folders:
        raise CheckFailure(f"the rule task's folderPath is {folder!r}, not the seeded folder {folder_path!r}")
    keys = {RULE} | {f"{f}.{RULE}" for f in folders}
    for key in (name_key, folder_key):
        if key is not None and key not in keys:
            raise CheckFailure(f"the rule task's binding is keyed {key!r}, not {folder_path}.{RULE}")
    return task.attrib["id"]


def decided_team(record: object) -> object:
    """The team decision's team column in one rule-task Outputs record (`{"team": {"team": ...}}`)."""
    decision = record.get("team") if isinstance(record, dict) else None
    return decision.get("team") if isinstance(decision, dict) else None


def assert_team(root: ET.Element, variables: object, team: str, folder_path: str) -> str:
    task_id = rule_task(root, folder_path)
    process = root.find(f"{{{BPMN_NS}}}process")
    values = named_values(process, variables, "team")
    if not any(norm_value(v) == norm_value(team) for v in values):
        raise CheckFailure(f"output `team` should be {team!r}; runtime values: {values!r}")
    outputs = element_output_records(variables, task_id)
    if not any(norm_value(decided_team(o)) == norm_value(team) for o in outputs):
        raise CheckFailure(f"rule task {task_id}'s team decision did not answer {team!r}; its Outputs: {json.dumps(outputs)[:400]}")
    return task_id


def main() -> None:
    seed_path = Path("seed.json")
    if not seed_path.is_file():
        raise SystemExit("FAIL: seed.json is missing; pre_run did not complete")
    seed = json.loads(seed_path.read_text(encoding="utf-8"))
    folder_path = f"{seed['parentFolderPath']}/{seed['folderName']}"
    for run, (amounts, tiers, team) in enumerate(CLAIMS, 1):
        inputs = draw(amounts, tiers)
        print(f"run {run} inputs: {inputs} (expected team {team!r})")
        try:
            run_data, instance_id, folder_key = run_deployed(folder_path, inputs, Path(f"deployed_run_{run}.log"),
                                                             timeout=600)
            print(f"OK: deployed {run_data['ProcessName']!r} finished in {folder_path} (instance {instance_id})")
            evidence = debug_evidence(instance_id, folder_key)
            require_clean_run(run_data, evidence)
            root = ET.fromstring(fetch_asset(instance_id, folder_key).encode("utf-8"))
            task_id = assert_team(root, evidence.variables, team, folder_path)
        except CheckFailure as error:
            raise SystemExit(f"FAIL: run {run} {inputs}: {error}") from error
        print(f"PASS: team={team!r}, answered by rule task {task_id}")


if __name__ == "__main__":
    main()
