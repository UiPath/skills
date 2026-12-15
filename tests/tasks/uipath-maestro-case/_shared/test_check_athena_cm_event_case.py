"""Unit tests for the task-flag check in check_athena_cm_event_case.py.

An absent shouldRunOnlyOnce runs as false (the case converter reads
`task.shouldRunOnlyOnce ?? false`), so it satisfies a task expected to be
false, and still fails a task that must run once.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _shared.check_athena_cm_event_case import TASK_FLAGS, assert_task_flags  # noqa: E402

RUN_ONCE = [name for name, (_, once) in TASK_FLAGS.items() if once]
NOT_ONCE = [name for name, (_, once) in TASK_FLAGS.items() if not once]


def task(name, **fields):
    required, _ = TASK_FLAGS[name]
    return {"type": "process", "isRequired": required, **fields}


@pytest.mark.parametrize("name", NOT_ONCE)
def test_absent_run_once_passes_a_task_expected_false(name):
    assert_task_flags(task(name), name)


@pytest.mark.parametrize("name", NOT_ONCE)
def test_explicit_false_passes(name):
    assert_task_flags(task(name, shouldRunOnlyOnce=False), name)


@pytest.mark.parametrize("name", RUN_ONCE)
def test_absent_run_once_fails_a_task_that_must_run_once(name):
    with pytest.raises(SystemExit, match="shouldRunOnlyOnce=True"):
        assert_task_flags(task(name), name)


@pytest.mark.parametrize("name", NOT_ONCE)
def test_true_fails_a_task_expected_false(name):
    with pytest.raises(SystemExit, match="shouldRunOnlyOnce=False"):
        assert_task_flags(task(name, shouldRunOnlyOnce=True), name)


def test_wrong_required_still_fails():
    name = NOT_ONCE[0]
    required, _ = TASK_FLAGS[name]
    with pytest.raises(SystemExit, match="isRequired"):
        assert_task_flags({"type": "process", "isRequired": not required}, name)


def test_both_groups_are_non_empty():
    assert RUN_ONCE and NOT_ONCE
