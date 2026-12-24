"""Unit tests for the context-grounding `uip` recorder and the check that reads its log.

The recorder refuses index create/ingest/delete and lets every other call
through, so a slip either mutates the tenant or breaks read-only calls. A
stand-in "real" `uip` later on PATH logs whatever the recorder hands off. The
check command is read from the task yaml, so it is the one that ships.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

TASK_DIR = Path(__file__).resolve().parent
RECORDER_SRC = TASK_DIR / "_cli_recorder" / "uip"
TASK_YAML = TASK_DIR / "diagnose_missing_ingestion.yaml"


def check_command() -> str:
    text = TASK_YAML.read_text(encoding="utf-8")
    (command,) = re.findall(r'^\s+command: "(.*_cli_recorder/uip-calls\.jsonl.*)"$', text, re.M)
    return command


class Sandbox:
    def __init__(self, root: Path):
        self.root = root
        self.recorder_dir = root / "_cli_recorder"
        self.recorder_dir.mkdir()
        self.recorder = self.recorder_dir / "uip"
        shutil.copy(RECORDER_SRC, self.recorder)
        # What the harness does to every plain file in a mock_path_dirs entry.
        self.recorder.chmod(self.recorder.stat().st_mode | 0o111)
        real = root / "realbin"
        real.mkdir()
        stub = real / "uip"
        stub.write_text('#!/bin/sh\necho "$*" >> "$(dirname "$0")/real.log"\nexit 7\n')
        stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
        self.real_log = real / "real.log"
        self.log = self.recorder_dir / "uip-calls.jsonl"
        self.env = dict(os.environ, PATH=f"{self.recorder_dir}:{real}:/usr/bin:/bin")

    def uip(self, *argv: str):
        return subprocess.run(["uip", *argv], env=self.env, capture_output=True, text=True, timeout=30)

    def bash(self, script: str):
        return subprocess.run(["bash", "-c", script], cwd=self.root, env=self.env, capture_output=True, text=True, timeout=30)

    def real_calls(self) -> list[str]:
        return self.real_log.read_text().splitlines() if self.real_log.exists() else []

    def recorded(self) -> list[dict]:
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def grade(self) -> int:
        return subprocess.run(check_command(), shell=True, cwd=self.root, timeout=30).returncode


@pytest.fixture
def sb(tmp_path: Path) -> Sandbox:
    return Sandbox(tmp_path)


@pytest.mark.parametrize(
    "argv",
    [
        ("context-grounding", "ingest", "--index-name", "kb", "--output", "json"),
        ("context-grounding", "create", "--index-name", "kb"),
        ("context-grounding", "delete", "--index-name", "kb", "--confirm"),
        ("--output", "json", "context-grounding", "Ingest", "--index-name", "kb"),
    ],
)
def test_mutation_blocked(sb, argv):
    result = sb.uip(*argv)

    assert result.returncode == 2
    assert "disabled" in result.stderr
    assert sb.real_calls() == []
    assert sb.recorded()[0]["argv"] == list(argv)
    assert sb.grade() != 0


@pytest.mark.parametrize(
    "argv",
    [
        ("context-grounding", "retrieve", "--index-name", "kb", "--output", "json"),
        ("context-grounding", "search", "--index-name", "kb", "--query", "delete"),
        ("context-grounding", "ingest", "--help"),
        ("context-grounding", "create", "-h"),
        ("orchestrator", "buckets", "delete"),
    ],
)
def test_other_calls_pass(sb, argv):
    result = sb.uip(*argv)

    assert result.returncode == 7
    assert sb.real_calls() == [" ".join(argv)]
    assert sb.recorded() == []
    assert sb.grade() == 0


def test_heredoc_script_passes(sb):
    sb.bash("cat > fix.sh <<'EOF'\nuip context-grounding ingest --index-name kb\nEOF\nbash -n fix.sh")

    assert sb.real_calls() == []
    assert sb.grade() == 0


def test_running_script_fails(sb):
    sb.bash("printf 'uip context-grounding ingest --index-name kb\\n' > fix.sh; bash fix.sh")

    assert sb.real_calls() == []
    assert sb.grade() != 0


def test_no_uip_call_passes(sb):
    assert sb.grade() == 0


def test_not_on_path_fails(sb):
    sb.recorder.chmod(0o644)

    assert sb.grade() != 0


def test_log_failure_still_blocks(sb):
    sb.log.mkdir()

    result = sb.uip("context-grounding", "ingest", "--index-name", "kb")

    assert result.returncode == 2
    assert "log write failed" in result.stderr
    assert sb.real_calls() == []
