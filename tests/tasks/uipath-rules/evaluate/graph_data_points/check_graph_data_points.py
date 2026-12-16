#!/usr/bin/env python3
"""Grades the `Loan checks` set an agent writes for the two-decision LoanRules graph.

Passes when the graph still returns the loan policy, the set is scored by exact match, holds a
data point per requested applicant, and each one expects every output of both decisions, in
every evaluator's copy too.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "_shared"))

from graph_check import LOAN_CASES, LOAN_PROJECT, check_eval_set, check_graph_cases  # noqa: E402
from rules_check import find_project, load_graph  # noqa: E402

SET_NAME = "Loan checks"
CASES = [
    {"creditScore": 550, "income": 90000, "loanAmount": 20000},
    {"creditScore": 650, "income": 60000, "loanAmount": 150000},
    {"creditScore": 720, "income": 30000, "loanAmount": 50000},
]

if __name__ == "__main__":
    project = find_project(LOAN_PROJECT)
    root = load_graph(project)[1]
    check_graph_cases(root, LOAN_CASES)
    check_eval_set(project, root, SET_NAME, CASES)
    print(f"OK: {SET_NAME} covers all {len(CASES)} applicants and expects both decisions")
