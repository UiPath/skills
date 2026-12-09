"""Tests for check_solution_state.py: a correct solution passes however it was built; a wrong one fails.

The trees below copy the layout CLI 1.207.0 leaves after `uip solution init`,
`projects add` / a member's own `init`, and `projects remove` (A/B run artifacts,
2026-12-08): `<Name>/<Name>.uipx`, one folder per project, and
`resources/solution_folder/{package,process/<kind>}/<Project>.json` per registered project.
"""
from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_solution_state  # noqa: E402


def write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data) if not isinstance(data, str) else data, encoding="utf-8")


def project(root: Path, name: str) -> None:
    write(root / name / "project.uiproj", {"Name": name, "ProjectType": "Flow"})


def solution(root: Path, name: str, registered: list[str], unregistered: tuple[str, ...] = (),
             ptype: str = "Flow") -> Path:
    sol = root / name
    rows = []
    for p in registered:
        project(sol, p)
        rows.append({"Type": ptype, "ProjectRelativePath": f"{p}/project.uiproj", "Id": str(uuid.uuid4())})
        write(sol / "resources" / "solution_folder" / "package" / f"{p}.json", {"resource": {"name": p}})
        write(sol / "resources" / "solution_folder" / "process" / "flow" / f"{p}.json", {"resource": {"name": p}})
    for p in unregistered:
        project(sol, p)
    write(sol / f"{name}.uipx", {"DocVersion": "1.0.0", "SolutionId": str(uuid.uuid4()), "Projects": rows})
    return sol


def run(tmp_path: Path, monkeypatch, *argv: str) -> list[str]:
    monkeypatch.chdir(tmp_path)
    return check_solution_state.check(check_solution_state.parse(list(argv)))


# --- passes -------------------------------------------------------------------

def test_new_empty_solution_passes(tmp_path, monkeypatch):
    solution(tmp_path, "MySolution", [])
    assert run(tmp_path, monkeypatch, "--solution", "MySolution") == []


def test_registered_external_project_passes(tmp_path, monkeypatch):
    solution(tmp_path, "OrderFlow", ["OrderProcessor"])
    project(tmp_path / "external", "OrderProcessor")
    assert run(tmp_path, monkeypatch, "--solution", "OrderFlow", "--min-projects", "1",
               "--registered", "--min-project-dirs", "2") == []


def test_one_of_two_removed_passes(tmp_path, monkeypatch):
    solution(tmp_path, "TidyDemo", ["KeepFlow"], unregistered=("DropFlow",))
    assert run(tmp_path, monkeypatch, "--solution", "TidyDemo", "--exact-projects", "1",
               "--registered", "--min-member-dirs", "2") == []


def test_solution_found_below_cwd(tmp_path, monkeypatch):
    solution(tmp_path / "work", "MySolution", [])
    assert run(tmp_path, monkeypatch, "--solution", "MySolution") == []


def test_node_modules_projects_are_not_counted(tmp_path, monkeypatch):
    solution(tmp_path, "TidyDemo", ["KeepFlow"])
    project(tmp_path / "TidyDemo" / "node_modules" / "x", "Vendored")
    fails = run(tmp_path, monkeypatch, "--solution", "TidyDemo", "--min-project-dirs", "2")
    assert any("project folder(s)" in f for f in fails)


# --- fails --------------------------------------------------------------------

def test_missing_solution_fails(tmp_path, monkeypatch):
    solution(tmp_path, "Other", [])
    assert run(tmp_path, monkeypatch, "--solution", "MySolution") == ["no MySolution.uipx in the workspace"]


def test_unparseable_uipx_fails(tmp_path, monkeypatch):
    write(tmp_path / "MySolution" / "MySolution.uipx", "{not json")
    (fail,) = run(tmp_path, monkeypatch, "--solution", "MySolution")
    assert "does not parse" in fail


def test_uipx_without_solution_id_fails(tmp_path, monkeypatch):
    write(tmp_path / "MySolution" / "MySolution.uipx", {"Projects": []})
    (fail,) = run(tmp_path, monkeypatch, "--solution", "MySolution")
    assert "no SolutionId" in fail


def test_too_few_projects_fails(tmp_path, monkeypatch):
    solution(tmp_path, "OrderFlow", [])
    fails = run(tmp_path, monkeypatch, "--solution", "OrderFlow", "--min-projects", "1")
    assert fails == ["0 registered project(s), want at least 1"]


