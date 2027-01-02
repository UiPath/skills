#!/usr/bin/env python3
"""One step is renamed and the rest of an old process comes back as it was.

The file holds sixteen kinds of step, some of which no tool offers any more. An
edit that rebuilds the file loses or rewrites them, so the whole tree is compared,
the diagram included.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")))
from _shared.bpmn_check import parse_bpmn, require_di_for_visible_elements, require_sequence_integrity  # noqa: E402
from _shared.edit_check import by_id, canonical, fail, load_original, local  # noqa: E402

STEP, OLD, NEW = "Task_Stock", "Check stock", "Check warehouse stock"


def first_difference(before, after, where: str = "") -> str:
    """Where two trees part, in words."""
    here = f"{where}/{local(before.tag)}" + (f"#{before.get('id')}" if before.get("id") else "")
    if local(before.tag) != local(after.tag):
        return f"{here}: became {local(after.tag)}"
    for key in sorted({*before.attrib, *after.attrib}):
        if before.get(key) != after.get(key):
            return f"{here}: {key} was {before.get(key)!r}, now {after.get(key)!r}"
    if (before.text or "").strip() != (after.text or "").strip():
        return f"{here}: its text changed"
    for old, new in zip(before, after, strict=False):
        if canonical(old) != canonical(new):
            return first_difference(old, new, here)
    return f"{here}: had {len(before)} parts, now {len(after)}"


def main() -> None:
    path, edited = parse_bpmn("LegacyOrders")
    original = load_original("nodes/contract_variant_wrappers", "LegacyOrders.bpmn")
    step = by_id(edited, STEP)
    if step is None:
        fail(f"the step {OLD!r} ({STEP}) is gone")
    if step.get("name") != NEW:
        fail(f"the step is called {step.get('name')!r}, not {NEW!r}")
    step.set("name", OLD)
    if canonical(original) != canonical(edited):
        fail(f"more than the name changed: {first_difference(original, edited)}")
    require_sequence_integrity(edited)
    require_di_for_visible_elements(edited)
    print(f"OK: {path} has the new name and nothing else changed")


if __name__ == "__main__":
    main()
