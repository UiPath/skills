#!/usr/bin/env python3
"""Grade the plan the gate showed against the plan the dialog ends with.

Runs after every turn (`check_criteria: both`). The first run that finds a plan
saves it outside the workspace: that is the plan the user saw at the gate.
Every run fails unless the saved plan is a skeleton (every task a blank
` [Kind]` box) and the current plan keeps its stages and tasks: the same stage
names in order, and in each stage the same task names once the ` [Kind]`
suffix and any ` → variable` hint are dropped.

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


def shape(doc: dict) -> list[tuple[str, list[str]]]:
    """Each stage's label with the sorted base names of its tasks, in plan order."""
    by_stage = {stage_label(s): [] for s in stages(doc)}
    for stage, task in tasks(doc):
        by_stage[stage].append(base_name(label_of(task)))
    return [(stage, sorted(names)) for stage, names in by_stage.items()]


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
        found.append(f"{path} does not keep the stages and tasks of the gate: gate {shape(gate)}, now {shape(doc)}")
    if found:
        return fail("; ".join(found))
    print(f"OK: {path} keeps the stages and tasks of the skeleton shown at the gate")
    return 0


if __name__ == "__main__":
    sys.exit(main())
