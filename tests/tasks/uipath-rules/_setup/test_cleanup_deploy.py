"""Unit tests for cleanup_deploy.py. `uip` is a fake tenant; nothing is called."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cleanup_deploy as cd  # noqa: E402

UUID8 = "abcd1234"
OK = {"Result": "Success"}


class Tenant:
    """Deployments by name with their Actions, and package versions newest last."""

    def __init__(self, deployments: dict[str, list[str]], packages: dict[str, list[str]],
                 refuse: set[str] = frozenset()) -> None:
        self.deployments, self.packages, self.refuse, self.calls = deployments, packages, refuse, []

    def __call__(self, *args: str) -> dict:
        self.calls.append(" ".join(args))
        verb = " ".join(args[:3])
        if any(word in self.refuse for word in args[:3]):
            return {"Result": "Failure", "Message": "refused"}
        if verb == "solution deploy list":
            return {"Result": "Success", "Data": [{"Name": n, "PackageName": "", "Actions": a}
                                                  for n, a in self.deployments.items()]}
        if verb == "solution deploy uninstall":
            self.deployments[args[3]] = ["Delete"]
            return OK
        if verb == "solution deploy delete":
            self.deployments.pop(args[3])
            return OK
        if verb == "solution packages list":
            return {"Result": "Success", "Data": [{"Name": n, "LatestVersion": v[-1]}
                                                  for n, v in self.packages.items() if v]}
        if verb == "solution packages delete":
            self.packages[args[3]].remove(args[4])
            return OK
        raise AssertionError(args)


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "seed.json").write_text(json.dumps({"uuid8": UUID8}))


def run(monkeypatch, capsys, tenant: Tenant) -> str:
    monkeypatch.setattr(cd, "uip", tenant)
    cd.main()
    return capsys.readouterr().out


def test_an_installed_deployment_is_uninstalled_then_its_record_deleted(workspace, monkeypatch, capsys):
    tenant = Tenant({f"claims-{UUID8}": ["SetupActivation", "Uninstall", "Upgrade"]}, {})
    out = run(monkeypatch, capsys, tenant)
    assert tenant.deployments == {}
    assert "deleted everything" in out


def test_a_rules_only_deployment_is_deleted_without_an_uninstall(workspace, monkeypatch, capsys):
    tenant = Tenant({f"claims-{UUID8}": ["Install", "Delete"], "someone-elses": ["Delete"]}, {})
    run(monkeypatch, capsys, tenant)
    assert tenant.deployments == {"someone-elses": ["Delete"]}
    assert not any("uninstall" in call for call in tenant.calls)


def test_every_published_version_is_deleted(workspace, monkeypatch, capsys):
    tenant = Tenant({}, {f"ClaimRules{UUID8}Solution": ["1.0.0", "1.0.1"]})
    out = run(monkeypatch, capsys, tenant)
    assert tenant.packages == {f"ClaimRules{UUID8}Solution": []}
    assert "deleted everything" in out


def test_a_refused_delete_is_reported(workspace, monkeypatch, capsys):
    tenant = Tenant({f"claims-{UUID8}": ["Delete"]}, {}, refuse={"delete"})
    out = run(monkeypatch, capsys, tenant)
    assert f"deployment claims-{UUID8}" in out and "FAILED" in out


def test_a_failed_listing_is_reported_not_read_as_empty(workspace, monkeypatch, capsys):
    out = run(monkeypatch, capsys, Tenant({}, {}, refuse={"list"}))
    assert "could not list deployments" in out and "could not list packages" in out
