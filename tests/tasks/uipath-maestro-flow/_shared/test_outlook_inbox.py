"""outlook_inbox resolves the Inbox folder id live from Graph's well-known Inbox and fails closed when it cannot."""

from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import outlook_inbox  # noqa: E402
from filter_expression import unmet_clauses  # noqa: E402
from outlook_inbox import inbox_clause, inbox_folder_ids  # noqa: E402

CONNECTION_ID = "75dfafb4-3717-470c-a5f6-bdc144757a67"
INBOX = {"Data": {"id": "AAMkInbox=", "displayName": "Inbox"}}
# A folder name no failure message may print.
PRIVATE_FOLDER = "Quarterly Board Minutes"
# The connector's answer to a `get` on an object with no Retrieve operation (captured live).
UNSUPPORTED = json.dumps(
    {"Result": "Failure", "ErrorCode": "not_found", "Message": "404 ", "Instructions": '{"message":"No API found at that URL for the given token and credentials"}'}
)


def lookup(monkeypatch, stdout: str = json.dumps(INBOX), returncode: int = 0, stderr: str = "") -> list[list[str]]:
    calls: list[list[str]] = []

    def run(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, returncode, stdout, stderr)

    monkeypatch.setattr(subprocess, "run", run)
    return calls


def test_returns_the_well_known_inbox_id_of_the_bound_connection(monkeypatch) -> None:
    calls = lookup(monkeypatch, "banner\n" + json.dumps(INBOX))

    assert inbox_folder_ids(CONNECTION_ID) == ["AAMkInbox="]
    assert calls == [
        [
            "uip", "is", "resources", "run", "get", "uipath-microsoft-outlook365", "MailFolder",
            "--connection-id", CONNECTION_ID, "--output", "json", "--query", "id=inbox",
        ]
    ]


@pytest.mark.parametrize(
    "folder",
    [{"id": "AAMkInbox=", "displayName": "Posteingang"}, {"Id": "AAMkInbox=", "DisplayName": "Boîte de réception"}],
    ids=["german", "french-pascal-case"],
)
def test_the_display_name_does_not_matter(monkeypatch, folder) -> None:
    lookup(monkeypatch, json.dumps({"Data": folder}))

    assert inbox_folder_ids(CONNECTION_ID) == ["AAMkInbox="]


def test_falls_back_to_the_legacy_execute_verb(monkeypatch) -> None:
    calls: list[list[str]] = []

    def run(args, **kwargs):
        calls.append(args)
        if args[3] == "run":
            return subprocess.CompletedProcess(args, 1, "", "error: unknown command 'run'")
        return subprocess.CompletedProcess(args, 0, json.dumps(INBOX), "")

    monkeypatch.setattr(subprocess, "run", run)

    assert inbox_folder_ids(CONNECTION_ID) == ["AAMkInbox="]
    assert [c[3] for c in calls] == ["run", "execute"]


def test_passes_the_given_environment_to_uip(monkeypatch) -> None:
    seen: list[object] = []

    def run(args, **kwargs):
        seen.append(kwargs.get("env"))
        return subprocess.CompletedProcess(args, 0, json.dumps(INBOX), "")

    monkeypatch.setattr(subprocess, "run", run)
    inbox_folder_ids(CONNECTION_ID, {"AUTH": "yes"})

    assert seen == [{"AUTH": "yes"}]


@pytest.mark.parametrize("connection_id", ["", "  "])
def test_fails_without_a_connection(monkeypatch, connection_id) -> None:
    calls = lookup(monkeypatch)

    with pytest.raises(SystemExit, match="no bound Outlook connection"):
        inbox_folder_ids(connection_id)
    assert calls == []


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"returncode": 1, "stdout": UNSUPPORTED}, r"ENVIRONMENT: the connector cannot retrieve a MailFolder"),
        ({"returncode": 1, "stderr": "AADSTS50173: invalid_grant"}, "ENVIRONMENT: the connection's grant is dead"),
        ({"returncode": 1, "stdout": json.dumps({"ErrorCode": "rate_limited", "Message": "429"})}, r"exited 1 \(rate_limited\)"),
        ({"returncode": 1, "stderr": "not logged in"}, r"exited 1, so"),
        ({"stdout": json.dumps({"Data": {"displayName": "Inbox"}})}, "returned no folder id"),
        ({"stdout": json.dumps({"Data": [{"id": "AAMkInbox=", "displayName": "Inbox"}]})}, "returned no folder id"),
        ({"stdout": json.dumps({"Data": {"id": True}})}, "returned no folder id"),
        ({"stdout": json.dumps({"Data": {"id": "  "}})}, "returned no folder id"),
        ({"stdout": "no json here"}, "returned no folder id"),
    ],
    ids=["no-retrieve", "dead-grant", "rate-limited", "cli-error", "no-id", "list-shaped", "boolean-id", "blank-id", "no-json"],
)
def test_fails_when_the_lookup_does_not_resolve(monkeypatch, kwargs, message) -> None:
    calls = lookup(monkeypatch, **kwargs)

    with pytest.raises(SystemExit, match=message):
        inbox_folder_ids(CONNECTION_ID)
    assert len(calls) == 1


