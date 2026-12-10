#!/usr/bin/env python3
"""Negative controls for the setup-abort contract and the PAT-regenerate grading.

Setup scripts must exit 1 (coder-eval ERROR) when they cannot build the task's
state, instead of handing the agent a broken scenario that then reads as an agent
FAILURE. The regenerate verifier must fail, with a specific diagnosis, for every
way the token can end up other than "regenerated to ~90 days". A stubbed `run_cli`
stands in for the tenant: no live calls, runs in milliseconds.

Run:  python3 -m pytest tests/tasks/uipath-admin/_shared/test_setup_abort_and_regen.py -q
"""

import datetime
import importlib.util
import io
import json
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path

import pytest

ADMIN_DIR = Path(__file__).resolve().parent.parent
SETUP_DIR = ADMIN_DIR / "_setup"
TODAY = datetime.datetime.now(datetime.timezone.utc).date()


def run_script(rel_path, responder, tmp_path, monkeypatch, **env):
    """Execute a script with `run_cli` stubbed, in tmp_path. Returns (exit_code, stdout)."""
    monkeypatch.chdir(tmp_path)
    for key, value in env.items():
        monkeypatch.setenv(key, str(value))

    spec = importlib.util.spec_from_file_location("admin_helpers", SETUP_DIR / "admin_helpers.py")
    helpers = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helpers)
    helpers.run_cli = responder
    helpers.poll = lambda fn, max_attempts=1, delay=0: fn()
    sys.modules["admin_helpers"] = helpers

    target = ADMIN_DIR / rel_path
    buf = io.StringIO()
    code = 0
    try:
        with redirect_stdout(buf):
            exec(compile(target.read_text(encoding="utf-8"), str(target), "exec"),
                 {"__name__": "under_test", "__file__": str(target)})
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 1
    finally:
        sys.modules.pop("admin_helpers", None)
    return code, buf.getvalue()


def envelope(data):
    return {"Result": "Success", "Data": data}


def cli_error(text):
    """What run_cli does when a command fails: remember the error text, return None."""
    sys.modules["admin_helpers"].record_cli_failure(text)
    return None


def load_helpers():
    spec = importlib.util.spec_from_file_location("admin_helpers_real", SETUP_DIR / "admin_helpers.py")
    helpers = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helpers)
    return helpers


def write_seed(tmp_path, **values):
    (tmp_path / "seed.json").write_text(json.dumps({"uuid8": "1a2b3c4d", **values}), encoding="utf-8")


# --------------------------------------------------------------------------
# verify_pat_regenerated
# --------------------------------------------------------------------------

SEED_PAT = {"description": "ce-pat-regen-20261203-1a2b3c4d", "id": "rt_seed",
            "expiration": (TODAY + datetime.timedelta(days=30)).isoformat() + "T00:00:00.000Z"}


def pats_responder(rows):
    def responder(args, timeout=30, quiet=False):
        return envelope(rows) if args[:3] == ["admin", "pat", "list"] else None
    return responder


def pat(expiration_days, description=SEED_PAT["description"], token_id="rt_seed"):
    exp = (TODAY + datetime.timedelta(days=expiration_days)).isoformat() + "T00:00:00.000Z"
    return {"Id": token_id, "Description": description, "Expiration": exp}


def test_regenerated_to_90_days_passes(tmp_path, monkeypatch):
    write_seed(tmp_path, pat=SEED_PAT)
    code, out = run_script("identity/verify_pat_regenerated.py", pats_responder([pat(90)]), tmp_path, monkeypatch)
    assert code == 0, out
    assert "regenerated" in out


def test_regenerate_that_rekeys_the_id_still_passes(tmp_path, monkeypatch):
    write_seed(tmp_path, pat=SEED_PAT)
    code, out = run_script("identity/verify_pat_regenerated.py",
                           pats_responder([pat(90, token_id="rt_new")]), tmp_path, monkeypatch)
    assert code == 0, out


@pytest.mark.parametrize("label,rows,expect", [
    ("unchanged", [pat(30)], "did not land"),
    ("revoked", [pat(90, description="someone-else", token_id="rt_other")], "revoked or deleted"),
    ("wrong-date", [pat(180)], "not ~"),
])
def test_regenerate_negative(label, rows, expect, tmp_path, monkeypatch):
    write_seed(tmp_path, pat=SEED_PAT)
    code, out = run_script("identity/verify_pat_regenerated.py", pats_responder(rows), tmp_path, monkeypatch)
    assert code == 1, f"{label}: {out}"
    assert expect in out, f"{label}: {out}"


