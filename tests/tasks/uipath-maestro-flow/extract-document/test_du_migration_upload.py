"""The DU modern migration task's upload criteria: the mock's refresh and upload, and the checker
that grades them, pass a run that uploads after validate and fail each wrong run."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent
CHECKER = ROOT.parent / "_shared" / "check_du_migration_upload.py"
TASK = ROOT / "du_modern_migration" / "du_modern_migration.yaml"
SOLUTION = "Riverbend Water Bills"
FLOW = "WaterBills"


@pytest.fixture
def sandbox(tmp_path):
    shutil.copytree(ROOT / "_fixtures/modern_projects_mock/mocks", tmp_path / "mocks")
    return tmp_path


def uip(sandbox, *args, env=None):
    """Run the mock with no real `uip` on PATH: a call it does not answer is logged, then fails."""
    run_env = {k: v for k, v in os.environ.items() if k != "STUDIOWEB_HOST_MOCK"}
    run_env.update(PATH=str(sandbox / "mocks"), **(env or {}))
    return subprocess.run(
        [sys.executable, str(sandbox / "mocks" / "uip"), *args],
        cwd=sandbox, capture_output=True, text=True, env=run_env,
    )


def check(sandbox, name):
    return subprocess.run(
        [sys.executable, str(CHECKER), name, SOLUTION, FLOW], cwd=sandbox, capture_output=True, text=True,
    )


def build(sandbox, solution=SOLUTION):
    project = sandbox / solution / FLOW
    (project / ".flow-sdk").mkdir(parents=True)
    (sandbox / solution / f"{solution}.uipx").write_text(
        json.dumps({"DocVersion": "1.0.0", "SolutionId": "11111111-2222-4333-8444-555555555555", "Projects": []}, indent=2)
    )
    (project / f"{FLOW}.flow").write_text('{"nodes": []}')
    (project / ".flow-sdk" / f"{FLOW}.flow.ts").write_text("// source")


def validate(sandbox):
    uip(sandbox, "maestro", "flow", "validate", f"{SOLUTION}/{FLOW}/{FLOW}.flow", "--output", "json")


def refresh(sandbox):
    result = uip(sandbox, "solution", "resources", "refresh", "--solution-folder", SOLUTION, "--output", "json")
    assert result.returncode == 0, result.stdout
    assert json.loads(result.stdout)["Code"] == "ResourceRefresh"


def upload(sandbox):
    result = uip(sandbox, "solution", "upload", SOLUTION, "--output", "json")
    assert result.returncode == 0, result.stdout
    return json.loads(result.stdout)


def test_upload_after_validate_and_refresh_passes(sandbox):
    build(sandbox)
    validate(sandbox)
    refresh(sandbox)
    first = upload(sandbox)
    assert first["Data"]["Action"] == "Imported"
    assert first["Data"]["DesignerUrl"].startswith("https://")
    assert first["Data"]["LocalSolutionIdUpdated"]["To"] == first["Data"]["SolutionId"]
    assert upload(sandbox)["Data"]["Action"] == "Overwritten"
    assert check(sandbox, "upload").returncode == 0
    assert check(sandbox, "solution").returncode == 0


def test_no_upload_fails(sandbox):
    build(sandbox)
    validate(sandbox)
    refresh(sandbox)
    result = check(sandbox, "upload")
    assert result.returncode == 1
    assert "never uploaded" in result.stderr


def test_upload_before_validate_fails(sandbox):
    build(sandbox)
    upload(sandbox)
    validate(sandbox)
    refresh(sandbox)
    upload(sandbox)
    result = check(sandbox, "upload")
    assert result.returncode == 1
    assert "before any" in result.stderr


def test_upload_without_refresh_fails(sandbox):
    build(sandbox)
    refresh(sandbox)
    validate(sandbox)
    upload(sandbox)
    result = check(sandbox, "upload")
    assert result.returncode == 1
    assert "refresh" in result.stderr


def test_flow_changed_after_the_upload_fails(sandbox):
    build(sandbox)
    validate(sandbox)
    refresh(sandbox)
    upload(sandbox)
    (sandbox / SOLUTION / FLOW / f"{FLOW}.flow").write_text('{"nodes": [{"id": "late"}]}')
    result = check(sandbox, "upload")
    assert result.returncode == 1
    assert "changed after the upload" in result.stderr


def test_solution_named_after_the_flow_fails(sandbox):
    build(sandbox, solution=FLOW)
    result = check(sandbox, "solution")
    assert result.returncode == 1
    assert repr(SOLUTION) in result.stderr


@pytest.mark.parametrize(
    "command",
    [
        ("solution", "publish", "out.zip"),
        ("solution", "deploy", "run", "--name", "x"),
        ("maestro", "flow", "debug", FLOW),
        ("maestro", "flow", "publish", FLOW),
        ("maestro", "flow", "process", "run", FLOW),
        ("solution", "delete", "cccccccc-dddd-4eee-8fff-aaaaaaaaaaaa"),
    ],
)
def test_tenant_writes_are_refused_and_logged(sandbox, command):
    result = uip(sandbox, *command, "--output", "json")
    assert result.returncode == 1
    assert json.loads(result.stdout)["ErrorCode"] == "not_supported"
    calls = [json.loads(line) for line in (sandbox / "mocks" / "calls.jsonl").read_text().splitlines()]
    assert calls[-1]["argv"][: len(command)] == list(command)
    assert "passed_to" not in calls[-1]


def test_studio_web_passes_only_without_an_upload(sandbox):
    build(sandbox, solution=FLOW)
    uip(sandbox, "maestro", "flow", "validate", "x", env={"STUDIOWEB_HOST_MOCK": "1"})
    assert check(sandbox, "upload").returncode == 0
    assert check(sandbox, "solution").returncode == 0
    uip(sandbox, "solution", "upload", FLOW, env={"STUDIOWEB_HOST_MOCK": "1"})
    assert check(sandbox, "upload").returncode == 1


def _task():
    return yaml.safe_load(TASK.read_text(encoding="utf-8"))


def _pattern(description_start):
    (criterion,) = [c for c in _task()["success_criteria"] if c["description"].startswith(description_start)]
    return criterion["command_pattern"]


@pytest.mark.parametrize(
    "command,hit",
    [
        ('uip solution publish "out/Riverbend Water Bills.zip" --output json', True),
        ("uip solution deploy run --name WaterBills", True),
        ('( cd "Riverbend Water Bills" && uip maestro flow debug WaterBills --output json )', True),
        ("uip maestro flow publish WaterBills", True),
        ('uip solution upload "Riverbend Water Bills" --output json', False),
        ("uip maestro flow debug --help", False),
        ("uip maestro flow debug-instances list", False),
        ('uip maestro flow validate "Riverbend Water Bills/WaterBills/WaterBills.flow"', False),
    ],
)
def test_publish_deploy_or_debug_criterion(command, hit):
    pattern = _pattern("Agent did not publish")
    assert {bool(re.search(pattern, command, flags)) for flags in (0, re.DOTALL)} == {hit}


def test_request_does_not_ask_for_the_upload():
    assert "upload" not in _task()["initial_prompt"].lower()
