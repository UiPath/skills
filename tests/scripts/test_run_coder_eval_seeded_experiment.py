"""run-coder-eval.yml: the seeded nightly copy differs from nightly.yaml only in the login mount and the first pre_run."""

from __future__ import annotations

import copy
import pathlib
import subprocess
import sys

import yaml

REPO = pathlib.Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github/workflows/run-coder-eval.yml"
NIGHTLY = REPO / "tests/experiments/nightly.yaml"
WRITABLE_MOUNT = "        - ~/.uipath:/.uipath:rw"


def _prepare_step_run() -> str:
    for job in yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"].values():
        for step in job.get("steps", []):
            if step.get("name") == "Prepare the coder-eval invocation":
                return step["run"]
    raise AssertionError("no step named 'Prepare the coder-eval invocation'")


def _transform_script() -> str:
    run = _prepare_step_run()
    start = run.index("<<'PY'\n") + len("<<'PY'\n")
    return run[start : run.index("\nPY\n", start)]


def _seed(tmp_path: pathlib.Path, source: pathlib.Path) -> subprocess.CompletedProcess:
    script = tmp_path / "transform.py"
    script.write_text(_transform_script(), encoding="utf-8")
    out = tmp_path / "seeded.yaml"
    return subprocess.run(
        [sys.executable, str(script), str(source), str(out), WRITABLE_MOUNT],
        capture_output=True,
        text=True,
    )


def test_the_workflow_guards_the_same_mount_line():
    assert f"writable_mount='{WRITABLE_MOUNT}'" in _prepare_step_run()


def test_nightly_has_exactly_one_writable_login_mount():
    assert NIGHTLY.read_text(encoding="utf-8").split("\n").count(WRITABLE_MOUNT) == 1


def test_the_copy_differs_only_in_the_mount_and_the_first_pre_run(tmp_path):
    result = _seed(tmp_path, NIGHTLY)
    assert result.returncode == 0, result.stderr
    seeded = yaml.safe_load((tmp_path / "seeded.yaml").read_text(encoding="utf-8"))

    expected = copy.deepcopy(yaml.safe_load(NIGHTLY.read_text(encoding="utf-8")))
    mounts = expected["defaults"]["sandbox"]["docker"]["extra_mounts"]
    mounts[mounts.index("~/.uipath:/.uipath:rw")] = "~/.uipath:/.uipath-host:ro"
    expected["defaults"]["pre_run"].insert(0, {"command": "seed-uipath-auth", "timeout": 30})
    assert seeded == expected


def test_the_copy_fails_without_a_top_level_pre_run(tmp_path):
    source = tmp_path / "no-pre-run.yaml"
    lines = NIGHTLY.read_text(encoding="utf-8").split("\n")
    source.write_text("\n".join(line for line in lines if line != "  pre_run:"), encoding="utf-8")
    result = _seed(tmp_path, source)
    assert result.returncode != 0
    assert "no top-level '  pre_run:' block" in result.stderr
