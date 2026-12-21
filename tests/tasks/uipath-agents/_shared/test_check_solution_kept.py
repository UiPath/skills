"""Tests for check_solution_kept.py, run against copies of the shipped fixtures."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_solution_kept  # noqa: E402

LOWCODE = HERE.parent / "lowcode"
# The brownfield tasks that stage a fixture solution at the sandbox root and
# grade it with --fixture. solution_deploy_activate renames its copy in
# pre_run and is graded with --seed (tests below).
TASKS = [
    "solution_agent_tool", "solution_apiworkflow_tool", "solution_escalation",
    "solution_flow_tool", "solution_maestro_tool", "solution_rpa_tool",
    "edit_roundtrip", "eval_run", "local_escalation",
    "guardrails/escalation_app_validation",
]
FIXTURES = [next((LOWCODE / t / "_fixtures").glob("*/*.uipx")) for t in TASKS]
DEPLOY_FIXTURE = LOWCODE / "solution_deploy_activate" / "_setup" / "_fixtures" / "EchoSol" / "EchoSol.uipx"
TASK_IDS = [t.replace("/", "-") for t in TASKS]


def stage(tmp_path: Path, fixture: Path) -> Path:
    """Copy the fixture solution as the task stages it: <Sol>/ at the sandbox root."""
    shutil.copytree(fixture.parent, tmp_path / fixture.parent.name)
    return tmp_path / fixture.parent.name / fixture.name


def edit(uipx: Path, change) -> None:
    data = json.loads(uipx.read_text(encoding="utf-8-sig"))
    change(data)
    uipx.write_text(json.dumps(data), encoding="utf-8")


# ValidationSol ships an empty solution (the agent adds the first project), so
# for it the check is one solution with the fixture's id.
EMPTY = {"ValidationSol"}


def test_every_fixture_has_an_id_and_the_expected_projects():
    for fixture in FIXTURES + [DEPLOY_FIXTURE]:
        data = json.loads(fixture.read_text(encoding="utf-8-sig"))
        assert data.get("SolutionId"), fixture
        assert bool(data.get("Projects")) == (fixture.parent.name not in EMPTY), fixture


@pytest.mark.parametrize("fixture", FIXTURES, ids=TASK_IDS)
def test_unchanged_fixture_passes(tmp_path, monkeypatch, fixture):
    stage(tmp_path, fixture)
    monkeypatch.chdir(tmp_path)
    assert check_solution_kept.check(str(fixture)) == []


@pytest.mark.parametrize("fixture", FIXTURES, ids=TASK_IDS)
def test_added_project_passes(tmp_path, monkeypatch, fixture):
    uipx = stage(tmp_path, fixture)
    edit(uipx, lambda d: d["Projects"].append({"Type": "Agent", "ProjectRelativePath": "New/project.uiproj", "Id": "n"}))
    monkeypatch.chdir(tmp_path)
    assert check_solution_kept.check(str(fixture)) == []


@pytest.mark.parametrize("fixture", FIXTURES, ids=TASK_IDS)
def test_reinitialized_solution_fails(tmp_path, monkeypatch, fixture):
    """What `uip solution init` over the folder leaves on CLI 1.207.0: a new id and no projects."""
    uipx = stage(tmp_path, fixture)
    edit(uipx, lambda d: d.update(SolutionId="5ad8583e-0fc7-4b7d-94ca-979f96de7bc1", Projects=[]))
    monkeypatch.chdir(tmp_path)
    fails = check_solution_kept.check(str(fixture))
    assert any("re-created" in f for f in fails)
    if fixture.parent.name not in EMPTY:
        assert any("lost the fixture's project" in f for f in fails)


@pytest.mark.parametrize("fixture", FIXTURES, ids=TASK_IDS)
def test_reinit_then_readd_still_fails(tmp_path, monkeypatch, fixture):
    """Re-init plus re-registering the projects brings the rows back, not the id."""
    uipx = stage(tmp_path, fixture)
    edit(uipx, lambda d: d.update(SolutionId="5ad8583e-0fc7-4b7d-94ca-979f96de7bc1"))
    monkeypatch.chdir(tmp_path)
    (fail,) = check_solution_kept.check(str(fixture))
    assert "re-created" in fail


def test_lost_project_row_fails(tmp_path, monkeypatch):
    fixture = FIXTURES[0]
    uipx = stage(tmp_path, fixture)
    edit(uipx, lambda d: d.update(Projects=[]))
    monkeypatch.chdir(tmp_path)
    (fail,) = check_solution_kept.check(str(fixture))
    assert "lost the fixture's project" in fail


def test_second_solution_fails(tmp_path, monkeypatch):
    fixture = FIXTURES[0]
    stage(tmp_path, fixture)
    (tmp_path / "Other").mkdir()
    (tmp_path / "Other" / "Other.uipx").write_text('{"SolutionId": "x", "Projects": []}', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    (fail,) = check_solution_kept.check(str(fixture))
    assert "want exactly one solution" in fail


def test_missing_solution_fails(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert check_solution_kept.main(["--fixture", str(FIXTURES[0])]) == 1


def test_node_modules_solutions_are_ignored(tmp_path, monkeypatch):
    fixture = FIXTURES[0]
    stage(tmp_path, fixture)
    vendored = tmp_path / "node_modules" / "pkg"
    vendored.mkdir(parents=True)
    (vendored / "Vendored.uipx").write_text("{}", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert check_solution_kept.main(["--fixture", str(fixture)]) == 0


def seed_deploy(tmp_path: Path) -> Path:
    """Stage the task's _setup/ as the sandbox mounts it, run its seed from there.

    The mounted copy keeps _setup/_fixtures/EchoSol/EchoSol.uipx in the
    sandbox, which the check must not count as a second solution.
    """
    import importlib.util

    shutil.copytree(DEPLOY_FIXTURE.parents[2], tmp_path / "_setup")
    spec = importlib.util.spec_from_file_location("seed_deploy_staged", tmp_path / "_setup" / "seed_deploy.py")
    seed_deploy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seed_deploy)
    seed_deploy.ensure_parent_folder = lambda *_a, **_k: None  # no tenant call in a unit test
    rc = seed_deploy.main()
    assert rc == 0
    assert (tmp_path / "_setup" / "_fixtures" / "EchoSol" / "EchoSol.uipx").is_file()
    name = json.loads((tmp_path / "deploy_seed.json").read_text())["solution_name"]
    return tmp_path / name / f"{name}.uipx"


def test_seeded_deploy_solution_passes(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    seed_deploy(tmp_path)
    assert check_solution_kept.main(["--fixture", str(DEPLOY_FIXTURE), "--seed", "deploy_seed.json"]) == 0


def test_seeded_deploy_solution_reinitialized_fails(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    uipx = seed_deploy(tmp_path)
    edit(uipx, lambda d: d.update(SolutionId="5ad8583e-0fc7-4b7d-94ca-979f96de7bc1", Projects=[]))
    fails = check_solution_kept.check(str(DEPLOY_FIXTURE), "deploy_seed.json")
    assert any("re-created" in f for f in fails) and any("lost the fixture's project" in f for f in fails)


def test_seed_without_solution_id_fails(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "deploy_seed.json").write_text('{"solution_name": "EchoSolabc"}', encoding="utf-8")
    (fail,) = check_solution_kept.check(str(DEPLOY_FIXTURE), "deploy_seed.json")
    assert "solution_id" in fail


def run_eval_run_pre_run(tmp_path: Path) -> Path:
    """Run eval_run's own pre_run (it re-mints SolutionId and records it)."""
    import subprocess

    import yaml

    task = yaml.safe_load((LOWCODE / "eval_run" / "eval_run.yaml").read_text())
    fixture = LOWCODE / "eval_run" / "_fixtures" / "EvalSol" / "EvalSol.uipx"
    stage(tmp_path, fixture)
    for step in task["pre_run"]:
        subprocess.run(step["command"], shell=True, cwd=tmp_path, check=True)
    return tmp_path / "EvalSol" / "EvalSol.uipx"


