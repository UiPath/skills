"""stage-run-dirs.py copies each run dir for the publication scrub and leaves the originals alone."""

from __future__ import annotations

import importlib.util
import json
import pathlib

import pytest

SCRIPTS = pathlib.Path(__file__).resolve().parents[2] / ".github/scripts"


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


stage_mod = _load("stage", "stage-run-dirs.py")
scrub_mod = _load("scrub", "scrub-run-artifacts.py")

TOKEN = "eyJsynthetic.token.value-0123456789abcdefgh"


def _run(root, name="t"):
    root.mkdir(parents=True)
    (root / "run.json").write_text("{}", encoding="utf-8")
    task = root / "default" / name / "00"
    task.mkdir(parents=True)
    body = {"task_id": name, "final_status": "SUCCESS", "llm_review": {"score": 0.9}, "error_message": TOKEN}
    (task / "task.json").write_text(json.dumps(body), encoding="utf-8")
    (task / "artifacts" / "node_modules").mkdir(parents=True)
    (task / "artifacts" / "out.txt").write_text(TOKEN, encoding="utf-8")
    return root


def test_the_root_itself_can_be_the_run_dir(tmp_path):
    _run(tmp_path / "runs")
    staged = stage_mod.stage(tmp_path / "runs", tmp_path / "pub")
    assert staged == [tmp_path / "pub" / "run-0"]
    assert (staged[0] / "default" / "t" / "00" / "task.json").is_file()


def test_every_timestamped_run_dir_is_staged(tmp_path):
    _run(tmp_path / "runs" / "2026-01-01_00-00-00")
    _run(tmp_path / "runs" / "2026-01-01_00-05-00", name="u")
    staged = stage_mod.stage(tmp_path / "runs", tmp_path / "pub")
    assert [p.name for p in staged] == ["run-0", "run-1"]


def test_artifacts_and_installs_are_not_copied(tmp_path):
    _run(tmp_path / "runs")
    (staged,) = stage_mod.stage(tmp_path / "runs", tmp_path / "pub")
    assert not list(staged.rglob("artifacts")) and not list(staged.rglob("node_modules"))


def test_a_run_dir_inside_artifacts_is_not_staged(tmp_path):
    _run(tmp_path / "runs")
    nested = tmp_path / "runs" / "default" / "t" / "00" / "artifacts" / "inner"
    nested.mkdir(parents=True)
    (nested / "run.json").write_text("{}", encoding="utf-8")
    assert len(stage_mod.stage(tmp_path / "runs", tmp_path / "pub")) == 1


def test_no_run_dir_is_an_error(tmp_path):
    (tmp_path / "runs").mkdir()
    with pytest.raises(SystemExit):
        stage_mod.stage(tmp_path / "runs", tmp_path / "pub")


def test_scrubbing_the_copy_leaves_the_originals_for_the_gate_steps(tmp_path, monkeypatch):
    original = _run(tmp_path / "runs")
    runner = tmp_path / "runner"
    runner.mkdir()
    (runner / "issued-tokens").write_text(TOKEN, encoding="utf-8")
    monkeypatch.setenv("RUNNER_TEMP", str(runner))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    (staged,) = stage_mod.stage(original, tmp_path / "pub")
    assert scrub_mod.main(["x", str(staged)]) == 0
    published = (staged / "default" / "t" / "00" / "task.json").read_text(encoding="utf-8")
    assert TOKEN not in published and "llm_review" not in published
    kept = json.loads((original / "default" / "t" / "00" / "task.json").read_text(encoding="utf-8"))
    assert kept["llm_review"] == {"score": 0.9}  # the threshold step still reads it
    assert (original / "default" / "t" / "00" / "artifacts" / "out.txt").is_file()
