#!/usr/bin/env python3
"""Grades ClaimRules<uuid8>: the rule's values offline, then the contract the tenant serves for it.

`local`: `uip rules validate` passes and the offline evaluator returns the policy's severity and
team for every case, with the team decision reading the severity decision's output. `deployed`: `uip rules describe` finds the rule in the folder the prompt
named, and serves the whole-file entry point the local `entry-points.json` publishes, with the
same uniqueId and the same input and output schemas. The output is decision-keyed, one property
per decision, so a consumer reads `<decision>.<column>`.

`describe` serves the whole-file entry point only, not one per decision (checked on the tenant).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "_shared"))

from graph_check import check_chain, check_graph_cases, decisions, reference_name  # noqa: E402
from rules_check import fail, find_project, load_graph, output_properties, read_entry_points, run_validate  # noqa: E402

# Each severity edge, then each team: Specialist for High, Fast track only for Medium Gold.
CASES = [
    ({"claimAmount": 999.99, "policyTier": "Gold"}, {"severity": "Low", "team": "Standard"}),
    ({"claimAmount": 1000, "policyTier": "Gold"}, {"severity": "Medium", "team": "Fast track"}),
    ({"claimAmount": 1000, "policyTier": "Silver"}, {"severity": "Medium", "team": "Standard"}),
    ({"claimAmount": 9999.99, "policyTier": "Gold"}, {"severity": "Medium", "team": "Fast track"}),
    ({"claimAmount": 10000, "policyTier": "Silver"}, {"severity": "High", "team": "Specialist"}),
    ({"claimAmount": 50000, "policyTier": "Gold"}, {"severity": "High", "team": "Specialist"}),
]
INPUTS = {"claimAmount": "number", "policyTier": "string"}
# The service answers a lookup just after a deploy with a retry hint; three tries a minute apart.
# 3 x 90 s calls + 2 x 60 s waits = 390 s, inside the criterion's 420 s timeout.
TRIES, WAIT, CALL_TIMEOUT = 3, 60, 90
# Critical Rule 12: `RetryAfter*` and `RetryLater` are worth another try; `RetryWillNotFix` is not.
RETRYABLE = ("RetryAfter", "RetryLater")


def seed() -> tuple[str, str]:
    try:
        uuid8 = json.loads(Path("seed.json").read_text(encoding="utf-8"))["uuid8"]
    except (OSError, ValueError, KeyError):
        fail("no seed.json with a uuid8 in the sandbox")
        raise AssertionError
    return f"ClaimRules{uuid8}", f"Shared/claims-{uuid8}"


def grade_local(name: str) -> None:
    project = find_project(name)
    root = load_graph(project)[1]
    run_validate(project)
    # The team depends on severity: two decisions, the team's reading the severity's output.
    check_chain(root, "team", "severity")
    check_graph_cases(root, CASES)
    print(f"OK: {name} validates and returns the policy's severity and team for all {len(CASES)} cases")


def describe(name: str, folder: str) -> list[dict]:
    for attempt in range(1, TRIES + 1):
        try:
            completed = subprocess.run(["uip", "rules", "describe", name, "--folder-path", folder, "--output", "json"],
                                       capture_output=True, text=True, timeout=CALL_TIMEOUT)
            text = completed.stdout or ""
            answer = text or completed.stderr or ""
        except subprocess.TimeoutExpired:
            # A hang is a service timeout: Critical Rule 12 runs it again.
            text, answer = '{"Retry": "RetryLater"}', f"no answer in {CALL_TIMEOUT} s"
        try:
            envelope = json.loads(text[text.find("{"):])
        except ValueError:
            envelope = {}
        if envelope.get("Result") == "Success":
            return envelope.get("Data") or []
        if not str(envelope.get("Retry", "")).startswith(RETRYABLE) or attempt == TRIES:
            fail(f"`uip rules describe {name} --folder-path {folder}` failed: {answer[-1200:]}")
        time.sleep(WAIT)
    raise AssertionError


def grade_deployed(name: str, folder: str) -> None:
    project = find_project(name)
    dmn_file, root = load_graph(project)
    path = f"/{dmn_file.name}"
    local = next((e for e in read_entry_points(project) if e.get("filePath") == path), None)
    if local is None:
        fail(f"the local entry-points.json has no whole-file entry point {path}; run `uip rules refresh`")
    served = next((e for e in describe(name, folder) if e.get("Path") == path), None)
    if served is None:
        fail(f"the deployed rule serves no entry point {path}")
    if served.get("UniqueId") != local["uniqueId"]:
        fail(f"the deployed entry point's uniqueId {served.get('UniqueId')} is not the local {local['uniqueId']}: "
             f"what was deployed is not this project")
    inputs, outputs = json.loads(served["InputArguments"]), json.loads(served["OutputArguments"])
    if inputs != local["input"] or outputs != local["output"]:
        fail("the deployed input or output schema differs from the local entry-points.json")
    declared = {key: (value or {}).get("type") for key, value in (inputs.get("properties") or {}).items()}
    if declared != INPUTS:
        fail(f"the deployed rule takes {declared}, expected {INPUTS}")
    if outputs.get("x-uipath-decision-keyed") is not True:
        fail("the deployed output schema is not decision-keyed")
    keys = set(outputs.get("properties") or {})
    names = {reference_name(decision) for decision in decisions(root)}
    if keys != names:
        fail(f"the deployed outputs are keyed {sorted(keys)}, not by the rule's decisions {sorted(names)}")
    columns = set(output_properties(outputs))
    if not {"severity", "team"} <= columns:
        fail(f"the deployed outputs carry the columns {sorted(columns)}; a caller reads severity and team")
    print(f"OK: {name} is deployed in {folder}, serving the local contract keyed by {sorted(keys)}")


def main(mode: str) -> None:
    name, folder = seed()
    if mode == "local":
        grade_local(name)
    elif mode == "deployed":
        grade_deployed(name, folder)
    else:
        fail(f"mode must be local or deployed, got {mode!r}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
