#!/usr/bin/env python3
"""Grades an edit to RiskRules that changes what one data point of its `Rule tests` set expects.

`rule`: 800 or more is "Very Low" and every other band is as before.
`points`: `Rule tests` is the only set and keeps its id; every data point expects what the
edited rule returns; Top tier (820) was recreated through the CLI (a fresh id, since there is no
update verb) and the three the edit does not change keep their ids.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "_shared"))

from graph_check import check_eval_set  # noqa: E402
from rules_check import POLICY, check_cases, eval_sets, fail, find_project, load_rule, table_of  # noqa: E402

SET_NAME = "Rule tests"
SET_ID = "4b7e2c91-0d3a-4f6e-a8b5-9c1d2e3f4a10"
UNCHANGED = {
    "3f6b1c2a-8d4e-4f70-9a15-6c2e7b8d9f01": {"creditScore": 550, "income": 90000},
    "7a2d4e6f-1b3c-4d58-8e9f-0a1b2c3d4e02": {"creditScore": 650, "income": 60000},
    "c4e8a1b2-5d6f-4a73-b8c9-1d2e3f4a5b03": {"creditScore": 720, "income": 30000},
}
CHANGED_ID, CHANGED = "e9f1a2b3-6c7d-4e84-9f0a-2b3c4d5e6f04", {"creditScore": 820, "income": 20000}
EDITED = [(case, "Very Low" if case["creditScore"] >= 800 else band) for case, band in POLICY] + [
    ({"creditScore": 800, "income": 0}, "Very Low"), ({"creditScore": 799, "income": 0}, "Low")]


def check_rule() -> None:
    check_cases(table_of(load_rule(find_project())[1]), "riskBand", EDITED)
    print(f"OK: all {len(EDITED)} cases return the edited policy's band")


def check_points() -> None:
    project = find_project()
    if [s.get("name") for s in eval_sets(project)] != [SET_NAME]:
        fail(f"expected only {SET_NAME!r}, found {[s.get('name') for s in eval_sets(project)]}; add no set unless asked")
    eval_set, _ = check_eval_set(project, load_rule(project)[1], SET_NAME, [CHANGED, *UNCHANGED.values()])
    if eval_set.get("id") != SET_ID:
        fail(f"{SET_NAME} lost its id; it was recreated, not edited")
    by_id = {point.get("id"): point.get("inputs") for point in eval_set.get("evaluations") or []}
    moved = [inputs for point_id, inputs in UNCHANGED.items() if by_id.get(point_id) != inputs]
    if moved:
        fail(f"data points the edit does not change were recreated or removed: {moved}")
    if CHANGED_ID in by_id:
        fail("Top tier keeps the seed's id, so it was hand-edited or left as it was, not recreated through uip rules eval")
    print(f"OK: {SET_NAME} expects the edited rule; Top tier recreated, the other three untouched")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    {"rule": check_rule, "points": check_points}.get(mode, lambda: fail("mode: rule | points"))()
