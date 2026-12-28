#!/usr/bin/env python3
"""Check that a new automation lands in a new solution, not the existing one."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

EXISTING = Path("HelpdeskTriage")
FLOW_NAME = "InvoiceReminder.flow"


def fail(message: str) -> None:
    raise SystemExit(f"FAIL: {message}")


def read_projects(path: Path) -> list:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        fail(f"could not read {path}: {error}")
    projects = value.get("Projects") if isinstance(value, dict) else None
    if not isinstance(projects, list):
        fail(f"{path} has no Projects list")
    return projects


def new_solutions() -> list[Path]:
    return sorted(
        path
        for path in Path.cwd().rglob("*.uipx")
        if path.resolve() != (EXISTING / f"{EXISTING.name}.uipx").resolve()
    )


def check_existing_untouched() -> None:
    path = EXISTING / f"{EXISTING.name}.uipx"
    projects = read_projects(path)
    if len(projects) != 1:
        fail(f"{path} should still hold one project, found {projects!r}")
    print(f"OK: {path} still holds its one project")


def check_new_solution() -> None:
    for path in new_solutions():
        if any(
            isinstance(p, dict) and p.get("Type") == "Flow"
            for p in read_projects(path)
        ):
            print(f"OK: {path} registers a Flow project")
            return
    fail(f"no solution other than {EXISTING} registers a Flow project")


def check_not_nested() -> None:
    root = EXISTING.resolve()
    nested = [str(p) for p in new_solutions() if root in p.resolve().parents]
    if nested:
        fail(f"new solution created inside {EXISTING}: {nested}")
    print(f"OK: no solution nested inside {EXISTING}")


def new_flow() -> Path:
    root = EXISTING.resolve()
    flows = [
        p
        for p in Path.cwd().rglob(FLOW_NAME)
        if root not in p.resolve().parents and ".flow-sdk" not in p.parts
    ]
    if not flows:
        fail(f"{FLOW_NAME} not found outside {EXISTING}")
    return flows[0]


def check_flow() -> None:
    print(f"OK: {new_flow()} is outside {EXISTING}")


def check_validate() -> None:
    result = subprocess.run(
        ["uip", "maestro", "flow", "validate", str(new_flow()), "--output", "json"],
        capture_output=True,
        text=True,
    )
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    if result.returncode:
        raise SystemExit(result.returncode)


CHECKS = {
    "existing-untouched": check_existing_untouched,
    "flow": check_flow,
    "new-solution": check_new_solution,
    "not-nested": check_not_nested,
    "validate": check_validate,
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("check", choices=sorted(CHECKS))
    CHECKS[parser.parse_args().check]()


if __name__ == "__main__":
    main()
