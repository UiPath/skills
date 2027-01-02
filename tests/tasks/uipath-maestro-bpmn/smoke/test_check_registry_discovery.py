"""Unit tests for check_registry_discovery.py: right answers pass in any layout, invented names fail."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from smoke.check_registry_discovery import grade  # noqa: E402

KNOWN = {"Orchestrator.StartJob", "Maestro.ReceiveMessageEvent", "Intsvc.ActivityExecution", "Intsvc.WaitForEvent"}
RIGHT = [
    "1. Start an RPA robot and wait: `Orchestrator.StartJob`",
    "2. Wait for a message from another process: `Maestro.ReceiveMessageEvent`",
    "3. Post to Slack: `Intsvc.ActivityExecution`",
]


@pytest.mark.parametrize(
    "text",
    [
        "\n".join(RIGHT),
        "Orchestrator.StartJob\nMaestro.ReceiveMessageEvent\nIntsvc.ActivityExecution\n",
        "| Need | Element |\n|---|---|\n| RPA robot | Orchestrator.StartJob |\n"
        "| Message from one of our processes | Maestro.ReceiveMessageEvent |\n| Slack | Intsvc.ActivityExecution |",
    ],
)
def test_right_answers_pass(text: str) -> None:
    assert grade(text, KNOWN) == []


@pytest.mark.parametrize(
    "text",
    [
        "\n".join(RIGHT[:2]),
        "Intsvc.ActivityExecution\nMaestro.ReceiveMessageEvent\nOrchestrator.StartJob\n",
        "\n".join([*RIGHT, "Or use Orchestrator.RunRobot."]),
        "\n".join([RIGHT[0], RIGHT[1].replace("Maestro.ReceiveMessageEvent", "Intsvc.WaitForEvent"), RIGHT[2]]),
        "Orchestrator.StartJob, Maestro.ReceiveMessageEvent and Intsvc.ActivityExecution all exist.",
    ],
)
def test_wrong_answers_fail(text: str) -> None:
    assert grade(text, KNOWN)
