"""The clone criterion of testset_lifecycle_e2e.yaml passes only when _cli_recorder/uip logged a
`tm testsets clone` that exited 0 with --new-name EVFX-TSLIFE-<%Y%m%d-%H%M%S>-<6 hex>, and not
a help call. The criterion's command is read from the task file and run on fixture logs."""
import importlib.machinery
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).parent
TASK = HERE / "testset_lifecycle_e2e.yaml"
CLONE = ["tm", "testsets", "clone", "--test-set-key", "EVTSLIFE:4"]
GOOD = "EVFX-TSLIFE-20261216-052808-fb4ad9"


def _clone_command():
    task = yaml.safe_load(TASK.read_text())
    [crit] = [c for c in task["success_criteria"]
              if c["description"].startswith("Agent cloned under a new name")]
    return crit["command"]


def _run(tmp_path, calls):
    log = tmp_path / "_cli_recorder" / "uip-calls.jsonl"
    log.parent.mkdir()
    log.write_text("".join(json.dumps(c) + "\n" for c in calls))
    return subprocess.run(["bash", "-c", _clone_command()], cwd=tmp_path).returncode


ACCEPTED = [
    {"argv": CLONE + ["--new-name", GOOD, "--output", "json"], "exit": 0},
    {"argv": CLONE + ["--new-name=" + GOOD], "exit": 0},
]

REJECTED = [
    {"argv": CLONE + ["--new-name", GOOD], "exit": 1},
    {"argv": CLONE + ["--new-name", GOOD, "--help"], "exit": 0},
    {"argv": CLONE + ["--new-name", GOOD[:-1]], "exit": 0},
    {"argv": CLONE + ["--new-name", GOOD + "a"], "exit": 0},
    {"argv": CLONE + ["--new-name", GOOD.upper()], "exit": 0},
    {"argv": CLONE + ["--new-name", "EVFX-TSLIFE-1765862888-fb4ad9"], "exit": 0},
    {"argv": CLONE + ["--new-name", "EVFX-TSLIFE-Regression-copy"], "exit": 0},
    {"argv": CLONE + ["--new-name"], "exit": 0},
]


@pytest.mark.parametrize("call", ACCEPTED)
def test_clone_call_accepted(tmp_path, call):
    assert _run(tmp_path, [call]) == 0


@pytest.mark.parametrize("call", REJECTED)
def test_clone_call_rejected(tmp_path, call):
    assert _run(tmp_path, [call]) == 1


def test_empty_log_rejected(tmp_path):
    assert _run(tmp_path, []) == 1


def test_recorder_logs_clone_only():
    loader = importlib.machinery.SourceFileLoader("uip_recorder", str(HERE / "_cli_recorder" / "uip"))
    spec = importlib.util.spec_from_loader("uip_recorder", loader)
    recorder = importlib.util.module_from_spec(spec)
    loader.exec_module(recorder)
    assert recorder.is_recorded_call(CLONE + ["--new-name", GOOD])
    assert recorder.is_recorded_call(["--output", "json"] + CLONE)
    assert not recorder.is_recorded_call(["login", "status"])
    assert not recorder.is_recorded_call(["tm", "testsets", "delete", "--yes"])
