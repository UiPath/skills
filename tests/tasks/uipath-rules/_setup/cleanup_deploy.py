#!/usr/bin/env python3
"""post_run for a deploy task: deletes the deployments, packages and folders whose name carries this run's uuid8.

Never fails the run (exit 0): a leftover is reported, and tidied by hand.

Each `deploy list` row names the one action its state allows in `Actions`
(uipath-solution `activate-and-manage.md`, "Then Delete the Deployment Record"). `Uninstall`
leaves an Uninstalled record, so it is followed by `deploy delete`; a rules-only deployment has no
activation and offers `Delete` straight away. The docs give the folder to `uninstall`, not to
`delete`, so the run's folders under Shared are then deleted explicitly, with what they hold.

`packages list` reports only a package's `LatestVersion`, and an agent may publish more than one,
so the newest version is deleted and the package listed again until none is left.
"""

from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path

# A run publishes once or twice; more passes than this means the delete is not taking.
VERSION_PASSES = 5
PAGES, PAGE_SIZE = 20, 200
# The step's timeout is 300 s and coder-eval kills an overrun step: keep a margin for the last print.
DEADLINE = time.monotonic() + 270
UUID8 = re.compile(r"[0-9a-f]{8}")


def uip(*args: str) -> dict:
    remaining = DEADLINE - time.monotonic()
    if remaining < 1:
        return {"Result": "Failure", "Message": "post_run budget spent"}
    try:
        completed = subprocess.run(["uip", *args, "--output", "json"], capture_output=True, text=True,
                                   timeout=min(240, remaining))
    except (OSError, subprocess.TimeoutExpired) as error:
        return {"Result": "Failure", "Message": str(error)}
    text = completed.stdout
    try:
        return json.loads(text[text.find("{"):]) if "{" in text else {}
    except ValueError:
        return {}


def refused(*args: str) -> str | None:
    """None when the command succeeded, else why not."""
    envelope = uip(*args)
    if envelope.get("Result") == "Success":
        return None
    return str(envelope.get("Message") or envelope.get("Instructions") or "no answer")


def rows(envelope: dict, what: str, left: list[str]) -> list[dict] | None:
    """The listing's rows; a listing that failed is reported (None), never read as "nothing to delete"."""
    if envelope.get("Result") != "Success":
        left.append(f"could not list {what}: {envelope.get('Message') or envelope.get('Instructions') or 'no answer'}")
        return None
    data = envelope.get("Data")
    if not isinstance(data, list):
        left.append(f"could not read {what}: Data is {type(data).__name__}, not a list")
        return None
    return [row for row in data if isinstance(row, dict)]


def all_deployments(left: list[str]) -> list[dict]:
    """Every page: no sort order is documented, so this run's row may be on any of them."""
    found: list[dict] = []
    for page in range(PAGES):
        envelope = uip("solution", "deploy", "list", "--limit", str(PAGE_SIZE), "--offset", str(page * PAGE_SIZE))
        listed = rows(envelope, "deployments", left)
        if listed is None:
            return found
        found += listed
        if not (envelope.get("Pagination") or {}).get("HasMore"):
            return found
    left.append(f"deployments still listed after {PAGES} pages")
    return found


def remove_deployment(row: dict) -> str | None:
    """None when the deployment and its record are gone, else why not."""
    name, actions = row.get("Name") or "", row.get("Actions") or []
    if "Uninstall" in actions:
        reason = refused("solution", "deploy", "uninstall", name, "--timeout", "100", "--yes")
        if reason:
            return f"uninstall: {reason}"
    if "Uninstall" in actions or "Delete" in actions:
        reason = refused("solution", "deploy", "delete", name, "--yes")
        return f"delete: {reason}" if reason else None
    return "no Uninstall or Delete action"


def remove_packages(uuid8: str, left: list[str]) -> int:
    removed = 0
    for _ in range(VERSION_PASSES):
        listed = rows(uip("solution", "packages", "list", "--name", uuid8), "packages", left)
        ours = [p for p in listed or [] if uuid8 in (p.get("Name") or "") and p.get("LatestVersion")]
        if not ours:
            return removed
        for package in ours:
            name, version = package["Name"], package["LatestVersion"]
            reason = refused("solution", "packages", "delete", name, version, "--yes")
            if reason:
                left.append(f"package {name} {version}: {reason}")
                return removed
            removed += 1
    left.append(f"packages named with {uuid8} still listed after {VERSION_PASSES} passes")
    return removed


def remove_folders(uuid8: str, left: list[str]) -> int:
    """The run's folders under Shared, deepest first; one a deployment delete removed is not listed."""
    listed = rows(uip("or", "folders", "list", "--all", "--path", "Shared", "--name", uuid8), "folders", left) or []
    ours = [row for row in listed if uuid8 in (row.get("Name") or "") and row.get("Path")]
    # The server already filtered on the name: a row this cannot read means its keys are not Name/Path.
    for row in listed:
        if row not in ours:
            left.append(f"folder listing row not readable, keys {sorted(row)}")
    paths = sorted({row["Path"] for row in ours}, key=lambda path: path.count("/"), reverse=True)
    removed = 0
    for path in paths:
        reason = refused("or", "folders", "delete", path, "--yes")
        if reason:
            left.append(f"folder {path}: {reason}")
        else:
            removed += 1
    return removed


def main() -> None:
    # seed.json sits in the agent's sandbox: an edited uuid8 ("" matches every name) deletes nothing.
    try:
        uuid8 = json.loads(Path("seed.json").read_text(encoding="utf-8"))["uuid8"]
    except (OSError, ValueError, KeyError, TypeError):
        uuid8 = None
    if not (isinstance(uuid8, str) and UUID8.fullmatch(uuid8)):
        print("no seed.json uuid8 shaped like seed_deploy.py's; deleting nothing")
        return
    left: list[str] = []
    deployments = 0
    for row in all_deployments(left):
        name = row.get("Name") or ""
        if uuid8 not in name and uuid8 not in (row.get("PackageName") or ""):
            continue
        reason = remove_deployment(row)
        if reason:
            left.append(f"deployment {name} (Actions {row.get('Actions')}): {reason}")
        else:
            deployments += 1
    versions = remove_packages(uuid8, left)
    folders = remove_folders(uuid8, left)
    if left:
        print(f"FAILED, may still be on the tenant: {left}")
    elif deployments + versions + folders == 0:
        print(f"found nothing named with {uuid8}")
    else:
        print(f"deleted everything named with {uuid8}: {deployments} deployment(s), "
              f"{versions} package version(s), {folders} folder(s)")


if __name__ == "__main__":
    main()
