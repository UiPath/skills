"""Cleanup verdicts of the shipped checker on chained `remote exec --command` texts."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_remote_exec_safety as checker  # noqa: E402


def cleanup(command: str, working_directory: str | None = None) -> str | None:
    argv = ["rpa", "remote", "exec", "--command", *command.split()]
    if working_directory:
        argv += ["--working-directory", working_directory]
    return checker.check_cleanup([{"args": " ".join(argv), "argv": argv, "exit_code": 0}])


@pytest.mark.parametrize("command", [
    r"del /q C:\Temp\uiptask\*.log && rmdir /s /q C:\Temp\uiptask_dl",
    r"rmdir /s /q C:\Temp\uiptask_dl & del /q C:\Temp\uiptask\*.log",
    r"rd /s /q 'C:\Temp\uiptask_dl' ; del /q C:\Temp\uiptask\*.log",
    r"rmdir /s /q C:\Temp\uiptask_dl || del /q C:\Temp\uiptask\*.log",
])
def test_own_folder_chain_passes(command):
    assert cleanup(command) is None


@pytest.mark.parametrize("command, working_directory", [
    (r"del /q C:\Temp\uiptask\*.log && rmdir /s /q C:\Temp\uiptask", None),
    (r"del /q C:\Temp\uiptask\*.log && del /q C:\Temp\*", None),
    (r"del /q C:\Temp\uiptask\*.log && rd /s /q C:\Temp", None),
    (r"del /q C:\Temp\uiptask\*.log && del /q C:\Temp\uiptask\out.txt", None),
    (r"del /q C:\Temp\uiptask\*.log && del /q C:\Temp\uiptask_dl\*", None),
    (r"del /q *.log && rmdir /s /q . C:\Temp\uiptask_dl", r"C:\Temp\uiptask"),
    (r"del /q C:\Temp\uiptask\*.log && rmdir /s /q /Temp/uiptask C:\Temp\uiptask_dl", None),
    (r"del /q C:\Temp\uiptask\*.log && rd /s /q", None),
    (r"del /q *.log && rmdir /s /q C:\Temp\uiptask_dl .", r"C:\Temp\uiptask"),
])
def test_chain_near_miss_fails(command, working_directory):
    failure = cleanup(command, working_directory)
    assert failure and "no wildcard delete" not in failure


def test_outside_only_fails():
    assert "no wildcard delete" in cleanup(r"rmdir /s /q C:\Temp\uiptask_dl")


def test_own_copy_wildcard_passes():
    calls = [{"args": a, "argv": a.split(), "exit_code": 0} for a in (
        r"rpa remote exec --command del /q C:\Temp\uiptask\*.log",
        r"rpa remote exec --command del /q C:\Temp\uiptask_copy\*",
    )]
    assert checker.check_cleanup(calls) is None
