"""outlook_inbox resolves the Inbox folder id from the live MailFolder listing and fails closed when it cannot."""

from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from filter_expression import unmet_clauses  # noqa: E402
from outlook_inbox import inbox_clause, inbox_folder_ids  # noqa: E402

CONNECTION_ID = "75dfafb4-3717-470c-a5f6-bdc144757a67"
FOLDERS = [{"id": "AAMkDrafts=", "displayName": "Drafts"}, {"id": "AAMkInbox=", "displayName": "Inbox"}]


def listing(monkeypatch, stdout: str = "", returncode: int = 0, stderr: str = "") -> list[list[str]]:
    calls: list[list[str]] = []

    def run(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, returncode, stdout, stderr)

    monkeypatch.setattr(subprocess, "run", run)
    return calls


def test_returns_the_inbox_id_of_the_bound_connection(monkeypatch) -> None:
    calls = listing(monkeypatch, "banner\n" + json.dumps({"Data": FOLDERS}))

    assert inbox_folder_ids(CONNECTION_ID) == ["AAMkInbox="]
    assert calls == [
        ["uip", "is", "resources", "run", "list", "uipath-microsoft-outlook365", "MailFolder", "--connection-id", CONNECTION_ID, "--output", "json"]
    ]


@pytest.mark.parametrize(
    "data",
    [
        {"items": [{"Id": "AAMkInbox=", "DisplayName": " INBOX "}]},
        {"Items": [{"id": "AAMkInbox=", "displayName": "inbox"}]},
        [{"id": "AAMkInbox=", "displayName": "Inbox"}],
    ],
    ids=["pascal-case-items", "capitalised-items", "plain-list"],
)
def test_reads_the_listing_shapes_the_cli_emits(monkeypatch, data) -> None:
    listing(monkeypatch, json.dumps({"Data": data}))

    assert inbox_folder_ids(CONNECTION_ID) == ["AAMkInbox="]


def test_falls_back_to_the_legacy_execute_verb(monkeypatch) -> None:
    calls: list[list[str]] = []

    def run(args, **kwargs):
        calls.append(args)
        if args[3] == "run":
            return subprocess.CompletedProcess(args, 1, "", "error: unknown command 'run'")
        return subprocess.CompletedProcess(args, 0, json.dumps({"Data": FOLDERS}), "")

    monkeypatch.setattr(subprocess, "run", run)

    assert inbox_folder_ids(CONNECTION_ID) == ["AAMkInbox="]
    assert [c[3] for c in calls] == ["run", "execute"]


def test_passes_the_given_environment_to_uip(monkeypatch) -> None:
    seen: list[object] = []

    def run(args, **kwargs):
        seen.append(kwargs.get("env"))
        return subprocess.CompletedProcess(args, 0, json.dumps({"Data": FOLDERS}), "")

    monkeypatch.setattr(subprocess, "run", run)
    inbox_folder_ids(CONNECTION_ID, {"AUTH": "yes"})

    assert seen == [{"AUTH": "yes"}]


@pytest.mark.parametrize("connection_id", ["", "  "])
def test_fails_without_a_connection(monkeypatch, connection_id) -> None:
    calls = listing(monkeypatch)

    with pytest.raises(SystemExit, match="no bound Outlook connection"):
        inbox_folder_ids(connection_id)
    assert calls == []


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"returncode": 1, "stderr": "not logged in"}, "exited 1"),
        ({"returncode": 1, "stderr": "invalid_grant"}, "ENVIRONMENT"),
        ({"stdout": "no json here"}, "no folder list"),
        ({"stdout": json.dumps({"Data": "oops"})}, "no folder list"),
        ({"stdout": json.dumps({"Data": [{"id": "AAMkDrafts=", "displayName": "Drafts"}]})}, "named Inbox"),
        ({"stdout": json.dumps({"Data": [{"displayName": "Inbox"}]})}, "named Inbox"),
    ],
    ids=["cli-error", "dead-grant", "no-json", "wrong-data-type", "no-inbox", "inbox-without-id"],
)
def test_fails_when_the_lookup_does_not_resolve(monkeypatch, kwargs, message) -> None:
    listing(monkeypatch, **kwargs)

    with pytest.raises(SystemExit, match=message):
        inbox_folder_ids(CONNECTION_ID)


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


def test_clause_accepts_any_folder_named_inbox() -> None:
    clause = inbox_clause(["A.1", "B+2"])

    assert not unmet_clauses("parentFolderId=='B+2'", [clause])
    assert unmet_clauses("parentFolderId=='A-1'", [clause])


def paged(monkeypatch, pages: list[dict]) -> list[list[str]]:
    calls: list[list[str]] = []

    def run(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, json.dumps({"Data": pages[len(calls) - 1]}), "")

    monkeypatch.setattr(subprocess, "run", run)
    return calls


