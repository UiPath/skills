"""Unit tests for the issue-log heading criterion of logging/logging_issue_log.yaml.

The criterion passes when build-issues.md (root or project-folder copy) has a
markdown heading line naming TimerLogCase, whatever the rest of the heading says.
The command is read from the task yaml, so the test grades what ships.
CI runs these via ``pytest tests/tasks/uipath-maestro-case/``.
"""

import subprocess
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

TASK = Path(__file__).resolve().parents[1] / "logging" / "logging_issue_log.yaml"
JOURNAL = "\n\n## Journal\n\n| Date | Step | Result | Recorded issue |\n|---|---|---|---|\n"


def heading_command() -> str:
    spec = yaml.safe_load(TASK.read_text(encoding="utf-8"))
    (cmd,) = [c["command"] for c in spec["success_criteria"]
              if c.get("type") == "run_command" and "heading" in c["description"]]
    return cmd


def run(tmp_path: Path, body: str, rel: str = "tasks/build-issues.md") -> int:
    target = tmp_path / rel
    target.parent.mkdir(parents=True)
    target.write_text(body, encoding="utf-8")
    return subprocess.run(["bash", "-c", heading_command()], cwd=tmp_path).returncode


@pytest.mark.parametrize("first", [
    "# TimerLogCase",
    "# Build Issues — TimerLogCase",
    "## TimerLogCase — Build Issues",
])
def test_heading_passes(tmp_path, first):
    assert run(tmp_path, first + JOURNAL) == 0


def test_project_folder_copy(tmp_path):
    rel = "TimerLogCase/TimerLogCase/tasks/build-issues.md"
    assert run(tmp_path, "# TimerLogCase" + JOURNAL, rel) == 0


@pytest.mark.parametrize("body", [
    "# Build Issues — OtherCase" + JOURNAL + "TimerLogCase failed validate\n",
    "Build Issues for TimerLogCase" + JOURNAL,
    "#TimerLogCase" + JOURNAL,
    "| # TimerLogCase |" + JOURNAL,
])
def test_near_miss_fails(tmp_path, body):
    assert run(tmp_path, body) == 1


def test_missing_file_fails(tmp_path):
    assert subprocess.run(["bash", "-c", heading_command()], cwd=tmp_path).returncode == 1
