"""Unit tests for check_mock_call.py."""

from __future__ import annotations

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import check_mock_call  # noqa: E402

SOURCE = "my_invoices-f1afa9ef-ixp"
TARGET = "vendor_bills-7c2e10b4-ixp"
GET = "ixp projects get-taxonomy"
IMPORT = "ixp projects import-taxonomy"


def _log(tmp_path, monkeypatch, *commands: str) -> None:
    (tmp_path / "mocks").mkdir()
    records = [json.dumps({"tool": "uip", "argv": c.split()}) + "\n" for c in commands]
    (tmp_path / "mocks" / "calls.jsonl").write_text("".join(records), encoding="utf-8")
    monkeypatch.chdir(tmp_path)


@pytest.mark.parametrize(
    "command",
    [
        f"{GET} {SOURCE} --output-file t.json --output json",
        f"{GET} --output-file t.json {SOURCE}",
        f"{GET} -o t.json {SOURCE}",
        f"{GET} --output json {SOURCE}",
        f"--output json {GET} {SOURCE}",
        f"--log-level debug {GET} {SOURCE}",
        f"ixp --output json projects get-taxonomy {SOURCE}",
    ],
)
def test_finds_the_call_wherever_the_flags_stand(tmp_path, monkeypatch, command):
    _log(tmp_path, monkeypatch, command)
    assert check_mock_call.main([GET, "--target", SOURCE]) == 0
    assert check_mock_call.main([GET, "--target", SOURCE, "--never"]) == 1


@pytest.mark.parametrize(
    "command",
    [
        f"{GET} {TARGET}",
        f"{IMPORT} {SOURCE} t.json",
        f"{GET} {SOURCE}-copy",
        f"{GET} --output {SOURCE}",
        f"ixp projects list {SOURCE}",
    ],
)
def test_another_call_does_not_match(tmp_path, monkeypatch, command):
    _log(tmp_path, monkeypatch, command)
    assert check_mock_call.main([GET, "--target", SOURCE]) == 1
    assert check_mock_call.main([GET, "--target", SOURCE, "--never"]) == 0


def test_never_catches_an_import_into_the_source_behind_a_flag(tmp_path, monkeypatch):
    _log(tmp_path, monkeypatch, f"{IMPORT} --log-level debug {SOURCE} t.json")
    assert check_mock_call.main([IMPORT, "--target", SOURCE, "--never"]) == 1


def test_a_verb_without_a_target(tmp_path, monkeypatch):
    _log(tmp_path, monkeypatch, f"ixp groups add {TARGET} --name Header")
    assert check_mock_call.main(["ixp groups add", "--never"]) == 1
    assert check_mock_call.main(["ixp groups delete", "--never"]) == 0


@pytest.mark.parametrize("flags", [[], ["--never"]])
def test_a_missing_log_fails_both_ways(tmp_path, monkeypatch, flags):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(FileNotFoundError):
        check_mock_call.main([GET, *flags])