def test_finds_the_inbox_on_a_later_page(monkeypatch) -> None:
    calls = paged(
        monkeypatch,
        [
            {"items": [FOLDERS[0]], "Pagination": {"HasMore": "true", "NextPageToken": "tok1"}},
            {"items": [FOLDERS[1]], "Pagination": {"HasMore": "false"}},
        ],
    )

    assert inbox_folder_ids(CONNECTION_ID) == ["AAMkInbox="]
    assert "--query" not in calls[0]
    assert calls[1][-2:] == ["--query", "nextPage=tok1"]


def test_stops_reading_pages_once_the_inbox_is_found(monkeypatch) -> None:
    calls = paged(monkeypatch, [{"items": FOLDERS, "Pagination": {"HasMore": True, "NextPageToken": "tok1"}}])

    assert inbox_folder_ids(CONNECTION_ID) == ["AAMkInbox="]
    assert len(calls) == 1


def test_fails_when_the_last_page_has_no_inbox(monkeypatch) -> None:
    paged(
        monkeypatch,
        [
            {"items": [FOLDERS[0]], "Pagination": {"HasMore": "true", "NextPageToken": "tok1"}},
            {"items": [FOLDERS[0]], "Pagination": {"HasMore": "false"}},
        ],
    )

    with pytest.raises(SystemExit, match=r"none of the 2 MailFolders"):
        inbox_folder_ids(CONNECTION_ID)


def test_fails_when_the_page_token_repeats(monkeypatch) -> None:
    page = {"items": [FOLDERS[0]], "Pagination": {"HasMore": "true", "NextPageToken": "tok1"}}
    calls = paged(monkeypatch, [page, page, page])

    with pytest.raises(SystemExit, match="repeated its page token"):
        inbox_folder_ids(CONNECTION_ID)
    assert len(calls) == 2


def test_fails_when_more_pages_are_reported_without_a_token(monkeypatch) -> None:
    paged(monkeypatch, [{"items": [FOLDERS[0]], "Pagination": {"HasMore": "true"}}])

    with pytest.raises(SystemExit, match="no NextPageToken"):
        inbox_folder_ids(CONNECTION_ID)


class Clock:
    """A fake monotonic clock that each stand-in `uip` call advances, recording the timeout it was given."""

    def __init__(self, monkeypatch, step: float = 0.0) -> None:
        import outlook_inbox

        self.now, self.step, self.timeouts = 0.0, step, []
        monkeypatch.setattr(outlook_inbox.time, "monotonic", lambda: self.now)

    def run(self, args, **kwargs):
        self.timeouts.append(kwargs["timeout"])
        self.now += self.step
        token = f"tok{len(self.timeouts)}"
        page = {"items": [FOLDERS[0]], "Pagination": {"HasMore": "true", "NextPageToken": token}}
        return subprocess.CompletedProcess(args, 0, json.dumps({"Data": page}), "")


def test_the_grader_deadline_is_below_the_criterion_limit() -> None:
    import outlook_inbox

    assert outlook_inbox.GRADER_DEADLINE_SECONDS < 300
    assert outlook_inbox.start_deadline() - outlook_inbox.time.monotonic() <= outlook_inbox.GRADER_DEADLINE_SECONDS


def test_each_call_gets_the_time_left_before_the_deadline(monkeypatch) -> None:
    clock = Clock(monkeypatch, step=100.0)
    monkeypatch.setattr(subprocess, "run", clock.run)

    with pytest.raises(SystemExit, match="deadline passed with no Inbox found in the 3 MailFolders"):
        inbox_folder_ids(CONNECTION_ID, deadline=250.0)
    assert clock.timeouts == [120, 120, 50]


def test_fails_without_calling_uip_when_the_deadline_passed_before_the_lookup(monkeypatch) -> None:
    clock = Clock(monkeypatch)
    monkeypatch.setattr(subprocess, "run", clock.run)
    import outlook_inbox

    deadline = outlook_inbox.start_deadline()
    clock.now = outlook_inbox.GRADER_DEADLINE_SECONDS + 1

    with pytest.raises(SystemExit, match="deadline passed"):
        inbox_folder_ids(CONNECTION_ID, deadline=deadline)
    assert clock.timeouts == []


def test_the_legacy_verb_retry_also_stops_at_the_deadline(monkeypatch) -> None:
    clock = Clock(monkeypatch)
    calls: list[float] = []

    def run(args, **kwargs):
        calls.append(kwargs["timeout"])
        clock.now = 300.0
        return subprocess.CompletedProcess(args, 1, "", "error: unknown command 'run'")

    monkeypatch.setattr(subprocess, "run", run)

    with pytest.raises(SystemExit, match="deadline passed before"):
        inbox_folder_ids(CONNECTION_ID, deadline=250.0)
    assert calls == [120]


def test_a_uip_call_that_times_out_fails_with_the_deadline_message(monkeypatch) -> None:
    def run(args, **kwargs):
        raise subprocess.TimeoutExpired(args, kwargs["timeout"])

    monkeypatch.setattr(subprocess, "run", run)

    with pytest.raises(SystemExit, match="deadline passed before"):
        inbox_folder_ids(CONNECTION_ID)
