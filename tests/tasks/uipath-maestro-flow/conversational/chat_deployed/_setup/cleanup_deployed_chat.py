#!/usr/bin/env python3
"""Uninstall and delete the seeded deployment, then delete its package.
Uninstall removes the deployment's folder, release and conversations; --force
gets past a job a stuck chat left running."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

STATE_FILE = Path("_setup/deployment.json")


def _uip(*args: str) -> None:
    result = subprocess.run(["uip", *args, "--output", "json"], capture_output=True, text=True)
    print(f"{' '.join(args[:3])} {args[3]}: rc={result.returncode}")


def main() -> None:
    if not STATE_FILE.is_file():
        print("cleanup: nothing seeded")
        return

    state = json.loads(STATE_FILE.read_text())
    name = state["name"]

    _uip("solution", "deploy", "uninstall", name, "--yes", "--force")
    _uip("solution", "deploy", "delete", name, "--yes")
    _uip("solution", "packages", "delete", name, state["version"], "--yes")


if __name__ == "__main__":
    main()
