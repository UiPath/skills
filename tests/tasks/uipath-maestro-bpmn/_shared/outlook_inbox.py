"""Look up an Outlook connection's Inbox folder id live, so a grader can require the exact folder a filter names.

A wait that filters `parentFolderId` on any other folder id passes `validate` and still never
fires for the Inbox, so a literal pattern like `parentFolderId=='[^']+'` proves nothing.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from collections.abc import Mapping
from typing import NoReturn

CONNECTOR_KEY = "uipath-microsoft-outlook365"
# The graders' criterion limit is 300s; stopping at 240s leaves time to print the failure before the run is killed.
GRADER_DEADLINE_SECONDS = 240
PAGE_TIMEOUT_SECONDS = 120
_DEAD_GRANT_MARKERS = ("invalid_grant", "aadsts50173", "aadsts700082", "reauthorize your account")


def _fail(message: str) -> NoReturn:
    sys.exit(f"FAIL: {message}")


def start_deadline() -> float:
    """The moment the grader must be done by; start it when the grader begins, before any authentication."""
    return time.monotonic() + GRADER_DEADLINE_SECONDS


def _timeout_message(args: list[str]) -> str:
    return f"the grader's {GRADER_DEADLINE_SECONDS}s deadline passed before `{' '.join(args)}` could resolve the Inbox folder id"


def _list_mail_folders(
    verb: str, connection_id: str, env: Mapping[str, str] | None, next_page: str | None, deadline: float
) -> tuple[list[str], subprocess.CompletedProcess[str]]:
    args = ["uip", "is", "resources", verb, "list", CONNECTOR_KEY, "MailFolder", "--connection-id", connection_id, "--output", "json"]
    if next_page:
        args += ["--query", f"nextPage={next_page}"]
    timeout = min(PAGE_TIMEOUT_SECONDS, deadline - time.monotonic())
    if timeout <= 0:
        _fail(_timeout_message(args))
    try:
        return args, subprocess.run(args, capture_output=True, text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        _fail(_timeout_message(args))
    except OSError as exc:
        _fail(f"could not run `{' '.join(args)}` to resolve the Inbox folder id: {exc}")


def _pick(mapping: Mapping, *names: str) -> object:
    lowered = {str(key).lower(): value for key, value in mapping.items()}
    return next((lowered[name] for name in names if name in lowered), None)


def _page(verb: str, connection_id: str, env: Mapping[str, str] | None, next_page: str | None, deadline: float) -> tuple[str, list[dict], str | None]:
    """One page of MailFolders: the verb that worked, the folders, and the token for the next page (None on the last page)."""
    args, result = _list_mail_folders(verb, connection_id, env, next_page, deadline)
    if verb == "run" and result.returncode != 0 and "unknown command 'run'" in result.stdout + result.stderr:
        verb = "execute"
        args, result = _list_mail_folders(verb, connection_id, env, next_page, deadline)
    blob = f"{result.stdout}\n{result.stderr}"
    if result.returncode != 0:
        grant = " (ENVIRONMENT: the connection's grant is dead, not a skill regression; reauthorize this Outlook connection in its Orchestrator folder)" if any(m in blob.lower() for m in _DEAD_GRANT_MARKERS) else ""
        _fail(f"`{' '.join(args)}` exited {result.returncode}{grant}, so the Inbox folder id could not be resolved.\nstderr: {result.stderr}\nstdout: {result.stdout}")
    start = result.stdout.find("{")
    try:
        data = json.loads(result.stdout[start:]).get("Data") if start >= 0 else None
    except (json.JSONDecodeError, AttributeError):
        data = None
    pagination = None
    if isinstance(data, dict):
        pagination = _pick(data, "pagination")
        data = _pick(data, "items")
    if not isinstance(data, list):
        _fail(f"`{' '.join(args)}` returned no folder list, so the Inbox folder id could not be resolved:\n{result.stdout}")
    token = None
    if isinstance(pagination, dict) and str(_pick(pagination, "hasmore")).lower() == "true":
        token = _pick(pagination, "nextpagetoken")
        if not token:
            _fail(f"`{' '.join(args)}` reports more MailFolders but no NextPageToken, so the Inbox folder id could not be resolved:\n{result.stdout}")
    return verb, [item for item in data if isinstance(item, dict)], str(token) if token else None


def _inbox_ids(folders: list[dict]) -> list[str]:
    return [
        str(folder_id)
        for folder in folders
        if str(folder.get("displayName") or folder.get("DisplayName") or "").strip().lower() == "inbox"
        and (folder_id := folder.get("id") or folder.get("Id"))
    ]


def inbox_folder_ids(connection_id: str, env: Mapping[str, str] | None = None, deadline: float | None = None) -> list[str]:
    """Ids of the folders named Inbox on the connection; exits with FAIL when the connection is unknown, the lookup fails or `deadline` passes.

    `deadline` is the grader-wide time from `start_deadline()`; every uip call gets at most the time left before it.
    """
    if not connection_id or not connection_id.strip():
        _fail("the node has no bound Outlook connection, so the Inbox folder id cannot be resolved to check its parentFolderId filter")
    connection_id = connection_id.strip()
    if deadline is None:
        deadline = start_deadline()
    verb, next_page, seen_tokens, total = "run", None, set(), 0
    while True:
        if deadline - time.monotonic() <= 0:
            _fail(f"the grader's {GRADER_DEADLINE_SECONDS}s deadline passed with no Inbox found in the {total} MailFolders read, so the Inbox folder id could not be resolved")
        verb, folders, next_page = _page(verb, connection_id, env, next_page, deadline)
        total += len(folders)
        ids = _inbox_ids(folders)
        if ids:
            return ids
        if next_page is None:
            _fail(f"none of the {total} MailFolders on the bound Outlook connection is named Inbox, so the Inbox folder id cannot be resolved")
        if next_page in seen_tokens:
            _fail(f"the MailFolder listing repeated its page token {next_page!r} after {total} folders with no Inbox, so the Inbox folder id could not be resolved")
        seen_tokens.add(next_page)


def inbox_clause(ids: list[str]) -> re.Pattern[str]:
    """Matches the conjunct `parentFolderId=='<id>'` for any of the Inbox ids."""
    return re.compile("parentFolderId=='(?:" + "|".join(re.escape(i) for i in ids) + ")'")
