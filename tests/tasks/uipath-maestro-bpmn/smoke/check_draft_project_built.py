#!/usr/bin/env python3
"""Grade a "draft project" request that asked for finished source files.

The word "draft" names a deliverable here, so the agent builds: every step in
the project's `.bpmn` is wired, not left as the shape the model step writes
first. The file sits beside `project.uiproj`, and `uip maestro bpmn validate`
reports it Valid. The request is all computation, so no step can lack a resource.

A wired step has a script, a bound action, or an assignment
(`.task(id, { set })`, which a build may use to compute a value with no script).

Usage: check_draft_project_built.py <ProjectName>
"""

import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.bpmn_check import fail, parse_bpmn  # noqa: E402
from _shared.unwired import label, steps, wiring  # noqa: E402


def main() -> None:
    path, root = parse_bpmn(sys.argv[1])

    built = steps(root)
    if not built:
        fail(f"{path} has no steps")
    left = [label(s) for s in built if wiring(root, s) is None]
    if left:
        fail(f"{path} has steps with only a shape: {', '.join(left)}")

    if not os.path.isfile(os.path.join(os.path.dirname(path), "project.uiproj")):
        fail(f"project.uiproj missing beside {path}")

    uip = shutil.which("uip")
    if not uip:
        fail("uip not found on PATH; cannot validate the process")
    res = subprocess.run([uip, "maestro", "bpmn", "validate", path, "--output", "json"],
                         capture_output=True, text=True, timeout=45)
    try:
        data = json.loads(res.stdout).get("Data") or {}
    except ValueError:
        data = {}
    status = data.get("Status") or data.get("status")
    if status != "Valid":
        fail(f"uip maestro bpmn validate did not report Valid (exit {res.returncode}): {res.stdout[:400]}")

    print(f"OK: {path} validates with {len(built)} wired step(s)")


if __name__ == "__main__":
    main()
