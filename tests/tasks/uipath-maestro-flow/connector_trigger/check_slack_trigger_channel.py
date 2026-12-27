#!/usr/bin/env python3
"""Slack channel-filtered start trigger: the emitted `.flow` carries the channel
in the compiled `inputs.detail.filterExpression`, the only filter the runtime
subscribes with, and in the designer's filter tree.

Modes:
    check_slack_trigger_channel.py node        message-posted Slack trigger node present
    check_slack_trigger_channel.py tree        tree has a channel Equals CHANNEL leaf
    check_slack_trigger_channel.py expression  filterExpression ANDs in `channel_id == 'CHANNEL'`
"""

from __future__ import annotations

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _shared.filter_expression import unmet_clauses  # noqa: E402
from _shared.flow_check import find_flow_files  # noqa: E402
from check_trigger_filter import _detail, _leaf_value, _leaves, _tree  # noqa: E402

FLOW_GLOB = "SlackChannelTrigger.flow"
NODE_PREFIX = "uipath.connector.trigger.uipath-salesforce-slack."
# Slack names a new channel message either way across its events.
MESSAGE_EVENTS = ("messageposted", "messagereceived")
CHANNEL = "C0123ABCDEF"
CHANNEL_CLAUSE = f"channel_id=='{CHANNEL}'"


def _fail(message: str) -> None:
    sys.exit(f"FAIL: {message}")


def _trigger_node() -> tuple[str, dict]:
    seen: list[str] = []
    found: list[tuple[str, dict]] = []
    for path in find_flow_files(flow_glob=FLOW_GLOB) or []:
        with open(path, encoding="utf-8") as handle:
            flow = json.load(handle)
        for node in flow.get("nodes", []):
            seen.append(str(node.get("type")))
            if str(node.get("type")).startswith(NODE_PREFIX):
                found.append((path, node))
    if not found:
        _fail(f"no {NODE_PREFIX}* node in {FLOW_GLOB} (node types: {sorted(set(seen))})")
    if len(found) > 1:
        _fail(f"{len(found)} Slack trigger nodes in {FLOW_GLOB} ({[node.get('id') for _, node in found]}): the flow must have exactly one")
    path, node = found[0]
    event = str(node.get("type"))[len(NODE_PREFIX):]
    if not any(e in re.sub(r"[^a-z]", "", event.lower()) for e in MESSAGE_EVENTS):
        _fail(f"Slack trigger '{node.get('id')}' in {path} is '{event}', not a message-posted event")
    return path, node


def check_node() -> None:
    path, node = _trigger_node()
    print(f"PASS: {path} has Slack trigger node '{node.get('id')}' ({node.get('type')})")


def check_tree() -> None:
    path, node = _trigger_node()
    tree = _tree(path, _detail(path, node))
    found = [(leaf.get("id"), leaf.get("operator"), _leaf_value(leaf)) for _, leaf in _leaves(tree)]
    if not any(
        "channel" in str(field).lower() and str(operator).lower() == "equals" and str(value) == CHANNEL
        for field, operator, value in found
    ):
        _fail(f"filter tree in {path} has no channel Equals {CHANNEL!r} leaf (leaves: {found})")
    print(f"PASS: {path} filter tree has a channel Equals {CHANNEL} leaf")


def check_expression() -> None:
    path, node = _trigger_node()
    expression = _detail(path, node).get("filterExpression")
    if not isinstance(expression, str) or not expression.strip():
        _fail(f"inputs.detail.filterExpression is empty in {path}: the trigger would fire on every channel")
    if unmet_clauses(expression, [CHANNEL_CLAUSE]):
        _fail(f"filterExpression {expression!r} in {path} does not enforce {CHANNEL_CLAUSE} (missing, negated or ORed)")
    print(f"PASS: {path} filterExpression selects the channel: {expression}")


def main() -> None:
    modes = {"node": check_node, "tree": check_tree, "expression": check_expression}
    if len(sys.argv) != 2 or sys.argv[1] not in modes:
        _fail(f"usage: check_slack_trigger_channel.py {{{'|'.join(modes)}}}")
    modes[sys.argv[1]]()


if __name__ == "__main__":
    main()
