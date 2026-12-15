"""Tests for the Outlook trigger checker.

The live MailFolder lookup itself (verbs, paging, key casing) is covered by
``_shared/test_outlook_inbox.py``; these tests cover what the checker does with
the Inbox ids it gets back.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

CHECKER = Path(__file__).with_name("check_outlook_trigger_inbox.py")
INBOX_ID = "AAMkInbox="


def _load_checker():
    spec = importlib.util.spec_from_file_location("check_outlook_trigger_inbox", CHECKER)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _patch_static(
    monkeypatch, checker, folder_id: str = INBOX_ID, bound_connection: str | None = None
) -> None:
    """Stub the flow file and the folder-default connection lookup."""
    detail: dict[str, Any] = {"eventParameters": {"parentFolderId": folder_id}}
    if bound_connection is not None:
        detail["connectionId"] = bound_connection
    monkeypatch.setattr(checker, "_read_flow", lambda: ({}, "OutlookTriggerInbox.flow"))
    monkeypatch.setattr(checker, "_find_trigger_node", lambda _flow: {"inputs": {"detail": detail}})
    monkeypatch.setattr(
        checker,
        "_find_default_outlook_connection",
        lambda: ("connection-1", "folder-key-1", "connection-name"),
    )


def _patch_lookup(monkeypatch, checker) -> list[tuple[str, float]]:
    calls: list[tuple[str, float]] = []

    def lookup(connection_id: str, env=None, *, deadline: float) -> list[str]:
        calls.append((connection_id, deadline))
        return [INBOX_ID]

    monkeypatch.setattr(checker, "start_deadline", lambda: 123.0)
    monkeypatch.setattr(checker, "inbox_folder_ids", lookup)
    return calls


def _fake_proc(returncode: int, stdout: str = "", stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=stderr)


def _fail_message(checker) -> str:
    with pytest.raises(SystemExit) as exc:
        checker.check_folder_id_fresh()
    return str(exc.value.code)


def test_inbox_id_passes(monkeypatch, capsys) -> None:
    checker = _load_checker()
    _patch_static(monkeypatch, checker)
    calls = _patch_lookup(monkeypatch, checker)

    checker.check_folder_id_fresh()

    assert calls == [("connection-1", 123.0)]
    assert "Inbox id on the bound connection" in capsys.readouterr().out


def test_passes_an_inbox_the_mailbox_displays_in_another_language(monkeypatch) -> None:
    checker = _load_checker()
    _patch_static(monkeypatch, checker)
    calls: list[list[str]] = []

    def fake_run(args, **_kwargs):
        calls.append(args)
        return _fake_proc(0, stdout=json.dumps({"Data": {"id": INBOX_ID, "displayName": "Posteingang"}}))

    monkeypatch.setattr(checker.subprocess, "run", fake_run)
    checker.check_folder_id_fresh()

    assert [c[4] for c in calls] == ["get"]
    assert calls[0][-2:] == ["--query", "id=inbox"]


def test_finds_the_inbox_past_the_first_mailfolder_page(monkeypatch) -> None:
    """A connector that cannot retrieve the well-known Inbox falls back to the listing."""
    checker = _load_checker()
    _patch_static(monkeypatch, checker)
    pages = [
        {"items": [{"id": "AAMkDrafts=", "displayName": "Drafts"}], "pagination": {"hasMore": True, "nextPageToken": "page-2"}},
        {"items": [{"id": INBOX_ID, "displayName": "Inbox"}], "pagination": {"hasMore": False}},
    ]
    calls: list[list[str]] = []

    def fake_run(args, **_kwargs):
        if args[4] == "get":
            return _fake_proc(1, stdout=json.dumps({"ErrorCode": "not_found", "Instructions": "No API found at that URL"}))
        calls.append(args)
        return _fake_proc(0, stdout=json.dumps({"Data": pages[len(calls) - 1]}))

    monkeypatch.setattr(checker.subprocess, "run", fake_run)
    checker.check_folder_id_fresh()

    assert len(calls) == 2
    assert calls[1][-2:] == ["--query", "nextPage=page-2"]


def test_folder_binding_requires_connection_and_reference(monkeypatch) -> None:
    checker = _load_checker()
    monkeypatch.setattr(
        checker,
        "_read_flow",
        lambda: (
            {
                "nodes": [
                    {
                        "type": checker.TRIGGER_TYPE_MARKER,
                        "inputs": {
                            "detail": {
                                "connectionId": "connection-1",
                                "eventParameters": {"parentFolderId": "mail-folder-1"},
                            }
                        },
                    }
                ]
            },
            "OutlookTriggerInbox.flow",
        ),
    )

    checker.check_folder_binding()


@pytest.mark.parametrize("folder_id", ["stale-id-from-old-connection", "AAMkDrafts=", "Posteingang"])
def test_a_value_other_than_the_inbox_id_fails_without_naming_a_cause(monkeypatch, folder_id) -> None:
    checker = _load_checker()
    _patch_static(monkeypatch, checker, folder_id=folder_id)
    _patch_lookup(monkeypatch, checker)

    message = _fail_message(checker)

    assert "is not the Inbox id on the bound connection" in message
    assert "PR #348" not in message


# ── failure classification ──────────────────────────────────────────────────


def _aadsts_403() -> str:
    """The 2026-09-03 envelope: the connection's grant was revoked."""
    return json.dumps(
        {
            "Result": "Failure",
            "Message": "403 Forbidden",
            "Instructions": json.dumps(
                {
                    "providerErrorMessage": (
                        "error - invalid_grant, error_description - AADSTS50173: The provided "
                        "grant has expired due to it being revoked, a fresh auth token is needed."
                    ),
                    "message": "We couldn't connect your account. Please reauthorize your account.",
                }
            ),
        }
    )


