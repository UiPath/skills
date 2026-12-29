import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
CHECKER = HERE / "check_advanced_agent_guardrail.py"
FIXTURE = HERE.parent / "_fixtures" / "ContractIntakeAdvancedSolution"
PII = {
    "id": "11111111-2222-4333-8444-555555555555",
    "$guardrailType": "builtInValidator",
    "validatorType": "pii_detection",
    "selector": {"scopes": ["Agent", "Llm"]},
    "action": {"$actionType": "block", "reason": "PII detected."},
    "validatorParameters": [{"$parameterType": "enum-list", "id": "entities", "value": ["Email"]}],
}


def run(tmp_path: Path, mutate=None, guardrail: dict | None = PII) -> subprocess.CompletedProcess:
    shutil.copytree(FIXTURE, tmp_path, dirs_exist_ok=True)
    path = tmp_path / "ContractIntakeSolution" / "ContractIntakeAgent" / "agent.json"
    agent = json.loads(path.read_text())
    agent["guardrails"] = [] if guardrail is None else [guardrail]
    if mutate:
        mutate(tmp_path, agent)
    path.write_text(json.dumps(agent))
    return subprocess.run([sys.executable, str(CHECKER)], cwd=tmp_path, capture_output=True, text=True)


def with_(**changes) -> dict:
    g = copy.deepcopy(PII)
    g.update(changes)
    return g


def test_fixture_is_advanced_without_guardrails() -> None:
    agent = json.loads((FIXTURE / "ContractIntakeSolution" / "ContractIntakeAgent" / "agent.json").read_text())
    assert agent["settings"]["mode"] == "advanced"
    assert agent["guardrails"] == []


def test_llm_scoped_pii_block_passes(tmp_path: Path) -> None:
    result = run(tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(("label", "kwargs", "message"), [
    ("no guardrail", {"guardrail": None}, "no pii_detection"),
    ("agent scope only", {"guardrail": with_(selector={"scopes": ["Agent"]})}, '"Llm"'),
    ("log action", {"guardrail": with_(action={"$actionType": "log"})}, '"block"'),
    ("no email", {"guardrail": with_(validatorParameters=[{"id": "entities", "value": ["PhoneNumber"]}])}, '"Email"'),
    ("standard mode", {"mutate": lambda _, a: a["settings"].update(mode="standard")}, 'stay "advanced"'),
    ("tool removed", {"mutate": lambda root, _: shutil.rmtree(
        root / "ContractIntakeSolution" / "ContractIntakeAgent" / "resources" / "Analyze Files")}, "Analyze Files"),
])
def test_wrong_shapes_fail(tmp_path: Path, label: str, kwargs: dict, message: str) -> None:
    result = run(tmp_path, **kwargs)
    assert result.returncode != 0, label
    assert message in result.stdout + result.stderr, label
