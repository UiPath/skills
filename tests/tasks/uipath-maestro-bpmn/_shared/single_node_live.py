#!/usr/bin/env python3
"""Shared plumbing for the single_node live graders.

Each grader runs the agent's process under `uip maestro bpmn debug` from its own
sandbox with inputs it picks, then asserts what the run returned. The prompts
forbid the agent's own debug, so these runs are the only execution.

`run_debug` stays in each checker so test_criterion_budgets.py can price it.
"""

from __future__ import annotations

import json
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

try:
    from _shared import bpmn_check
    from _shared.bpmn_live import (
        BPMN_NS, UIPATH_NS, CheckFailure, declarations, get_ci, import_exact, named_values, q, root_scope,
    )
except ImportError:  # imported with _shared itself on sys.path (unit tests)
    import bpmn_check
    from bpmn_live import (
        BPMN_NS, UIPATH_NS, CheckFailure, declarations, get_ci, import_exact, named_values, q, root_scope,
    )

PROJECT_FILE = "project.uiproj"


def stage_project(bpmn_path: Path, stage_dir: Path) -> Path:
    """Copy the project's top-level files into `stage_dir/<Name>/`.

    The skill scaffolds a root-level `<Name>.bpmn` with `bpmn init --path .`, so
    the project directory can be the workspace itself. Importing that directly
    copies the grader's own run directory into itself (`ENAMETOOLONG`), and
    would upload every unrelated workspace file to Studio Web.
    """

    project_dir = bpmn_path.parent
    if not (project_dir / PROJECT_FILE).is_file():
        raise CheckFailure(
            f"no {PROJECT_FILE} beside {bpmn_path}: the process is not a runnable Maestro "
            "project (`uip maestro bpmn init` scaffolds one)"
        )
    target = stage_dir / bpmn_path.stem
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    for item in project_dir.iterdir():
        if item.is_file() and not item.name.startswith("."):
            shutil.copy2(item, target / item.name)
    return target / bpmn_path.name


def prepare(name: str, run_dir: Path) -> tuple[Path, ET.Element, Path]:
    """Locate `<name>.bpmn`, stage and import it; return (bpmn, process, project)."""

    bpmn_path = bpmn_check.locate_bpmn(f"{name}.bpmn", [run_dir])
    try:
        root = ET.parse(bpmn_path).getroot()
    except ET.ParseError as exc:
        raise CheckFailure(f"{bpmn_path} is not well-formed XML: {exc}") from None
    process = root.find(q(BPMN_NS, "process"))
    if process is None:
        raise CheckFailure(f"{bpmn_path} has no bpmn:process")
    staged = stage_project(bpmn_path, run_dir / "source")
    project = import_exact(staged, staged.parent, run_dir / f"{name}LiveEval")
    return bpmn_path, process, project


def loose_json(value: Any) -> Any:
    """A value the process may have serialized itself, parsed back."""
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    return value


def output_values(process: ET.Element, variables_data: Any, name: str) -> list[Any]:
    """Every non-null runtime value of the process output `name`."""
    values = [loose_json(v) for v in named_values(process, variables_data, name)]
    if not values:
        raise CheckFailure(f"the run left the process output {name!r} empty; {explain(process, variables_data)}")
    return values


def explain(process: ET.Element, variables_data: Any) -> str:
    """What the process declares and maps at its end events, and what the run set:
    the CI artifact scrub drops the workspace, so this is all a failure leaves."""
    declared = [
        f"{d.tag.rsplit('}', 1)[-1]} {d.attrib.get('name') or d.attrib.get('id')}:{d.attrib.get('type')}"
        for d in declarations(process)
    ]
    ends = [
        f"{event.attrib.get('id')}: {row.attrib.get('name')} <- {row.attrib.get('source')}"
        for event in process.iter(q(BPMN_NS, "endEvent"))
        for row in event.iter(q(UIPATH_NS, "output"))
    ]
    try:
        set_vars = sorted(k for k, v in (get_ci(root_scope(variables_data), "Globals", {}) or {}).items() if v is not None)
    except CheckFailure:
        set_vars = []
    return f"declared {declared}; end-event mappings {ends or 'none'}; variables set by the run {set_vars}"[:1500]


def executions(debug_data: Any, status: str = "completed") -> list[tuple[str, str]]:
    """(ElementId, ElementType) of every element execution with `status`, in run order."""
    return [
        (str(get_ci(item, "ElementId") or ""), str(get_ci(item, "ElementType") or ""))
        for item in get_ci(debug_data, "ElementExecutions", []) or []
        if isinstance(item, dict) and str(get_ci(item, "Status") or "").casefold() == status
    ]


def require_completed_type(debug_data: Any, element_type: str) -> list[str]:
    ids = [i for i, t in executions(debug_data) if t == element_type]
    if not ids:
        seen = sorted({t for _, t in executions(debug_data)})
        raise CheckFailure(f"no {element_type} completed in the run; completed types: {seen}")
    return ids


def field(row: Any, key: str) -> Any:
    """`row[key]`, ignoring case: variables-all re-cases object keys (`name` reads back `Name`)."""
    return get_ci(row, key)


def report(label: str, inputs: Any, values: list[Any]) -> str:
    return f"{label}; inputs {json.dumps(inputs)}; output read back {json.dumps(values, default=str)[:800]}"
