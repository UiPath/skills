#!/usr/bin/env python3
"""Seed a finished Flow solution with a unique name, so its package never
collides with an earlier run's in the tenant feed."""

from __future__ import annotations

import subprocess
import sys
import uuid

PROJECT_NAME = "PublishFlow"


def _uip(*args: str, cwd: str = ".") -> None:
    result = subprocess.run(["uip", *args, "--output", "json"], cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"seed: uip {' '.join(args)} failed: {result.stdout}{result.stderr}")


def main() -> None:
    solution = f"FlowPublish{uuid.uuid4().hex[:8]}"

    _uip("solution", "init", solution)
    _uip("maestro", "flow", "init", PROJECT_NAME, cwd=solution)
    _uip("maestro", "flow", "validate", f"{solution}/{PROJECT_NAME}/{PROJECT_NAME}.flow")

    print(f"seed: {solution}/{PROJECT_NAME}")


if __name__ == "__main__":
    main()
