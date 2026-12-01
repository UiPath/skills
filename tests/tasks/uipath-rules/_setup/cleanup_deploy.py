#!/usr/bin/env python3
"""post_run for a deploy task: deletes the deployments and packages whose name carries this run's uuid8.

Never fails the run (exit 0): a leftover is reported, and tidied by hand.

Each `deploy list` row names the one action its state allows in `Actions`
(uipath-solution `activate-and-manage.md`, "Then Delete the Deployment Record"). `Uninstall`
leaves an Uninstalled record, so it is followed by `deploy delete`; a rules-only deployment has no
activation and offers `Delete` straight away. Deleting the deployment removes its folder.

`packages list` reports only a package's `LatestVersion`, and an agent may publish more than one,
so the newest version is deleted and the package listed again until none is left.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

# A run publishes once or twice; more passes than this means the delete is not taking.
VERSION_PASSES = 5


def uip(*args: str) -> dict:
    try:
        completed = subprocess.run(["uip", *args, "--output", "json"], capture_output=True, text=True, timeout=240)
    except (OSError, subprocess.TimeoutExpired) as error:
        return {"Result": "Failure", "Message": str(error)}
    text = completed.stdout
    try:
        return json.loads(text[text.find("{"):]) if "{" in text else {}
    except ValueError:
        return {}


def ok(*args: str) -> bool:
    return uip(*args).get("Result") == "Success"


def rows(envelope: dict, what: str, left: list[str]) -> list[dict] | None:
    """The listing's rows; a listing that failed is reported (None), never read as "nothing to delete"."""
    if envelope.get("Result") != "Success":
        left.append(f"could not list {what}: {envelope.get('Message') or envelope.get('Instructions') or 'no answer'}")
        return None
    data = envelope.get("Data")
    return [row for row in data if isinstance(row, dict)] if isinstance(data, list) else []


def remove_deployment(row: dict) -> bool:
    name, actions = row.get("Name") or "", row.get("Actions") or []
    if "Uninstall" in actions and not ok("solution", "deploy", "uninstall", name, "--yes"):
        return False
    if "Uninstall" in actions or "Delete" in actions:
        return ok("solution", "deploy", "delete", name, "--yes")
    return False


def remove_packages(uuid8: str, left: list[str]) -> None:
    for _ in range(VERSION_PASSES):
        listed = rows(uip("solution", "packages", "list", "--name", uuid8), "packages", left)
        ours = [p for p in listed or [] if uuid8 in (p.get("Name") or "") and p.get("LatestVersion")]
        if not ours:
            return
        for package in ours:
            name, version = package["Name"], package["LatestVersion"]
            if not ok("solution", "packages", "delete", name, version, "--yes"):
                left.append(f"package {name} {version}")
                return
    left.append(f"packages named with {uuid8} still listed after {VERSION_PASSES} passes")


def main() -> None:
    try:
        uuid8 = json.loads(Path("seed.json").read_text(encoding="utf-8"))["uuid8"]
    except (OSError, ValueError, KeyError):
        print("no seed.json uuid8; deleting nothing")
        return
    left: list[str] = []
    # Newest first by default, so this run's deployment is on the first page.
    for row in rows(uip("solution", "deploy", "list", "--limit", "200"), "deployments", left) or []:
        name = row.get("Name") or ""
        if (uuid8 in name or uuid8 in (row.get("PackageName") or "")) and not remove_deployment(row):
            left.append(f"deployment {name} (Actions {row.get('Actions')})")
    remove_packages(uuid8, left)
    print(f"FAILED, may still be on the tenant: {left}" if left else f"deleted everything named with {uuid8}")


if __name__ == "__main__":
    main()
