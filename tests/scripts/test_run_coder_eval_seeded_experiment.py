"""Guard the login mount and first pre_run for Docker experiments and the seeded nightly copy."""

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


def _docker_experiments():
    # The runners rewrite nightly. The same-ground runner supplies its own login directory.
    for path in sorted(NIGHTLY.parent.glob("*.yaml")):
        if path.name in {"nightly.yaml", "same-ground-headtohead.yaml"}:
            continue
        defaults = yaml.safe_load(path.read_text(encoding="utf-8"))["defaults"]
        if defaults.get("sandbox", {}).get("driver") == "docker":
            yield pytest.param(path.name, defaults, id=path.name)


@pytest.mark.parametrize("name,defaults", list(_docker_experiments()))
def test_docker_experiments_seed_login_first(name, defaults):
    mounts = defaults["sandbox"]["docker"]["extra_mounts"]
    if name in {"flow-v2-preview.yaml", "use-case-tiers.yaml"}:
        expected = ["$UIPATH_AUTH_SEED:/.uipath-host:ro"]
        if name == "flow-v2-preview.yaml":
            expected.append("$SKILLS_REPO_PATH/tests/scripts:$SKILLS_REPO_PATH/tests/scripts:ro")
        assert mounts == expected
    else:
        assert [mount for mount in mounts if mount.startswith("~/.uipath:")] == ["~/.uipath:/.uipath-host:ro"]
    assert defaults["pre_run"][0]["command"] == "seed-uipath-auth"


def _seed(tmp_path: pathlib.Path, text: str) -> subprocess.CompletedProcess:
    source = tmp_path / "source.yaml"
    source.write_text(text, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(source), str(tmp_path / "seeded.yaml")],
        capture_output=True,
        text=True,
    )


def test_workflow_calls_script():
    assert "../.github/scripts/seed-nightly-experiment.py \\\n            experiments/nightly.yaml" in WORKFLOW.read_text(
        encoding="utf-8"
    )


def test_copy_diff_is_minimal(tmp_path):
    result = _seed(tmp_path, NIGHTLY.read_text(encoding="utf-8"))
    assert result.returncode == 0, result.stderr
    seeded = yaml.safe_load((tmp_path / "seeded.yaml").read_text(encoding="utf-8"))

    expected = copy.deepcopy(yaml.safe_load(NIGHTLY.read_text(encoding="utf-8")))
    mounts = expected["defaults"]["sandbox"]["docker"]["extra_mounts"]
    mounts[mounts.index("~/.uipath:/.uipath:rw")] = "~/.uipath:/.uipath-host:ro"
    expected["defaults"]["pre_run"].insert(0, {"command": "seed-uipath-auth", "timeout": 30})
    assert seeded == expected


@pytest.mark.parametrize("count", [0, 2])
def test_mount_count_guard(tmp_path, count):
    lines = [line for line in NIGHTLY.read_text(encoding="utf-8").split("\n") if line != WRITABLE_MOUNT]
    at = next(i for i, line in enumerate(lines) if line.strip() == "extra_mounts:") + 1
    lines[at:at] = [WRITABLE_MOUNT] * count
    result = _seed(tmp_path, "\n".join(lines))
    assert result.returncode == 1
    assert "exactly one" in result.stderr
    assert not (tmp_path / "seeded.yaml").exists()


def test_missing_pre_run_fails(tmp_path):
    lines = NIGHTLY.read_text(encoding="utf-8").split("\n")
    result = _seed(tmp_path, "\n".join(line for line in lines if line != "  pre_run:"))
    assert result.returncode == 1
    assert "no top-level '  pre_run:' block" in result.stderr
    assert not (tmp_path / "seeded.yaml").exists()
