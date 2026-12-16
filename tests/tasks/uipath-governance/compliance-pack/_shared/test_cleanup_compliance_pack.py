"""Unit tests for the live e2e's pack cleanup (`_setup/cleanup_compliance_pack.py`).

A pack left active keeps its policies deployed for every other run on the
shared test tenant, so the disable path is pinned here for both org settings:
mode selection off (single-pack disable) and on (the service refuses it with
`disable_all_required`; only disable-all works), plus the retry and the exit
code that reports a pack still active.

Runs against a fake `run_cli` / `subprocess.run` — no `uip`, no tenant.
"""

from __future__ import annotations

import importlib.util
import json
import logging
import runpy
import subprocess
import time
from pathlib import Path

import pytest

CLEANUP_PY = Path(__file__).resolve().parent.parent / "_setup" / "cleanup_compliance_pack.py"
TENANT = "tenant-1"


def load_cleanup():
    spec = importlib.util.spec_from_file_location("cleanup_compliance_pack", CLEANUP_PY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeTenant:
    """Pack state behind `run_cli`; a refused call returns None, as a non-zero CLI exit does.

    `conflicts` = how many disable-all calls answer 409 before one goes through.
    """

    def __init__(self, active=True, modes_on=False, disable_all_works=True, conflicts=0):
        self.active, self.modes_on, self.disable_all_works = active, modes_on, disable_all_works
        self.conflicts = conflicts
        self.verbs = []

    def run_cli(self, args, timeout=30):
        assert args[:3] == ["gov", "compliance-packs", "state"], f"unexpected call {args}"
        verb = args[3]
        self.verbs.append(verb)
        if verb == "get":
            assert args[4:] == ["tenant", TENANT, "iso-42001-2023"]
            return {"Result": "Success", "Data": {"Active": self.active}}
        if verb == "disable":
            assert args[4:] == ["tenant", TENANT, "iso-42001-2023"]
            if self.modes_on:
                return None
            self.active = False
            return {"Result": "Success"}
        if verb == "disable-all":
            assert args[4:] == [TENANT]
            if not (self.modes_on and self.disable_all_works):
                return None
            if self.conflicts:
                self.conflicts -= 1
                return None
            self.active = False
            return {"Result": "Success"}
        raise AssertionError(f"unexpected call {args}")


@pytest.fixture
def disable(monkeypatch):
    """Runs `disable_pack()` against a FakeTenant; returns (its result, the waits it slept)."""
    def _disable(tenant):
        cleanup, waits = load_cleanup(), []
        monkeypatch.setattr(cleanup, "run_cli", tenant.run_cli)
        monkeypatch.setattr(cleanup, "get_tenant_id", lambda: TENANT)
        monkeypatch.setattr(cleanup.time, "sleep", waits.append)
        return cleanup.disable_pack(), waits
    return _disable


def test_modes_off_disables_the_one_pack(disable):
    tenant = FakeTenant(modes_on=False)

    still_active, waits = disable(tenant)

    assert (tenant.active, still_active, waits) == (False, False, [])
    assert "disable-all" not in tenant.verbs


def test_modes_on_falls_back_to_disable_all(disable):
    tenant = FakeTenant(modes_on=True)

    still_active, waits = disable(tenant)

    assert (tenant.active, still_active, waits) == (False, False, [])
    assert tenant.verbs == ["get", "disable", "disable-all", "get"]


def test_inactive_pack_is_left_alone(disable):
    tenant = FakeTenant(active=False)

    still_active, _ = disable(tenant)

    assert still_active is False
    assert tenant.verbs == ["get"]


def test_refused_disable_all_is_retried(disable):
    tenant = FakeTenant(modes_on=True, conflicts=2)

    still_active, waits = disable(tenant)

    assert (tenant.active, still_active) == (False, False)
    assert waits == [10, 10]


def test_pack_still_active_is_reported(disable, caplog):
    tenant = FakeTenant(modes_on=True, disable_all_works=False)

    with caplog.at_level(logging.ERROR):
        still_active, waits = disable(tenant)

    assert (tenant.active, still_active) == (True, True)
    assert tenant.verbs.count("disable-all") == 3
    assert waits == [10, 10]
    errors = [r.getMessage() for r in caplog.records if r.levelno == logging.ERROR]
    assert len(errors) == 1
    assert "STILL ACTIVE" in errors[0]
    assert f"disable-all {TENANT}" in errors[0]


@pytest.mark.parametrize("disable_all_works, expected", [(True, 0), (False, 1)])
def test_exit_code_is_1_only_for_a_pack_still_active(monkeypatch, disable_all_works, expected):
    """The exit code is what a pre_run step turns into an ERROR, so it is run as the task runs it."""
    tenant = FakeTenant(modes_on=True, disable_all_works=disable_all_works)

    def fake_uip(cmd, **kwargs):
        args = cmd[1:-2]  # drop `uip` and the trailing `--output json`
        if args[:3] != ["gov", "compliance-packs", "state"]:
            return subprocess.CompletedProcess(cmd, 1, "", "not signed in")  # aops-policy list
        result = tenant.run_cli(args)
        return subprocess.CompletedProcess(cmd, 0 if result else 3, json.dumps(result or {}), "")

    monkeypatch.setenv("UIPATH_CLI_TENANT_ID", TENANT)
    monkeypatch.setattr(subprocess, "run", fake_uip)
    monkeypatch.setattr(time, "sleep", lambda seconds: None)

    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(CLEANUP_PY), run_name="__main__")

    assert exit_info.value.code == expected
