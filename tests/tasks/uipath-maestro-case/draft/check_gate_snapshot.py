#!/usr/bin/env python3
"""Grade the plan the gate showed against the plan the dialog ends with.

`_setup/save_gate_plan.py` runs after every turn (`check_criteria: both`) and
saves the first plan it finds outside the workspace: that is the plan the user
saw at the gate. This script only reads that copy, and fails when there is none.
It also fails unless the saved plan is a skeleton (every task a blank
` [Kind]` box) and the current plan keeps its stages and tasks: the same stage
names in order, each stage's entry and exit conditions, and in each stage the
same lanes in order. A task is its name (once the ` [Kind]` suffix and any
` → variable` hint are dropped), its required flag and its entry conditions.
The case exit rules are compared too. A condition keeps its rule groups and every
field of each rule; generated ids are dropped, and a rule's stage and task ids
become the names of those stages and tasks.

Usage (cwd = sandbox root): check_gate_snapshot.py
"""

from __future__ import annotations

import glob
import hashlib
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "_shared"))
from case_check import find_caseplan  # noqa: E402
from draft_case import KIND_SUFFIX, fail, is_blank, label_of, load_plan, stage_label, stages, tasks  # noqa: E402

HINT = re.compile(r"\s*(?:→|->).*$")


def snapshot_path() -> str:
    """The directory `_setup/save_gate_plan.py` saves to: keep the two in step."""
    key = hashlib.sha1(os.getcwd().encode()).hexdigest()[:12]
    return os.environ.get("DRAFT_GATE_SNAPSHOT") or os.path.join(tempfile.gettempdir(), f"case-draft-gate-{key}")


def base_name(label: str) -> str:
    return HINT.sub("", KIND_SUFFIX.sub("", label)).strip()


def rule_shape(rule: dict, names: dict[str, str]) -> str:
    """One rule with every field but its id; stage and task ids become names."""
    out = {}
    for key, value in rule.items():
        if key == "id":
            continue
        if key in ("selectedStageIds", "selectedTasksIds") and isinstance(value, list):
            value = sorted(names.get(i, str(i)) for i in value)
        out[key] = value
    return json.dumps(out, sort_keys=True)


def conditions(items: list | None, names: dict[str, str], keep_name: bool = True) -> list[str]:
    """Each condition with its rule groups (each group's rules as a set); ids dropped."""
    found = []
    for cond in items or []:
        groups = []
        for group in cond.get("rules") or []:
            rules = group if isinstance(group, list) else [group]
            groups.append(sorted(rule_shape(r, names) for r in rules if isinstance(r, dict)))
        rest = {k: v for k, v in cond.items() if k not in ("id", "rules") and (keep_name or k != "displayName")}
        found.append(json.dumps({"groups": sorted(groups), **rest}, sort_keys=True))
    return sorted(found)


def shape(doc: dict) -> list:
    """The stages in plan order with their conditions and lanes, then the case exit rules."""
    names = {task.get("id"): base_name(label_of(task)) for _, task in tasks(doc)}
    names.update({stage.get("id"): stage_label(stage) for stage in stages(doc)})
    out = []
    for stage in stages(doc):
        data = stage.get("data") or {}
        lanes = []
        for lane in data.get("tasks") or []:
            row = [t for t in (lane if isinstance(lane, list) else [lane]) if isinstance(t, dict)]
            lanes.append([[base_name(label_of(t)), bool(t.get("isRequired")),
                           conditions(t.get("entryConditions"), names, keep_name=False)] for t in row])
        out.append([stage_label(stage), conditions(data.get("entryConditions"), names),
                    conditions(data.get("exitConditions"), names), lanes])
    exits = (doc.get("metadata") or {}).get("caseExitRules")
    return [out, conditions(exits, names)]


def gate_problems(gate: dict) -> list[str]:
    found = [task for _, task in tasks(gate)]
    if not found:
        return ["the plan at the gate had no task"]
    built = [label_of(t) for t in found if not is_blank(t) or not KIND_SUFFIX.search(label_of(t))]
    return [f"the plan at the gate already held built or unlabelled tasks: {built}"] if built else []


def main() -> int:
    saved = snapshot_path()
    if not os.path.isdir(saved):
        return fail(f"no plan was saved at the gate: {saved} does not exist, so there is nothing to compare the build with")
    path, doc = load_plan()
    with open(find_caseplan(os.path.join(glob.escape(saved), "**", "caseplan.json")), encoding="utf-8") as fh:
        gate = json.load(fh)
    found = gate_problems(gate)
    if shape(gate) != shape(doc):
        found.append(f"{path} does not keep the stages, conditions, task order and required flags of the gate: gate {json.dumps(shape(gate))}, now {json.dumps(shape(doc))}")
    if found:
        return fail("; ".join(found))
    print(f"OK: {path} keeps the stages and tasks of the skeleton shown at the gate")
    return 0


if __name__ == "__main__":
    sys.exit(main())
