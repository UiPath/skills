"""check_case_source.py picks the .case.ts behind the graded plan and runs `case check` on it.

A stub `uip` on PATH records its argv, so no SDK or tenant is needed.

    cd tests && uv run -q --with pytest --with pyyaml python -m pytest -q tasks/uipath-maestro-case/single_node/timer_from_input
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
        (["Sol/TimerHoldCase.case.ts", "Sol/TimerHoldCase/TimerHoldCase.case.ts"], "Sol/TimerHoldCase.case.ts"),
        (["Sol/TimerHoldCase.case.ts", "Sol/TimerHoldCaseOld.case.ts"], "Sol/TimerHoldCase.case.ts"),
        (["Sol/TimerHoldCase.case.ts", "Sol/helper.ts"], "Sol/TimerHoldCase.case.ts"),
    ],
    ids=["solution-folder", "project-folder", "only-candidate", "named-wins", "flow-sdk-ignored", "outside-ignored",
         "named-in-both-solution-wins", "exact-name-not-prefix", "plain-ts-ignored"],
)
def test_the_source_behind_the_plan_is_picked(tmp_path: Path, sources: list[str], picked: str) -> None:
    plan = _workspace(tmp_path, *sources)
    assert source_check.pick_source(plan, tmp_path) == (tmp_path / picked).resolve()


@pytest.mark.parametrize(
    "sources,found",
    [([], 0), (["Sol/A.case.ts", "Sol/B.case.ts"], 2), (["Sol/TimerHoldCase/.flow-sdk/TimerHoldCase.case.ts"], 0),
     (["Sol/TimerHoldCaseOld.case.ts", "Sol/Other.case.ts"], 2), (["Sol/helper.ts"], 0)],
    ids=["none", "two-unnamed", "only-a-flow-sdk-copy", "prefix-is-not-the-name", "only-a-plain-ts"],
)
def test_no_single_source_fails_and_names_the_count(tmp_path: Path, capsys, sources: list[str], found: int) -> None:
    plan = _workspace(tmp_path, *sources)
    with pytest.raises(SystemExit) as exc:
        source_check.pick_source(plan, tmp_path)
    assert exc.value.code == 1
    err = capsys.readouterr().err
    assert f"found {found}" in err
    for rel in sources:
        if "/.flow-sdk/" not in rel and rel.endswith(".case.ts"):
            assert rel.rsplit("/", 1)[-1] in err, f"{rel} is not named in the failure"


def test_run_check_calls_uip_case_check_on_the_source(tmp_path: Path, monkeypatch) -> None:
    plan = _workspace(tmp_path, "Sol/TimerHoldCase.case.ts")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "argv.txt"
    stub = bin_dir / "uip"
    stub.write_text(f'#!/bin/sh\necho "$PWD|$*" > "{log}"\nexit 0\n')
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    assert source_check.run_check(plan, tmp_path) == 0
    cwd, argv = log.read_text().strip().split("|")
    assert Path(cwd).resolve() == (tmp_path / "Sol").resolve()
    assert argv == "maestro case check TimerHoldCase.case.ts --source"


def _stub_uip(tmp_path: Path, monkeypatch, code: int) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    stub = bin_dir / "uip"
    stub.write_text(f"#!/bin/sh\nexit {code}\n")
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    return stub


def test_a_failing_case_check_is_reported(tmp_path: Path, monkeypatch) -> None:
    plan = _workspace(tmp_path, "Sol/TimerHoldCase.case.ts")
    _stub_uip(tmp_path, monkeypatch, 3)
    assert source_check.run_check(plan, tmp_path) == 3


def test_a_missing_uip_names_the_next_step(tmp_path: Path, monkeypatch, capsys) -> None:
    plan = _workspace(tmp_path, "Sol/TimerHoldCase.case.ts")
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    with pytest.raises(SystemExit) as exc:
        source_check.run_check(plan, tmp_path)
    assert exc.value.code == 1
    assert "uip is not on PATH: install @uipath/cli" in capsys.readouterr().err


def test_a_plan_at_the_root_never_searches_above_it(tmp_path: Path) -> None:
    root = tmp_path / "sandbox"
    root.mkdir()
    (root / "caseplan.case").write_text("{}")
    (tmp_path / "stray.case.ts").write_text("x")
    (root / "Other.case.ts").write_text("x")
    assert source_check.pick_source(root / "caseplan.case", root) == (root / "Other.case.ts").resolve()


def test_a_relative_plan_path_resolves_from_the_working_directory(tmp_path: Path, monkeypatch) -> None:
    _workspace(tmp_path, "Sol/TimerHoldCase.case.ts")
    monkeypatch.chdir(tmp_path)
    picked = source_check.pick_source(Path("Sol/TimerHoldCase/caseplan.case"))
    assert picked == (tmp_path / "Sol/TimerHoldCase.case.ts").resolve()


def test_a_solution_folder_that_is_the_root_is_searched(tmp_path: Path) -> None:
    root = tmp_path / "sandbox"
    plan = root / "P" / "caseplan.case"
    plan.parent.mkdir(parents=True)
    plan.write_text("{}")
    (root / "Source.case.ts").write_text("x")
    assert source_check.pick_source(plan, root) == (root / "Source.case.ts").resolve()


def test_the_solution_folder_is_searched_under_a_symlinked_root(tmp_path: Path) -> None:
    real = tmp_path / "real"
    plan = real / "Sol" / "TimerHoldCase" / "caseplan.case"
    plan.parent.mkdir(parents=True)
    plan.write_text("{}")
    (real / "Sol" / "Other.case.ts").write_text("x")
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    linked_plan = link / "Sol" / "TimerHoldCase" / "caseplan.case"
    assert source_check.pick_source(linked_plan, link) == (real / "Sol" / "Other.case.ts").resolve()


def test_the_script_runs_as_the_task_runs_it(tmp_path: Path, monkeypatch) -> None:
    import subprocess
    import sys

    plan = tmp_path / "Sol" / "TimerHoldCase" / "caseplan.json"
    plan.parent.mkdir(parents=True)
    plan.write_text('{"nodes": [{}, {}]}')
    (tmp_path / "Sol" / "TimerHoldCase.case.ts").write_text("x")
    _stub_uip(tmp_path, monkeypatch, 7)
    out = subprocess.run(
        [sys.executable, str(HERE / "check_case_source.py")], cwd=tmp_path, capture_output=True, text=True,
        env={**os.environ},
    )
    assert out.returncode == 7, out.stdout + out.stderr
    assert "checking" in out.stdout and "TimerHoldCase.case.ts" in out.stdout


def test_the_script_fails_with_exit_1_and_names_several_sources(tmp_path: Path, monkeypatch) -> None:
    import subprocess
    import sys

    plan = tmp_path / "Sol" / "TimerHoldCase" / "caseplan.json"
    plan.parent.mkdir(parents=True)
    plan.write_text('{"nodes": [{}, {}]}')
    for name in ("A.case.ts", "B.case.ts"):
        (tmp_path / "Sol" / name).write_text("x")
    _stub_uip(tmp_path, monkeypatch, 0)
    out = subprocess.run([sys.executable, str(HERE / "check_case_source.py")], cwd=tmp_path, capture_output=True, text=True)
    assert out.returncode == 1, out.stdout + out.stderr
    assert "found 2" in out.stderr and "A.case.ts" in out.stderr and "B.case.ts" in out.stderr


def test_the_task_runs_this_script() -> None:
    import yaml

    task = yaml.safe_load((HERE / "timer_from_input.yaml").read_text())
    commands = [c["command"] for c in task["success_criteria"] if c.get("type") == "run_command"]
    targets = [c.split("$REFERENCE_DIR/", 1)[1].split()[0] for c in commands if "$REFERENCE_DIR/" in c]
    root = HERE.parents[1]
    assert "single_node/timer_from_input/check_case_source.py" in targets
    advisory = next(c for c in task["success_criteria"] if "check_case_source.py" in c.get("command", ""))
    assert advisory["weight"] == 0 and advisory["pass_threshold"] == 0, "the source check must stay advisory and unscored"
    assert advisory["expected_exit_code"] == 0
    for rel in targets:
        assert (root / rel).is_file(), f"the task runs $REFERENCE_DIR/{rel}, which does not exist"
