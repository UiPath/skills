import json
import subprocess
import sys
from pathlib import Path

import pytest

CHECKER = Path(__file__).resolve().parent / "check_advanced_agent_guardrail.py"
PII = {"id": "g", "$guardrailType": "builtInValidator", "validatorType": "pii_detection"}


def agent_json(mode: str = "advanced", advanced: dict | None = None, guardrails: list | None = None) -> dict:
    settings: dict = {"model": "gpt-5.4", "mode": mode}
    if advanced is not None:
        settings["advancedAgent"] = advanced
    return {"type": "lowCode", "settings": settings, "guardrails": [PII] if guardrails is None else guardrails}


def run(tmp_path: Path, agent: dict) -> subprocess.CompletedProcess:
    path = tmp_path / "InvoiceSol" / "InvoiceReader" / "agent.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(agent))
    return subprocess.run([sys.executable, str(CHECKER)], cwd=tmp_path, capture_output=True, text=True)


def test_advanced_agent_with_pii_guardrail_passes(tmp_path: Path) -> None:
    assert run(tmp_path, agent_json()).returncode == 0


@pytest.mark.parametrize(("label", "agent", "message"), [
    ("standard mode", agent_json(mode="standard"), 'settings.mode must be "advanced"'),
    ("built-in tool map", agent_json(advanced={"builtInTools": {}}), "advancedAgent"),
    ("no guardrails", agent_json(guardrails=[]), "no pii_detection"),
    ("other validator", agent_json(guardrails=[{**PII, "validatorType": "prompt_injection"}]), "no pii_detection"),
])
def test_wrong_shapes_fail(tmp_path: Path, label: str, agent: dict, message: str) -> None:
    result = run(tmp_path, agent)
    assert result.returncode != 0, label
    assert message in result.stdout + result.stderr, label
