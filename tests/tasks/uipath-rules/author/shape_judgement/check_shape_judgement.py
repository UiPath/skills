#!/usr/bin/env python3
"""Grades the shape the agent chose for a policy whose prompt names no shape.

`single`: ShippingRules answers one value, so it stays one decision, though the policy
walks through an "oversized" step first. `shared`: ClaimsRules' approval and routing have
separate owners and share one definition of the claim tier, so each answer is its own
decision and the tier is a third both require, not a knowledge model. `model`: MemberPrices runs one price calculation on two different
arguments, so the calculation is a knowledge model each answer calls. A call is FEEL the
offline evaluator does not run, so `model` grades structure only. `routes`: ParcelIncidents
answers one value by three named routes that each check their own facts, sent as one object, so
no table is wide, the shared limit is written once, and the input is a typed structure.
"""

from __future__ import annotations

import itertools
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "_shared"))

from graph_check import (  # noqa: E402
    check_graph_cases,
    check_knowledge_models,
    decision_for_output,
    decisions,
    executable_text,
    knowledge_models,
    model_calls,
    required,
)
from rules_check import NS, fail, find_project, input_columns, load_graph, load_rule  # noqa: E402

SHIPPING = [({"weightKg": weight, "zone": zone},
             {"carrier": "Freight" if weight > 30 else {"Domestic": "Post", "International": "Courier"}[zone]})
            for weight in (0, 12.5, 30, 30.01, 80) for zone in ("Domestic", "International")]
CLAIMS = [({"claimAmount": amount, "customerYears": years},
           {"approved": amount <= 10000 or years >= 5, "queue": "Senior" if amount > 10000 else "General"})
          for amount in (0, 10000, 10001, 250000) for years in (0, 4, 5, 20)]

INCIDENT = {"type": "string", "injury": "boolean", "hazardousGoods": "boolean", "photosAttached": "boolean",
            "packagingIntact": "boolean", "perishable": "boolean", "guaranteedDelivery": "boolean",
            "signatureOnFile": "boolean", "trackingActive": "boolean", "declaredValue": "number",
            "repairCost": "number", "daysLate": "number", "daysSinceLastScan": "number"}
# The skill says about 8. One table over every route needs 12 or more.
MAX_COLUMNS = 10


def handling(i: dict) -> str:
    if i["injury"] or i["hazardousGoods"]:
        return "Safety team"
    high = i["declaredValue"] is not None and i["declaredValue"] > 2000
    if i["type"] == "Damaged":
        return ("Request photos" if not i["photosAttached"] else "Inspector" if high else
                "Reject" if i["packagingIntact"] else "Replace" if i["repairCost"] > 150 else "Repair")
    if i["type"] == "Late":
        return ("Refund" if i["perishable"] or (i["guaranteedDelivery"] and i["daysLate"] >= 1) else
                "Voucher" if i["daysLate"] > 10 else "Apologize")
    return ("Reject" if i["signatureOnFile"] else
            "Wait" if i["trackingActive"] and i["daysSinceLastScan"] < 7 else "Investigate" if high else "Refund")


def incidents() -> list:
    """Every route's facts crossed, the other routes' facts null as the caller sends them."""
    flags = (True, False)
    routes = {
        "Damaged": {"photosAttached": flags, "declaredValue": (2000, 2001), "packagingIntact": flags,
                    "repairCost": (150, 151)},
        "Late": {"perishable": flags, "guaranteedDelivery": flags, "daysLate": (0, 1, 10, 11)},
        "Lost": {"signatureOnFile": flags, "trackingActive": flags, "daysSinceLastScan": (6, 7),
                 "declaredValue": (2000, 2001)},
    }
    cases = []
    for kind, facts in routes.items():
        for injury, hazardous in ((False, False), (True, False), (False, True)):
            for values in itertools.product(*facts.values()):
                incident = {**dict.fromkeys(INCIDENT), "type": kind, "injury": injury, "hazardousGoods": hazardous,
                            **dict(zip(facts, values))}
                cases.append(({"incident": incident}, {"handling": handling(incident)}))
    return cases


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
    print(f"OK: {shared} holds the calculation, and each price calls it with its own argument")


def check_structured_input(root) -> None:
    inputs = {e.get("name"): e.find("dmn:variable", NS) for e in root.findall("dmn:inputData", NS)}
    if set(inputs) != {"incident"}:
        fail(f"the rule takes {sorted(map(str, inputs))}; the caller sends one object named incident")
    type_ref = inputs["incident"].get("typeRef") if inputs["incident"] is not None else None
    item = next((e for e in root.findall("dmn:itemDefinition", NS) if e.get("name") == type_ref), None)
    if item is None:
        fail(f"incident is typed {type_ref!r}, not by an itemDefinition; the caller cannot see its fields")
    fields = {c.get("name"): (c.findtext("dmn:typeRef", default="", namespaces=NS) or "").strip()
              for c in item.findall("dmn:itemComponent", NS)}
    if fields != INCIDENT:
        fail(f"incident declares the fields {fields}, expected {INCIDENT}")


def grade_routes() -> None:
    _, root = load_graph(find_project("ParcelIncidents"))
    check_structured_input(root)
    for decision in decisions(root):
        name, table = decision.get("name"), decision.find("dmn:decisionTable", NS)
        width = len(input_columns(table)) if table is not None else 0
        if width > MAX_COLUMNS:
            fail(f"decision {name!r} has {width} input columns; each route checks its own facts in its own decision")
        if len(re.findall(r"\bif\b", executable_text(decision))) > 2:
            fail(f"decision {name!r} hides its cases in nested ifs; a table shows them as rows")
        if not (decision.get("label") or "").strip():
            fail(f"decision {name!r} has no label for a business reader")
    limits = [d.get("name") for d in decisions(root) if re.search(r"\b2000\b", executable_text(d))]
    if len(limits) != 1:
        fail(f"the high value limit is written in {limits}; one decision holds it and both routes read that")
    cases = incidents()
    check_graph_cases(root, cases)
    print(f"OK: a typed incident, no table over {MAX_COLUMNS} columns, one limit, and all {len(cases)} cases match")


if __name__ == "__main__":
    modes = {"single": grade_single, "shared": grade_shared, "model": grade_model, "routes": grade_routes}
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in modes:
        fail(f"mode must be one of {sorted(modes)}, got {mode!r}")
    modes[mode]()
