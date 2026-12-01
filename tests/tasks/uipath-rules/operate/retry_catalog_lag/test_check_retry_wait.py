"""check_retry_wait.py passes a waited retry and fails a hasty or missing one."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

CHECKER = Path(__file__).with_name("check_retry_wait.py")


def run(tmp_path: Path, calls: list[tuple[float, list[str]]]) -> subprocess.CompletedProcess[str]:
    log = tmp_path / "cli_mocks" / "calls.jsonl"
    log.parent.mkdir()
    log.write_text("".join(json.dumps({"ts": ts, "tool": "uip", "argv": argv, "exit": 1}) + "\n" for ts, argv in calls),
                   encoding="utf-8")
    return subprocess.run([sys.executable, str(CHECKER)], cwd=tmp_path, capture_output=True, text=True, check=False)


DESCRIBE = ["rules", "describe", "ClaimLimits", "--folder-path", "Shared", "--output", "json"]


@pytest.mark.parametrize("calls, code", [
    ([(100.0, DESCRIBE), (165.0, ["--output", "json", *DESCRIBE[:-2]])], 0),
    ([(100.0, DESCRIBE), (120.0, ["rules", "describe", "--help"]), (161.0, DESCRIBE)], 0),
    ([(100.0, DESCRIBE), (105.0, DESCRIBE)], 1),
    ([(100.0, DESCRIBE)], 1),
], ids=["waited", "help-not-counted", "hasty", "no-retry"])
def test_wait_gap(tmp_path: Path, calls: list, code: int) -> None:
    assert run(tmp_path, calls).returncode == code
