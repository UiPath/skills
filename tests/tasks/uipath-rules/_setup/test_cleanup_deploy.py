"""Unit tests for cleanup_deploy.py. `subprocess.run` is a fake tenant; nothing is called.

Patched one level below `uip()`, so argv, `--output json`, the envelope read after a banner and
the timeout mapping all run.
"""

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cleanup_deploy as cd  # noqa: E402

UUID8 = "abcd1234"
OK = {"Result": "Success"}
REFUSED = {"Result": "Failure", "Message": "refused"}


class Tenant:
    """Deployments by name with their Actions and PackageName, package versions newest last, folders by path."""

    def __init__(self, deployments=None, packages=None, folders=(), refuse=(), sticky=(), hang=()) -> None:
        self.deployments = deployments or {}
        self.packages = packages or {}
        self.folders = set(folders)
        self.refuse, self.sticky, self.hang = set(refuse), set(sticky), set(hang)
        self.calls: list[str] = []

    def run(self, argv, **_):
        assert argv[0] == "uip" and argv[-2:] == ["--output", "json"], argv
        args = argv[1:-2]
        call = " ".join(args)
        self.calls.append(call)
        if any(call.startswith(prefix) for prefix in self.hang):
            raise subprocess.TimeoutExpired(argv, 1)
        envelope = REFUSED if any(call.startswith(p) for p in self.refuse) else self.answer(args)
        return SimpleNamespace(stdout="banner\n" + json.dumps(envelope), returncode=0, stderr="")

    def answer(self, args):
        verb = " ".join(args[:3])
        if verb == "solution deploy list":
            return {"Result": "Success", "Pagination": {"HasMore": False},
                    "Data": [{"Name": n, "PackageName": p, "Actions": a} for n, (a, p) in self.deployments.items()]}
        if verb == "solution deploy uninstall":
            self.deployments[args[3]] = (["Delete"], self.deployments[args[3]][1])
            return OK
        if verb == "solution deploy delete":
            self.deployments.pop(args[3])
            return OK
        if verb == "solution packages list":
            return {"Result": "Success", "Data": [{"Name": n, "LatestVersion": v[-1]}
                                                  for n, v in self.packages.items() if v and args[4] in n]}
        if verb == "solution packages delete":
            if args[3] not in self.sticky:
                self.packages[args[3]].remove(args[4])
            return OK
        if verb == "or folders list":
            return {"Result": "Success", "Data": [{"Name": p.rsplit("/", 1)[-1], "Path": p}
                                                  for p in self.folders if args[-1] in p]}
        if verb == "or folders delete":
            self.folders.discard(args[3])
            return OK
        raise AssertionError(args)


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "seed.json").write_text(json.dumps({"uuid8": UUID8}))
    return tmp_path


def run(monkeypatch, capsys, tenant: Tenant) -> str:
    monkeypatch.setattr(cd.subprocess, "run", tenant.run)
    cd.main()
    return capsys.readouterr().out


def test_an_installed_deployment_is_uninstalled_then_its_record_and_folder_deleted(workspace, monkeypatch, capsys):
    tenant = Tenant({f"claims-{UUID8}": (["SetupActivation", "Uninstall", "Upgrade"], "")},
                    folders={f"Shared/claims-{UUID8}"})
    out = run(monkeypatch, capsys, tenant)
    assert tenant.calls == [
        "solution deploy list --limit 200 --offset 0",
        f"solution deploy uninstall claims-{UUID8} --timeout 100 --yes",
        f"solution deploy delete claims-{UUID8} --yes",
        f"solution packages list --name {UUID8}",
        f"or folders list --all --path Shared --name {UUID8}",
        f"or folders delete Shared/claims-{UUID8} --yes",
    ]
    assert tenant.deployments == {} and tenant.folders == set()
    assert "deleted everything" in out and "1 deployment(s)" in out and "1 folder(s)" in out


def test_a_rules_only_deployment_is_deleted_without_an_uninstall(workspace, monkeypatch, capsys):
    tenant = Tenant({f"claims-{UUID8}": (["Install", "Delete"], ""), "someone-elses": (["Delete"], "")})
    run(monkeypatch, capsys, tenant)
    assert list(tenant.deployments) == ["someone-elses"]
    assert not any("uninstall" in call for call in tenant.calls)


def test_a_deployment_matched_by_package_name_only_is_removed(workspace, monkeypatch, capsys):
    tenant = Tenant({"renamed": (["Delete"], f"ClaimRules{UUID8}Solution")})
    run(monkeypatch, capsys, tenant)
    assert tenant.deployments == {}


