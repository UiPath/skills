"""check_studio_web_saved.py passes the one-cell edit and fails an edit that touched designer content."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

CHECKER = Path(__file__).with_name("check_studio_web_saved.py")
FIXTURE = Path(__file__).with_name("fixtures") / "PremiumSolution"
DMN = "PremiumRules/Business rule.dmn"
YOUNG = ("<text>&lt; 25</text>", "<text>&lt; 26</text>")


def run(tmp_path: Path, edits: list[tuple[str, str]], remove: str | None = None,
        edit_file: tuple[str, str, str] | None = None) -> subprocess.CompletedProcess[str]:
    solution = tmp_path / "PremiumSolution"
    shutil.copytree(FIXTURE, solution)
    target = solution / DMN
    text = target.read_text(encoding="utf-8")
    for old, new in edits:
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    target.write_text(text, encoding="utf-8")
    if edit_file:
        other = solution / edit_file[0]
        content = other.read_text(encoding="utf-8")
        assert content.count(edit_file[1]) >= 1, edit_file
        other.write_text(content.replace(edit_file[1], edit_file[2], 1), encoding="utf-8")
    if remove:
        shutil.rmtree(solution / "PremiumRules" / remove)
    return subprocess.run([sys.executable, str(CHECKER)], cwd=tmp_path, capture_output=True, text=True, check=False)


@pytest.mark.parametrize("cell", ["&lt; 26", "&lt;= 25", "[0..26)"])
def test_young_driver_edit_passes(tmp_path: Path, cell: str) -> None:
    result = run(tmp_path, [(YOUNG[0], f"<text>{cell}</text>")])
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("edits, remove, message", [
    ([], None, "misses a driver aged 25"),
    ([YOUNG, ("<text>&gt;= 75</text>", "<text>&gt;= 76</text>")], None, "beyond the young-driver age cell"),
    ([YOUNG, ('label="Base Premium"', 'label="Base premium"')], None, "changed; the request did not name it"),
    ([YOUNG, ('exporter="UiPath Maestro"', 'exporter="uip"')], None, "definitions element's attributes"),
    ([YOUNG], "evals", "is gone"),
])
def test_edit_that_went_too_far_fails(tmp_path: Path, edits: list[tuple[str, str]], remove: str | None, message: str) -> None:
    result = run(tmp_path, edits, remove)
    assert result.returncode != 0 and message in result.stdout, result.stdout


def test_dropped_layout_fails(tmp_path: Path) -> None:
    text = (FIXTURE / DMN).read_text(encoding="utf-8")
    start, end = text.index("<dmndi:DMNDI"), text.index("</dmndi:DMNDI>") + len("</dmndi:DMNDI>")
    result = run(tmp_path, [YOUNG, (text[start:end], "")])
    assert result.returncode != 0 and "the diagram (DMNDI) changed" in result.stdout, result.stdout


def test_resized_shape_fails(tmp_path: Path) -> None:
    # Refs and positions still match; only a size moved. The old shape check let this through.
    result = run(tmp_path, [YOUNG, ('x="400" y="0" width="288" height="96"', 'x="400" y="0" width="300" height="96"')])
    assert result.returncode != 0 and "the diagram (DMNDI) changed" in result.stdout, result.stdout


@pytest.mark.parametrize("relative, old, new, message", [
    ("PremiumSolution.uipx", '"SolutionName": "PremiumSolution"', '"SolutionName": "Other"', "PremiumSolution.uipx changed"),
    ("SolutionStorage.json", '"ProjectId"', '"projectId"', "SolutionStorage.json changed"),
    ("PremiumRules/project.uiproj", "{", '{"Extra": 1, ', "project.uiproj changed"),
])
def test_rewritten_solution_file_fails(tmp_path: Path, relative: str, old: str, new: str, message: str) -> None:
    result = run(tmp_path, [YOUNG], edit_file=(relative, old, new))
    assert result.returncode != 0 and message in result.stdout, result.stdout


def test_rotated_solution_id_passes(tmp_path: Path) -> None:
    # `pre_run` rotates the SolutionId, and a `rules debug` may write the id Studio Web gave it.
    result = run(tmp_path, [YOUNG], edit_file=("PremiumSolution.uipx", "76219844-1d46-4d49-ac5d-ed0985b59f33",
                                               "00000000-0000-4000-8000-000000000001"))
    assert result.returncode == 0, result.stdout
