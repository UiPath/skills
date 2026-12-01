"""Unit tests for `_setup/record_folder_connection.py`, the pre_run step of multiselect."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

SUITE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SUITE / "_setup"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_slack_multiselect as grader  # noqa: E402
import record_folder_connection as recorder  # noqa: E402

CONNECTOR = "uipath-salesforce-slack"
FOLDER = "Shared/uipath-maestro-flow"
FOLDER_KEY = "5da18ec0-7de1-4e57-aaf1-ddc8a369c199"
OTHER_FOLDER_KEY = "0b0c1d2e-3f40-4a5b-8c6d-7e8f9a0b1c2d"
CONNECTION_ID = "849e85d8-1aa9-4d52-8bbd-20041c8f05d8"
OTHER_CONNECTION_ID = "2bbc2253-29a4-4952-a436-6705d74e5943"


def _row(connection_id: str = CONNECTION_ID, *, state: object = "Enabled", folder_key: str = FOLDER_KEY, **extra):
    row = {
        "Id": connection_id,
        "ConnectorKey": CONNECTOR,
        "State": state,
        "Folder": "uipath-maestro-flow",
        "FolderKey": folder_key,
    }
    return {**row, **extra}


def _completed(payload: object, returncode: int = 0) -> subprocess.CompletedProcess[str]:
    stdout = payload if isinstance(payload, str) else json.dumps(payload)
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr="")


@pytest.fixture
def tenant(monkeypatch):
    """A fake `uip`: `answers` maps the first two arguments to a result or an exception."""
    answers: dict[str, object] = {
        "or folders": _completed({"Result": "Success", "Data": {"Key": FOLDER_KEY, "Path": FOLDER}}),
        "is connections": _completed({"Result": "Success", "Data": [_row()]}),
    }
    calls: list[list[str]] = []

    def fake_run(cmd, **_kwargs):
        calls.append(list(cmd))
        answer = answers[" ".join(cmd[1:3])]
        if isinstance(answer, BaseException):
            raise answer
        return answer

    monkeypatch.setattr(recorder.subprocess, "run", fake_run)
    monkeypatch.setattr(recorder, "grader_env", lambda: {})
    answers["calls"] = calls
    return answers


def _listing(tenant, rows: object) -> None:
    tenant["is connections"] = _completed({"Result": "Success", "Data": rows})


def _run(tmp_path: Path) -> tuple[int, Path]:
    record = tmp_path / "record.json"
    return recorder.main([CONNECTOR, FOLDER, str(record)]), record


def test_it_records_the_hash_of_the_one_enabled_connection_of_the_folder(tenant, tmp_path) -> None:
    status, record = _run(tmp_path)

    assert status == 0
    text = record.read_text(encoding="utf-8")
    assert json.loads(text) == {"connector": CONNECTOR, "folder": FOLDER, "sha256": grader.fingerprint(CONNECTION_ID)}
    assert CONNECTION_ID not in text
    assert tenant["calls"][0][:5] == ["uip", "or", "folders", "get", FOLDER]


def test_the_recorder_and_the_check_hash_an_id_the_same_way() -> None:
    for value in (CONNECTION_ID, CONNECTION_ID.upper(), f"  {CONNECTION_ID}\n"):
        assert recorder.fingerprint(value) == grader.fingerprint(value) == recorder.fingerprint(CONNECTION_ID)
    assert recorder.fingerprint(OTHER_CONNECTION_ID) != recorder.fingerprint(CONNECTION_ID)


@pytest.mark.parametrize("state", [1, "1", "Enabled", "enabled", " ENABLED "])
def test_each_form_of_the_enabled_state_is_accepted(tenant, tmp_path, state) -> None:
    _listing(tenant, [_row(state=state)])

    assert _run(tmp_path)[0] == 0


@pytest.mark.parametrize("state", [0, 2, "2", "Disabled", "Failed", "", None, True])
def test_another_state_is_not_enabled(tenant, tmp_path, capsys, state) -> None:
    _listing(tenant, [_row(state=state)])

    status, record = _run(tmp_path)

    assert status == 1
    assert not record.exists()
    assert "TENANT NOT READY" in capsys.readouterr().err


def test_a_folder_with_the_same_leaf_name_is_not_counted(tenant, tmp_path) -> None:
    _listing(tenant, [_row(), _row(OTHER_CONNECTION_ID, folder_key=OTHER_FOLDER_KEY)])

    status, record = _run(tmp_path)

    assert status == 0
    assert json.loads(record.read_text(encoding="utf-8"))["sha256"] == grader.fingerprint(CONNECTION_ID)


def test_a_connection_only_in_a_folder_with_the_same_leaf_name_is_refused(tenant, tmp_path, capsys) -> None:
    _listing(tenant, [_row(OTHER_CONNECTION_ID, folder_key=OTHER_FOLDER_KEY)])

    status, record = _run(tmp_path)

    assert status == 1
    assert not record.exists()
    err = capsys.readouterr().err
    assert f"expected one Enabled {CONNECTOR} connection in folder {FOLDER!r}, found 0" in err
    assert "are in folders ['uipath-maestro-flow']" in err


@pytest.mark.parametrize(
    "rows",
    [
        [_row(), _row(OTHER_CONNECTION_ID)],
        [],
        [_row(ConnectorKey="uipath-microsoft-teams")],
        [_row("")],
        [_row(folder_key="")],
        {"Id": CONNECTION_ID},
    ],
    ids=["two-in-folder", "none", "another-connector", "blank-id", "no-folder-key", "not-a-list"],
)
def test_it_refuses_without_exactly_one_candidate(tenant, tmp_path, capsys, rows) -> None:
    _listing(tenant, rows)

    status, record = _run(tmp_path)

    assert status == 1
    assert not record.exists()
    assert "TENANT NOT READY" in capsys.readouterr().err


@pytest.mark.parametrize(
    "call,answer,message",
    [
        ("or folders", _completed({"Result": "Failure", "Message": "HTTP 404"}, returncode=1), "exited 1"),
        ("or folders", _completed({"Result": "Failure", "Message": "HTTP 403"}), "failed: HTTP 403"),
        ("or folders", _completed({"Result": "Success", "Data": {"Key": FOLDER_KEY, "Path": "Shared"}}), "got 'Shared'"),
        ("or folders", _completed({"Result": "Success", "Data": {"Path": FOLDER}}), "has no key"),
        ("or folders", _completed({"Result": "Success", "Data": {"Key": FOLDER_KEY, "Path": FOLDER}}, 1), "exited 1"),
        ("is connections", _completed("not json"), "printed no JSON"),
        ("is connections", _completed({"Result": "Success", "Data": [_row()]}, returncode=1), "exited 1"),
        ("is connections", subprocess.TimeoutExpired(cmd="uip", timeout=90), "did not answer within 90s"),
    ],
    ids=[
        "folder-exit-1",
        "folder-failure",
        "another-folder",
        "folder-no-key",
        "folder-success-exit-1",
        "listing-not-json",
        "listing-success-exit-1",
        "listing-timeout",
    ],
)
def test_a_tenant_that_does_not_answer_is_an_environment_failure(tenant, tmp_path, capsys, call, answer, message) -> None:
    tenant[call] = answer

    status, record = _run(tmp_path)

    assert status == 1
    assert not record.exists()
    err = capsys.readouterr().err
    assert "TENANT NOT READY" in err
    assert message in err


def test_a_wrong_argument_count_prints_the_usage(tmp_path, capsys) -> None:
    assert recorder.main([CONNECTOR, FOLDER]) == 2
    assert "Usage:" in capsys.readouterr().err
