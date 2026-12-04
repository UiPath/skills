#!/usr/bin/env python3
"""Grades the agent's `Policy` set for RiskRules, locally and through the run the agent started.

`set`: every data point expects what the rule returns, and the boundaries are covered.
`run`: the `set` checks hold, the agent ran the set at least twice (the prompt asks for a run
before and after the boundaries, to compare), and its latest run (`runs list`, from the run record
its session kept) completes, covers every data point, and `runs results --only-failed` lists none. The grader starts no run of its own: one live run per trial, as the agent's.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "_shared"))

from graph_check import check_eval_set  # noqa: E402
from rules_check import POLICY, check_cases, fail, find_eval_set, find_project, load_rule, table_of  # noqa: E402

SET_NAME = "Policy"
# One case per row too: 579 Subprime, 580/50000 and 650/49999 the two near-prime rows, 700 Prime.
BOUNDARIES = [
    {"creditScore": 579, "income": 50000},
    {"creditScore": 580, "income": 50000},
    {"creditScore": 650, "income": 49999},
    {"creditScore": 699, "income": 75000},
    {"creditScore": 700, "income": 0},
]
# The CLI's own terminal set (eval-sdk isTerminalRemoteStatus).
TERMINAL = {"completed", "partiallycompleted", "failed", "workloadfailed"}
WAIT_SECONDS = 600
POLL_SECONDS = 15
CALL_TIMEOUT = 120


def check_set() -> None:
    project = find_project()
    root = load_rule(project)[1]
    check_cases(table_of(root), "riskBand", POLICY)
    check_eval_set(project, root, SET_NAME, BOUNDARIES)
    print(f"OK: {SET_NAME} matches the rule and covers the boundaries")


def uip(*args: str) -> dict:
    """One `uip rules eval runs` call's envelope; any failure to get one fails the criterion."""
    command = ["uip", "rules", "eval", "runs", *args, "--output", "json"]
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=CALL_TIMEOUT)
    except FileNotFoundError:
        fail("uip is not on PATH")
    except subprocess.TimeoutExpired:
        fail(f"{' '.join(command[:5])} did not answer within {CALL_TIMEOUT} seconds")
    try:
        envelope = json.loads(completed.stdout)
    except ValueError:
        fail(f"{' '.join(command[:5])} exited {completed.returncode} with no JSON envelope: "
             f"{(completed.stdout or completed.stderr)[-1500:]}")
    if completed.returncode != 0:
        fail(f"{' '.join(command[:5])} exited {completed.returncode}: {json.dumps(envelope)[-1500:]}")
    return envelope


def check_run() -> None:
    # A run of a set that misses the boundaries scores in full too, so the set is graded first.
    check_set()
    project = str(find_project())
    points = len(find_eval_set(find_project(), SET_NAME).get("evaluations") or [])
    runs = uip("list", "--set", SET_NAME, "--path", project).get("Data") or []
    if len(runs) < 2:
        fail(f"{len(runs)} run(s) of {SET_NAME} recorded; the prompt asks for two, before and after the boundaries")
    run_id = max(runs, key=lambda row: row.get("CreatedAt") or "").get("EvalSetRunId")
    deadline = time.monotonic() + WAIT_SECONDS
    while True:
        status = str((uip("status", run_id, "--path", project).get("Data") or {}).get("Status", ""))
        if status.lower() in TERMINAL or time.monotonic() > deadline:
            break
        time.sleep(POLL_SECONDS)
    if status.lower() != "completed":
        fail(f"run {run_id} ended {status!r}, not Completed")
    results = uip("results", run_id, "--path", project).get("Data") or []
    if len(results) != points:
        fail(f"run {run_id} scored {len(results)} data points, the set holds {points}")
    missed = uip("results", run_id, "--only-failed", "--path", project).get("Data") or []
    if missed:
        fail(f"run {run_id} missed {[row.get('DataPoint') for row in missed]}: {json.dumps(missed)[-1500:]}")
    print(f"OK: run {run_id} completed and all {points} data points scored in full")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    {"set": check_set, "run": check_run}.get(mode, lambda: fail("mode: set | run"))()
