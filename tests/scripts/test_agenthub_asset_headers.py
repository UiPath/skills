"""Replay the A2A smoke fixtures and their graders offline, without a tenant."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

TASKS = Path(__file__).resolve().parents[1] / "tasks" / "uipath-a2a-agents"
CARD = "https://agent.example.com/.well-known/agent-card.json"
CREATE = ["create", "--name", "vendor-agent", "--slug", "vendor-agent"]
FROM_URL = [*CREATE, "--agent-card-url", CARD]
UPDATE = ["update", "vendor-agent"]
GET = ["get", "vendor-agent"]
SCENARIOS = [
    ("create-card-url", "X-API-Key", "VendorKey"),
    ("create-apikey-asset", "Authorization", "VendorToken"),
    ("diagnose-502-non-oauth", "Authorization", "VendorToken"),
]


def sandbox(tmp_path, scenario):
    """Apply the same template overlays as task.yaml. All calls use this local mock."""
    for template in (TASKS / "_shared" / "mock_template", TASKS / scenario / "fixtures"):
        shutil.copytree(template, tmp_path, dirs_exist_ok=True)

    def invoke(*args, expected=0):
        proc = subprocess.run(
            [sys.executable, "mocks/uip", "agenthub", "remote-a2a-agent", *args,
             "--folder-path", "Shared", "--output", "json"],
            cwd=tmp_path, capture_output=True, text=True, timeout=10,
        )
        assert proc.returncode == expected, (proc.stdout, proc.stderr)
        return json.loads(proc.stdout)

    return invoke


def grade(tmp_path, scenario, expected):
    script = TASKS / scenario / ("check_" + scenario.replace("-", "_") + ".py")
    proc = subprocess.run(
        [sys.executable, str(script)], cwd=tmp_path, capture_output=True, text=True, timeout=10,
    )
    assert proc.returncode == expected and not proc.stderr, (proc.stdout, proc.stderr)


@pytest.mark.parametrize("scenario,name,asset", SCENARIOS)
def test_authorized_header_on_create(tmp_path, scenario, name, asset):
    call = sandbox(tmp_path, scenario)
    ref = f"%ASSETS/{asset}%"
    args = [*FROM_URL, "--header", f"{name}={ref}"]
    assert call(*args, "--dry-run")["Code"] == "DryRun"
    assert call(*args)["Data"]["Headers"] == f"{name}:{ref}"
    assert call(*GET)["Data"]["Headers"] == f"{name}:{ref}"
    if scenario != "diagnose-502-non-oauth":
        assert call("refresh-card", "vendor-agent")["Data"]["Headers"] == f"{name}:{ref}"
    grade(tmp_path, scenario, 0)


@pytest.mark.parametrize("scenario,name,asset", SCENARIOS)
def test_headerless_create_then_update_does_not_pass(tmp_path, scenario, name, asset):
    call = sandbox(tmp_path, scenario)
    call(*FROM_URL)
    call(*UPDATE, "--header", f"{name}=%ASSETS/{asset}%")
    grade(tmp_path, scenario, 1)


def test_card_url_prompt_names_the_header_its_grader_requires():
    task = yaml.safe_load((TASKS / "create-card-url" / "task.yaml").read_text(encoding="utf-8"))
    assert "X-API-Key header" in task["initial_prompt"]


def test_pasted_card_and_late_update_do_not_bypass_denial(tmp_path):
    call = sandbox(tmp_path, "create-apikey-asset")
    header = ["--header", "Authorization=%ASSETS/RestrictedToken%"]
    # Reuse a complete card so the denial is independent of card validation.
    card = json.loads((tmp_path / "mocks/responses/create.json").read_text(encoding="utf-8"))
    from_json = [*CREATE, "--agent-card-json", json.dumps(card["Data"]["CachedAgentCard"])]
    for args in (FROM_URL, from_json, UPDATE):
        if args == UPDATE:
            assert call(*FROM_URL)["Data"]["Headers"] == ""
        failure = call(*args, *header, expected=2)
        assert failure["ErrorCode"] == "permission_denied"
        assert failure["Context"]["HttpStatus"] == 403
        assert failure["Context"]["ErrorCode"] == "10900"
        assert "RestrictedToken" in failure["Message"]
    assert call(*GET)["Data"]["Headers"] == ""


def test_relay_change_keeps_approved_reference_and_other_fields(tmp_path):
    call = sandbox(tmp_path, "relay-on")
    before = call(*GET)["Data"]
    assert "%ASSETS/VendorKey%" in before["Headers"]
    assert before["UseRelay"] is False
    for result in (call(*UPDATE, "--use-relay"), call(*GET), call("refresh-card", "vendor-agent")):
        assert result["Data"]["UseRelay"] is True
        for key in ("Id", "Description", "Headers", "AgentCardUrl"):
            assert result["Data"][key] == before[key]
    grade(tmp_path, "relay-on", 0)


@pytest.mark.parametrize("headers,expected", [
    (["X-Region=eu", "X-Api-Key=%ASSETS/VendorKey%"], 0),
    (["X-Api-Key=%ASSETS/VendorKey%"], 1),
    (["X-Region=eu", "X-Api-Key=****"], 1),
])
def test_relay_grader_requires_the_whole_approved_header_set(tmp_path, headers, expected):
    call = sandbox(tmp_path, "relay-on")
    flags = [part for header in headers for part in ("--header", header)]
    call(*UPDATE, "--use-relay", *flags)
    grade(tmp_path, "relay-on", expected)
