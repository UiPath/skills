#!/usr/bin/env python3
"""Grades the tests an agent adds to the RiskRules rule it just authored.

The request names no set and no cases, so this grades what the Evaluate Guide asks for then: the
project holds exactly one exact-match set, every data point expects what the rule returns, one
hits each row of the table, and one sits at each boundary the policy names (579 and 580 for
"below 580", 700 for "700 or more", and an income of 49999 or 50000 in the 580-699 band).
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "_shared"))

from graph_check import check_eval_set  # noqa: E402
from rules_check import (  # noqa: E402
    NS, data_point_inputs, eval_sets, fail, find_project, input_columns, load_rule, table_of, unary_test,
)

BOUNDARIES = {
    "credit score 579": lambda i: i.get("creditScore") == 579,
    "credit score 580": lambda i: i.get("creditScore") == 580,
    "credit score 700": lambda i: i.get("creditScore") == 700,
    "income 49999 or 50000 at a credit score of 580-699":
        lambda i: i.get("income") in (49999, 50000) and 580 <= (i.get("creditScore") or 0) < 700,
}


def row_hit(table, inputs: dict) -> int | None:
    """The first row whose input entries all match: the row a FIRST table answers with."""
    columns = input_columns(table)
    for index, rule in enumerate(table.findall("dmn:rule", NS)):
        cells = [e.findtext("dmn:text", default="", namespaces=NS) or "" for e in rule.findall("dmn:inputEntry", NS)]
        if all(unary_test(cell, inputs.get(column)) for cell, column in zip(cells, columns)):
            return index
    return None


if __name__ == "__main__":
    project = find_project()
    sets = eval_sets(project)
    if len(sets) != 1:
        fail(f"expected one evaluation set in {project}/evals/rule/eval-sets/, found {len(sets)}")
    name = sets[0].get("name")
    table = table_of(load_rule(project)[1])
    eval_set, _ = check_eval_set(project, load_rule(project)[1], name, [])
    inputs = data_point_inputs(eval_set)
    rows = len(table.findall("dmn:rule", NS))
    missed_rows = sorted(set(range(rows)) - {row_hit(table, i) for i in inputs})
    if missed_rows:
        fail(f"no data point in {name!r} hits row(s) {[r + 1 for r in missed_rows]} of {rows}")
    missed = [label for label, test in BOUNDARIES.items() if not any(test(i) for i in inputs)]
    if missed:
        fail(f"no data point in {name!r} sits at the boundary: {missed}")
    print(f"OK: {name!r} expects what the rule returns, hits all {rows} rows and every named boundary")
