"""Look up an Outlook connection's Inbox folder id live, so a grader can require the exact folder a filter names.

A wait that filters `parentFolderId` on any other folder id passes `validate` and still never
fires for the Inbox, so a literal pattern like `parentFolderId=='[^']+'` proves nothing.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections.abc import Mapping
from typing import NoReturn

CONNECTOR_KEY = "uipath-microsoft-outlook365"
_DEAD_GRANT_MARKERS = ("invalid_grant", "aadsts50173", "aadsts700082", "reauthorize your account")


def _fail(message: str) -> NoReturn:
    sys.exit(f"FAIL: {message}")


def _list_mail_folders(verb: str, connection_id: str, env: Mapping[str, str] | None) -> tuple[list[str], subprocess.CompletedProcess[str]]:
    args = ["uip", "is", "resources", verb, "list", CONNECTOR_KEY, "MailFolder", "--connection-id", connection_id, "--output", "json"]
    try:
        return args, subprocess.run(args, capture_output=True, text=True, timeout=120, env=env)
    except (OSError, subprocess.TimeoutExpired) as exc:
        _fail(f"could not run `{' '.join(args)}` to resolve the Inbox folder id: {exc}")


def _folders(connection_id: str, env: Mapping[str, str] | None) -> list[dict]:
    args, result = _list_mail_folders("run", connection_id, env)
    if result.returncode != 0 and "unknown command 'run'" in result.stdout + result.stderr:
        args, result = _list_mail_folders("execute", connection_id, env)
    blob = f"{result.stdout}\n{result.stderr}"
    if result.returncode != 0:
        grant = " (ENVIRONMENT: the connection's grant is dead, not a skill regression)" if any(m in blob.lower() for m in _DEAD_GRANT_MARKERS) else ""
        _fail(f"`{' '.join(args)}` exited {result.returncode}{grant}, so the Inbox folder id could not be resolved.\nstderr: {result.stderr}\nstdout: {result.stdout}")
    start = result.stdout.find("{")
    try:
        data = json.loads(result.stdout[start:]).get("Data") if start >= 0 else None
    except (json.JSONDecodeError, AttributeError):
        data = None
    if isinstance(data, dict):
        data = data.get("items") or data.get("Items")
    if not isinstance(data, list):
        _fail(f"`{' '.join(args)}` returned no folder list, so the Inbox folder id could not be resolved:\n{result.stdout}")
    return [item for item in data if isinstance(item, dict)]


def inbox_folder_ids(connection_id: str, env: Mapping[str, str] | None = None) -> list[str]:
    """Ids of the folders named Inbox on the connection; exits with FAIL when the connection is unknown or the lookup fails."""
    if not connection_id or not connection_id.strip():
        _fail("the node has no bound Outlook connection, so the Inbox folder id cannot be resolved to check its parentFolderId filter")
    folders = _folders(connection_id.strip(), env)
    ids = [
        str(folder_id)
        for folder in folders
        if str(folder.get("displayName") or folder.get("DisplayName") or "").strip().lower() == "inbox"
        and (folder_id := folder.get("id") or folder.get("Id"))
    ]
    if not ids:
        _fail(f"none of the {len(folders)} MailFolders on the bound Outlook connection is named Inbox, so the Inbox folder id cannot be resolved")
    return ids


def inbox_clause(ids: list[str]) -> re.Pattern[str]:
    """Matches the conjunct `parentFolderId=='<id>'` for any of the Inbox ids."""
    return re.compile("parentFolderId=='(?:" + "|".join(re.escape(i) for i in ids) + ")'")
