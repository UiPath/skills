#!/usr/bin/env python3
"""HITL multi-outcome routing check.

The manager's step is an Actions.HITL user task. The process is run once for each
button, and each answer has to lead to its own step and its own ending. One gateway
with three ways out and two gateways in a row both do that.
"""

from __future__ import annotations

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from _shared.bpmn_check import (  # noqa: E402
    elements,
    fail,
    has_uipath_extension,
    parse_bpmn,
    require_di_for_visible_elements,
    require_no_private_connector_values,
    require_sequence_integrity,
    tag_case_hint,
)
from _shared.process_run import _forms, finished, process_run  # noqa: E402


NAMES = re.compile(r"approv|reject|escalat", re.IGNORECASE)


def main() -> None:
    path, root = parse_bpmn("LeaveRequestBpmn")

    hitl = [t for t in elements(root, "userTask") if has_uipath_extension(t, "Actions.HITL")]
    if not hitl:
        fail("no bpmn:userTask carrying an Actions.HITL uipath:activity shell" + tag_case_hint(root, "userTask"))

    forms = {name: form for name, form in _forms(root).items() if NAMES.search(" ".join(b.get("name") or "" for b in form["outcomes"]))}
    if not forms:
        fail(f"no form lets the manager approve, reject or escalate; the forms: {_forms(root)}")
    ways = {}
    for said in ("approv", "reject", "escalat"):
        steps = {}
        for name, form in forms.items():
            button = next((b["name"] for b in form["outcomes"] if re.search(said, b.get("name") or "", re.IGNORECASE)), None)
            if button is None:
                fail(f"the manager has no button for {said!r}; the buttons: {[b.get('name') for b in form['outcomes']]}")
            steps["^" + re.escape(name) + "$"] = f"({json.dumps({'Action': button})})"
        run = finished(process_run(root, steps=steps), f"the manager answers {said}")
        after = [step for step in run["did"] if step not in forms]
        if not after:
            fail(f"nothing is done when the manager answers {said!r}")
        ways[said] = (tuple(run["ends"]), after[-1])
    if len({end for end, _ in ways.values()}) < 3 or len({step for _, step in ways.values()}) < 3:
        fail(f"the three answers do not each get their own step and ending: {ways}")

    require_no_private_connector_values(root)
    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    print(f"OK: {path} routes the HITL outcome into three steps and endings")


if __name__ == "__main__":
    main()
