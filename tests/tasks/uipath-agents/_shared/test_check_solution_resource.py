"""Tests for check_solution_resource.py.

The layouts mirror the 2026-12-08 CLI/SDK A/B artifacts, where both arms
left the same file, for example
`FibonacciFlowSol/resources/solution_folder/process/process/FibonacciRPA.json`.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

import check_solution_resource as csr  # noqa: E402


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def _resource(sol: Path, rel: str, kind: str, name: str) -> None:
    _write(sol / "resources" / "solution_folder" / rel, {"docVersion": "1.0.0", "resource": {"kind": kind, "name": name}})


@pytest.fixture
def solution(tmp_path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    sol = tmp_path / "FibonacciSol"
    _write(sol / "FibonacciSol.uipx", {"Projects": [{"Type": "Agent", "ProjectRelativePath": "FibonacciAgent/project.uiproj"}]})
    _resource(sol, "process/agent/FibonacciAgent.json", "process", "FibonacciAgent")
    _resource(sol, "package/FibonacciAgent.json", "package", "FibonacciAgent")
    return sol


def _run(*args: str) -> int:
    return csr.main(["--solution", "FibonacciSol", *args])


def test_declared_resource_passes(solution):
    _resource(solution, "process/process/FibonacciRPA.json", "process", "FibonacciRPA")
    assert _run("--kind", "process", "--name", "FibonacciRPA") == 0


def test_kind_is_case_insensitive(solution):
    # The CLI wrote `Process` for one API workflow in the A/B artifacts.
    _resource(solution, "process/Api/WeatherAPI.json", "Process", "WeatherAPI")
    assert _run("--kind", "process", "--name", "WeatherAPI") == 0


def test_kind_without_name(solution):
    _resource(solution, "connection/uipath-uipath-airdk/Web.json", "connection", "Web")
    assert _run("--kind", "connection") == 0


@pytest.mark.parametrize(
    ("rel", "kind", "name"),
    [
        (None, None, None),  # nothing declared
        ("index/FibonacciRPA.json", "index", "FibonacciRPA"),  # wrong kind
        ("process/process/Fibonacci.json", "process", "Fibonacci"),  # wrong name
        ("package/FibonacciRPA.json", "process", "FibonacciRPA"),  # only a package file
    ],
)
def test_missing_or_wrong_resource_fails(solution, rel, kind, name):
    if rel:
        _resource(solution, rel, kind, name)
    assert _run("--kind", "process", "--name", "FibonacciRPA") == 1


def test_member_entry_is_not_the_external_resource(solution):
    # The agent's own entry is kind process too; it must not stand in for the tool.
    assert _run("--kind", "process", "--name", "FibonacciRPA") == 1


def test_a_local_member_of_that_name_is_not_the_external_resource(solution):
    # Built as a member instead of imported: the entry exists but is the member's own.
    _write(solution / "FibonacciSol.uipx", {"Projects": [
        {"Type": "Agent", "ProjectRelativePath": "FibonacciAgent/project.uiproj"},
        {"Type": "Process", "ProjectRelativePath": "FibonacciRPA/project.uiproj"},
    ]})
    _resource(solution, "process/process/FibonacciRPA.json", "process", "FibonacciRPA")
    assert _run("--kind", "process", "--name", "FibonacciRPA") == 1


def test_unreadable_file_is_ignored(solution):
    bad = solution / "resources" / "solution_folder" / "process" / "process" / "FibonacciRPA.json"
    bad.parent.mkdir(parents=True, exist_ok=True)
    bad.write_text("{not json", encoding="utf-8")
    assert _run("--kind", "process", "--name", "FibonacciRPA") == 1


def test_missing_solution_fails(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert _run("--kind", "process") == 1


def test_members_only_passes_with_member_entries(solution):
    assert _run("--members-only") == 0


def test_members_only_accepts_the_project_name(solution):
    # A member entry named after project.uiproj's Name, not its folder.
    _write(solution / "FibonacciAgent" / "project.uiproj", {"Name": "Fibonacci Agent", "ProjectType": "Agent"})
    _resource(solution, "process/agent/Fibonacci_Agent.json", "process", "Fibonacci Agent")
    assert _run("--members-only") == 0


def test_members_only_passes_without_resources_folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _write(tmp_path / "FibonacciSol" / "FibonacciSol.uipx", {"Projects": []})
    assert _run("--members-only") == 0


@pytest.mark.parametrize(
    ("rel", "kind", "name"),
    [
        ("process/process/AnalyzeFiles.json", "process", "Analyze Files"),
        ("connection/uipath-uipath-airdk/Web.json", "connection", "Web"),
        ("index/Docs.json", "index", "Docs"),
    ],
)
def test_members_only_fails_on_an_extra_resource(solution, rel, kind, name):
    _resource(solution, rel, kind, name)
    assert _run("--members-only") == 1


def test_kind_and_members_only_are_exclusive(solution):
    with pytest.raises(SystemExit):
        _run("--kind", "process", "--members-only")


def _bom(path: Path) -> None:
    """Rewrite a file with a UTF-8 byte-order mark, as some Windows tools save JSON."""
    path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())


def test_bom_uipx_still_names_the_members(solution):
    _bom(solution / "FibonacciSol.uipx")
    assert _run("--members-only") == 0


def test_bom_resource_file_is_read(solution):
    _resource(solution, "process/process/FibonacciRPA.json", "process", "FibonacciRPA")
    _bom(solution / "resources" / "solution_folder" / "process" / "process" / "FibonacciRPA.json")
    assert _run("--kind", "process", "--name", "FibonacciRPA") == 0


def test_bom_uiproj_name_is_read(solution):
    _write(solution / "FibonacciAgent" / "project.uiproj", {"Name": "Fibonacci Agent", "ProjectType": "Agent"})
    _bom(solution / "FibonacciAgent" / "project.uiproj")
    _resource(solution, "process/agent/Fibonacci_Agent.json", "process", "Fibonacci Agent")
    assert _run("--members-only") == 0
