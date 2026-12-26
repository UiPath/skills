#!/usr/bin/env python3
"""Grade the kind of element each step of a shape is.

Usage (cwd = sandbox root):
  check_skeleton_kinds.py <ProjectName> [--apps <name> ...] [--has <type> ...] [--registry-json <file>]

The model step writes each step as its element, so its kind is the element's own
type (or its ``unboundType`` tag) and its label carries no bracket. It passes
when the toolbox offers that type. ``--has`` lists the types the request calls
for, such as ``Orchestrator.StartJob`` for a named robot: each must be the kind
of at least one step.

A skeleton built by hand has bare ``bpmn:task`` boxes instead, each labeled
``<action> [<kind>]``. The kind is the short name
Studio Web's BPMN toolbox shows, from the skill's "Toolbox kinds" table
(phase-2-skeleton-guide.md) for the types that table lists, and the type's
registry ``Label`` for every other type. A connector box
(``Intsvc.ActivityExecution``) is labeled with the app it calls (``Slack``,
``Outlook``, ``Jira``), or ``Connector`` when the request names no app. App
names are open-ended, so they are opt-in: ``--apps`` lists the names the task's
prompt gives (case-insensitive, any word count); without it a connector box
must be ``[Connector]``. This passes when every bare box carries a bracketed
kind from the table, a ``registry list`` Label, or a listed app name. It fails on a box with no kind, on the long ``Label`` of a type
the table names, and on a type 1a's filter drops (case management, A2A, the
legacy HTTP request and external agents, and non-task elements such as
triggers), which the BPMN toolbox does not offer.

The table is embedded below (TOOLBOX_KINDS), not parsed from the skill: the
grader cannot assume where an agent harness installed the skill, and the
staged reference directory holds graders, not skills. Keep it in step with the
guide's table.

The Labels come from the installed CLI, not a copy pinned here:
``uip maestro bpmn registry list`` reads the CLI's built-in catalog (logged in,
a cold cache first runs tenant discovery), is the same call the agent made in 1a,
so the grade cannot drift from what the agent was shown when the CLI adds or
renames a type. ``--registry-json`` grades against a saved list instead
(fixtures).

Standalone on purpose (stdlib only, no ``_shared`` import), so it runs from a
staged copy of ``smoke/`` alone. The draft-skeleton tasks stage the parent
(``reference.directory: ..``) because check_draft_skeleton.py imports ``_shared``.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

BPMN_NS = "http://www.omg.org/spec/BPMN/20100524/MODEL"
UIPATH_NS = "http://uipath.org/schema/bpmn"
SCRIPT_TYPE = "BPMN.ScriptTask"
ACTIVITY_TAGS = ("task", "serviceTask", "sendTask", "receiveTask", "scriptTask", "userTask",
                 "businessRuleTask", "manualTask", "callActivity")
REGISTRY_TIMEOUT_SECONDS = 110  # under the criteria's `timeout: 120`, so a hang fails with this checker's message

# The types SKILL.md 1a's --output-filter drops: Studio Web generates them for
# case management, and its BPMN toolbox does not offer them.
CASE_ONLY_EXACT = {"Maestro.UpdateCaseState", "Maestro.RetrieveCaseState", "Maestro.NotificationService",
                   "Maestro.AcquireLock", "Maestro.ReleaseLock", "BPMN.Variables", "uipath:Activity"}
CASE_ONLY_PREFIX = "Maestro.Case"
# SKILL.md 1a also drops these (A2A, the legacy HTTP request, the older
# external agents) and keeps only task / call-activity elements.
OTHER_DROPPED_EXACT = {"A2A.AgentExecution", "Intsvc.HttpExecution", "Intsvc.SyncAgentExecution",
                       "Intsvc.AsyncAgentExecution", "Intsvc.SyncWorkflowExecution"}
CONNECTOR_TYPE = "Intsvc.ActivityExecution"
CONNECTOR_KIND = "Connector"

# phase-2-skeleton-guide.md "Toolbox kinds": the toolbox's short name for
# these types, used instead of their registry Label.
TOOLBOX_KINDS = {
    "Actions.HITL": "Action app",
    "Orchestrator.StartJob": "RPA workflow",
    "Orchestrator.StartAgentJob": "Agent",
    "Orchestrator.ExecuteApiWorkflowAsync": "API workflow",
    "Orchestrator.ExecuteFunctionAsync": "Function",
    "Orchestrator.BusinessRules": "Business rule",
    CONNECTOR_TYPE: CONNECTOR_KIND,
    "Orchestrator.StartAgenticProcess": "Maestro BPMN",
    "Orchestrator.StartAgenticProcessAsync": "Maestro BPMN",
    "Orchestrator.StartCaseMgmtProcess": "Maestro Case",
    "Orchestrator.StartCaseMgmtProcessAsync": "Maestro Case",
    "Orchestrator.StartFlowProcess": "Maestro Flow",
    "Orchestrator.StartFlowProcessAsync": "Maestro Flow",
}


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    sys.exit(1)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def is_case_only(extension_type: str) -> bool:
    return extension_type.startswith(CASE_ONLY_PREFIX) or extension_type in CASE_ONLY_EXACT


def is_dropped(t: dict) -> bool:
    """True for a type 1a's filter drops: case-only, A2A/legacy, or not a task element."""
    ext = t.get("ExtensionType") or ""
    if is_case_only(ext) or ext in OTHER_DROPPED_EXACT:
        return True
    element = t.get("BpmnElement")
    return bool(element) and not (element.endswith("Task") or element == "bpmn:CallActivity")


