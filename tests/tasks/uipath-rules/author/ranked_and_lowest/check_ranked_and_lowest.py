#!/usr/bin/env python3
"""Grades ParcelRules: a ranked list and the lowest of the matching limits.

The rows of both tables stay in the policy's order, so the order `checks` comes back in has to come
from the output's allowed values, and `storageHours` has to combine the rows that match. Any hit
policy that returns the right values from rows in that order passes. A `defaultOutputEntry` fails:
`uip rules validate` and the engine accept it, but the designer cannot open a table that has one.
"""

from __future__ import annotations

import os
import re
import sys
from itertools import product

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "_shared"))

from graph_check import decision_for_output, same_value  # noqa: E402
from rules_check import NS, fail, find_project, input_columns, literal, load_graph, unary_test  # noqa: E402

PROJECT = "ParcelRules"
SERVICE_LEVELS = ["Economy", "Express", "Standard"]
CHECK_ROWS = ["Label scan", "Weigh again", "Temperature reading", "Customs papers"]
HOUR_ROWS = [12.0, 96.0, 24.0, 36.0]
DEFAULT_HOURS = 72
VALUE_LIST = re.compile(r'\s*"[^"]*"(\s*,\s*"[^"]*")*\s*|\s*[\d.]+(\s*,\s*[\d.]+)*\s*')


def expected(case: dict) -> dict:
    checks = [name for applies, name in (
        (case["isChilled"], "Temperature reading"),
        (case["destination"] != "Domestic", "Customs papers"),
        (case["weightKg"] > 30, "Weigh again"),
        (True, "Label scan"),
    ) if applies]
    limits = [hours for applies, hours in (
        (case["isChilled"], 12),
        (case["serviceLevel"] == "Economy", 96),
        (case["serviceLevel"] == "Express", 24),
        (case["declaredValue"] >= 5000, 36),
    ) if applies]
    return {"checks": checks, "storageHours": min(limits, default=DEFAULT_HOURS)}


CASES = [dict(zip(("weightKg", "destination", "declaredValue", "isChilled", "serviceLevel"), values))
         for values in product((30, 31), ("Domestic", "Export"), (4999, 5000), (True, False), SERVICE_LEVELS)]


def text_of(element) -> str:
    return (element.findtext("dmn:text", default="", namespaces=NS) or "").strip() if element is not None else ""


def allowed_values(column, kind: str) -> list:
    """The column's allowed values in file order; empty when it has none or they are not a list."""
    text = text_of(column.find(f"dmn:{kind}", NS))
    if not VALUE_LIST.fullmatch(text):
        return []
    return [literal(part) for part in re.findall(r'"[^"]*"|[\d.]+', text)]


def table_for(root, output: str):
    table = decision_for_output(root, output).find("dmn:decisionTable", NS)
    if table is None:
        fail(f"{output} is not answered by a decision table")
    if len(table.findall("dmn:output", NS)) != 1:
        fail(f"the {output} table has more than one output")
    if table.findall("dmn:output/dmn:defaultOutputEntry", NS):
        fail(f"the {output} table has a defaultOutputEntry; the designer cannot open it")
    return table


def output_cells(table) -> list:
    return [literal(text_of(rule.find("dmn:outputEntry", NS))) for rule in table.findall("dmn:rule", NS)]


def answer(table, inputs: dict) -> object:
    """What the table returns under its own hit policy, as the engine applies it."""
    columns = input_columns(table)
    unknown = [column for column in columns if column not in inputs]
    if unknown:
        fail(f"a table reads {unknown}, which the caller does not send")
    hits = []
    for rule, value in zip(table.findall("dmn:rule", NS), output_cells(table)):
        cells = [text_of(cell) for cell in rule.findall("dmn:inputEntry", NS)]
        if all(unary_test(cell, inputs[column]) for cell, column in zip(cells, columns)):
            hits.append(value)

    policy, aggregation = table.get("hitPolicy", "UNIQUE"), table.get("aggregation")
    if policy in ("PRIORITY", "OUTPUT ORDER"):
        ranks = allowed_values(table.find("dmn:output", NS), "outputValues")
        unranked = [value for value in output_cells(table) if value not in ranks]
        if unranked:
            fail(f"{policy} ranks by the output's allowed values, which leave out {unranked}")
        hits = sorted(hits, key=ranks.index)
    if policy in ("COLLECT", "RULE ORDER", "OUTPUT ORDER") and not aggregation:
        return hits
    if policy == "COLLECT":
        # The engine counts different answers, not rows.
        totals = {"SUM": sum, "MIN": min, "MAX": max, "COUNT": lambda values: len(set(values))}
        return totals[aggregation](hits) if hits else (0 if aggregation == "COUNT" else None)
    if policy == "UNIQUE" and len(hits) > 1:
        fail(f"UNIQUE, but {inputs} matches {len(hits)} rows")
    return hits[0] if hits else None


def check_rows(table, output: str, clauses: list, default: object = None) -> None:
    rows = output_cells(table)
    if rows != clauses and (default is None or rows not in (clauses + [default], [default] + clauses)):
        fail(f"the {output} rows answer {rows}, expected one row per clause in clause order: {clauses}")


def check_allowed_values(root) -> None:
    columns = [column for column in root.findall("dmn:decision/dmn:decisionTable/dmn:input", NS)
               if text_of(column.find("dmn:inputExpression", NS)) == "serviceLevel"]
    if not columns:
        fail("no table reads serviceLevel")
    for column in columns:
        values = allowed_values(column, "inputValues")
        if sorted(map(str, values)) != SERVICE_LEVELS:
            fail(f"the serviceLevel column's allowed values are {values}, expected {SERVICE_LEVELS} in <inputValues><text>")


def main() -> None:
    _, root = load_graph(find_project(PROJECT))
    checks, hours = table_for(root, "checks"), table_for(root, "storageHours")
    check_rows(checks, "checks", CHECK_ROWS)
    check_rows(hours, "storageHours", HOUR_ROWS, float(DEFAULT_HOURS))
    check_allowed_values(root)
    for case in CASES:
        want = expected(case)
        got = {"checks": answer(checks, case), "storageHours": answer(hours, case)}
        for name, value in want.items():
            if not same_value(got[name], value):
                fail(f"{case} returned {name}={got[name]!r}, expected {value!r}")
    print(f"OK: rows in clause order, allowed values set, and all {len(CASES)} cases match")


if __name__ == "__main__":
    main()