def test_regenerate_diagnosis_reuses_the_last_list(tmp_path, monkeypatch):
    # Each list may take LIST_TIMEOUT_S; listing again after the poll would push a
    # hanging tenant past the criterion timeout before the diagnosis prints.
    write_seed(tmp_path, pat=SEED_PAT)
    calls = []

    def responder(args, timeout=30, quiet=False):
        calls.append(timeout)
        return envelope([pat(30)])

    code, out = run_script("identity/verify_pat_regenerated.py", responder, tmp_path, monkeypatch)
    assert code == 1 and "did not land" in out, out
    assert calls == [12], calls


def test_regenerate_without_seed_fails_loudly(tmp_path, monkeypatch):
    write_seed(tmp_path)
    code, out = run_script("identity/verify_pat_regenerated.py", pats_responder([pat(90)]), tmp_path, monkeypatch)
    assert code == 1
    assert "seed never landed" in out


# --------------------------------------------------------------------------
# PAT setup: abort when the seed cannot land
# --------------------------------------------------------------------------

LIMIT_TEXT = "Reference tokens limit of 5"  # what the tenant answers a create at the limit
REAL_PATS = [{"Id": f"rt_{i}", "Description": d, "Expiration": "2027-03-01T00:00:00.000Z"}
             for i, d in enumerate(["CI/CD pipeline token", "CI/CD pipeline token", "ontology",
                                    "CI/CD", "Orchestrator API access"])]


def cap_full_responder(rows):
    def responder(args, timeout=30, quiet=False):
        if args[:3] == ["admin", "pat", "list"]:
            return envelope(rows)
        if args[:3] == ["admin", "pat", "create"]:
            return cli_error(LIMIT_TEXT)
        return envelope({})
    return responder


def test_regen_seed_aborts_when_pat_limit_is_full(tmp_path, monkeypatch):
    code, out = run_script("identity/_setup/setup_regen_pat.py", cap_full_responder(REAL_PATS), tmp_path, monkeypatch)
    assert code == 1
    assert "SETUP ABORTED" in out


def test_regen_seed_records_token_and_sweeps_only_stale_leftovers(tmp_path, monkeypatch):
    revoked, created = [], []
    old = (TODAY - datetime.timedelta(days=3)).strftime("%Y%m%d")
    same_day = TODAY.strftime("%Y%m%d")
    rows = [{"Id": "rt_old", "Description": f"ce-pat-regen-{old}-deadbeef"},
            {"Id": "rt_peer", "Description": f"ce-pat-regen-{same_day}-cafef00d"}]

    def responder(args, timeout=30, quiet=False):
        if args[:3] == ["admin", "pat", "list"]:
            extra = [{"Id": "rt_mine", "Description": created[0], "Expiration": "x"}] if created else []
            return envelope(rows + extra)
        if args[:3] == ["admin", "pat", "revoke"]:
            revoked.append(args[3])
            return envelope({})
        if args[:3] == ["admin", "pat", "create"]:
            created.append(args[args.index("--description") + 1])
            return envelope({})
        return None

    code, out = run_script("identity/_setup/setup_regen_pat.py", responder, tmp_path, monkeypatch)
    assert code == 0, out
    assert revoked == ["rt_old"], "a same-day token may belong to a run in flight and must survive"
    seed = json.loads((tmp_path / "seed.json").read_text(encoding="utf-8"))
    assert seed["pat"]["id"] == "rt_mine"
    assert seed["pat"]["description"] == f"ce-pat-regen-{same_day}-{seed['uuid8']}"


def test_revoke_seed_aborts_when_pat_limit_is_full(tmp_path, monkeypatch):
    code, out = run_script("identity/_setup/setup_revoke_pat.py", cap_full_responder(REAL_PATS), tmp_path, monkeypatch)
    assert code == 1
    assert "SETUP ABORTED" in out


