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


def run(tmp_path: Path, edits: list[tuple[str, str]], remove: str | None = None) -> subprocess.CompletedProcess[str]:
    solution = tmp_path / "PremiumSolution"
    shutil.copytree(FIXTURE, solution)
    target = solution / DMN
    text = target.read_text(encoding="utf-8")
    for old, new in edits:
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    target.write_text(text, encoding="utf-8")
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
    ([YOUNG], "evals", "is gone or changed"),
])
def test_edit_that_went_too_far_fails(tmp_path: Path, edits: list[tuple[str, str]], remove: str | None, message: str) -> None:
    result = run(tmp_path, edits, remove)
    assert result.returncode != 0 and message in result.stdout, result.stdout


def test_dropped_layout_fails(tmp_path: Path) -> None:
    text = (FIXTURE / DMN).read_text(encoding="utf-8")
    start, end = text.index("<dmndi:DMNDI"), text.index("</dmndi:DMNDI>") + len("</dmndi:DMNDI>")
    result = run(tmp_path, [YOUNG, (text[start:end], "")])
    assert result.returncode != 0 and "moved or dropped shapes" in result.stdout, result.stdout
