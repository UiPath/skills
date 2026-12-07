"""check_case_source.py picks the .case.ts behind the graded plan and runs `case check` on it.

A stub `uip` on PATH records its argv, so no SDK or tenant is needed.

    cd tests && uv run -q --with pytest python -m pytest -q tasks/uipath-maestro-case/single_node/timer_from_input
"""

from __future__ import annotations

import importlib.util
import os
import stat
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("check_case_source_under_test", HERE / "check_case_source.py")
source_check = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(source_check)


def _workspace(tmp_path: Path, *sources: str) -> Path:
    """A solution folder `Sol/` holding project `TimerHoldCase/` with its plan, plus the given sources."""
    plan = tmp_path / "Sol" / "TimerHoldCase" / "caseplan.case"
    plan.parent.mkdir(parents=True)
    plan.write_text("{}")
    for rel in sources:
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("export default 1;\n")
    return plan


@pytest.mark.parametrize(
    "sources,picked",
    [
        (["Sol/TimerHoldCase.case.ts"], "Sol/TimerHoldCase.case.ts"),
        (["Sol/TimerHoldCase/TimerHoldCase.case.ts"], "Sol/TimerHoldCase/TimerHoldCase.case.ts"),
        (["Sol/Other.case.ts"], "Sol/Other.case.ts"),
        (["Sol/TimerHoldCase.case.ts", "Sol/Scratch.case.ts"], "Sol/TimerHoldCase.case.ts"),
        (["Sol/TimerHoldCase.case.ts", "Sol/TimerHoldCase/.flow-sdk/TimerHoldCase.case.ts"], "Sol/TimerHoldCase.case.ts"),
        (["Sol/TimerHoldCase.case.ts", "Sol/node_modules/x/Lib.case.ts", "Stray.case.ts"], "Sol/TimerHoldCase.case.ts"),
    ],
    ids=["solution-folder", "project-folder", "only-candidate", "named-wins", "flow-sdk-ignored", "outside-ignored"],
)
def test_the_source_behind_the_plan_is_picked(tmp_path: Path, sources: list[str], picked: str) -> None:
    plan = _workspace(tmp_path, *sources)
    assert source_check.pick_source(plan) == (tmp_path / picked).resolve()


@pytest.mark.parametrize(
    "sources,found",
    [([], 0), (["Sol/A.case.ts", "Sol/B.case.ts"], 2), (["Sol/TimerHoldCase/.flow-sdk/TimerHoldCase.case.ts"], 0)],
    ids=["none", "two-unnamed", "only-a-flow-sdk-copy"],
)
def test_no_single_source_fails_and_names_the_count(tmp_path: Path, capsys, sources: list[str], found: int) -> None:
    plan = _workspace(tmp_path, *sources)
    with pytest.raises(SystemExit):
        source_check.pick_source(plan)
    assert f"found {found}" in capsys.readouterr().err


def test_run_check_calls_uip_case_check_on_the_source(tmp_path: Path, monkeypatch) -> None:
    plan = _workspace(tmp_path, "Sol/TimerHoldCase.case.ts")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "argv.txt"
    stub = bin_dir / "uip"
    stub.write_text(f'#!/bin/sh\necho "$PWD|$*" > "{log}"\nexit 0\n')
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    assert source_check.run_check(plan) == 0
    cwd, argv = log.read_text().strip().split("|")
    assert Path(cwd).resolve() == (tmp_path / "Sol").resolve()
    assert argv == "maestro case check TimerHoldCase.case.ts --source"
