#!/usr/bin/env python3
"""Grades the shape the agent chose for a policy whose prompt names no shape.

`single`: ShippingRules answers one value, so it stays one decision, though the policy
walks through an "oversized" step first. `shared`: ClaimsRules' approval and routing have
separate owners and share one definition of the claim tier, so each answer is its own
decision and the tier is a third both require, not a knowledge model. `model`: MemberPrices runs one price calculation on two different
arguments, so the calculation is a knowledge model each answer calls; `check_answers` runs
each price's call through the model, so a model holding the wrong discount or no rounding fails.
"""

from __future__ import annotations

import os
import sys
from decimal import ROUND_HALF_EVEN, Decimal

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "_shared"))

from graph_check import (  # noqa: E402
    check_answers,
    check_graph_cases,
    check_knowledge_models,
    decision_for_output,
    executable_text,
    knowledge_models,
    model_calls,
    required,
)
from rules_check import fail, find_project, load_graph, load_rule  # noqa: E402

SHIPPING = [({"weightKg": weight, "zone": zone},
             {"carrier": "Freight" if weight > 30 else {"Domestic": "Post", "International": "Courier"}[zone]})
            for weight in (0, 12.5, 30, 30.01, 80) for zone in ("Domestic", "International")]
CLAIMS = [({"claimAmount": amount, "customerYears": years},
           {"approved": amount <= 10000 or years >= 5, "queue": "Senior" if amount > 10000 else "General"})
          for amount in (0, 10000, 10001, 250000) for years in (0, 4, 5, 20)]


def member(price: str) -> float:
    """The price less 10%, to the nearest cent. No test price lands on a half cent, so every round-half mode agrees."""
    return float((Decimal(price) * Decimal("0.9")).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN))


# 19.99 -> 17.991 and 3.33 -> 2.997: a model that skips the rounding answers a third decimal.
MEMBER = [({"itemPrice": float(item), "deliveryFee": float(fee)},
           {"memberItemPrice": member(item), "memberDeliveryFee": member(fee)})
          for item, fee in (("19.99", "12.34"), ("100", "0"), ("7.77", "3.33"))]


def no_models(root) -> None:
    if knowledge_models(root):
        fail(f"the rule declares knowledge models {[m.get('name') for m in knowledge_models(root)]}; "
             f"nothing in this policy is a calculation run on different arguments")


def grade_single() -> None:
    _, root = load_rule(find_project("ShippingRules"))
    no_models(root)
    check_graph_cases(root, SHIPPING)
    print(f"OK: one decision, and all {len(SHIPPING)} cases return the carrier")


def grade_shared() -> None:
    _, root = load_graph(find_project("ClaimsRules"))
    no_models(root)
    approval, routing = decision_for_output(root, "approved"), decision_for_output(root, "queue")
    if approval is routing:
        fail("one decision answers both approved and queue; the business decides them separately")
    shared = set(required(approval, "requiredDecision")) & set(required(routing, "requiredDecision"))
    if not shared:
        fail("approved and queue require no common decision; the claim tier is decided once and read by both")
    check_graph_cases(root, CLAIMS)
    print(f"OK: the tier is one decision both answers require, and all {len(CLAIMS)} cases match")


def grade_model() -> None:
    _, root = load_graph(find_project("MemberPrices"))
    check_knowledge_models(root)
    models = [m.get("name") or "" for m in knowledge_models(root)]
    # Calls are kept per model: merged across models, two copies of the calculation, each called
    # by one price, passed although no model was shared.
    calls: dict[str, dict[str, list[str]]] = {}
    for output in ("memberItemPrice", "memberDeliveryFee"):
        decision = decision_for_output(root, output)
        if "0.9" in executable_text(decision):
            fail(f"the decision answering {output} computes the discount itself instead of calling the model")
        by_model = {model: [call.strip() for call in model_calls(decision, model)] for model in models}
        calls[output] = {model: found for model, found in by_model.items() if found}
        if not calls[output]:
            fail(f"the decision answering {output} calls none of {models}")
    if decision_for_output(root, "memberItemPrice") is decision_for_output(root, "memberDeliveryFee"):
        fail("one decision answers both prices; the caller reads them as two values")
    item, fee = calls["memberItemPrice"], calls["memberDeliveryFee"]
    shared = sorted(set(item) & set(fee))
    if not shared:
        fail(f"memberItemPrice calls {sorted(item)} and memberDeliveryFee calls {sorted(fee)}: no model is "
             f"shared, so the calculation is written twice instead of once")
    if all(item[model] == fee[model] for model in shared):
        fail(f"both prices call {shared} with {item[shared[0]]}; each passes its own price")
    check_answers(root, MEMBER)
    print(f"OK: {shared} holds the calculation, each price calls it with its own argument, "
          f"and all {len(MEMBER)} cases return the member prices")


if __name__ == "__main__":
    modes = {"single": grade_single, "shared": grade_shared, "model": grade_model}
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in modes:
        fail(f"mode must be one of {sorted(modes)}, got {mode!r}")
    modes[mode]()
