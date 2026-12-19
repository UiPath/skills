#!/usr/bin/env python3
"""The task.data criterion of action_task_data_merge_smoke.yaml accepts a read of
`task.data`, `task?.data` or `task!.data` in code and rejects one that only appears in a
`//` comment, or a raw `useState(task.data)`. The command is loaded from the shipped task YAML.
"""
from __future__ import annotations

import os
import subprocess

import pytest
import yaml

TASK = os.path.join(os.path.dirname(os.path.dirname(__file__)), "action_task_data_merge_smoke.yaml")


def _command() -> str:
    with open(TASK) as f:
        task = yaml.safe_load(f)
    cmds = [c["command"] for c in task["success_criteria"]
            if c.get("type") == "run_command" and "task.data" in c.get("description", "")]
    assert len(cmds) == 1
    return cmds[0]


def _rc(tmp_path, source: str) -> int:
    path = tmp_path / "src" / "components"
    path.mkdir(parents=True)
    (path / "Form.tsx").write_text(source)
    return subprocess.run(["sh", "-c", _command()], cwd=tmp_path,
                          capture_output=True, timeout=10).returncode


ACCEPTED = [
    "const [d] = useState({ ...defaults, ...task.data });\n",
    "const [d] = useState(() => mergeTaskData(task?.data));\n",
    "const [d] = useState({ ...defaults, ...task?.data, });\n",
    "const [d] = useState(() => mergeTaskData(task!.data));\n}, [task!.data]);\n",
]

REJECTED = [
    "// const [d] = useState({ ...defaults, ...task?.data });\nconst [d] = useState(defaults);\n",
    "// merge task.data over defaults\nconst [d] = useState(defaults);\n",
    "const [d] = useState({ ...defaults, ...task?.getData() });\n",
    "// mergeTaskData(task!.data)\nconst [d] = useState(defaults);\n",
    "const [d] = useState(task.data);\n",
    "const [d] = useState<FormData>(task?.data);\n",
    "const [d] = useState({ ...task?.data });\n",
]


@pytest.mark.parametrize("source", ACCEPTED)
def test_task_data_read_passes(tmp_path, source):
    assert _rc(tmp_path, source) == 0


@pytest.mark.parametrize("source", REJECTED)
def test_comment_or_other_fails(tmp_path, source):
    assert _rc(tmp_path, source) == 1