def test_eval_run_pre_run_seed_passes_and_catches_reinit(tmp_path, monkeypatch):
    fixture = LOWCODE / "eval_run" / "_fixtures" / "EvalSol" / "EvalSol.uipx"
    uipx = run_eval_run_pre_run(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert check_solution_kept.check(str(fixture), "solution_seed.json") == []
    edit(uipx, lambda d: d.update(SolutionId="5ad8583e-0fc7-4b7d-94ca-979f96de7bc1", Projects=[]))
    fails = check_solution_kept.check(str(fixture), "solution_seed.json")
    assert any("re-created" in f for f in fails) and any("lost the fixture's project" in f for f in fails)


@pytest.mark.parametrize("where", [".hid", ".x/Nested", "Work/_setup", "Work/.cache"])
def test_second_solution_in_a_hidden_or_nested_setup_folder_fails(tmp_path, monkeypatch, where):
    """glob('**') skipped dot-folders and any `_setup` part; os.walk must see them."""
    fixture = FIXTURES[0]
    stage(tmp_path, fixture)
    copy = tmp_path / where / fixture.parent.name
    shutil.copytree(fixture.parent, copy)
    monkeypatch.chdir(tmp_path)
    (fail,) = check_solution_kept.check(str(fixture))
    assert "want exactly one solution" in fail and where.split("/")[0] in fail


def test_top_level_setup_and_tool_folders_are_skipped(tmp_path, monkeypatch):
    fixture = FIXTURES[0]
    stage(tmp_path, fixture)
    for d in ("_setup/_fixtures/Sol", "a/node_modules/pkg", ".venv/lib", ".git/x"):
        (tmp_path / d).mkdir(parents=True)
        (tmp_path / d / "S.uipx").write_text("{}", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert check_solution_kept.check(str(fixture)) == []
