#!/usr/bin/env python3
"""post_run for a deploy task: deletes the deployments and packages whose name carries this run's uuid8.

Never fails the run (exit 0): a leftover is reported, and tidied by hand.

A rules-only deployment has no activation, so `deploy uninstall` refuses it (HTTP 400, 4007) and
offers only `deploy delete`; delete is tried first, uninstall second. Deleting the deployment
removes its folder. The package is deleted after; a run publishes one version of it.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path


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


def rows(envelope: dict, what: str, left: list[str]) -> list[dict]:
    """The listing's rows; a listing that failed is reported, never read as "nothing to delete"."""
    if envelope.get("Result") != "Success":
        left.append(f"could not list {what}: {envelope.get('Message') or envelope.get('Instructions') or 'no answer'}")
        return []
    data = envelope.get("Data")
    return data if isinstance(data, list) else []


def main() -> None:
    try:
        uuid8 = json.loads(Path("seed.json").read_text(encoding="utf-8"))["uuid8"]
    except (OSError, ValueError, KeyError):
        print("no seed.json uuid8; deleting nothing")
        return
    left = []
    # Newest first by default, so this run's deployment is on the first page.
    for deployment in rows(uip("solution", "deploy", "list", "--limit", "200"), "deployments", left):
        name = deployment.get("Name") or ""
        if uuid8 not in name and uuid8 not in (deployment.get("PackageName") or ""):
            continue
        if uip("solution", "deploy", "delete", name, "--yes").get("Result") != "Success" \
                and uip("solution", "deploy", "uninstall", name, "--yes").get("Result") != "Success":
            left.append(f"deployment {name}")
    for package in rows(uip("solution", "packages", "list", "--name", uuid8), "packages", left):
        name, version = package.get("Name") or "", package.get("LatestVersion") or ""
        if uuid8 in name and version and uip("solution", "packages", "delete", name, version, "--yes").get("Result") != "Success":
            left.append(f"package {name} {version}")
    print(f"FAILED, may still be on the tenant: {left}" if left else f"deleted everything named with {uuid8}")


if __name__ == "__main__":
    main()
