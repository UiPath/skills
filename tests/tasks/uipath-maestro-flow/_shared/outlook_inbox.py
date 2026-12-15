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
# Graph's well-known folder name: it resolves to the Inbox whatever the mailbox's language calls it.
WELL_KNOWN_INBOX = "inbox"
# The graders' criterion limit is 300s; stopping at 240s leaves time to print the failure before the run is killed.
GRADER_DEADLINE_SECONDS = 240
PAGE_TIMEOUT_SECONDS = 120
_DEAD_GRANT_MARKERS = ("invalid_grant", "aadsts50173", "aadsts700082", "reauthorize your account")
# What the connector answers when it has no Retrieve operation for MailFolder; any other failed lookup is not a reason
# to fall back to matching the English folder name.
_UNSUPPORTED_MARKER = "no api found at that url"


def _fail(message: str) -> NoReturn:
    sys.exit(f"FAIL: {message}")


def start_deadline() -> float:
    """The moment the grader must be done by; start it when the grader begins, before any authentication."""
    return time.monotonic() + GRADER_DEADLINE_SECONDS


def _command(args: list[str]) -> str:
    """The command for a failure message, without the page token: it is a cursor into the mailbox's folders."""
    return " ".join("nextPage=<token>" if arg.startswith("nextPage=") else arg for arg in args)


def _timeout_message(args: list[str]) -> str:
    return f"the grader's {GRADER_DEADLINE_SECONDS}s deadline passed before `{_command(args)}` could resolve the Inbox folder id"


