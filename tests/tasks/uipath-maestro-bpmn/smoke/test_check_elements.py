"""check_elements.py takes a step whose element says who does it, and refuses the rest."""

from __future__ import annotations

import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _shared.bpmn_check import NS  # noqa: E402
from smoke import check_elements  # noqa: E402

REGISTRY = {"Data": {"ExtensionTypes": [
    {"ExtensionType": "Actions.HITL"},
    {"ExtensionType": "Orchestrator.StartJob", "BpmnElement": "bpmn:ServiceTask"},
    {"ExtensionType": "Orchestrator.StartAgenticProcess", "BpmnElement": "bpmn:CallActivity"},
    {"ExtensionType": "Intsvc.ActivityExecution"},
    {"ExtensionType": "Intsvc.HttpExecution"},
    {"ExtensionType": "Maestro.CaseManagerPlaceholder"},
    {"ExtensionType": "BPMN.TimerTrigger", "BpmnElement": "bpmn:StartEvent"},
]}}
TAG = '<uipath:tags><uipath:tag key="unboundType">{}</uipath:tag></uipath:tags>'
ACTION = '<uipath:activity><uipath:type value="{}" /></uipath:activity>'
SETS = '<uipath:mapping><uipath:type value="BPMN.Variables" /><uipath:output name="x" var="x" /></uipath:mapping>'


def process(*steps: tuple[str, str]) -> str:
    spaces = " ".join(f'xmlns:{p}="{u}"' for p, u in NS.items() if p in ("bpmn", "uipath"))
    rows = "".join(f'<bpmn:{tag} id="S{i}" name="Do it"><bpmn:extensionElements>{inner}</bpmn:extensionElements></bpmn:{tag}>'
                   for i, (tag, inner) in enumerate(steps))
    return f'<bpmn:definitions {spaces}><bpmn:process id="P">{rows}</bpmn:process></bpmn:definitions>'


@pytest.fixture
def types(tmp_path: Path) -> set[str]:
    (tmp_path / "registry.json").write_text(json.dumps(REGISTRY), encoding="utf-8")
    return check_elements.offered(str(tmp_path / "registry.json"))


@pytest.mark.parametrize("step, says", [
    (("serviceTask", TAG.format("Orchestrator.StartJob")), None),
    (("callActivity", ACTION.format("Orchestrator.StartAgenticProcess")), None),
    (("scriptTask", ""), None),
    (("userTask", ""), None),
    (("task", SETS), None),
    (("task", ""), "plain box"),
    (("task", "<uipath:mapping />"), "plain box"),
    (("serviceTask", ACTION.format("Orchestrator.Invented")), "does not offer"),
    (("sendTask", TAG.format("Intsvc.HttpExecution")), "does not offer"),
    (("userTask", TAG.format("Maestro.CaseManagerPlaceholder")), "does not offer"),
    (("receiveTask", TAG.format("BPMN.TimerTrigger")), "does not offer"),
])
def test_a_step_says_who_or_what_does_it(types: set[str], step: tuple[str, str], says: str | None) -> None:
    wrong = check_elements.findings(ET.fromstring(process(step)), types, [])
    assert (says in wrong[0] if says else not wrong), wrong


def test_the_request_calls_for_a_robot(types: set[str]) -> None:
    root = ET.fromstring(process(("userTask", TAG.format("Actions.HITL"))))
    assert not check_elements.findings(root, types, ["Actions.HITL"])
    assert "calls for" in check_elements.findings(root, types, ["Orchestrator.StartJob"])[0]


def test_a_process_with_no_steps_fails(types: set[str]) -> None:
    assert check_elements.findings(ET.fromstring(process()), types, []) == ["the process has no steps"]


@pytest.mark.parametrize("folder, file", [("P", "P.bpmn"), ("P/P", "Process.bpmn")])
def test_it_finds_the_process(tmp_path: Path, folder: str, file: str) -> None:
    project = tmp_path / folder
    project.mkdir(parents=True)
    (project / "project.uiproj").write_text("{}", encoding="utf-8")
    (tmp_path / "registry.json").write_text(json.dumps(REGISTRY), encoding="utf-8")
    for step, code in ((("scriptTask", ""), 0), (("task", ""), 1)):
        (project / file).write_text(process(step), encoding="utf-8")
        done = subprocess.run([sys.executable, check_elements.__file__, "P", "--registry-json", "registry.json"],
                              cwd=tmp_path, capture_output=True, text=True)
        assert done.returncode == code, done.stdout + done.stderr


def test_a_silent_cli_fails_with_a_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    def run(cmd, timeout, **_):
        raise subprocess.TimeoutExpired(cmd, timeout)

    monkeypatch.setattr(check_elements.shutil, "which", lambda _: "uip")
    monkeypatch.setattr(check_elements.subprocess, "run", run)
    with pytest.raises(SystemExit, match="did not answer"):
        check_elements.offered()
