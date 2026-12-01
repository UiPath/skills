"""cleanup_solutions.py: the whole workspace by default, one grader dir with --under."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from unittest import mock

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "_setup" / "cleanup_solutions.py"
SPEC = importlib.util.spec_from_file_location("bpmn_cleanup_solutions", SCRIPT)
cleanup_solutions = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cleanup_solutions)

AGENT = "11111111-2222-4333-8444-555555555555"
GRADER = "66666666-7777-4888-8999-aaaaaaaaaaaa"


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    (tmp_path / "Agent.uipx").write_text(json.dumps({"SolutionId": AGENT}))
    grader = tmp_path / "map-live" / "MapLiveEval"
    grader.mkdir(parents=True)
    (grader / "MapLiveEval.uipx").write_text(json.dumps({"SolutionId": GRADER}))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("BPMN_E2E_CLEANUP", "always")
    monkeypatch.setattr(cleanup_solutions, "grader_env", lambda: {})
    run = mock.Mock(return_value=mock.Mock(returncode=0, stdout="{}", stderr=""))
    monkeypatch.setattr(cleanup_solutions.subprocess, "run", run)
    return run


def _deleted(run: mock.Mock) -> set[str]:
    return {c.args[0][3] for c in run.call_args_list}


def test_default_deletes_every_manifest(workspace):
    assert cleanup_solutions.main([]) == 0
    assert _deleted(workspace) == {AGENT, GRADER}


def test_under_deletes_only_the_grader_dir(workspace):
    assert cleanup_solutions.main(["--under", "map-live"]) == 0
    assert _deleted(workspace) == {GRADER}


def test_under_a_missing_dir_deletes_nothing(workspace):
    assert cleanup_solutions.main(["--under", "absent-live"]) == 0
    assert _deleted(workspace) == set()


def test_under_a_symlinked_dir_deletes_nothing(workspace, tmp_path):
    foreign = tmp_path / "elsewhere"
    foreign.mkdir()
    (foreign / "Foreign.uipx").write_text(json.dumps({"SolutionId": AGENT}))
    (tmp_path / "linked-live").symlink_to(foreign, target_is_directory=True)
    assert cleanup_solutions.main(["--under", "linked-live"]) == 0
    assert _deleted(workspace) == set()


def test_under_does_not_follow_links_inside(workspace, tmp_path):
    foreign = tmp_path / "elsewhere"
    foreign.mkdir()
    (foreign / "Foreign.uipx").write_text(json.dumps({"SolutionId": AGENT}))
    (tmp_path / "map-live" / "dir-link").symlink_to(foreign, target_is_directory=True)
    (tmp_path / "map-live" / "file-link.uipx").symlink_to(tmp_path / "Agent.uipx")
    assert cleanup_solutions.main(["--under", "map-live"]) == 0
    assert _deleted(workspace) == {GRADER}
