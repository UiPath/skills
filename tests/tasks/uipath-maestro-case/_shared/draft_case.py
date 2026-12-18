"""Helpers the draft-mode graders share: find the plan, read it, tell blank boxes from built tasks."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from case_check import find_caseplan, find_stages, find_triggers  # noqa: E402

KIND_SUFFIX = re.compile(r"\s\[[^\[\]]+\](?=\s*(?:→|->|$))")
BOX_LABEL = re.compile(r"\S(?:.*?\S)? \[(?P<kind>[^\[\]\s][^\[\]]*)\](?:\s*(?:→|->)\s*\S.*)?")

# The Box kinds table of draft-skeleton.md: label kind -> blank task type in the compiled plan.
CONNECTOR_TYPES = ("execute-connector-activity", "wait-for-connector")
KIND_TYPES = {
    "Human task": "action",
    "RPA workflow": "rpa",
    "Agent": "agent",
    "API workflow": "api-workflow",
    "Function": "function",
    "Maestro process": "process",
    "Case": "case-management",
    "Data Fabric": "execute-connector-activity",
    "Document extraction": "process",
    "Business rule": "process",
    "Script": "process",
    "HTTP request": "process",
    "Timer": "process",
}


def kind_mismatch(label: str, task_type: str) -> bool:
    """True when a box's label kind and its blank task type disagree with the Box kinds table."""
    match = BOX_LABEL.fullmatch(label)
    if not match:
        return False
    expected = KIND_TYPES.get(match.group("kind"))
    return task_type != expected if expected else task_type not in CONNECTOR_TYPES


def fail(msg: str) -> int:
    print(f"FAIL: {msg}", file=sys.stderr)
    return 1


def load_plan() -> tuple[str, dict]:
    path = find_caseplan()
    with open(path, encoding="utf-8") as fh:
        return path, json.load(fh)


def stages(doc: dict) -> list[dict]:
    return find_stages(doc, include_exception=True)


def stage_label(stage: dict) -> str:
    return (stage.get("data") or {}).get("label") or ""


def tasks(doc: dict) -> list[tuple[str, dict]]:
    """Every task with its stage's label, stage by stage in plan order."""
    found = []
    for stage in stages(doc):
        for lane in (stage.get("data") or {}).get("tasks") or []:
            for task in lane if isinstance(lane, list) else [lane]:
                if isinstance(task, dict):
                    found.append((stage_label(stage), task))
    return found


def is_blank(task: dict) -> bool:
    """A skeleton box: `unresolved('<kind>')` compiles to an empty `data` block."""
    return not task.get("data")


def label_of(task: dict) -> str:
    return task.get("displayName") or ""


def trigger_kinds(doc: dict) -> list[str]:
    """`manual`, `timer`, `event` (a placeholder event trigger) or the trigger's own service type, one per trigger."""
    kinds = []
    for node in find_triggers(doc):
        inputs = (node.get("data") or {}).get("inputs") or {}
        service = str(inputs.get("serviceType") or "None")
        # A placeholder `eventTrigger({ name, object, description })` binds no connector: no connector inputs, context only objectName.
        context = [(c or {}).get("name") for c in inputs.get("context") or []]
        placeholder = (service == "Intsvc.EventTrigger" and set(inputs) <= {"serviceType", "entryPointId", "context", "outputs"}
                       and ("context" not in inputs or context == ["objectName"]))
        kinds.append("manual" if service == "None" else "event" if placeholder else service.lower())
    return kinds


# The one warning a skeleton may keep: one per blank box.
SKELETON_WARNINGS = ("TASK_NOT_CONFIGURED",)


def unexpected_codes(issues: list, allowed: tuple[str, ...]) -> list[str]:
    return sorted({str(i.get("Code")) for i in issues if isinstance(i, dict) and i.get("Code") not in allowed})


def validate(path: str, allowed: tuple[str, ...] | None = None) -> int:
    """`uip maestro case validate --strict` must report Valid, with no finding outside `allowed` when given."""
    try:
        run = subprocess.run(
            ["uip", "maestro", "case", "validate", path, "--strict", "--output", "json"],
            capture_output=True, text=True, timeout=150,
        )
    except (OSError, subprocess.TimeoutExpired) as err:
        return fail(f"uip maestro case validate did not run: {err}")
    start = run.stdout.find("{")
    try:
        data = (json.loads(run.stdout[start:]).get("Data") or {}) if start >= 0 else {}
    except json.JSONDecodeError:
        data = {}
    status = data.get("Status")
    if run.returncode != 0 or status != "Valid":
        return fail(f"validate --strict exit {run.returncode}, status {status!r}\n{run.stdout[-2000:]}\n{run.stderr[-1000:]}")
    if allowed is not None:
        extra = unexpected_codes(data.get("Issues") or [], allowed)
        if extra:
            return fail(f"{path} keeps validate findings a skeleton must fix: {extra}")
    print(f"OK: {path} validates (strict)")
    return 0