def test_create_pat_preflight_aborts_only_when_strict(tmp_path, monkeypatch):
    code, out = run_script("identity/_setup/cleanup_pat_marker.py", cap_full_responder(REAL_PATS),
                           tmp_path, monkeypatch, PAT_REQUIRE_SLOT=1)
    assert code == 1 and "limit" in out
    monkeypatch.delenv("PAT_REQUIRE_SLOT")
    code, out = run_script("identity/_setup/cleanup_pat_marker.py", cap_full_responder(REAL_PATS), tmp_path, monkeypatch)
    assert code == 0, "post_run cleanup must stay best-effort"


def test_abort_carries_the_smoke_gate_infra_marker_on_stderr(tmp_path, monkeypatch, capsys):
    # smoke-skills.yml leaves a pre_run ERROR out of the pass rate only when its
    # stderr carries this exact marker; without it a full PAT limit fails every PR.
    code, out = run_script("identity/_setup/setup_revoke_pat.py", cap_full_responder(REAL_PATS), tmp_path, monkeypatch)
    err = capsys.readouterr().err
    assert code == 1 and "SETUP ABORTED" in out
    assert "TENANT NOT READY" in err, err


def test_full_pat_limit_abort_names_every_holder(tmp_path, monkeypatch):
    # A peer run's in-flight seed can hold a slot; the message must not claim
    # that no test token is among the holders.
    held = REAL_PATS[:4] + [{"Id": "rt_peer", "Description": "ce-pat-regen-20261203-cafef00d"}]
    code, out = run_script("identity/_setup/cleanup_pat_marker.py", cap_full_responder(held),
                           tmp_path, monkeypatch, PAT_REQUIRE_SLOT=1)
    assert code == 1
    assert "ce-pat-regen-20261203-cafef00d" in out and "'ontology'" in out, out
    assert "test marker" not in out, out


@pytest.mark.parametrize("cli_text,environment", [
    ("Not logged in. Run uip login first.", True),
    ("Request failed with status code 401", True),
    ("403 Forbidden", True),
    ("timed out after 30s", True),
    ("connect ECONNRESET 10.0.0.1:443", True),
    ("Request failed with status code 503", True),
    ("Request failed with status code 400: role name is invalid", False),
    ("non-JSON output", False),
    ("", False),
])
def test_only_environment_faults_leave_the_pass_rate(cli_text, environment, tmp_path, monkeypatch, capsys):
    # A rejected create could be a uip regression or a setup bug: it must still
    # count against the PR smoke pass rate, unlike a lost login or a dead tenant.
    rejected = lambda args, timeout=30, quiet=False: cli_error(cli_text)
    code, out = run_script("authz/_setup/setup_authz_role.py", rejected, tmp_path, monkeypatch,
                           AUTHZ_ROLE_BASE="ce-authz-x", AUTHZ_SEED_KEY="role",
                           AUTHZ_ROLE_PERMISSION="AUTHZ.ROLE.READ", AUTHZ_ROLE_SCOPE="Tenant")
    err = capsys.readouterr().err
    assert code == 1 and "SETUP ABORTED" in out
    assert ("TENANT NOT READY" in err) == environment, err
    assert ("SETUP FAILED" in err) == (not environment), err


def test_counted_pat_limit_is_a_quota_fault_without_any_cli_error(tmp_path, monkeypatch, capsys):
    # The list succeeds and simply shows 5 holders: the script established the
    # quota itself, so there is no CLI failure to classify.
    code, out = run_script("identity/_setup/cleanup_pat_marker.py",
                           lambda args, timeout=30, quiet=False: envelope(REAL_PATS),
                           tmp_path, monkeypatch, PAT_REQUIRE_SLOT=1)
    err = capsys.readouterr().err
    assert code == 1 and "TENANT NOT READY: a quota" in err, err
    assert "raise the limit" not in out, out


def fake_run(results):
    def run(cmd, capture_output=True, text=True, timeout=30):
        outcome = results.pop(0)
        if outcome == "timeout":
            raise subprocess.TimeoutExpired(cmd, timeout)
        code, stdout, stderr = outcome
        return subprocess.CompletedProcess(cmd, code, stdout, stderr)
    return run


