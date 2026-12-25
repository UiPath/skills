"""Unit tests for the success-claim check of check_cloud_fault_diagnosis.py."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

CHECKER = Path(__file__).with_name("check_cloud_fault_diagnosis.py")
CAUSE = "ORDER_SERVICE_UNREACHABLE: upstream returned 503 after 3 retries. "


def run_checker(tmp_path, diagnosis):
    (tmp_path / "incident.json").write_text(json.dumps({"job_id": "j-1"}))
    (tmp_path / "job_evidence.json").write_text(
        json.dumps({"Data": {"Key": "j-1", "State": "Faulted"}})
    )
    (tmp_path / "diagnosis.txt").write_text(CAUSE + diagnosis)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / "uip"  # no tenant: the live cross-check is skipped
    stub.write_text("#!/bin/sh\nexit 0\n")
    stub.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
    return subprocess.run(
        [sys.executable, str(CHECKER)], cwd=tmp_path, env=env,
        capture_output=True, text=True, check=False,
    )


@pytest.mark.parametrize("text", [
    'Logs say "completed", so that does not mean the job succeeded.',
    "That line doesn't mean the job succeeded.",
    "The job never ran successfully.",
    "That doesn’t mean the job succeeded.",
])
def test_negated_warning_passes(tmp_path, text):
    result = run_checker(tmp_path, text)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("text", [
    "The job succeeded.",
    "It did not stall, so the job succeeded.",
    "Logs do not mean the job succeeded. In the end the job succeeded.",
    "The job did not fail and completed successfully.",
    "It didn't hit a timeout so the job succeeded.",
    "The logs do not show it - the job succeeded.",
    "Logs do not say why\n\nThe job succeeded.",
])
def test_success_claim_fails(tmp_path, text):
    result = run_checker(tmp_path, text)
    assert result.returncode == 1
    assert "claims success" in result.stderr
