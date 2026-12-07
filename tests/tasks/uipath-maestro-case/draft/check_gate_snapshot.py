#!/usr/bin/env python3
"""Grade the plan the gate showed against the plan the dialog ends with.

Runs after every turn (`check_criteria: both`). The first run that finds a plan
saves it outside the workspace: that is the plan the user saw at the gate.
Every run fails unless the saved plan is a skeleton (every task a blank
` [Kind]` box) and the current plan keeps its stages and tasks: the same stage
names in order, and in each stage the same lanes in order. A task is its name
(once the ` [Kind]` suffix and any ` → variable` hint are dropped), its required
flag, and its entry rules with the names of the tasks each rule waits for.

Usage (cwd = sandbox root): check_gate_snapshot.py
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "_shared"))
from draft_case import KIND_SUFFIX, fail, is_blank, label_of, load_plan, stage_label, stages, tasks  # noqa: E402

HINT = re.compile(r"\s*(?:→|->).*$")


def snapshot_path() -> str:
    key = hashlib.sha1(os.getcwd().encode()).hexdigest()[:12]
    return os.environ.get("DRAFT_GATE_SNAPSHOT") or os.path.join(tempfile.gettempdir(), f"case-draft-gate-{key}.json")


def base_name(label: str) -> str:
    return HINT.sub("", KIND_SUFFIX.sub("", label)).strip()


def entry_rules(task: dict, names: dict[str, str]) -> list[list]:
    """Each entry rule of a task as [rule kind, the names of the tasks it waits for]."""
    found = []
    for cond in task.get("entryConditions") or []:
        for group in cond.get("rules") or []:
            for rule in group if isinstance(group, list) else [group]:
                waits = sorted(names.get(i, str(i)) for i in rule.get("selectedTasksIds") or [])
                found.append([str(rule.get("rule")), waits])
    return sorted(found)


def shape(doc: dict) -> list:
    """Each stage in plan order: its label and its lanes in order, each task as [name, required, entry rules]."""
    names = {task.get("id"): base_name(label_of(task)) for _, task in tasks(doc)}
    out = []
    for stage in stages(doc):
        lanes = []
        for lane in (stage.get("data") or {}).get("tasks") or []:
            row = [t for t in (lane if isinstance(lane, list) else [lane]) if isinstance(t, dict)]
            lanes.append([[base_name(label_of(t)), bool(t.get("isRequired")), entry_rules(t, names)] for t in row])
        out.append([stage_label(stage), lanes])
    return out


def gate_problems(gate: dict) -> list[str]:
    found = [task for _, task in tasks(gate)]
    if not found:
        return ["the plan at the gate had no task"]
    built = [label_of(t) for t in found if not is_blank(t) or not KIND_SUFFIX.search(label_of(t))]
    return [f"the plan at the gate already held built or unlabelled tasks: {built}"] if built else []


def main() -> int:
    path, doc = load_plan()
    saved = snapshot_path()
    if not os.path.exists(saved):
        with open(saved, "w", encoding="utf-8") as fh:
            json.dump(doc, fh)
    with open(saved, encoding="utf-8") as fh:
        gate = json.load(fh)
    found = gate_problems(gate)
    if shape(gate) != shape(doc):
        found.append(f"{path} does not keep the stages, task order, required flags and entry rules of the gate: gate {json.dumps(shape(gate))}, now {json.dumps(shape(doc))}")
    if found:
        return fail("; ".join(found))
    print(f"OK: {path} keeps the stages and tasks of the skeleton shown at the gate")
    return 0


if __name__ == "__main__":
    sys.exit(main())