def test_dead_connection_is_reported_as_environment(monkeypatch) -> None:
    """A revoked grant never ran the assertion, so it must not read as a regression."""
    checker = _load_checker()
    _patch_static(monkeypatch, checker)
    monkeypatch.setattr(checker.subprocess, "run", lambda _a, **_k: _fake_proc(1, stdout=_aadsts_403()))

    message = _fail_message(checker)

    assert "ENVIRONMENT" in message
    assert "PR #348" not in message


@pytest.mark.parametrize("folder_id", ["Inbox", "inbox"])
def test_display_name_is_not_reported_as_the_pr348_regression(monkeypatch, folder_id) -> None:
    """The 2026-09-03 shape: a skipped resolve, not a stale reference. Graph well-known names arrive lowercased."""
    checker = _load_checker()
    _patch_static(monkeypatch, checker, folder_id=folder_id)
    _patch_lookup(monkeypatch, checker)

    message = _fail_message(checker)

    assert "displayName, not its id" in message
    assert "PR #348 regression" not in message


# ── connection binding ──────────────────────────────────────────────────────


def test_resolves_against_the_triggers_bound_connection(monkeypatch) -> None:
    """The flow's own `inputs.detail.connectionId` wins over the folder default:
    validating against a different connection checks the wrong grant."""
    checker = _load_checker()
    _patch_static(monkeypatch, checker, bound_connection="connection-bound")
    monkeypatch.setattr(
        checker,
        "_find_default_outlook_connection",
        lambda: (_ for _ in ()).throw(AssertionError("must not fall back to the folder default")),
    )
    calls = _patch_lookup(monkeypatch, checker)

    checker.check_folder_id_fresh()

    assert calls[0][0] == "connection-bound"


def test_falls_back_to_default_connection_when_unbound(monkeypatch) -> None:
    """A flow that never persisted a connectionId still gets checked."""
    checker = _load_checker()
    _patch_static(monkeypatch, checker)
    calls = _patch_lookup(monkeypatch, checker)

    checker.check_folder_id_fresh()

    assert calls[0][0] == "connection-1"


def test_dead_cli_session_does_not_blame_the_outlook_connection() -> None:
    """`or folders get` / `is connections list` run on the CLI's own session,
    not the Outlook grant. A dead credential there is still ENVIRONMENT, but
    reauthorizing the Outlook connection would not fix it."""
    checker = _load_checker()

    with pytest.raises(SystemExit) as exc:
        checker._parse_uip_stdout(
            ["uip", "or", "folders", "get", "Shared/uipath-maestro-flow", "--output", "json"],
            _fake_proc(1, stdout=_aadsts_403()),
        )

    message = str(exc.value.code)
    assert "ENVIRONMENT, not a skill regression" in message
    assert "uip login" in message
    assert "Reauthorize the connection" not in message


def test_stale_id_error_never_echoes_the_configured_value(monkeypatch) -> None:
    """The value can be another folder's name, so it is never printed, not even truncated."""
    checker = _load_checker()
    _patch_static(monkeypatch, checker, folder_id="Quarterly Board Minutes")
    _patch_lookup(monkeypatch, checker)

    message = _fail_message(checker)

    assert "is not the Inbox id" in message
    assert "Quarterly" not in message
