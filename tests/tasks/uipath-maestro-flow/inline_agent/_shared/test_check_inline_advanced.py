import json
import subprocess
import sys
from pathlib import Path

import pytest

CHECKER = Path(__file__).resolve().parent / "check_inline_advanced.py"
AGENT_ID = "11111111-2222-4333-8444-555555555555"
MAP = {"builtInTools": {"ls": {"enabled": True}}}


def agent_json(mode: str = "advanced", advanced: dict | None = None, guardrails: list | None = None) -> dict:
    settings: dict = {"model": "gpt-5.4", "mode": mode}
    if advanced is not None:
        settings["advancedAgent"] = advanced
    return {
        "type": "lowCode",
        "projectId": AGENT_ID,
        "settings": settings,
        "guardrails": guardrails or [],
        "messages": [{"role": "system", "content": "Read the invoice."}, {"role": "user", "content": "{{input.text}}"}],
    }


def run(tmp_path: Path, agent: dict) -> subprocess.CompletedProcess:
    project = tmp_path / "InvoiceReaderSol" / "InvoiceReaderFlow"
    (project / AGENT_ID).mkdir(parents=True)
    (project / "InvoiceReaderFlow.flow").write_text(json.dumps(
        {"nodes": [{"id": "read", "type": "uipath.agent.autonomous", "inputs": {"source": AGENT_ID}}]}))
    (project / AGENT_ID / "agent.json").write_text(json.dumps(agent))
    return subprocess.run([sys.executable, str(CHECKER)], cwd=tmp_path, capture_output=True, text=True)


def test_advanced_agent_passes(tmp_path: Path) -> None:
    assert run(tmp_path, agent_json()).returncode == 0


def test_advanced_agent_with_guardrails_passes(tmp_path: Path) -> None:
    assert run(tmp_path, agent_json(guardrails=[{"id": "g"}])).returncode == 0


@pytest.mark.parametrize(("label", "agent", "message"), [
    ("standard mode", agent_json(mode="standard"), "settings.mode must be 'advanced'"),
    ("built-in tool map", agent_json(advanced=MAP), "advancedAgent"),
])
def test_wrong_shapes_fail(tmp_path: Path, label: str, agent: dict, message: str) -> None:
    result = run(tmp_path, agent)
    assert result.returncode != 0, label
    assert message in result.stdout + result.stderr, label
