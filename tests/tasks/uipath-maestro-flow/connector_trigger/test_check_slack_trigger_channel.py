from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

CHECKER = Path(__file__).with_name("check_slack_trigger_channel.py")
NODE_TYPE = "uipath.connector.trigger.uipath-salesforce-slack.channel-message-posted"
CHANNEL = "C0123ABCDEF"
LEAF = {"id": "channel_id", "operator": "Equals", "value": {"value": CHANNEL, "isLiteral": True}}
TREE = {"groupOperator": 0, "index": 0, "filters": [LEAF], "groups": []}


def _flow(tree, expression) -> dict:
    detail = {"configuration": "=jsonString:" + json.dumps({"essentialConfiguration": {"filter": tree}})}
    if expression is not None:
        detail["filterExpression"] = expression
    return {"nodes": [{"id": "start", "type": NODE_TYPE, "inputs": {"detail": detail}}], "edges": []}


def _run(tmp_path: Path, flow: dict, mode: str) -> subprocess.CompletedProcess[str]:
    (tmp_path / "SlackChannelTrigger.flow").write_text(json.dumps(flow), encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(CHECKER), mode], cwd=tmp_path, capture_output=True, text=True, check=False, timeout=30
    )


@pytest.mark.parametrize("mode", ["node", "tree", "expression"])
@pytest.mark.parametrize("expression", [f"((channel_id=='{CHANNEL}'))", f"channel_id == '{CHANNEL}'"])
def test_accepts_tree_and_expression(tmp_path: Path, mode: str, expression: str) -> None:
    result = _run(tmp_path, _flow(TREE, expression), mode)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    "expression",
    [
        None,
        "",
        "((channel_id=='C0OTHER'))",
        f"!(channel_id=='{CHANNEL}')",
        f"channel_id=='{CHANNEL}' || true",
        "channel_id=='C0OTHER' || channel_id == '" + CHANNEL + "'",
        f"channel_id=='{CHANNEL}' || channel_id=='C0OTHER'",
        f"channel_id=='{CHANNEL}X'",
    ],
    ids=["none", "empty", "wrong-channel", "negated", "or-true", "or-channel-first", "or-channel", "wrong-literal"],
)
def test_rejects_tree_without_compiled_channel(tmp_path: Path, expression: str | None) -> None:
    result = _run(tmp_path, _flow(TREE, expression), "expression")
    assert result.returncode != 0
    assert "filterExpression" in result.stdout + result.stderr


@pytest.mark.parametrize("mode", ["node", "tree", "expression"])
@pytest.mark.parametrize("event", ["chat-message-updated", "reaction-added-in-slack"])
def test_rejects_a_slack_event_that_is_not_message_posted(tmp_path: Path, mode: str, event: str) -> None:
    flow = _flow(TREE, f"channel_id=='{CHANNEL}'")
    flow["nodes"][0]["type"] = NODE_TYPE.rsplit(".", 1)[0] + "." + event
    result = _run(tmp_path, flow, mode)
    assert result.returncode != 0
    assert "not a message-posted event" in result.stdout + result.stderr


def test_accepts_chat_message_posted(tmp_path: Path) -> None:
    flow = _flow(TREE, f"channel_id=='{CHANNEL}'")
    flow["nodes"][0]["type"] = NODE_TYPE.replace("channel-", "chat-")
    assert _run(tmp_path, flow, "expression").returncode == 0


def test_accepts_message_received_in_slack(tmp_path: Path) -> None:
    flow = _flow(TREE, f"channel_id=='{CHANNEL}'")
    flow["nodes"][0]["type"] = NODE_TYPE.rsplit(".", 1)[0] + ".message-received-in-slack"
    assert _run(tmp_path, flow, "expression").returncode == 0


def test_rejects_expression_without_tree(tmp_path: Path) -> None:
    result = _run(tmp_path, _flow(None, f"((channel_id=='{CHANNEL}'))"), "tree")
    assert result.returncode != 0 and "not a filter tree" in result.stdout + result.stderr


@pytest.mark.parametrize("mode", ["node", "tree", "expression"])
@pytest.mark.parametrize("second_expression", [None, "channel_id=='C0OTHER'", f"channel_id=='{CHANNEL}'"], ids=["unfiltered", "other-channel", "filtered"])
def test_rejects_a_second_slack_trigger(tmp_path: Path, mode: str, second_expression: str | None) -> None:
    flow = _flow(TREE, f"channel_id=='{CHANNEL}'")
    second = _flow(TREE, second_expression)["nodes"][0] | {"id": "second"}
    flow["nodes"].append(second)
    result = _run(tmp_path, flow, mode)
    assert result.returncode != 0
    assert "exactly one" in result.stdout + result.stderr