def test_hand_added_row_fails_registered(tmp_path, monkeypatch):
    """A `.uipx` row typed by hand: the project exists but nothing registered its package file."""
    sol = solution(tmp_path, "OrderFlow", [])
    project(sol, "OrderProcessor")
    uipx = json.loads((sol / "OrderFlow.uipx").read_text())
    uipx["Projects"].append({"Type": "Flow", "ProjectRelativePath": "OrderProcessor/project.uiproj", "Id": "x"})
    write(sol / "OrderFlow.uipx", uipx)
    fails = run(tmp_path, monkeypatch, "--solution", "OrderFlow", "--min-projects", "1", "--registered")
    assert fails == ["OrderProcessor: resources/solution_folder/package/OrderProcessor.json missing"]


def test_registered_row_with_missing_manifest_fails(tmp_path, monkeypatch):
    sol = solution(tmp_path, "OrderFlow", ["OrderProcessor"])
    (sol / "OrderProcessor" / "project.uiproj").unlink()
    fails = run(tmp_path, monkeypatch, "--solution", "OrderFlow", "--min-projects", "1")
    assert any("is registered but missing" in f for f in fails)


def test_nothing_removed_fails(tmp_path, monkeypatch):
    solution(tmp_path, "TidyDemo", ["KeepFlow", "DropFlow"])
    fails = run(tmp_path, monkeypatch, "--solution", "TidyDemo", "--exact-projects", "1", "--registered")
    assert fails == ["2 registered project(s), want exactly 1"]


def test_hand_deleted_row_leaves_orphans_and_fails(tmp_path, monkeypatch):
    """Deleting the `.uipx` row by hand leaves the removed project's package and process files."""
    sol = solution(tmp_path, "TidyDemo", ["KeepFlow", "DropFlow"])
    uipx = json.loads((sol / "TidyDemo.uipx").read_text())
    uipx["Projects"] = [r for r in uipx["Projects"] if not r["ProjectRelativePath"].startswith("DropFlow/")]
    write(sol / "TidyDemo.uipx", uipx)
    fails = run(tmp_path, monkeypatch, "--solution", "TidyDemo", "--exact-projects", "1", "--registered")
    assert len(fails) == 2 and all("is left for DropFlow, which is not registered" in f for f in fails)


def test_only_one_project_ever_made_fails(tmp_path, monkeypatch):
    solution(tmp_path, "TidyDemo", ["KeepFlow"])
    fails = run(tmp_path, monkeypatch, "--solution", "TidyDemo", "--exact-projects", "1",
                "--registered", "--min-member-dirs", "2")
    assert len(fails) == 1 and "want at least 2" in fails[0]


def test_second_project_only_outside_the_solution_fails_member_dirs(tmp_path, monkeypatch):
    """One project registered (copied in) and its source outside: two folders on disk, one in the solution."""
    solution(tmp_path, "TidyDemo", ["KeepFlow"])
    project(tmp_path / "external", "KeepFlow")
    assert run(tmp_path, monkeypatch, "--solution", "TidyDemo", "--min-project-dirs", "2") == []
    fails = run(tmp_path, monkeypatch, "--solution", "TidyDemo", "--min-member-dirs", "2")
    assert len(fails) == 1 and "in TidyDemo" in fails[0]


@pytest.mark.parametrize("ptype", ["BusinessRules", "Entity", "AppV2"])
def test_member_types_without_a_name_keyed_package_file_pass(tmp_path, monkeypatch, ptype):
    """A business rule or entity has no package file; an AppV2 package file is named after its app title."""
    sol = solution(tmp_path, "ClaimsDesk", ["ClaimRules"], ptype=ptype)
    (sol / "resources" / "solution_folder" / "package" / "ClaimRules.json").unlink()
    if ptype == "AppV2":
        write(sol / "resources" / "solution_folder" / "package" / "Claims Portal.json", {"resource": {}})
    assert run(tmp_path, monkeypatch, "--solution", "ClaimsDesk", "--min-projects", "1", "--registered") == []


def test_projects_that_are_not_rows_fail(tmp_path, monkeypatch):
    write(tmp_path / "MySolution" / "MySolution.uipx", {"SolutionId": "x", "Projects": ["a"]})
    (fail,) = run(tmp_path, monkeypatch, "--solution", "MySolution")
    assert "not a list of rows" in fail


@pytest.mark.parametrize("argv,code", [(["--solution", "MySolution"], 0), (["--solution", "Nope"], 1)])
def test_main_exit_code(tmp_path, monkeypatch, argv, code):
    solution(tmp_path, "MySolution", [])
    monkeypatch.chdir(tmp_path)
    assert check_solution_state.main(argv) == code
