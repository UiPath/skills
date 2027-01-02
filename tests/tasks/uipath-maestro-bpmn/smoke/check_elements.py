#!/usr/bin/env python3
"""Grade which element each step of a modelled process is.

Usage (cwd = sandbox root):
  check_elements.py <Name> [--has <type> ...] [--registry-json <file>]

Every step says who or what does it: a person, a robot, an agent, a script, an app.
A plain box says none of that, unless it only sets a value. An element has to be
one a BPMN process can hold, by `uip maestro bpmn registry list`. ``--has`` lists
the types the request calls for, such as ``Orchestrator.StartJob`` for a named robot.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.bpmn_check import NS, fail, parse_bpmn  # noqa: E402
from _shared.unwired import _q, label, steps  # noqa: E402

REGISTRY_TIMEOUT_SECONDS = 110  # under the criteria's `timeout: 120`, so a hang fails with this checker's message
# Studio Web makes these for case management, or no longer offers them in a BPMN process.
NOT_OFFERED = {"Maestro.UpdateCaseState", "Maestro.RetrieveCaseState", "Maestro.NotificationService", "Maestro.AcquireLock",
               "Maestro.ReleaseLock", "BPMN.Variables", "uipath:Activity", "A2A.AgentExecution", "Intsvc.HttpExecution",
               "Intsvc.SyncAgentExecution", "Intsvc.AsyncAgentExecution", "Intsvc.SyncWorkflowExecution"}


def offered(saved: str | None = None) -> set[str]:
    """The types a step of a BPMN process can be."""
    if saved:
        text = Path(saved).read_text(encoding="utf-8")
    else:
        uip = shutil.which("uip") or fail("uip not found on PATH; cannot read the element types")
        try:
            text = subprocess.run([uip, "maestro", "bpmn", "registry", "list", "--limit", "-1", "--output", "json"],
                                  capture_output=True, text=True, timeout=REGISTRY_TIMEOUT_SECONDS).stdout
        except subprocess.TimeoutExpired:
            fail(f"`uip maestro bpmn registry list` did not answer within {REGISTRY_TIMEOUT_SECONDS}s")
    try:
        types = json.loads(text)["Data"]["ExtensionTypes"]
    except (ValueError, KeyError, TypeError):
        fail(f"`uip maestro bpmn registry list` returned no types: {text[:300]}")
    return {t["ExtensionType"] for t in types
            if t.get("ExtensionType") not in NOT_OFFERED and not t["ExtensionType"].startswith("Maestro.Case")
            and (t.get("BpmnElement") or "Task").endswith(("Task", "CallActivity"))}


def element(step: ET.Element) -> str | None:
    """The type a step says it is, or None for a plain box that does nothing."""
    ext = step.find("bpmn:extensionElements", NS)
    if ext is not None:
        for tag in ext.iter(_q("uipath:tag")):
            if tag.get("key") == "unboundType":
                return (tag.text or "").strip()
        for kind in ext.findall("uipath:activity/uipath:type", NS):
            if kind.get("value"):
                return kind.get("value")
    local = step.tag.rsplit("}", 1)[1]
    if local == "scriptTask":
        return "BPMN.ScriptTask"
    if local == "task":
        sets = ext is not None and ext.find("uipath:mapping/uipath:output", NS) is not None
        return "bpmn:Task" if sets else None
    return f"bpmn:{local[0].upper()}{local[1:]}"


def findings(root: ET.Element, types: set[str], wanted: list[str]) -> list[str]:
    every = [(label(s), element(s)) for s in steps(root)]
    wrong = [] if every else ["the process has no steps"]
    for name, kind in every:
        if kind is None:
            wrong.append(f"{name!r} is a plain box: it doesn't say who or what does the step")
        elif not kind.startswith("bpmn:") and kind != "BPMN.ScriptTask" and kind not in types:
            wrong.append(f"{name!r} is {kind!r}, which a BPMN process does not offer")
    return wrong + [f"no step is {w!r}, which the request calls for" for w in wanted if w not in {k for _, k in every}]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--has", nargs="*", default=[])
    parser.add_argument("--registry-json")
    asked = parser.parse_args(argv)
    path, root = parse_bpmn(asked.name)
    wrong = findings(root, offered(asked.registry_json), asked.has)
    if wrong:
        print(f"FAIL: {path}\n" + "\n".join(f"  - {w}" for w in wrong))
        return 1
    print(f"OK: every step of {path} says who or what does it: {[(label(s), element(s)) for s in steps(root)]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
