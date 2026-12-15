#!/usr/bin/env python3
"""Grades the `Member checks` set an agent writes for MemberPrices.

Both decisions are literal expressions keyed by their own name twice. They call the
`memberPrice` knowledge model, which the offline evaluator does not run, so this grader works
the member price out itself: 10% off, rounded to cents, as `decimal(price * 0.9, 2)` does.
"""

from __future__ import annotations

import os
import sys
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "_shared"))

from graph_check import check_eval_set, decisions, same_value  # noqa: E402
from rules_check import NS, fail, find_project, load_graph  # noqa: E402

PROJECT = "MemberPrices"
SET_NAME = "Member checks"
CASES = [{"itemPrice": 100, "deliveryFee": 5}, {"itemPrice": 19.99, "deliveryFee": 4.99}]
FIXTURE = Path(__file__).resolve().parents[2] / "author" / "testdata" / PROJECT
# Each decision and the input it prices.
PRICED = {"memberItemPrice": "itemPrice", "memberDeliveryFee": "deliveryFee"}


def member_price(price: float) -> float:
    return float((Decimal(str(price)) * Decimal("0.9")).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN))


def literal_texts(root) -> dict:
    return {d.get("name"): d.findtext("dmn:literalExpression/dmn:text", default="", namespaces=NS) for d in decisions(root)}


if __name__ == "__main__":
    project = find_project(PROJECT)
    root = load_graph(project)[1]
    if literal_texts(root) != literal_texts(load_graph(FIXTURE)[1]):
        fail("the decisions' expressions changed; the rule was to stay as it is")
    eval_set, _ = check_eval_set(project, root, SET_NAME, CASES)
    for point in eval_set.get("evaluations") or []:
        inputs, expected = point.get("inputs") or {}, point.get("expectedOutput") or {}
        for decision, field in PRICED.items():
            want = member_price(inputs[field])
            got = (expected.get(decision) or {}).get(decision)
            if not same_value(got, want):
                fail(f"data point {point.get('name')!r} expects {decision}={got!r}, the member price of {inputs[field]} is {want}")
    print(f"OK: {SET_NAME} keys both decisions by name and expects the member prices")
