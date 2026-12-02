"""Every grader a task scores on must fail when there is nothing to grade.

A `run_command` criterion is graded on the exit code alone, so a grader that
exits 0 without checking anything awards its whole weight to an agent that
built nothing. That is how `check_graph_formula_and_model_debug.py` shipped
with no `if __name__ == "__main__":` block and a weight-5.0 criterion that
passed unconditionally — the file defined `main()` and never called it.

Running each grader in an empty directory catches the class, not the instance:
no project, no `.dmn`, nothing to find, so the only correct answer is non-zero.
"""

import re
import subprocess
import sys
from pathlib import Path

import pytest

TASKS = Path(__file__).resolve().parent.parent
COMMAND = re.compile(r"command:\s*[\"']?(?P<cmd>[^\"'\n]*check_[a-z_]+\.py[^\"'\n]*)")
ROW = re.compile(r"\$\{row\.([A-Za-z_]+)\}")


def per_row(task: Path, line: str) -> list[str]:
    """`line` once per dataset row, its `${row.<key>}` placeholders filled from that row.

    Run verbatim, a placeholder is an unknown mode, and the grader fails on that before it
    reaches the empty-sandbox path this test exists for.
    """
    if not ROW.search(line):
        return [line]
    # No YAML parser: the checker unit-test job installs only pytest. Each row starts `- id:`
    # under `dataset:`, and its scalar fields are `key: value` lines until the next row.
    text = task.read_text(encoding="utf-8")
    dataset = text[text.find("\ndataset:"):] if "\ndataset:" in text else ""
    dataset = re.split(r"\n(?=\S)", dataset[1:], maxsplit=1)[0]
    rows = [dict(re.findall(r"^\s*(?:- )?(\w+):[ \t]*(\S[^\n]*)$", block, re.M))
            for block in re.split(r"\n\s*- (?=id:)", dataset)[1:]]
    assert rows, f"{task}: a command uses a row placeholder, but the task has no dataset rows"
    return [ROW.sub(lambda m, row=row: row[m.group(1)].strip("\"'"), line) for row in rows]


def graders() -> list[tuple[str, Path, list[str]]]:
    """Every `check_*.py` a task's criteria run, with the arguments the task passes it."""
    found = []
    for task in sorted(TASKS.rglob("*.yaml")):
        for line in (filled for raw in COMMAND.findall(task.read_text(encoding="utf-8")) for filled in per_row(task, raw)):
            words = line.replace("$REFERENCE_DIR/", "").split()
            script = next(word for word in words if word.endswith(".py"))
            arguments = words[words.index(script) + 1:]
            found.append((f"{task.parent.name}: {script.split('/')[-1]} {' '.join(arguments)}".strip(),
                          TASKS / script, arguments))
    return found


@pytest.mark.parametrize("label,script,arguments", graders(), ids=lambda value: value if isinstance(value, str) else "")
def test_a_grader_refuses_an_empty_sandbox(label, script, arguments, tmp_path):
    assert script.exists(), f"{label}: the task names {script}, which does not exist"
    completed = subprocess.run([sys.executable, str(script), *arguments], cwd=tmp_path,
                               capture_output=True, text=True, timeout=120)
    assert completed.returncode != 0, (
        f"{label}: {script.name} exited 0 in an empty directory, so its criterion scores an agent "
        f"that built nothing. stdout={completed.stdout!r} stderr={completed.stderr!r}"
    )
