#!/usr/bin/env python3
"""Grades DiscountRules, whose tier lookup sits in a business knowledge model the decision calls.

Structure, then values. The prompt leaves the model's signature to the agent, so the values are
graded through the decision: `check_answers` evaluates the cell `discount` answers with and runs
its call through the model's own table or expression, with the arguments bound by position.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "_shared"))

from graph_check import (  # noqa: E402
    check_annotations_attached,
    check_answers,
    check_knowledge_models,
    check_no_overlap,
    knowledge_models,
    model_calls,
)
from rules_check import NS, fail, find_project, load_graph  # noqa: E402

PROJECT = "DiscountRules"
DISCOUNT = {"Gold": (10, 15), "Silver": (5, 7.5), "Standard": (0, 2)}
CASES = [({"customerTier": tier, "orderTotal": total}, {"discount": DISCOUNT[tier][total >= 1000]})
         for tier in DISCOUNT for total in (0, 999.99, 1000, 2500)]


def main() -> None:
    _, root = load_graph(find_project(PROJECT))
    check_knowledge_models(root)

    # The decision has to call the model, not inline the lookup it was asked to extract.
    models = {m.get("name") for m in knowledge_models(root)}
    callers = [d for d in root.findall("dmn:decision", NS)
               if d.findall("dmn:knowledgeRequirement/dmn:requiredKnowledge", NS)]
    if not callers:
        fail(f"no decision calls {sorted(models)}; the lookup was asked for as a knowledge model")

    # Read from the FEEL each caller runs, not from all of its descendant text: a decision can
    # inline the lookup and name the model in a rule annotation, which a text search reads as a call.
    for name in models:
        if not any(model_calls(caller, name or "") for caller in callers):
            fail(f"no decision's logic calls {name}(...), so the model is wired but never used")

    check_answers(root, CASES)
    check_annotations_attached(root)
    check_no_overlap(root)
    print(f"OK: {sorted(models)} declared and called, all {len(CASES)} cases return the discount, "
          f"and the diagram is annotated and whole")


if __name__ == "__main__":
    main()
