"""What a task mounts into the agent's folder never brings the checks along.

In CI, `tests/scripts/stage_shared.sh` copies the whole `_shared/` folder beside every
script that imports from it. A mounted folder with one such script gave the agent every
check of the suite, and agents ran them before they were graded.
"""

from __future__ import annotations

import ast
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

SUITE = Path(__file__).resolve().parents[1]
# The two patterns stage_shared.sh looks for.
STAGED = re.compile(r"from _shared|import _shared|sys\.path\.insert\(.*_shared")


def mounted() -> dict[Path, list[str]]:
    folders: dict[Path, list[str]] = {}
    for path in sorted(SUITE.rglob("*.yaml")):
        task = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(task, dict) or "task_id" not in task:
            continue
        for source in (task.get("sandbox") or {}).get("template_sources") or []:
            if source.get("type") == "template_dir":
                folders.setdefault((path.parent / source["path"]).resolve(), []).append(task["task_id"])
    return folders


FOLDERS = mounted()


def test_the_suite_mounts_its_setup_folder() -> None:
    assert SUITE / "_setup" in FOLDERS


@pytest.mark.parametrize("folder", FOLDERS, ids=lambda folder: os.path.relpath(folder, SUITE))
def test_no_mounted_script_pulls_the_checks_in(folder: Path) -> None:
    pulls = [os.path.relpath(p, SUITE) for p in folder.rglob("*.py") if STAGED.search(p.read_text(encoding="utf-8"))]
    assert not pulls, f"{pulls} would put every check into the folder of {len(FOLDERS[folder])} task(s)"
    assert not [p.name for p in folder.rglob("check_*.py")]


def functions(path: Path, names: set[str] | None = None) -> dict[str, str]:
    body = ast.parse(path.read_text(encoding="utf-8")).body
    return {n.name: ast.dump(n) for n in body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and (names is None or n.name in names)}


def test_the_copied_helpers_match_the_original() -> None:
    copied = functions(SUITE / "_setup" / "uip_calls.py")
    assert copied == functions(SUITE / "_shared" / "bpmn_live.py", set(copied))


@pytest.mark.parametrize("script", ["escalation_is.py", "teardown_escalation.py"])
def test_the_scripts_run_with_only_the_mounted_folder(script: str, tmp_path: Path) -> None:
    for source in (SUITE / "_setup").glob("*.py"):
        (tmp_path / "_setup").mkdir(exist_ok=True)
        (tmp_path / "_setup" / source.name).write_bytes(source.read_bytes())
    env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
    run = subprocess.run([sys.executable, f"_setup/{script}"], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr
