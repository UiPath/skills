#!/usr/bin/env python3
"""Grades the tests an agent adds to the RiskRules rule it just authored.

The request names no set, so the project must hold exactly one evaluation set: exact match,
every data point expecting what the rule returns, and the policy's boundaries covered.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "_shared"))

from graph_check import check_eval_set  # noqa: E402
from rules_check import eval_sets, fail, find_project, load_rule  # noqa: E402

BOUNDARIES = [
    {"creditScore": 579, "income": 50000},
    {"creditScore": 580, "income": 50000},
    {"creditScore": 650, "income": 49999},
    {"creditScore": 699, "income": 75000},
    {"creditScore": 700, "income": 0},
]

if __name__ == "__main__":
    project = find_project()
    sets = eval_sets(project)
    if len(sets) != 1:
        fail(f"expected one evaluation set in {project}/evals/rule/eval-sets/, found {len(sets)}")
    name = sets[0].get("name")
    check_eval_set(project, load_rule(project)[1], name, BOUNDARIES)
    print(f"OK: {name!r} expects what the rule returns and covers all {len(BOUNDARIES)} boundaries")
