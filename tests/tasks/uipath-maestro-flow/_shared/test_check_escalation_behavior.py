"""Unit tests for ``check_escalation_behavior.py`` step 6 (the ticket on the standard branch)."""

import json
import os
import subprocess
import sys

import pytest

CHECKER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "check_escalation_behavior.py")

# Steps 1-5 satisfied: trigger, urgency+VIP routing into two branches, Slack, Outlook reply.
BASE_NODES = [
    {"id": "start", "type": "uipath.connector.trigger.uipath-microsoft-outlook365.email-received"},
    {"id": "classify", "type": "core.action.script", "inputs": {"script": "return {urgent: true, isVip: true};"}},
    {"id": "urgentVip", "type": "core.logic.decision", "inputs": {"expression": "$vars.classify.output.urgent && $vars.classify.output.isVip"}},
    {"id": "notify", "type": "uipath.connector.uipath-salesforce-slack.send-message-to-channel"},
    {"id": "reply", "type": "uipath.connector.uipath-microsoft-outlook365.reply-to-email"},
    {"id": "end", "type": "core.control.end"},
    {"id": "end2", "type": "core.control.end"},
]
EDGES = [
    {"sourceNodeId": "urgentVip", "sourcePort": "true", "targetNodeId": "notify"},
    {"sourceNodeId": "urgentVip", "sourcePort": "false", "targetNodeId": "standard"},
]


def _run(tmp_path, standard_node):
    project = tmp_path / "Sol" / "Proj"
    project.mkdir(parents=True)
    (project / "project.uiproj").write_text(json.dumps({"ProjectType": "Flow"}), encoding="utf-8")
    flow = {"nodes": BASE_NODES + [dict(standard_node, id="standard")], "edges": EDGES}
    (project / "new.flow").write_text(json.dumps(flow), encoding="utf-8")
    return subprocess.run([sys.executable, CHECKER], cwd=tmp_path, capture_output=True, text=True)


@pytest.mark.parametrize(
    "node",
    [
        {"type": "uipath.connector.uipath-atlassian-jira.create-issue"},
        {"type": "uipath.connector.uipath-zendesk-zendesk.create-ticket"},
        # The 2026-12-08 run: the user picked Action Center, so the ticket is a human task.
        {"type": "uipath.human-in-the-loop", "model": {"type": "bpmn:UserTask", "serviceType": "Actions.HITL"}},
        {"type": "uipath.human-in-the-loop.quick-form"},
    ],
)
def test_ticket_step_passes(tmp_path, node):
    result = _run(tmp_path, node)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    "node",
    [
        {"type": "core.action.script", "inputs": {"script": "return 'logged';"}},
        # Near miss: a script that only mentions the human-task node type is not one.
        {"type": "core.action.script", "inputs": {"script": "// TODO uipath.human-in-the-loop review"}},
        # Near misses: only the node's own type counts, with a dot boundary after the prefix.
        {"type": "core.action.script", "inputs": {"form": {"type": "uipath.human-in-the-loop"}}},
        {"type": "uipath.human-in-the-loopback"},
    ],
)
def test_no_ticket_step_fails(tmp_path, node):
    result = _run(tmp_path, node)
    assert result.returncode != 0
    assert "No support-ticket node" in result.stderr
