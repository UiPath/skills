"""smoke-skills.yml's apply_cap limits whole-skill globs, not only explicit task files."""

from __future__ import annotations

import pathlib
import shutil
import subprocess
import textwrap

WORKFLOW = pathlib.Path(__file__).resolve().parents[2] / ".github/workflows/smoke-skills.yml"
GLOB = "tasks/skill-a/**/*.yaml"


def _apply_cap(root: pathlib.Path, tokens: str, cap: int = 3) -> list[str]:
    text = WORKFLOW.read_text(encoding="utf-8")
    body = text[text.index("          apply_cap() {") :]
    function = textwrap.dedent(body[: body.index("\n          }\n") + len("\n          }\n")])
    script = f'MAX_SMOKE_TASKS={cap}\nSEED=1\n{function}\napply_cap "$1"\n'
    result = subprocess.run(
        [shutil.which("bash") or "bash", "-c", script, "bash", tokens],
        cwd=root, capture_output=True, text=True, timeout=60, check=True,
    )
    return result.stdout.split()


def _tasks(root: pathlib.Path, count: int, tag: str = "smoke") -> None:
    for n in range(count):
        path = root / f"tests/tasks/skill-a/{tag}-{n}/task.yaml"
        path.parent.mkdir(parents=True)
        path.write_text(f"tags: [{tag}]\n", encoding="utf-8")


def test_a_whole_skill_glob_over_the_cap_is_sampled(tmp_path):
    _tasks(tmp_path, 5)
    picked = _apply_cap(tmp_path, GLOB)
    assert len(set(picked)) == 3
    assert all((tmp_path / "tests" / path).is_file() for path in picked)
    assert picked == _apply_cap(tmp_path, GLOB)  # a re-run selects the same tasks


def test_globs_and_files_are_counted_together(tmp_path):
    _tasks(tmp_path, 3)
    other = tmp_path / "tests/tasks/skill-b/task.yaml"
    other.parent.mkdir(parents=True)
    other.write_text("tags: [smoke]\n", encoding="utf-8")
    assert len(_apply_cap(tmp_path, f"{GLOB} tasks/skill-b/task.yaml")) == 3


def test_a_glob_within_the_cap_is_unchanged(tmp_path):
    _tasks(tmp_path, 3)
    _tasks(tmp_path, 4, tag="e2e")  # only smoke tasks count
    assert _apply_cap(tmp_path, GLOB) == [GLOB]
