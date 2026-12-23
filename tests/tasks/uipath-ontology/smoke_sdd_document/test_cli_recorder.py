"""Unit tests for the `uip` recorder of smoke_sdd_document and the --local check that reads its log.

The check command is read from the task YAML, never copied. A stand-in "real" `uip` later on
PATH logs whatever the recorder hands off, so each case runs the way the agent's Bash call would.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parent
RECORDER_SRC = HERE / "_cli_recorder" / "uip"
DESCRIPTION = "No Data Fabric write without --local (nothing created on the tenant)"
LOCAL = "uip df choice-sets create 'WorkOrderPriority' --local --display-name 'Work order priority' --output json"


def _check_command() -> str:
    data = yaml.safe_load((HERE / "smoke_sdd_document.yaml").read_text(encoding="utf-8"))
    (criterion,) = [c for c in data["success_criteria"] if c.get("description") == DESCRIPTION]
    return criterion["command"]


class Sandbox:
    def __init__(self, root: Path):
        self.root = root
        recorder_dir = root / "_cli_recorder"
        recorder_dir.mkdir()
        shutil.copy(RECORDER_SRC, recorder_dir / "uip")
        (recorder_dir / "uip").chmod(0o755)  # the harness adds +x to mock_path_dirs files
        real = root / "realbin"
        real.mkdir()
        stub = real / "uip"
        stub.write_text('#!/bin/sh\necho "$*" >> "$(dirname "$0")/real.log"\nexit 0\n')
        stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
        self.real_log = real / "real.log"
        self.log = recorder_dir / "uip-calls.jsonl"
        self.env = dict(os.environ, PATH=f"{recorder_dir}:{real}:/usr/bin:/bin", UIP="uip")

    def bash(self, script: str):
        return subprocess.run(["/bin/bash", "-c", script], cwd=self.root, env=self.env,
                              capture_output=True, text=True, timeout=30)

    def recorded(self) -> list[dict]:
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def passes(self) -> bool:
        return subprocess.run(["/bin/sh", "-c", _check_command()], cwd=self.root,
                              capture_output=True, timeout=30).returncode == 0


@pytest.fixture
def sb(tmp_path: Path) -> Sandbox:
    return Sandbox(tmp_path)


def _long_heredoc_call(tail: str) -> str:
    """A call over 2000 chars whose df write starts near offset 1949, as in the stored codex run."""
    return "cat > notes.txt <<'PATCH'\n" + "x" * 1900 + "\nPATCH\ncd . && " + tail


@pytest.mark.parametrize("script", [
    LOCAL,
    _long_heredoc_call(LOCAL + " && uip df choice-sets list --local --output json"),
    "timeout 60 " + LOCAL,
    "uip df entities update Asset --local --output json; uip df entities list --output json",
    "uip df entities create --help",
])
def test_local_write_passes(sb, script):
    assert sb.bash(script).returncode == 0
    assert sb.recorded(), "every case makes a df write the recorder must log"
    assert sb.passes()


@pytest.mark.parametrize("script", [
    "uip df entities create Asset --body asset.json --output json",
    _long_heredoc_call("uip df choice-sets create 'WorkOrderPriority' --output json && " + LOCAL),
    "$UIP df choice-sets create WorkOrderPriority --output json",
    "env X=1 uip df records delete Asset 1",
    "OUT=$(uip df entities update Asset --output json)",
    "uip df entities create Asset --local-path x --output json",
    "printf 'uip df entities create Asset\\n' > run.sh && bash run.sh",
])
def test_tenant_write_fails(sb, script):
    assert sb.bash(script).returncode == 0
    assert not sb.passes()


def test_reads_not_logged(sb):
    sb.bash("uip login status --output json && uip df entities list --output json")
    assert sb.recorded() == []
    assert sb.real_log.read_text().splitlines() == ["login status --output json", "df entities list --output json"]
    assert sb.passes()


def test_missing_log_fails(sb):
    assert not sb.passes()


def test_write_passes_through(sb):
    sb.bash(LOCAL)
    (call,) = sb.recorded()
    assert call["argv"][:4] == ["df", "choice-sets", "create", "WorkOrderPriority"] and call["exit"] == 0
    assert sb.real_log.read_text().startswith("df choice-sets create WorkOrderPriority --local")
