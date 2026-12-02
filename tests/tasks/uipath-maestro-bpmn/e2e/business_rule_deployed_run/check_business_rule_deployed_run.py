#!/usr/bin/env python3
"""Behaviour: the deployed process, run from the seeded folder, returns the team the in-solution ClaimRules decides.

Runs two claims picked now, after the agent stopped: the Specialist claim and one of the other two
teams' claims, so a process that hard-codes a team or always reads the same answer fails. Starts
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
CLAIMS = [
    ({"claimAmount": 25000, "policyTier": "Silver"}, "Specialist"),
    ({"claimAmount": 5000, "policyTier": "Gold"}, "Fast track"),
    ({"claimAmount": 5000, "policyTier": "Silver"}, "Standard"),
]


def rule_task(root: ET.Element) -> str:
    """The id of the one v3 business rule task bound to ClaimRules."""
    tasks = root.findall(f".//{{{BPMN_NS}}}businessRuleTask")
    if len(tasks) != 1 or activity_type(tasks[0]) != "Orchestrator.BusinessRules":
        raise CheckFailure(f"expected one Orchestrator.BusinessRules businessRuleTask, found {len(tasks)}")
    task = tasks[0]
    version = task.find(f".//{{{UIPATH_NS}}}type")
    if version is None or version.attrib.get("version") != "v3":
        raise CheckFailure("the rule task is not v3; an in-solution rule needs v3")
    names = {b.attrib.get("default") for b in root.iter(f"{{{UIPATH_NS}}}binding")
             if b.attrib.get("resource") == "BusinessRule" and b.attrib.get("propertyAttribute") == "name"}
    if names != {RULE}:
        raise CheckFailure(f"the rule task's BusinessRule binding names {sorted(n for n in names if n)}, not {RULE}")
    return task.attrib["id"]


def leaves(value: object) -> list[object]:
    if isinstance(value, dict):
        return [leaf for item in value.values() for leaf in leaves(item)]
    if isinstance(value, list):
        return [leaf for item in value for leaf in leaves(item)]
    return [value]


def assert_team(root: ET.Element, variables: object, team: str) -> str:
    task_id = rule_task(root)
    process = root.find(f"{{{BPMN_NS}}}process")
    values = named_values(process, variables, "team")
    if not any(norm_value(v) == norm_value(team) for v in values):
        raise CheckFailure(f"output `team` should be {team!r}; runtime values: {values!r}")
    outputs = element_output_records(variables, task_id)
    if not any(norm_value(v) == norm_value(team) for v in leaves(outputs)):
        raise CheckFailure(f"rule task {task_id}'s run did not answer {team!r}; its Outputs: {json.dumps(outputs)[:400]}")
    return task_id


def main() -> None:
    seed_path = Path("seed.json")
    if not seed_path.is_file():
        raise SystemExit("FAIL: seed.json is missing; pre_run did not complete")
    seed = json.loads(seed_path.read_text(encoding="utf-8"))
    folder_path = f"{seed['parentFolderPath']}/{seed['folderName']}"
    claims = [CLAIMS[0], random.SystemRandom().choice(CLAIMS[1:])]
    for run, (inputs, team) in enumerate(claims, 1):
        print(f"run {run} inputs: {inputs} (expected team {team!r})")
        try:
            run_data, instance_id, folder_key = run_deployed(folder_path, inputs, Path(f"deployed_run_{run}.log"),
                                                             timeout=600)
            print(f"OK: deployed {run_data['ProcessName']!r} finished in {folder_path} (instance {instance_id})")
            evidence = debug_evidence(instance_id, folder_key)
            require_clean_run(run_data, evidence)
            root = ET.fromstring(fetch_asset(instance_id, folder_key).encode("utf-8"))
            task_id = assert_team(root, evidence.variables, team)
        except CheckFailure as error:
            raise SystemExit(f"FAIL: run {run} {inputs}: {error}") from error
        print(f"PASS: team={team!r}, answered by rule task {task_id}")


if __name__ == "__main__":
    main()
