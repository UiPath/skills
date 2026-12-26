#!/usr/bin/env python3
"""The repair fixes both causes and changes nothing else.

The fixture reads an undeclared variable on one path and has no condition on the
other. Each path must decide at 1000 the way the request says, with no default path,
and everything but the two conditions stays as it was. The amount is ``claimAmount``,
which the start fills: only the start can read the input itself.
"""

from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from _shared.bpmn_check import NS, parse_bpmn  # noqa: E402
from _shared.edit_check import by_id, canonical, fail, load_original  # noqa: E402

AMOUNT = r"vars\.(?:Var_ClaimAmount|claimAmount)\b"
PATHS = {"Flow_Manager": {999: False, 1000: False, 1001: True}, "Flow_Auto": {999: True, 1000: True, 1001: False}}


def condition(root, flow: str) -> str:
    element = by_id(root, flow)
    if element is None:
        fail(f"path {flow} is gone")
    found = element.find("bpmn:conditionExpression", NS)
    text = (found.text or "").strip() if found is not None else ""
    if not text:
        fail(f"path {flow} has no condition")
    return re.sub(r"^=(?:js:)?", "", text)


def holds(text: str, amount: int) -> bool:
    """A comparison of the amount, in the JavaScript a condition is written in."""
    python = re.sub(AMOUNT, str(amount), text)
    python = python.replace("&&", " and ").replace("||", " or ").replace("===", "==").replace("!==", "!=")
    python = re.sub(r"!(?!=)", " not ", python)
    if not re.fullmatch(r"(?:\d|\.|\s|[()<>=!]|and|or|not)+", python):
        fail(f"condition {text!r} reads something other than the amount the process holds")
    return bool(eval(python.strip()))  # noqa: S307  only digits, comparisons and and/or/not get here


def main() -> None:
    _path, root = parse_bpmn("ExpenseApproval")
    original = load_original("diagnose/validate_fix_loop", "ExpenseApproval.bpmn")
    gateway = by_id(root, "Gw_Route")
    if gateway is None or gateway.get("default"):
        fail("a default path hides the missing condition instead of fixing it")
    for flow, expected in PATHS.items():
        text = condition(root, flow)
        for amount, taken in expected.items():
            if holds(text, amount) is not taken:
                fail(f"for an amount of {amount}, {flow} is {'not ' if taken else ''}taken: {text!r}")
    for tree in (original, root):
        for flow in PATHS:
            element = by_id(tree, flow)
            for found in element.findall("bpmn:conditionExpression", NS):
                element.remove(found)
            if not len(element):
                element.text = None
    if canonical(original) != canonical(root):
        fail("the repair changed more than the two conditions")
    print("OK: both paths decide on the declared amount, and nothing else changed")


if __name__ == "__main__":
    main()
