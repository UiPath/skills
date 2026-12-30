#!/usr/bin/env python3
"""Record the one Enabled connection of a connector in a folder, before the agent runs.

Usage:
    record_folder_connection.py <connector-key> <folder-path> <record-file>

Run it as a `pre_run` step. A `pre_run` failure lands the run as
``FinalStatus.ERROR``, so a tenant that does not answer is not scored against
the agent. The graded check then compares the bound connection with the record
and makes no tenant call.

The folder is matched by the key of its full path, because two folders can have
the same leaf name. The record holds the SHA-256 of the connection id, not the
id: the agent must find the connection itself.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

# Sibling copy: _setup is mounted alone into task sandboxes (no _shared next to it).
# sys.path[0] is this directory, so a bare import resolves in every load mode.
from uip_auth import grader_env  # noqa: E402

CLI_TIMEOUT_S = 90
# ConnectionState.Enabled in the Integration Service SDK.
ENABLED_STATE = 1


class TenantNotReady(RuntimeError):
    """The tenant did not give one usable answer."""


def _uip(args: list[str]) -> object:
    """The `Data` of a successful `uip` call."""
    call = "uip " + " ".join(args)
    try:
        proc = subprocess.run(
            ["uip", *args, "--output", "json"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=CLI_TIMEOUT_S,
            env=grader_env(),
        )
    except subprocess.TimeoutExpired as exc:
        raise TenantNotReady(f"`{call}` did not answer within {exc.timeout:.0f}s") from exc
    if proc.returncode != 0:
        raise TenantNotReady(f"`{call}` exited {proc.returncode}: {proc.stderr.strip() or proc.stdout.strip()}")
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise TenantNotReady(f"`{call}` printed no JSON") from exc
    if not isinstance(payload, dict) or payload.get("Result") != "Success":
        message = payload.get("Message", payload) if isinstance(payload, dict) else payload
        raise TenantNotReady(f"`{call}` failed: {message}")
    return payload.get("Data")


def is_enabled(state: object) -> bool:
    """The CLI passes the state through: its name, its number, or the number as text."""
    if isinstance(state, bool):
        return False
    if isinstance(state, int):
        return state == ENABLED_STATE
    if isinstance(state, str):
        text = state.strip()
        return text.casefold() == "enabled" or text == str(ENABLED_STATE)
    return False


def folder_key(folder_path: str) -> str:
    data = _uip(["or", "folders", "get", folder_path])
    key = data.get("Key") if isinstance(data, dict) else None
    path = data.get("Path") if isinstance(data, dict) else None
    if not isinstance(key, str) or not key.strip():
        raise TenantNotReady(f"folder {folder_path!r} has no key")
    if not isinstance(path, str) or path.casefold() != folder_path.casefold():
        raise TenantNotReady(f"asked for folder {folder_path!r}, got {path!r}")
    return key.strip()


def folder_connection_id(connector_key: str, folder_path: str) -> str:
    """The id of the one Enabled connection of the connector in exactly this folder."""
    key = folder_key(folder_path)
    rows = _uip(["is", "connections", "list", connector_key, "--all-folders", "--refresh"])
    if not isinstance(rows, list):
        raise TenantNotReady(f"the {connector_key} connection listing returned no list")
    enabled = [
        row
        for row in rows
        if isinstance(row, dict)
        and row.get("ConnectorKey") == connector_key
        and is_enabled(row.get("State"))
        and isinstance(row.get("Id"), str)
        and row["Id"].strip()
    ]
    ids = sorted({row["Id"].strip() for row in enabled if str(row.get("FolderKey") or "").casefold() == key.casefold()})
    if len(ids) != 1:
        folders = sorted({str(row.get("Folder")) for row in enabled})
        raise TenantNotReady(
            f"expected one Enabled {connector_key} connection in folder {folder_path!r}, found {len(ids)}; "
            f"Enabled {connector_key} connections are in folders {folders}"
        )
    return ids[0]


def fingerprint(connection_id: str) -> str:
    """The SHA-256 of a connection id. `_shared/check_slack_multiselect.py` has the same function."""
    return hashlib.sha256(connection_id.strip().casefold().encode("utf-8")).hexdigest()


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    connector_key, folder_path, record_file = argv
    try:
        connection_id = folder_connection_id(connector_key, folder_path)
    except TenantNotReady as exc:
        print(
            f"TENANT NOT READY — this is an environment failure, not an agent failure.\n  {exc}",
            file=sys.stderr,
        )
        return 1
    record = {"connector": connector_key, "folder": folder_path, "sha256": fingerprint(connection_id)}
    Path(record_file).write_text(json.dumps(record) + "\n", encoding="utf-8")
    print(f"OK: recorded the Enabled {connector_key} connection of {folder_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
