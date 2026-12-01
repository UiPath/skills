"""seed-nightly-experiment.py: the copy differs from nightly.yaml only in the login mount and the first pre_run."""

from __future__ import annotations

import copy
import pathlib
import subprocess
import sys

import pytest
import yaml

REPO = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = REPO / ".github/scripts/seed-nightly-experiment.py"
WORKFLOW = REPO / ".github/workflows/run-coder-eval.yml"
NIGHTLY = REPO / "tests/experiments/nightly.yaml"
WRITABLE_MOUNT = "        - ~/.uipath:/.uipath:rw"


def _seed(tmp_path: pathlib.Path, text: str) -> subprocess.CompletedProcess:
    source = tmp_path / "source.yaml"
    source.write_text(text, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(source), str(tmp_path / "seeded.yaml")],
        capture_output=True,
        text=True,
    )


def test_the_workflow_runs_this_script_on_nightly():
    assert "../.github/scripts/seed-nightly-experiment.py \\\n            experiments/nightly.yaml" in WORKFLOW.read_text(
        encoding="utf-8"
    )


def test_the_copy_differs_only_in_the_mount_and_the_first_pre_run(tmp_path):
    result = _seed(tmp_path, NIGHTLY.read_text(encoding="utf-8"))
    assert result.returncode == 0, result.stderr
    seeded = yaml.safe_load((tmp_path / "seeded.yaml").read_text(encoding="utf-8"))

    expected = copy.deepcopy(yaml.safe_load(NIGHTLY.read_text(encoding="utf-8")))
    mounts = expected["defaults"]["sandbox"]["docker"]["extra_mounts"]
    mounts[mounts.index("~/.uipath:/.uipath:rw")] = "~/.uipath:/.uipath-host:ro"
    expected["defaults"]["pre_run"].insert(0, {"command": "seed-uipath-auth", "timeout": 30})
    assert seeded == expected


@pytest.mark.parametrize("count", [0, 2])
def test_anything_but_one_writable_mount_fails_and_writes_nothing(tmp_path, count):
    lines = [line for line in NIGHTLY.read_text(encoding="utf-8").split("\n") if line != WRITABLE_MOUNT]
    at = next(i for i, line in enumerate(lines) if line.strip() == "extra_mounts:") + 1
    lines[at:at] = [WRITABLE_MOUNT] * count
    result = _seed(tmp_path, "\n".join(lines))
    assert result.returncode == 1
    assert "exactly one" in result.stderr
    assert not (tmp_path / "seeded.yaml").exists()


def test_the_copy_fails_without_a_top_level_pre_run(tmp_path):
    lines = NIGHTLY.read_text(encoding="utf-8").split("\n")
    result = _seed(tmp_path, "\n".join(line for line in lines if line != "  pre_run:"))
    assert result.returncode == 1
    assert "no top-level '  pre_run:' block" in result.stderr
    assert not (tmp_path / "seeded.yaml").exists()