def load_registry(saved: str | None) -> list[dict]:
    if saved:
        data = json.loads(Path(saved).read_text(encoding="utf-8"))
    else:
        uip = shutil.which("uip")
        if not uip:
            fail("uip not found on PATH; cannot read the toolbox kinds")
        try:
            res = subprocess.run([uip, "maestro", "bpmn", "registry", "list", "--limit", "-1", "--output", "json"],
                                 capture_output=True, text=True, timeout=REGISTRY_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            fail(f"`uip maestro bpmn registry list` did not answer within {REGISTRY_TIMEOUT_SECONDS}s")
        try:
            data = json.loads(res.stdout)
        except ValueError:
            fail(f"`uip maestro bpmn registry list` returned no JSON (exit {res.returncode}): {res.stdout[:300]}")
    types = ((data.get("Data") or {}).get("ExtensionTypes")) or []
    if not types:
        fail("`uip maestro bpmn registry list` returned no ExtensionTypes")
    return types


def kind_sets(types: list[dict]) -> tuple[dict[str, str], dict[str, str]]:
    """(toolbox kinds, dropped kinds), each normalized text -> display text.

    A type the table lists contributes only its table kind (its long
    registry Label is not accepted); any other type contributes its registry Label,
    to the dropped map when 1a's filter drops it. The table's kinds are
    allowed even when the installed CLI does not list the type.
    """
    toolbox: dict[str, str] = {_norm(k): k for k in TOOLBOX_KINDS.values()}
    dropped: dict[str, str] = {}
    for t in types:
        ext = t.get("ExtensionType") or ""
        label = t.get("Label")
        if not label:
            continue
        if ext not in TOOLBOX_KINDS:
            (dropped if is_dropped(t) else toolbox).setdefault(_norm(label), label)
    for key in toolbox:
        dropped.pop(key, None)
    return toolbox, dropped


def bracket_candidates(name: str) -> list[str]:
    """Every ``[...]`` suffix of a box label, longest first.

    A label may itself contain brackets (``Execute business rule [Preview]``),
    so each ``[`` that opens a suffix ending in ``]`` is a candidate. A
    trailing ``→ Variable`` note (phase 2 rule: name what the box assigns) is
    dropped first.
    """
    label = re.sub(r"\s*(→|->)\s*[^\[\]]*$", "", name.strip())
    if not label.endswith("]"):
        return []
    return [label[i + 1:-1] for i, ch in enumerate(label) if ch == "["]


def step_type(el: ET.Element) -> str | None:
    """The type a step's element says it is, or None for a bare box, whose label says it.

    A typed task with no action yet (``bpmn:UserTask``) returns its element.
    """
    ext = el.find(f"{{{BPMN_NS}}}extensionElements")
    if ext is not None:
        for tag in ext.iter(f"{{{UIPATH_NS}}}tag"):
            if tag.get("key") == "unboundType":
                return (tag.text or "").strip()
        for act in ext.iter(f"{{{UIPATH_NS}}}activity"):
            kind = act.find(f"{{{UIPATH_NS}}}type")
            if kind is not None and kind.get("value"):
                return kind.get("value")
    local = el.tag.rsplit("}", 1)[1]
    if local == "scriptTask":
        return SCRIPT_TYPE
    # A plain box that sets a value is an element of its own (`name = value` in an outline).
    if local == "task" and ext is not None and ext.find(f"{{{UIPATH_NS}}}mapping/{{{UIPATH_NS}}}output") is not None:
        return "bpmn:Task"
    return None if local == "task" else f"bpmn:{local[0].upper()}{local[1:]}"


def check_types(typed: list[tuple[str, str]], types: list[dict]) -> list[str]:
    """Errors for steps whose element is a type the BPMN toolbox does not offer."""
    listed = {t.get("ExtensionType"): t for t in types}
    errors = []
    for name, kind in typed:
        if kind.startswith("bpmn:") or kind in TOOLBOX_KINDS or kind == SCRIPT_TYPE:
            continue
        if kind not in listed:
            errors.append(f"step {name!r} is {kind!r}, which `registry list` does not know")
        elif is_dropped(listed[kind]):
            errors.append(f"step {name!r} is {kind!r}, which the BPMN toolbox does not offer")
    return errors


def missing_types(wanted: list[str], typed: list[tuple[str, str]], boxes: list[str], types: list[dict]) -> list[str]:
    """Wanted types that no step is, by its element or by a bare box's label."""
    labels = {t.get("ExtensionType"): t.get("Label") or "" for t in types}
    said = {_norm(c) for box in boxes for c in bracket_candidates(box)}
    kinds = {kind for _, kind in typed}
    return [w for w in wanted
            if w not in kinds and _norm(TOOLBOX_KINDS.get(w) or labels.get(w) or w) not in said]


def find_bpmn(name: str) -> str:
    paths = [p for p in sorted(glob.glob("**/*.bpmn", recursive=True)) if "node_modules" not in p]
    hinted = [p for p in paths if os.path.basename(p).lower() == f"{name.lower()}.bpmn"]
    if not hinted:
        # Studio Web names the main file Process.bpmn, in a project folder named after the task's name.
        hinted = [p for p in paths
                  if os.path.basename(p) == "Process.bpmn" and Path(p).parent.name.lower() == name.lower()]
    in_project = [p for p in hinted if (Path(p).parent / "project.uiproj").is_file()]
    chosen = in_project or hinted
    if not chosen:
        fail(f"no {name}.bpmn found; found {paths}")
    return chosen[0]


def check(boxes: list[str], toolbox: dict[str, str], dropped: dict[str, str],
          apps: set[str] | None = None) -> list[str]:
    apps = {_norm(a) for a in (apps or ())}
    errors = []
    for box in boxes:
        candidates = bracket_candidates(box)
        if not candidates:
            errors.append(f"box {box!r} carries no `[kind]` label")
            continue
        if any(_norm(c) in toolbox for c in candidates):
            continue
        hit = next((dropped[_norm(c)] for c in candidates if _norm(c) in dropped), None)
        if hit:
            errors.append(f"box {box!r} uses {hit!r}, a type 1a's filter drops that the BPMN toolbox does not offer")
            continue
        # Anything else is valid only as a connector box's app name the task listed.
        if any(_norm(c) in apps for c in candidates):
            continue
        errors.append(f"box {box!r}: {candidates[0].strip()!r} is neither a toolbox kind from the table, a "
                      "`registry list` Label, nor a listed app name (a connector box is `[Connector]` "
                      "unless the request names the app)")
    return errors


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--apps", nargs="*", default=[], help="app names a connector box may carry")
    ap.add_argument("--has", nargs="*", default=[], help="types at least one step each must be")
    ap.add_argument("--registry-json")
    args = ap.parse_args(argv)

    path = find_bpmn(args.name)
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        fail(f"{path} is not well-formed XML: {exc}")
    boxes: list[str] = []
    typed: list[tuple[str, str]] = []
    step_tags = {f"{{{BPMN_NS}}}{tag}" for tag in ACTIVITY_TAGS}
    for el in root.iter():
        if el.tag not in step_tags:
            continue
        kind = step_type(el)
        if kind is None:
            boxes.append(el.get("name") or "")
        else:
            typed.append((el.get("name") or el.get("id") or "", kind))
    if not boxes and not typed:
        fail(f"{path} has no steps")

    types = load_registry(args.registry_json)
    toolbox, dropped = kind_sets(types)
    errors = check(boxes, toolbox, dropped, args.apps) + check_types(typed, types)
    errors += [f"no step is {w!r}, which the request calls for"
               for w in missing_types(args.has, typed, boxes, types)]
    if errors:
        print("FAIL:\n" + "\n".join(f"  - {e}" for e in errors))
        print("toolbox kinds: " + ", ".join(sorted(toolbox.values())) + " (or a listed app name, for a connector box)")
        return 1
    print(f"OK: every step in {path} is a toolbox kind: {typed + boxes}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
