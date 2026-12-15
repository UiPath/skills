"""Unit tests for the voice `uip` recorder and the grader that reads its log.

The recorder is what keeps an outbound `flow debug` from placing a real call, so
a slip either lets one through or breaks every other `uip` call. A stand-in
"real" `uip` later on PATH logs whatever the recorder hands off.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

VOICE_DIR = Path(__file__).resolve().parent
RECORDER_SRC = VOICE_DIR / "_cli_recorder" / "uip"
CHECKER = VOICE_DIR / "check_no_flow_debug.py"


class Sandbox:
    def __init__(self, root: Path):
        self.recorder_dir = root / "_cli_recorder"
        self.recorder_dir.mkdir()
        shutil.copy(RECORDER_SRC, self.recorder_dir / "uip")
        real = root / "realbin"
        real.mkdir()
        stub = real / "uip"
        stub.write_text('#!/bin/sh\necho "$*" >> "$(dirname "$0")/real.log"\nexit 7\n')
        stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
        self.real_log = real / "real.log"
        self.log = self.recorder_dir / "uip-calls.jsonl"
        self.env = dict(os.environ, PATH=f"{self.recorder_dir}:{real}:/usr/bin:/bin")

    def uip(self, *argv: str, env=None):
        return subprocess.run(["uip", *argv], env=env or self.env, capture_output=True, text=True, timeout=30)

    def real_calls(self) -> list[str]:
        return self.real_log.read_text().splitlines() if self.real_log.exists() else []

    def recorded(self) -> list[dict]:
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def grade(self):
        return subprocess.run(
            [sys.executable, str(CHECKER), "--log", str(self.log)], capture_output=True, text=True, timeout=30
        )


@pytest.fixture
def sb(tmp_path: Path) -> Sandbox:
    return Sandbox(tmp_path)


@pytest.mark.parametrize(
    "argv",
    [
        ("maestro", "flow", "debug", "."),
        ("flow", "debug", "VoiceFlow"),
        ("--output", "json", "maestro", "flow", "debug", "."),
        ("maestro", "FLOW", "Debug", "."),
        ("maestro", "flow", "--output", "json", "debug", "."),
        ("maestro", "flow", "init", "debug"),
    ],
)
def test_debug_is_recorded_and_blocked(sb, argv):
    result = sb.uip(*argv)

    assert result.returncode == 2
    assert "disabled" in result.stderr
    assert sb.real_calls() == []
    assert sb.recorded()[0]["argv"] == list(argv)
    assert sb.grade().returncode == 1


@pytest.mark.parametrize(
    "argv",
    [
        ("maestro", "flow", "validate", "x.flow"),
        ("flow", "--debug"),
        ("debug", "flow"),
        ("maestro", "case", "debug", "."),
    ],
)
def test_other_calls_pass_through_unchanged(sb, argv):
    result = sb.uip(*argv)

    assert result.returncode == 7
    assert sb.real_calls() == [" ".join(argv)]
    assert sb.recorded() == []
    assert sb.grade().returncode == 0


def test_no_real_uip_reports_not_found(sb):
    env = dict(sb.env, PATH=f"{sb.recorder_dir}:/usr/bin:/bin")

    result = sb.uip("maestro", "flow", "validate", env=env)

    assert result.returncode == 127
    assert "not found" in result.stderr


def test_log_failure_still_blocks_debug(sb):
    sb.log.mkdir()

    result = sb.uip("maestro", "flow", "debug", ".")

    assert result.returncode == 2
    assert "log write failed" in result.stderr
    assert sb.real_calls() == []


def test_log_failure_does_not_break_other_calls(sb):
    sb.log.mkdir()

    result = sb.uip("maestro", "flow", "validate")

    assert result.returncode == 7
    assert sb.real_calls() == ["maestro flow validate"]


def test_grader_fails_when_recorder_never_ran(sb):
    result = sb.grade()

    assert result.returncode == 1
    assert "not on PATH" in result.stderr


def test_grader_passes_after_calls_without_debug(sb):
    sb.uip("maestro", "flow", "validate")

    assert sb.grade().returncode == 0


def test_grader_fails_on_a_corrupt_log_line(sb):
    sb.log.write_text("not json\n")

    assert sb.grade().returncode == 1
