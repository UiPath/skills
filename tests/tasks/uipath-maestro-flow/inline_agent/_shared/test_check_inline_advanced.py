import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

CHECKER = Path(__file__).resolve().parent / "check_inline_advanced.py"
AGENT_ID = "11111111-2222-4333-8444-555555555555"
READ_ONLY = {
    "ls": True, "read_file": True, "write_file": False, "edit_file": False,
    "delete": False, "glob": True, "grep": True, "eval": False,
}


def agent_json(tools: dict | None, mode: str = "advanced", guardrails: list | None = None) -> dict:
    settings: dict = {"model": "gpt-5.4", "mode": mode}
    if tools is not None:
        settings["advancedAgent"] = {"builtInTools": {k: {"enabled": v} for k, v in tools.items()}}
    return {
        "type": "lowCode",
        "projectId": AGENT_ID,
        "settings": settings,
        "guardrails": guardrails or [],
        "messages": [{"role": "system", "content": "Read the invoice."}, {"role": "user", "content": "{{input.text}}"}],
    }


def with_entry(tools: dict, name: str, entry: object) -> dict:
    agent = agent_json(tools)
    agent["settings"]["advancedAgent"]["builtInTools"][name] = entry
    return agent


def run(tmp_path: Path, agent: dict) -> subprocess.CompletedProcess:
    project = tmp_path / "InvoiceReaderSol" / "InvoiceReaderFlow"
    (project / AGENT_ID).mkdir(parents=True)
    (project / "InvoiceReaderFlow.flow").write_text(json.dumps(
        {"nodes": [{"id": "read", "type": "uipath.agent.autonomous", "inputs": {"source": AGENT_ID}}]}))
    (project / AGENT_ID / "agent.json").write_text(json.dumps(agent))
    return subprocess.run([sys.executable, str(CHECKER)], cwd=tmp_path, capture_output=True, text=True)


def test_read_only_map_passes(tmp_path: Path) -> None:
    assert run(tmp_path, agent_json(READ_ONLY)).returncode == 0


def test_stricter_map_without_listing_or_search_passes(tmp_path: Path) -> None:
    tools = {**READ_ONLY, "ls": False, "glob": False, "grep": False, "eval": True}
    assert run(tmp_path, agent_json(tools)).returncode == 0


@pytest.mark.parametrize(("label", "agent", "message"), [
    ("standard mode", agent_json(READ_ONLY, mode="standard"), "settings.mode must be 'advanced'"),
    ("no map", agent_json(None), "no settings.advancedAgent.builtInTools"),
    ("partial map", agent_json({"read_file": True, "ls": True}), "exactly the eight tools"),
    ("extra task entry", agent_json({**READ_ONLY, "task": True}), "exactly the eight tools"),
    ("write_file on", agent_json({**READ_ONLY, "write_file": True}), "write_file must be off"),
    ("edit_file on", agent_json({**READ_ONLY, "edit_file": True}), "edit_file must be off"),
    ("delete on", agent_json({**READ_ONLY, "delete": True}), "delete must be off"),
    ("read_file off", agent_json({**READ_ONLY, "read_file": False}), "read_file must be on"),
    ("guardrails", agent_json(READ_ONLY, guardrails=[{"id": "g"}]), "must not have guardrails"),
    ("non-boolean enabled", with_entry(READ_ONLY, "write_file", {"enabled": "false"}), "must be a boolean"),
])
def test_wrong_shapes_fail(tmp_path: Path, label: str, agent: dict, message: str) -> None:
    result = run(tmp_path, copy.deepcopy(agent))
    assert result.returncode != 0, label
    assert message in result.stdout + result.stderr, label
