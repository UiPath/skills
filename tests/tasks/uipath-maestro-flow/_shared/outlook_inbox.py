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
CALL_TIMEOUT_SECONDS = 120
_DEAD_GRANT_MARKERS = ("invalid_grant", "aadsts50173", "aadsts700082", "reauthorize your account")
# What the connector answers when it has no Retrieve operation for MailFolder.
_UNSUPPORTED_MARKER = "no api found at that url"


def _fail(message: str) -> NoReturn:
    sys.exit(f"FAIL: {message}")


def start_deadline() -> float:
    """The moment the grader must be done by; start it when the grader begins, before any authentication."""
    return time.monotonic() + GRADER_DEADLINE_SECONDS


def _timeout_message(args: list[str]) -> str:
    return f"the grader's {GRADER_DEADLINE_SECONDS}s deadline passed before `{' '.join(args)}` could resolve the Inbox folder id"


def _get_inbox(verb: str, connection_id: str, env: Mapping[str, str] | None, deadline: float) -> tuple[list[str], subprocess.CompletedProcess[str]]:
    args = ["uip", "is", "resources", verb, "get", CONNECTOR_KEY, "MailFolder", "--connection-id", connection_id, "--output", "json", "--query", f"id={WELL_KNOWN_INBOX}"]
    timeout = min(CALL_TIMEOUT_SECONDS, deadline - time.monotonic())
    if timeout <= 0:
        _fail(_timeout_message(args))
    try:
        return args, subprocess.run(args, capture_output=True, text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        if timeout < CALL_TIMEOUT_SECONDS:
            _fail(_timeout_message(args))
        _fail(f"`{' '.join(args)}` did not answer within its {CALL_TIMEOUT_SECONDS}s call limit, so the Inbox folder id could not be resolved")
    except OSError as exc:
        _fail(f"could not run `{' '.join(args)}` to resolve the Inbox folder id: {exc}")


def _envelope(result: subprocess.CompletedProcess[str]) -> dict:
    start = result.stdout.find("{")
    try:
        envelope = json.loads(result.stdout[start:]) if start >= 0 else None
    except json.JSONDecodeError:
        return {}
    return envelope if isinstance(envelope, dict) else {}


def _fail_on_exit(args: list[str], result: subprocess.CompletedProcess[str]) -> NoReturn:
    """Reports the exit code and the CLI's error code only: the raw output can echo the mailbox's folder names."""
    output = f"{result.stdout}\n{result.stderr}".lower()
    if any(m in output for m in _DEAD_GRANT_MARKERS):
        cause = " (ENVIRONMENT: the connection's grant is dead, not a skill regression; reauthorize this Outlook connection in its Orchestrator folder)"
    elif _UNSUPPORTED_MARKER in output:
        # Matching the folder by its English name instead could pick a user-created "Inbox" in a localized mailbox.
        cause = " (ENVIRONMENT: the connector cannot retrieve a MailFolder, so no authoritative Inbox id exists; not a skill regression)"
    else:
        code = _envelope(result).get("ErrorCode")
        cause = f" ({code})" if isinstance(code, str) and re.fullmatch(r"[a-z_]+", code) else ""
    _fail(f"`{' '.join(args)}` exited {result.returncode}{cause}, so the Inbox folder id could not be resolved")


def _pick(mapping: Mapping, *names: str) -> object:
    lowered = {str(key).lower(): value for key, value in mapping.items()}
    return next((lowered[name] for name in names if name in lowered), None)


def inbox_folder_ids(connection_id: str, env: Mapping[str, str] | None = None, deadline: float | None = None) -> list[str]:
    """The connection's Inbox id, from Graph's well-known Inbox; exits with FAIL when the connection is unknown, the lookup fails or `deadline` passes.

    `deadline` is the grader-wide time from `start_deadline()`; every uip call gets at most the time left before it.
    """
    if not connection_id or not connection_id.strip():
        _fail("the node has no bound Outlook connection, so the Inbox folder id cannot be resolved to check its parentFolderId filter")
    connection_id = connection_id.strip()
    if deadline is None:
        deadline = start_deadline()
    args, result = _get_inbox("run", connection_id, env, deadline)
    if result.returncode != 0 and "unknown command 'run'" in result.stdout + result.stderr:
        args, result = _get_inbox("execute", connection_id, env, deadline)
    if result.returncode != 0:
        _fail_on_exit(args, result)
    data = _envelope(result).get("Data")
    folder_id = _pick(data, "id") if isinstance(data, dict) else None
    if not isinstance(folder_id, str) or not folder_id.strip():
        _fail(f"`{' '.join(args)}` returned no folder id, so the Inbox folder id could not be resolved")
    return [folder_id]


def inbox_clause(ids: list[str]) -> re.Pattern[str]:
    """Matches the conjunct `parentFolderId=='<id>'` for any of the Inbox ids."""
    return re.compile("parentFolderId=='(?:" + "|".join(re.escape(i) for i in ids) + ")'")
