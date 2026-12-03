"""Unit tests for the live e2e's pack cleanup (`_setup/cleanup_compliance_pack.py`).

A pack left active keeps its policies deployed for every other run on the
shared test tenant, so the disable path is pinned here for both org settings:
mode selection off (single-pack disable) and on (the service refuses it with
`disable_all_required`; only disable-all works).

Runs against a fake `run_cli` — no `uip`, no tenant.
"""

from __future__ import annotations

import importlib.util
import logging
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
    """Pack state behind `run_cli`; a refused call returns None, as a non-zero CLI exit does."""

    def __init__(self, active=True, modes_on=False, disable_all_works=True):
        self.active, self.modes_on, self.disable_all_works = active, modes_on, disable_all_works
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
            self.active = False
            return {"Result": "Success"}
        raise AssertionError(f"unexpected call {args}")


@pytest.fixture
def run(monkeypatch):
    def _run(tenant):
        cleanup = load_cleanup()
        monkeypatch.setattr(cleanup, "run_cli", tenant.run_cli)
        monkeypatch.setattr(cleanup, "get_tenant_id", lambda: TENANT)
        cleanup.disable_pack()
        return tenant
    return _run


def test_modes_off_disables_the_one_pack(run):
    tenant = run(FakeTenant(modes_on=False))

    assert tenant.active is False
    assert "disable-all" not in tenant.verbs


def test_modes_on_falls_back_to_disable_all(run):
    tenant = run(FakeTenant(modes_on=True))

    assert tenant.active is False
    assert tenant.verbs == ["get", "disable", "disable-all", "get"]


def test_inactive_pack_is_left_alone(run):
    tenant = run(FakeTenant(active=False))

    assert tenant.verbs == ["get"]


def test_pack_still_active_is_logged_as_an_error(run, caplog):
    with caplog.at_level(logging.ERROR):
        tenant = run(FakeTenant(modes_on=True, disable_all_works=False))

    assert tenant.active is True
    errors = [r.getMessage() for r in caplog.records if r.levelno == logging.ERROR]
    assert len(errors) == 1
    assert "STILL ACTIVE" in errors[0] and f"disable-all {TENANT}" in errors[0]
