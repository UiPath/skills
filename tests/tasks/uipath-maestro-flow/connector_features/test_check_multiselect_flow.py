"""The Slack users multiselect counts as populated only with real user ids."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

CHECKER = Path(__file__).resolve().parent / "check_multiselect_flow.py"
SLACK_TYPE = "uipath.connector.uipath-salesforce-slack.create-group-direct-message"


def _run(tmp_path: Path, users_key: str, users: object, *args: str) -> subprocess.CompletedProcess[str]:
    node = {
        "id": "slack",
        "type": SLACK_TYPE,
        "inputs": {"detail": {"bodyParameters": {users_key: users}}},
    }
    (tmp_path / "ComplexArrayTest.flow").write_text(
        json.dumps({"nodes": [node], "edges": []}), encoding="utf-8"
    )
    return subprocess.run(
        [sys.executable, str(CHECKER), *args],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    ("users_key", "users"),
    [
        ("users", "U0B7Y855WGG,U05Q882RHFZ"),  # connector's comma-separated string field
        ("users", "U0B7Y855WGG, U05Q882RHFZ"),
        ("users[*]", ["U0B7Y855WGG", "U05Q882RHFZ"]),
        ("users", "=js:(['U0B7Y855WGG','U05Q882RHFZ'])"),
    ],
)
def test_populated_accepts(tmp_path: Path, users_key: str, users: object) -> None:
    result = _run(tmp_path, users_key, users, "populated")
    assert result.returncode == 0, result.stderr or result.stdout


@pytest.mark.parametrize(
    "users",
    ["", ",", " , ", "TBD", "TODO: resolve user ids", "=vars.userIds", "Coder Eval Test,E2E Nightly Summary"],
)
def test_populated_rejects(tmp_path: Path, users: str) -> None:
    result = _run(tmp_path, "users", users, "populated")
    assert result.returncode != 0
    assert "no 'users' multiselect field" in result.stderr


def test_comma_count_three_passes(tmp_path: Path) -> None:
    assert _run(tmp_path, "users", "U1,U2,U3", "3").returncode == 0


@pytest.mark.parametrize("users", ["U1,U2", "U1,U2,", "U1,U2,U3,U4"])
def test_comma_count_mismatch(tmp_path: Path, users: str) -> None:
    result = _run(tmp_path, "users", users, "3")
    assert result.returncode != 0
    assert "expected 3" in result.stderr
