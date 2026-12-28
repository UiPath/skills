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

FIXTURES = sorted((HERE.parent).glob("inline_solution_*/_fixtures/*/*.uipx"))


def stage(tmp_path: Path, fixture: Path) -> Path:
    """Copy the fixture solution as the task stages it: <Sol>/ at the sandbox root."""
    shutil.copytree(fixture.parent, tmp_path / fixture.parent.name)
    return tmp_path / fixture.parent.name / fixture.name


def edit(uipx: Path, change) -> None:
    data = json.loads(uipx.read_text(encoding="utf-8-sig"))
    change(data)
    uipx.write_text(json.dumps(data), encoding="utf-8")


def test_every_inline_solution_task_has_a_fixture():
    assert len(FIXTURES) == 5


@pytest.mark.parametrize("fixture", FIXTURES, ids=lambda p: p.parent.name)
def test_added_project_passes(tmp_path, monkeypatch, fixture):
    uipx = stage(tmp_path, fixture)
    edit(uipx, lambda d: d["Projects"].append({"Type": "Flow", "ProjectRelativePath": "New/project.uiproj", "Id": "n"}))
    monkeypatch.chdir(tmp_path)
    assert check_solution_kept.check(str(fixture)) == []


@pytest.mark.parametrize("fixture", FIXTURES, ids=lambda p: p.parent.name)
def test_reinitialized_solution_fails(tmp_path, monkeypatch, fixture):
    """What `uip solution init` over the folder leaves on CLI 1.207.0: a new id and no projects."""
    uipx = stage(tmp_path, fixture)
    edit(uipx, lambda d: d.update(SolutionId="5ad8583e-0fc7-4b7d-94ca-979f96de7bc1", Projects=[]))
    monkeypatch.chdir(tmp_path)
    fails = check_solution_kept.check(str(fixture))
    assert any("re-created" in f for f in fails) and any("lost the fixture's project" in f for f in fails)


def test_lost_sibling_fails(tmp_path, monkeypatch):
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