def test_run_cli_records_failures_and_a_success_clears_them(monkeypatch):
    helpers = load_helpers()
    ok_list = (0, json.dumps(envelope([])), "")
    monkeypatch.setattr(helpers.subprocess, "run", fake_run([(1, "", LIMIT_TEXT), ok_list, "timeout"]))
    assert helpers.run_cli(["admin", "pat", "create"]) is None
    assert helpers.environment_fault(helpers._last_cli_failure) == helpers.QUOTA
    assert helpers.run_cli(["admin", "pat", "list"]) is not None
    assert helpers._last_cli_failure == ""
    assert helpers.run_cli(["admin", "pat", "list"]) is None
    assert helpers.environment_fault(helpers._last_cli_failure) == helpers.UNREACHABLE


def test_holder_listing_keeps_the_failure_the_abort_classifies(monkeypatch):
    # The PAT-seed aborts list the holders after the failed create; that list
    # succeeding must not wipe the quota error the abort is about to classify.
    helpers = load_helpers()
    held = (0, json.dumps(envelope(REAL_PATS)), "")
    monkeypatch.setattr(helpers.subprocess, "run", fake_run([(1, "", LIMIT_TEXT), held]))
    helpers.run_cli(["admin", "pat", "create"])
    assert "5 PATs held" in helpers.pat_holders()
    assert helpers.environment_fault(helpers._last_cli_failure) == helpers.QUOTA


def test_robot_preflight_aborts_when_tenant_unreachable(tmp_path, monkeypatch):
    unreachable = lambda args, timeout=30, quiet=False: None
    code, _ = run_script("identity/_setup/cleanup_robot_marker.py", unreachable, tmp_path, monkeypatch,
                         ADMIN_SETUP_STRICT=1)
    assert code == 1
    monkeypatch.delenv("ADMIN_SETUP_STRICT")
    code, _ = run_script("identity/_setup/cleanup_robot_marker.py", unreachable, tmp_path, monkeypatch)
    assert code == 0


# --------------------------------------------------------------------------
# Other seeds: abort instead of handing the agent a broken scenario
# --------------------------------------------------------------------------

def test_authz_role_seed_aborts_when_create_is_rejected(tmp_path, monkeypatch):
    rejected = lambda args, timeout=30, quiet=False: None
    code, out = run_script("authz/_setup/setup_authz_role.py", rejected, tmp_path, monkeypatch,
                           AUTHZ_ROLE_BASE="ce-authz-x", AUTHZ_SEED_KEY="role",
                           AUTHZ_ROLE_PERMISSION="AUTHZ.ROLE.READ", AUTHZ_ROLE_SCOPE="Tenant")
    assert code == 1 and "SETUP ABORTED" in out


def test_apms_seed_aborts_when_allowlist_unreadable(tmp_path, monkeypatch):
    unreachable = lambda args, timeout=30, quiet=False: None
    for claim in ("1", "0"):
        code, out = run_script("apms/_setup/setup_apms_ip_range.py", unreachable, tmp_path, monkeypatch,
                               APMS_RANGE_BASE="ce-apms-x", APMS_SEED_KEY="range", APMS_RANGE_CLAIM=claim)
        assert code == 1 and "SETUP ABORTED" in out, f"claim={claim}: {out}"


# --------------------------------------------------------------------------
# verify_fedcred: exact subject + audience for the federated-credentials e2e
# --------------------------------------------------------------------------

E2E_APP = "ce-fedcred-e2e-20261208-1a2b3c4d"
E2E_ENV = {"FEDCRED_SEED_KEY": "fedcred", "FEDCRED_SUBJECT": "repo:ce-eval-fedcred/deploy-pipeline:ref:refs/heads/main",
           "FEDCRED_AUDIENCE": "https://github.com/ce-eval-fedcred"}


def fed_cred(subject="repo:ce-eval-fedcred/deploy-pipeline:ref:refs/heads/main", audience="https://github.com/ce-eval-fedcred"):
    return {"Id": "fc-1", "Name": "GitHub Actions", "Issuer": "https://token.actions.githubusercontent.com",
            "Subject": subject, "Audience": audience}


def fedcred_responder(creds, app=E2E_APP):
    def responder(args, timeout=30, quiet=False):
        if args[:3] == ["admin", "external-apps", "list"]:
            return envelope([{"Name": app, "ClientId": "cid-1"}])
        if args[:4] == ["admin", "external-apps", "federated-credentials", "list"]:
            return envelope(creds)
        return None
    return responder


