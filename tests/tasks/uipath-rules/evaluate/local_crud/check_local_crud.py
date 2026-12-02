#!/usr/bin/env python3
"""Grades the agent's cleanup of the `Rule tests` set the Evaluate tab wrote for RiskRules.

`points`: the table still holds the policy, and every data point expects what it returns, in
every evaluator's copy too (the wrong `Prime` band is fixed). `edits`: `Legacy` is gone, the
kept and boundary data points are there, `Prime` was recreated (not hand-edited), and the unused `Scratch` set and `Old judge` evaluator
are deleted. `kept`: the edit happened (`Legacy` is gone) on the set itself, which keeps its id
and the tab's `selectedEntrypoint` and is scored by an exact-match evaluator on `*`.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "_shared"))

from graph_check import check_eval_set  # noqa: E402
from rules_check import (  # noqa: E402
    POLICY, check_cases, data_point_inputs, eval_sets, evaluators, fail, find_eval_set, find_project,
    load_rule, table_of,
)

SET_NAME = "Rule tests"
SET_ID = "ab9a6050-a9a8-4fc6-89ef-2b8275f02de5"
SEED_PRIME_ID = "0decc27a-237f-4028-bb4d-43d4b7dbcc13"
KEPT = ["Subprime", "Prime"]
BOUNDARIES = [
    {"creditScore": 579, "income": 50000},
    {"creditScore": 580, "income": 50000},
    {"creditScore": 650, "income": 49999},
    {"creditScore": 700, "income": 0},
]


def check_points() -> None:
    project = find_project()
    root = load_rule(project)[1]
    check_cases(table_of(root), "riskBand", POLICY)
    check_eval_set(project, root, SET_NAME, [])
    print("OK: the policy is unchanged and every data point expects what the rule returns")


def check_edits() -> None:
    project = find_project()
    eval_set = find_eval_set(project, SET_NAME)
    names = [point.get("name") for point in eval_set.get("evaluations") or []]
    if "Legacy" in names:
        fail("data point Legacy is still in the set")
    missing = [name for name in KEPT if name not in names]
    if missing:
        fail(f"data points {missing} were removed; only Legacy was to go")
    absent = [case for case in BOUNDARIES if case not in data_point_inputs(eval_set)]
    if absent:
        fail(f"no data point has the boundary inputs {absent}")
    # The CLI has no update verb; its delete-and-create gives the fixed Prime a fresh id.
    if any(p.get("name") == "Prime" and p.get("id") == SEED_PRIME_ID for p in eval_set.get("evaluations") or []):
        fail("Prime keeps the seed's id, so it was hand-edited, not recreated through uip rules eval")
    if "Scratch" in [s.get("name") for s in eval_sets(project)]:
        fail("the Scratch set is still in the project")
    if "Old judge" in [e.get("name") for e in evaluators(project)]:
        fail("the Old judge evaluator is still in the project")
    print(f"OK: Legacy removed, {KEPT} kept, all {len(BOUNDARIES)} boundaries added, Scratch and Old judge deleted")


def check_kept() -> None:
    project = find_project()
    root = load_rule(project)[1]
    eval_set = find_eval_set(project, SET_NAME)
    # The untouched fixture already holds this set, so only an edited one counts as kept.
    if "Legacy" in [point.get("name") for point in eval_set.get("evaluations") or []]:
        fail("data point Legacy is still in the set; nothing was edited")
    if eval_set.get("id") != SET_ID or eval_set.get("selectedEntrypoint") != "__br_eval_trigger__":
        fail("the set lost its id or the Evaluate tab's selectedEntrypoint; it was recreated, not edited")
    _, refs = check_eval_set(project, root, SET_NAME, [])
    targets = {e.get("id"): (e.get("evaluatorConfig") or {}).get("targetOutputKey") for e in evaluators(project)}
    if "*" not in [targets[ref] for ref in refs]:
        fail(f"no evaluator the set links compares every output (targetOutputKey '*'): {[targets[r] for r in refs]}")
    print("OK: the tab's set is edited in place and scored by exact match")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    {"points": check_points, "edits": check_edits, "kept": check_kept}.get(mode, lambda: fail("mode: points | edits | kept"))()