def _uip_mail_folder(
    verb: str, operation: str, connection_id: str, env: Mapping[str, str] | None, query: str | None, deadline: float
) -> tuple[list[str], subprocess.CompletedProcess[str]]:
    args = ["uip", "is", "resources", verb, operation, CONNECTOR_KEY, "MailFolder", "--connection-id", connection_id, "--output", "json"]
    if query:
        args += ["--query", query]
    timeout = min(PAGE_TIMEOUT_SECONDS, deadline - time.monotonic())
    if timeout <= 0:
        _fail(_timeout_message(args))
    try:
        return args, subprocess.run(args, capture_output=True, text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        _fail(_timeout_message(args))
    except OSError as exc:
        _fail(f"could not run `{_command(args)}` to resolve the Inbox folder id: {exc}")


def _call(
    verb: str, operation: str, connection_id: str, env: Mapping[str, str] | None, query: str | None, deadline: float
) -> tuple[str, list[str], subprocess.CompletedProcess[str]]:
    """One MailFolder call and the verb that worked, retrying with the legacy `execute` verb on a CLI that predates `run`."""
    args, result = _uip_mail_folder(verb, operation, connection_id, env, query, deadline)
    if verb == "run" and result.returncode != 0 and "unknown command 'run'" in result.stdout + result.stderr:
        verb = "execute"
        args, result = _uip_mail_folder(verb, operation, connection_id, env, query, deadline)
    return verb, args, result


def _output(result: subprocess.CompletedProcess[str]) -> str:
    return f"{result.stdout}\n{result.stderr}".lower()


def _grant_is_dead(result: subprocess.CompletedProcess[str]) -> bool:
    return any(m in _output(result) for m in _DEAD_GRANT_MARKERS)


def _envelope(result: subprocess.CompletedProcess[str]) -> dict:
    start = result.stdout.find("{")
    try:
        envelope = json.loads(result.stdout[start:]) if start >= 0 else None
    except json.JSONDecodeError:
        return {}
    return envelope if isinstance(envelope, dict) else {}


def _fail_on_exit(args: list[str], result: subprocess.CompletedProcess[str]) -> NoReturn:
    """Reports the exit code and the CLI's error code only: the raw output can echo folder names and page tokens."""
    code = _envelope(result).get("ErrorCode")
    code = f" ({code})" if isinstance(code, str) and re.fullmatch(r"[a-z_]+", code) else ""
    grant = " (ENVIRONMENT: the connection's grant is dead, not a skill regression; reauthorize this Outlook connection in its Orchestrator folder)" if _grant_is_dead(result) else ""
    _fail(f"`{_command(args)}` exited {result.returncode}{code}{grant}, so the Inbox folder id could not be resolved")


def _data(result: subprocess.CompletedProcess[str]) -> object:
    return _envelope(result).get("Data")


def _pick(mapping: Mapping, *names: str) -> object:
    lowered = {str(key).lower(): value for key, value in mapping.items()}
    return next((lowered[name] for name in names if name in lowered), None)


def _well_known_inbox(connection_id: str, env: Mapping[str, str] | None, deadline: float) -> tuple[str, str | None]:
    """The verb that worked and the Inbox id behind Graph's well-known name, or None when the connector cannot retrieve a MailFolder."""
    verb, args, result = _call("run", "get", connection_id, env, f"id={WELL_KNOWN_INBOX}", deadline)
    if result.returncode != 0:
        if _UNSUPPORTED_MARKER in _output(result) and not _grant_is_dead(result):
            return verb, None
        _fail_on_exit(args, result)
    data = _data(result)
    folder_id = _pick(data, "id") if isinstance(data, dict) else None
    if not folder_id:
        _fail(f"`{_command(args)}` returned no folder id, so the Inbox folder id could not be resolved")
    return verb, str(folder_id)


def _page(verb: str, connection_id: str, env: Mapping[str, str] | None, next_page: str | None, deadline: float) -> tuple[str, list[dict], str | None]:
    """One page of MailFolders: the verb that worked, the folders, and the token for the next page (None on the last page).

    A malformed page fails without echoing the response: it holds the mailbox's folder names.
    """
    verb, args, result = _call(verb, "list", connection_id, env, f"nextPage={next_page}" if next_page else None, deadline)
    if result.returncode != 0:
        _fail_on_exit(args, result)
    data = _data(result)
    pagination = None
    if isinstance(data, dict):
        pagination = _pick(data, "pagination")
        data = _pick(data, "items")
    if not isinstance(data, list):
        _fail(f"`{_command(args)}` returned no folder list, so the Inbox folder id could not be resolved")
    token = None
    if isinstance(pagination, dict) and str(_pick(pagination, "hasmore")).lower() == "true":
        token = _pick(pagination, "nextpagetoken")
        if not token:
            _fail(f"`{_command(args)}` reports more MailFolders but no NextPageToken, so the Inbox folder id could not be resolved")
    return verb, [item for item in data if isinstance(item, dict)], str(token) if token else None


def _inbox_ids(folders: list[dict]) -> list[str]:
    return [
        str(folder_id)
        for folder in folders
        if str(folder.get("displayName") or folder.get("DisplayName") or "").strip().lower() == "inbox"
        and (folder_id := folder.get("id") or folder.get("Id"))
    ]


def inbox_folder_ids(connection_id: str, env: Mapping[str, str] | None = None, deadline: float | None = None) -> list[str]:
    """The connection's Inbox id; exits with FAIL when the connection is unknown, the lookup fails or `deadline` passes.

    Asks for Graph's well-known Inbox first. Only a connector with no MailFolder Retrieve operation gets the fallback:
    MailFolder pages are read until one holds a folder named Inbox, whose ids are returned, or the listing ends. That
    name is English, so a mailbox showing its Inbox in another language ends as an environment failure, not the agent's.
    `deadline` is the grader-wide time from `start_deadline()`; every uip call gets at most the time left before it.
    """
    if not connection_id or not connection_id.strip():
        _fail("the node has no bound Outlook connection, so the Inbox folder id cannot be resolved to check its parentFolderId filter")
    connection_id = connection_id.strip()
    if deadline is None:
        deadline = start_deadline()
    verb, inbox_id = _well_known_inbox(connection_id, env, deadline)
    if inbox_id is not None:
        return [inbox_id]
    next_page, seen_tokens, total = None, set(), 0
    while True:
        if deadline - time.monotonic() <= 0:
            _fail(f"the grader's {GRADER_DEADLINE_SECONDS}s deadline passed with no Inbox found in the {total} MailFolders read, so the Inbox folder id could not be resolved")
        verb, folders, next_page = _page(verb, connection_id, env, next_page, deadline)
        total += len(folders)
        ids = _inbox_ids(folders)
        if ids:
            return ids
        if next_page is None:
            _fail(
                f"ENVIRONMENT, not a skill regression: the connector cannot retrieve the well-known Inbox and none of the {total} "
                "MailFolders on the bound Outlook connection is named Inbox (the mailbox may show it in another language), "
                "so the expected Inbox folder id cannot be established"
            )
        if next_page in seen_tokens:
            _fail(f"the MailFolder listing repeated its page token after {total} folders with no Inbox, so the Inbox folder id could not be resolved")
        seen_tokens.add(next_page)


def inbox_clause(ids: list[str]) -> re.Pattern[str]:
    """Matches the conjunct `parentFolderId=='<id>'` for any of the Inbox ids."""
    return re.compile("parentFolderId=='(?:" + "|".join(re.escape(i) for i in ids) + ")'")