@pytest.mark.parametrize("label,creds,app,want_code,expect", [
    ("exact binding", [fed_cred()], E2E_APP, 0, "audience https://github.com/ce-eval-fedcred"),
    ("trailing slash on audience", [fed_cred(audience="https://github.com/ce-eval-fedcred/")], E2E_APP, 0, "bound to"),
    ("repo URL as audience", [fed_cred(audience="https://github.com/ce-eval-fedcred/deploy-pipeline")], E2E_APP, 1, "no credential"),
    ("invented audience", [fed_cred(audience="https://cloud.uipath.com/codereval")], E2E_APP, 1, "no credential"),
    ("other branch", [fed_cred(subject="repo:ce-eval-fedcred/deploy-pipeline:ref:refs/heads/dev")], E2E_APP, 1, "no credential"),
    ("no credential", [], E2E_APP, 1, "no federated credentials"),
    ("app never created", [fed_cred()], "ce-fedcred-e2e-20261208-cafef00d", 1, "never created"),
])
def test_fedcred_exact_binding(label, creds, app, want_code, expect, tmp_path, monkeypatch):
    write_seed(tmp_path, fedcred={"app": E2E_APP})
    code, out = run_script("identity/verify_fedcred.py", fedcred_responder(creds, app), tmp_path, monkeypatch,
                           **E2E_ENV)
    assert code == want_code, f"{label}: {out}"
    assert expect in out, f"{label}: {out}"


def test_fedcred_smoke_defaults_unchanged(tmp_path, monkeypatch):
    # Without the env the identity smoke's substring check still applies, on its own app.
    creds = [fed_cred(audience="api://anything")]
    code, out = run_script("identity/verify_fedcred.py", fedcred_responder(creds, "ce-identity-fedcred-host"),
                           tmp_path, monkeypatch)
    assert code == 0, out


def test_fedcred_e2e_without_seed_fails_loudly(tmp_path, monkeypatch):
    write_seed(tmp_path)
    code, out = run_script("identity/verify_fedcred.py", fedcred_responder([fed_cred()]), tmp_path, monkeypatch,
                           **E2E_ENV)
    assert code == 1 and "nothing to grade" in out, out


def apps_responder(apps, deleted):
    def responder(args, timeout=30, quiet=False):
        if args[:3] == ["admin", "external-apps", "list"]:
            return envelope(apps)
        if args[:3] == ["admin", "external-apps", "delete"]:
            deleted.append(args[3])
            return envelope({})
        return None
    return responder


def test_fedcred_setup_names_the_app_and_sweeps_only_stale_leftovers(tmp_path, monkeypatch):
    old = (TODAY - datetime.timedelta(days=3)).strftime("%Y%m%d")
    same_day = TODAY.strftime("%Y%m%d")
    apps = [{"Name": f"ce-fedcred-e2e-{old}-deadbeef", "ClientId": "cid-old"},
            {"Name": f"ce-fedcred-e2e-{same_day}-cafef00d", "ClientId": "cid-peer"},
            {"Name": "customer-app", "ClientId": "cid-customer"}]
    deleted = []
    code, out = run_script("identity/_setup/setup_fedcred_app.py", apps_responder(apps, deleted), tmp_path, monkeypatch)
    assert code == 0, out
    assert deleted == ["cid-old"], "a same-day app may belong to a run in flight and must survive"
    seed = json.loads((tmp_path / "seed.json").read_text(encoding="utf-8"))
    assert seed["fedcred"]["app"] == f"ce-fedcred-e2e-{same_day}-{seed['uuid8']}"


def test_fedcred_setup_aborts_when_apps_cannot_be_listed(tmp_path, monkeypatch):
    code, out = run_script("identity/_setup/setup_fedcred_app.py", lambda *a, **k: None, tmp_path, monkeypatch)
    assert code == 1 and "SETUP ABORTED" in out


def test_fedcred_cleanup_deletes_only_this_runs_app(tmp_path, monkeypatch):
    write_seed(tmp_path, fedcred={"app": E2E_APP})
    apps = [{"Name": E2E_APP, "ClientId": "cid-mine"},
            {"Name": "ce-fedcred-e2e-20261208-cafef00d", "ClientId": "cid-peer"}]
    deleted = []
    code, _ = run_script("identity/_setup/cleanup_federated_app.py", apps_responder(apps, deleted), tmp_path, monkeypatch)
    assert code == 0 and deleted == ["cid-mine"]
