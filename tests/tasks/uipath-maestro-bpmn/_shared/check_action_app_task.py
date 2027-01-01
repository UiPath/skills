#!/usr/bin/env python3
"""Assert a human task is bound to a deployed Action App, not an inline form.

The engine resolves the app only from a v2 `Actions.HITL` task's `name` and
`folderPath` context inputs, which must reference `resource="app"` bindings.

Usage: check_action_app_task.py <Name> --app APP --folder FOLDER
"""

from __future__ import annotations

import argparse
import os
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.bpmn_check import (  # noqa: E402
    NS,
    context_value,
    elements,
    fail,
    has_uipath_extension,
    parse_bpmn,
)

COMPLETER = "hitlTask.CompletedByUser.EmailAddress"


def bound_value(root: ET.Element, task: ET.Element, field: str) -> str:
    """The default of the `app` binding the task's ``field`` input references."""
    ref = context_value(task, field)
    for binding in root.findall(".//uipath:bindings/uipath:binding", NS):
        if ref == f"=bindings.{binding.get('id')}":
            if (binding.get("resource"), binding.get("propertyAttribute")) != ("app", field):
                fail(f"{field!r} references binding {binding.get('id')!r}, which is not an app {field} binding")
            return binding.get("default") or ""
    fail(f"{field!r} is {ref!r}, not a reference to a declared binding")


def check(root: ET.Element, app: str, folder: str) -> None:
    tasks = [t for t in elements(root, "userTask") if has_uipath_extension(t, "Actions.HITL")]
    if len(tasks) != 1:
        fail(f"expected one Actions.HITL user task, found {len(tasks)}")
    task = tasks[0]
    if context_value(task, "hitlType") == "quick" or context_value(task, "__hitlFormSchema"):
        fail("the human task is an inline form, not the named Action App")
    version = task.find(".//uipath:activity/uipath:type", NS).get("version")
    if version != "v2":
        fail(f"Actions.HITL is {version!r}; the engine resolves an app only at v2")
    bound = (bound_value(root, task, "name"), bound_value(root, task, "folderPath"))
    if tuple(v.lower() for v in bound) != (app.lower(), folder.lower()):
        fail(f"bound to {bound}, expected {(app, folder)}")

    outputs = root.findall(".//uipath:output", NS)
    if not any(COMPLETER in (o.get("source") or "") and o.get("var") for o in outputs):
        fail(f"no output maps the completer's email from {COMPLETER}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="check_action_app_task.py")
    parser.add_argument("name")
    parser.add_argument("--app", required=True)
    parser.add_argument("--folder", required=True)
    args = parser.parse_args()
    path, root = parse_bpmn(args.name)
    check(root, args.app, args.folder)
    print(f"OK: {path} binds its human task to {args.app} in {args.folder}")


if __name__ == "__main__":
    main()
