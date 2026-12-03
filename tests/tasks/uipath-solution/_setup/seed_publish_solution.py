#!/usr/bin/env python3
"""Seed a finished, validated solution with a unique name, so its package never
collides with an earlier run's in the tenant feed.

Usage: seed_publish_solution.py flow|bpmn
"""

from __future__ import annotations

import subprocess
import sys
import uuid

FLOW = "flow"
BPMN = "bpmn"
FLOW_PROJECT = "PublishFlow"


def _uip(*args: str, cwd: str = ".") -> None:
    result = subprocess.run(["uip", *args, "--output", "json"], cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"seed: uip {' '.join(args)} failed: {result.stdout}{result.stderr}")


def _seed_flow() -> str:
    solution = f"FlowPublish{uuid.uuid4().hex[:8]}"
    _uip("solution", "init", solution)
    _uip("maestro", "flow", "init", FLOW_PROJECT, cwd=solution)
    _uip("maestro", "flow", "validate", f"{solution}/{FLOW_PROJECT}/{FLOW_PROJECT}.flow")
    return f"{solution}/{FLOW_PROJECT}"


def _seed_bpmn() -> str:
    project = f"BpmnPublish{uuid.uuid4().hex[:8]}"
    project_dir = f"{project}Solution/{project}"
    _uip("maestro", "bpmn", "init", project)
    _uip("maestro", "bpmn", "validate", f"{project_dir}/{project}.bpmn")
    _uip("maestro", "bpmn", "refresh", project_dir)
    return project_dir


SEEDERS = {FLOW: _seed_flow, BPMN: _seed_bpmn}


def main() -> None:
    kind = sys.argv[1] if len(sys.argv) > 1 else ""
    seeder = SEEDERS.get(kind)
    if seeder is None:
        sys.exit(f"seed: expected one of {sorted(SEEDERS)}, got {kind!r}")

    print(f"seed: {seeder()}")


if __name__ == "__main__":
    main()