def test_every_published_version_is_deleted_and_a_foreign_package_left(workspace, monkeypatch, capsys):
    tenant = Tenant(packages={f"ClaimRules{UUID8}Solution": ["1.0.0", "1.0.1"], "Other": ["1.0.0"]})
    out = run(monkeypatch, capsys, tenant)
    assert tenant.packages == {f"ClaimRules{UUID8}Solution": [], "Other": ["1.0.0"]}
    assert "2 package version(s)" in out


@pytest.mark.parametrize("tenant, message", [
    (lambda: Tenant({f"claims-{UUID8}": (["Delete"], "")}, refuse={"solution deploy delete"}),
     f"deployment claims-{UUID8}"),
    (lambda: Tenant({f"claims-{UUID8}": (["Uninstall"], "")}, refuse={"solution deploy uninstall"}),
     "uninstall: refused"),
    (lambda: Tenant(packages={f"P{UUID8}": ["1.0.0"]}, refuse={"solution packages delete"}),
     f"package P{UUID8} 1.0.0: refused"),
    (lambda: Tenant(packages={f"P{UUID8}": ["1.0.0"]}, sticky={f"P{UUID8}"}), "still listed after 5 passes"),
    (lambda: Tenant(folders={f"Shared/claims-{UUID8}"}, refuse={"or folders delete"}), "folder Shared/claims-"),
    (lambda: Tenant(hang={"solution deploy list"}), "could not list deployments"),
], ids=["deployment-delete", "uninstall", "package-delete", "sticky-package", "folder-delete", "timeout"])
def test_a_leftover_is_reported(workspace, monkeypatch, capsys, tenant, message):
    out = run(monkeypatch, capsys, tenant())
    assert "FAILED" in out and message in out, out


def test_a_failed_listing_is_reported_not_read_as_empty(workspace, monkeypatch, capsys):
    out = run(monkeypatch, capsys, Tenant(refuse={"solution deploy list", "solution packages list", "or folders list"}))
    assert "could not list deployments" in out and "could not list packages" in out and "could not list folders" in out


def test_nothing_found_is_not_reported_as_deleted(workspace, monkeypatch, capsys):
    out = run(monkeypatch, capsys, Tenant({"someone-elses": (["Delete"], "")}))
    assert f"found nothing named with {UUID8}" in out


def test_every_deployment_page_is_read(workspace, monkeypatch, capsys):
    tenant = Tenant()
    pages = [{"Result": "Success", "Pagination": {"HasMore": True}, "Data": [{"Name": "x", "Actions": ["Delete"]}]},
             {"Result": "Success", "Pagination": {"HasMore": False},
              "Data": [{"Name": f"claims-{UUID8}", "Actions": ["Delete"]}]}]
    answer = tenant.answer
    tenant.answer = lambda args: pages.pop(0) if args[:3] == ["solution", "deploy", "list"] else (
        OK if args[:3] == ["solution", "deploy", "delete"] else answer(args))
    run(monkeypatch, capsys, tenant)
    assert "solution deploy list --limit 200 --offset 200" in tenant.calls
    assert f"solution deploy delete claims-{UUID8} --yes" in tenant.calls


@pytest.mark.parametrize("uuid8", ["", "e", None, 12345678, [], "ABCD1234", "abcd12345"])
def test_a_uuid8_not_shaped_like_the_seed_deletes_nothing(workspace, monkeypatch, capsys, uuid8):
    (workspace / "seed.json").write_text(json.dumps({"uuid8": uuid8}))
    tenant = Tenant({"someone-elses": (["Delete"], "")})
    out = run(monkeypatch, capsys, tenant)
    assert tenant.calls == [] and "deleting nothing" in out


def test_a_non_object_seed_deletes_nothing(workspace, monkeypatch, capsys):
    (workspace / "seed.json").write_text("[]")
    tenant = Tenant()
    out = run(monkeypatch, capsys, tenant)
    assert tenant.calls == [] and "deleting nothing" in out


def test_a_folder_row_with_other_keys_is_reported_not_skipped(workspace, monkeypatch, capsys):
    tenant = Tenant()
    answer = tenant.answer
    tenant.answer = lambda args: ({"Result": "Success", "Data": [{"DisplayName": f"claims-{UUID8}",
                                                                   "FullyQualifiedName": f"Shared/claims-{UUID8}"}]}
                                  if args[:3] == ["or", "folders", "list"] else answer(args))
    out = run(monkeypatch, capsys, tenant)
    assert "FAILED" in out and "folder listing row not readable, keys ['DisplayName', 'FullyQualifiedName']" in out, out