def test_a_failed_call_never_prints_its_output(monkeypatch) -> None:
    envelope = json.dumps({"Result": "Failure", "ErrorCode": "invalid_argument", "Message": PRIVATE_FOLDER})
    lookup(monkeypatch, envelope, returncode=1, stderr=PRIVATE_FOLDER)

    with pytest.raises(SystemExit) as exc:
        inbox_folder_ids(CONNECTION_ID)
    message = str(exc.value.code)
    assert "exited 1 (invalid_argument)" in message
    assert PRIVATE_FOLDER not in message


def test_fails_when_uip_cannot_run(monkeypatch) -> None:
    def run(args, **kwargs):
        raise FileNotFoundError("uip")

    monkeypatch.setattr(subprocess, "run", run)

    with pytest.raises(SystemExit, match="could not run"):
        inbox_folder_ids(CONNECTION_ID)


def test_clause_requires_the_exact_id_as_a_whole_conjunct() -> None:
    clause = inbox_clause(["AAMkInbox="])

    assert not unmet_clauses("contains(subject,'X') && parentFolderId == 'AAMkInbox='", [clause])
    for expression in (
        "parentFolderId == 'AAMkDrafts='",
        "parentFolderId == 'AAMkInbox=X'",
        "parentFolderId == 'AAMkInbox=' || true",
        "!(parentFolderId == 'AAMkInbox=')",
        "",
    ):
        assert unmet_clauses(expression, [clause]), expression


def test_clause_escapes_the_ids() -> None:
    clause = inbox_clause(["A.1", "B+2"])

    assert not unmet_clauses("parentFolderId=='B+2'", [clause])
    assert unmet_clauses("parentFolderId=='A-1'", [clause])


def test_the_grader_deadline_is_below_the_criterion_limit() -> None:
    assert outlook_inbox.GRADER_DEADLINE_SECONDS < 300
    assert outlook_inbox.start_deadline() - outlook_inbox.time.monotonic() <= outlook_inbox.GRADER_DEADLINE_SECONDS


def test_the_call_gets_the_time_left_before_the_deadline(monkeypatch) -> None:
    monkeypatch.setattr(outlook_inbox.time, "monotonic", lambda: 200.0)
    timeouts: list[float] = []

    def run(args, **kwargs):
        timeouts.append(kwargs["timeout"])
        return subprocess.CompletedProcess(args, 0, json.dumps(INBOX), "")

    monkeypatch.setattr(subprocess, "run", run)
    inbox_folder_ids(CONNECTION_ID, deadline=250.0)

    assert timeouts == [50.0]


def test_fails_without_calling_uip_when_the_deadline_passed(monkeypatch) -> None:
    deadline = outlook_inbox.start_deadline()
    monkeypatch.setattr(outlook_inbox.time, "monotonic", lambda: deadline + 1)
    calls = lookup(monkeypatch)

    with pytest.raises(SystemExit, match="deadline passed"):
        inbox_folder_ids(CONNECTION_ID, deadline=deadline)
    assert calls == []


def test_the_legacy_verb_retry_also_stops_at_the_deadline(monkeypatch) -> None:
    now = [0.0]
    monkeypatch.setattr(outlook_inbox.time, "monotonic", lambda: now[0])
    timeouts: list[float] = []

    def run(args, **kwargs):
        timeouts.append(kwargs["timeout"])
        now[0] = 300.0
        return subprocess.CompletedProcess(args, 1, "", "error: unknown command 'run'")

    monkeypatch.setattr(subprocess, "run", run)

    with pytest.raises(SystemExit, match="deadline passed before"):
        inbox_folder_ids(CONNECTION_ID, deadline=250.0)
    assert timeouts == [120]


@pytest.mark.parametrize(
    ("deadline_left", "message"),
    [(1000.0, "did not answer within its 120s call limit"), (50.0, "deadline passed before")],
    ids=["call-limit", "grader-deadline"],
)
def test_a_uip_call_that_times_out_names_the_limit_it_hit(monkeypatch, deadline_left, message) -> None:
    monkeypatch.setattr(outlook_inbox.time, "monotonic", lambda: 0.0)

    def run(args, **kwargs):
        raise subprocess.TimeoutExpired(args, kwargs["timeout"])

    monkeypatch.setattr(subprocess, "run", run)

    with pytest.raises(SystemExit, match=message):
        inbox_folder_ids(CONNECTION_ID, deadline=deadline_left)
