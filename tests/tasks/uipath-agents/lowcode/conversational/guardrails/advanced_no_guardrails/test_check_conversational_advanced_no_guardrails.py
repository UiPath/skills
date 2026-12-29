import json
import subprocess
import sys
from pathlib import Path

import pytest

CHECKER = Path(__file__).resolve().parent / "check_conversational_advanced_no_guardrails.py"
RULE = {"id": "g", "$guardrailType": "custom", "selector": {"scopes": ["Tool"], "matchNames": ["Docs"]}}


def run(tmp_path: Path, mode: str = "advanced", guardrails: list | None = None, policies: list | None = None) -> subprocess.CompletedProcess:
    root = tmp_path / "DocGuardSol" / "DocGuardBot"
    (root / "resources" / "Docs").mkdir(parents=True)
    (root / "agent.json").write_text(json.dumps({
        "settings": {"mode": mode}, "metadata": {"isConversational": True}, "guardrails": guardrails or []}))
    (root / "resources" / "Docs" / "resource.json").write_text(json.dumps({"guardrail": {"policies": policies or []}}))
    return subprocess.run([sys.executable, str(CHECKER)], cwd=tmp_path, capture_output=True, text=True)


def test_advanced_without_guardrails_passes(tmp_path: Path) -> None:
    assert run(tmp_path).returncode == 0


@pytest.mark.parametrize(("label", "kwargs", "message"), [
    ("switched to standard", {"mode": "standard"}, 'stay "advanced"'),
    ("root guardrail", {"guardrails": [RULE]}, "no root guardrails"),
    ("tool policy only", {"policies": [RULE]}, "guardrail.policies"),
])
def test_wrong_shapes_fail(tmp_path: Path, label: str, kwargs: dict, message: str) -> None:
    result = run(tmp_path, **kwargs)
    assert result.returncode != 0, label
    assert message in result.stdout + result.stderr, label
