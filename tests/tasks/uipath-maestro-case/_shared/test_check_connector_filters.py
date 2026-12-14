"""check_connector_filters reads the compiled expression only from the node's `body` input row."""

from __future__ import annotations

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import check_connector_filters as grader  # noqa: E402

SLACK_EXPRESSION = "channel_id == 'C0123ABCDEF'"
OUTLOOK_EXPRESSION = "parentFolderId == 'AAMkADInbox=' && contains(subject,'TestWaitFor')"
SLACK_KEY = "uipath-salesforce-slack"
OUTLOOK_KEY = "uipath-microsoft-outlook365"
CONNECTION_ID = "75dfafb4-3717-470c-a5f6-bdc144757a67"


@pytest.fixture(autouse=True)
def inbox(monkeypatch) -> list[str]:
    """Stands in for the live MailFolder listing; records the connection ids it was asked about."""
    asked: list[str] = []

    def lookup(connection_id: str, env=None, deadline=None) -> list[str]:
        asked.append(connection_id)
        if not connection_id:
            sys.exit("FAIL: the node has no bound Outlook connection")
        return ["AAMkADInbox="]

    monkeypatch.setattr(grader, "inbox_folder_ids", lookup)
    return asked


def body_row(expression: str | None, as_string: bool = False) -> dict:
    """The compiled shape: a filter lives in `body.filters.expression`; no filter leaves an empty `value`."""
    if expression is None:
        return {"name": "body", "value": ""}
    body = {"filters": {"expression": expression}}
    return {"name": "body", "type": "json", "target": "body", "body": json.dumps(body) if as_string else body}


def other_row(expression: str) -> dict:
    return {"name": "queryParameters", "type": "json", "target": "queryParameters", "body": {"filters": {"expression": expression}}}


def context(connector: str, expression: str | None, operation: str | None = None) -> list[dict]:
    metadata = json.dumps({"filters": {"expression": expression}}) if expression else ""
    rows = [{"name": "connectorKey", "value": connector, "metadata": metadata}]
    return rows + [{"name": "operation", "value": operation}] if operation else rows


def trigger(
    rows: list[dict],
    connector: str = SLACK_KEY,
    node_type: str = "uipath.case.trigger",
    bag_key: str = "inputs",
    stray: str | None = None,
    operation: str = "CHANNEL_MESSAGE_POSTED",
) -> dict:
    bag = {"serviceType": "Intsvc.EventTrigger", "context": context(connector, stray, operation), "inputs": rows}
    return {"id": "trigger_1", "type": node_type, "data": {bag_key: bag}}


def wait(
    rows: list[dict],
    stray: str | None = None,
    connector: str = OUTLOOK_KEY,
    connection: list[dict] | None = None,
    operation: str | None = "EMAIL_RECEIVED",
) -> dict:
    conditions = [{"rules": [{"rule": "current-stage-entered", "expression": stray}]}] if stray else []
    connection = [{"name": "resourceKey", "value": CONNECTION_ID}] if connection is None else connection
    return {
        "type": "wait-for-connector",
        "data": {"serviceType": "Intsvc.WaitForEvent", "context": context(connector, stray, operation) + connection, "inputs": rows},
        "entryConditions": conditions,
    }


def plan(trigger_node: dict | None = None, task: dict | None = None, *more: dict) -> dict:
    tasks = [[t] for t in (task, *more) if t]
    stage = {"type": "case-management:Stage", "data": {"tasks": tasks}}
    return {"nodes": [n for n in (trigger_node, stage) if n]}


def fails(run) -> None:
    with pytest.raises(SystemExit) as exit_:
        run()
    assert "FAIL" in str(exit_.value)


@pytest.mark.parametrize("as_string", [True, False])
@pytest.mark.parametrize(
    ("node_type", "bag_key"),
    [("uipath.case.trigger", "inputs"), ("case-management:Trigger", "uipath")],
    ids=["v32", "legacy"],
)
def test_trigger_passes_with_channel_expression(as_string, node_type, bag_key) -> None:
    node = trigger([body_row(SLACK_EXPRESSION, as_string)], node_type=node_type, bag_key=bag_key)
    grader.check_trigger(plan(node))


def test_trigger_accepts_a_jsonstring_body() -> None:
    row = body_row(SLACK_EXPRESSION)
    row["body"] = "=jsonString:" + json.dumps(row["body"])
    grader.check_trigger(plan(trigger([row])))


@pytest.mark.parametrize(
    "expression",
    [
        "channel_id == 'C0OTHER'",
        "channel_id == 'C0123ABCDEFX'",
        "!(channel_id == 'C0123ABCDEF')",
        "not channel_id == 'C0123ABCDEF'",
        "channel_id == 'C0123ABCDEF' || true",
        "channel_id == 'C0123ABCDEF' || channel_id == 'C0OTHER'",
        "channel_id == 'C0OTHER' || channel_id == 'C0123ABCDEF'",
        "",
    ],
)
def test_trigger_fails_when_the_expression_does_not_enforce_the_channel(expression) -> None:
    fails(lambda: grader.check_trigger(plan(trigger([body_row(expression)]))))


@pytest.mark.parametrize("operation", ["CHAT_MESSAGE_UPDATED", "REACTION_ADDED_IN_SLACK"])
def test_trigger_fails_for_a_slack_event_that_is_not_message_posted(operation) -> None:
    fails(lambda: grader.check_trigger(plan(trigger([body_row(SLACK_EXPRESSION)], operation=operation))))
    both = plan(trigger([body_row(SLACK_EXPRESSION)]), None)
    both["nodes"].insert(0, trigger([body_row(SLACK_EXPRESSION)], operation=operation))
    fails(lambda: grader.check_trigger(both))


@pytest.mark.parametrize("operation", ["SLACK_EVENT_MESSAGE", "chat-message-posted", "Channel message posted"])
def test_trigger_accepts_other_message_posted_spellings(operation) -> None:
    grader.check_trigger(plan(trigger([body_row(SLACK_EXPRESSION)], operation=operation)))


@pytest.mark.parametrize(
    "node",
    [
        trigger([body_row(None)]),
        trigger([]),
        trigger([body_row(SLACK_EXPRESSION)], connector=OUTLOOK_KEY),
        trigger([body_row(None)], stray=SLACK_EXPRESSION),
        trigger([body_row(None), other_row(SLACK_EXPRESSION)]),
        trigger([body_row(None)], bag_key="uipath", node_type="case-management:Trigger", stray=SLACK_EXPRESSION),
    ],
    ids=["empty-body", "no-rows", "other-connector", "expression-in-context-metadata", "expression-in-other-row", "legacy-context-metadata"],
)
def test_trigger_fails(node) -> None:
    fails(lambda: grader.check_trigger(plan(node)))


def test_trigger_fails_without_a_trigger() -> None:
    fails(lambda: grader.check_trigger(plan()))


@pytest.mark.parametrize("as_string", [True, False])
def test_wait_passes_with_subject_expression(as_string) -> None:
    grader.check_wait(plan(task=wait([body_row(OUTLOOK_EXPRESSION, as_string)])))


def test_wait_lists_the_inbox_of_the_bound_connection(inbox) -> None:
    grader.check_wait(plan(task=wait([body_row(OUTLOOK_EXPRESSION)])))
    assert inbox == [CONNECTION_ID]


def test_wait_resolves_the_connection_through_the_plan_bindings(inbox) -> None:
    task = wait([body_row(OUTLOOK_EXPRESSION)], connection=[{"name": "connection", "value": "=bindings.b1"}])
    bindings = [
        {"id": "b0", "propertyAttribute": "folderKey", "resourceKey": "folder"},
        {"id": "b1", "propertyAttribute": "ConnectionId", "resourceKey": CONNECTION_ID},
    ]
    grader.check_wait({**plan(task=task), "bindings": bindings})
    assert inbox == [CONNECTION_ID]


@pytest.mark.parametrize(
    "connection",
    [[], [{"name": "connection", "value": "=bindings.gone"}]],
    ids=["no-connection", "dangling-binding"],
)
def test_wait_fails_without_a_resolvable_connection(connection) -> None:
    fails(lambda: grader.check_wait(plan(task=wait([body_row(OUTLOOK_EXPRESSION)], connection=connection))))


def test_wait_fails_when_the_folder_is_not_the_inbox() -> None:
    other_folder = "parentFolderId == 'AAMkADDrafts=' && contains(subject,'TestWaitFor')"
    fails(lambda: grader.check_wait(plan(task=wait([body_row(other_folder)]))))


def test_wait_fails_when_the_inbox_lookup_fails(monkeypatch) -> None:
    def broken(connection_id: str, env=None, deadline=None) -> list[str]:
        sys.exit("FAIL: `uip is resources run list` exited 1")

    monkeypatch.setattr(grader, "inbox_folder_ids", broken)
    fails(lambda: grader.check_wait(plan(task=wait([body_row(OUTLOOK_EXPRESSION)]))))


@pytest.mark.parametrize(
    "expression",
    [
        "parentFolderId == 'AAMkADInbox=' && contains(subject,'Other')",
        "parentFolderId == 'AAMkADInbox=' && !contains(subject,'TestWaitFor')",
        "parentFolderId == 'AAMkADInbox=' && contains(subject,'TestWaitFor') || true",
        "parentFolderId == 'AAMkADInbox=' && contains(subject,'TestWaitFor') || contains(subject,'Other')",
        "contains(subject,'TestWaitFor')",
        "parentFolderId == 'AAMkADInbox='",
        "!(parentFolderId == 'AAMkADInbox=') && contains(subject,'TestWaitFor')",
        "parentFolderId == 'AAMkADInbox=' || contains(subject,'TestWaitFor')",
        "",
    ],
    ids=["wrong-subject", "negated-subject", "or-true", "or-subject", "subject-only", "folder-only", "negated-folder", "or-folder", "empty"],
)
def test_wait_fails_when_the_expression_does_not_enforce_the_inbox_and_subject(expression) -> None:
    fails(lambda: grader.check_wait(plan(task=wait([body_row(expression)]))))


@pytest.mark.parametrize(
    "task",
    [
        wait([body_row(None)]),
        wait([]),
        wait([body_row(None)], stray=OUTLOOK_EXPRESSION),
        wait([body_row(None), other_row(OUTLOOK_EXPRESSION)]),
        wait([body_row(OUTLOOK_EXPRESSION)], connector=SLACK_KEY),
    ],
    ids=["empty-body", "no-rows", "expression-in-context-metadata-and-conditions", "expression-in-other-row", "other-connector"],
)
def test_wait_fails(task) -> None:
    fails(lambda: grader.check_wait(plan(task=task)))


def test_wait_fails_without_a_wait_task() -> None:
    fails(lambda: grader.check_wait(plan()))


def mention_elsewhere(node: dict, bag: dict, connector: str) -> dict:
    bag["context"][0]["metadata"] = json.dumps({"note": connector})
    node["description"] = connector
    return node


def test_trigger_fails_when_the_connector_key_is_only_mentioned_elsewhere() -> None:
    node = trigger([body_row(SLACK_EXPRESSION)], connector=OUTLOOK_KEY)
    node = mention_elsewhere(node, node["data"]["inputs"], SLACK_KEY)
    fails(lambda: grader.check_trigger(plan(node)))


def test_wait_fails_when_the_connector_key_is_only_mentioned_elsewhere() -> None:
    task = wait([body_row(OUTLOOK_EXPRESSION)], connector=SLACK_KEY)
    task = mention_elsewhere(task, task["data"], OUTLOOK_KEY)
    fails(lambda: grader.check_wait(plan(task=task)))


@pytest.mark.parametrize("unfiltered", [[body_row(None)], [], [body_row("channel_id == 'C0OTHER'")]], ids=["empty-body", "no-rows", "wrong-channel"])
def test_trigger_fails_when_one_slack_trigger_is_filtered_and_another_is_not(unfiltered) -> None:
    filtered = trigger([body_row(SLACK_EXPRESSION)])
    other = trigger(unfiltered)
    fails(lambda: grader.check_trigger({"nodes": [filtered, other]}))
    fails(lambda: grader.check_trigger({"nodes": [other, filtered]}))


def test_trigger_passes_when_every_slack_trigger_is_filtered() -> None:
    grader.check_trigger({"nodes": [trigger([body_row(SLACK_EXPRESSION)]), trigger([body_row(SLACK_EXPRESSION, True)])]})


@pytest.mark.parametrize("unfiltered", [wait([body_row(None)]), wait([body_row("contains(subject,'Other')")])], ids=["empty-body", "wrong-subject"])
def test_wait_fails_when_one_wait_is_filtered_and_another_is_not(unfiltered) -> None:
    filtered = wait([body_row(OUTLOOK_EXPRESSION)])
    fails(lambda: grader.check_wait(plan(None, filtered, unfiltered)))
    fails(lambda: grader.check_wait(plan(None, unfiltered, filtered)))


def test_wait_passes_when_every_wait_is_filtered() -> None:
    grader.check_wait(plan(None, wait([body_row(OUTLOOK_EXPRESSION)]), wait([body_row(OUTLOOK_EXPRESSION, True)])))


def test_wait_lists_the_inbox_once_per_connection(inbox) -> None:
    grader.check_wait(plan(None, wait([body_row(OUTLOOK_EXPRESSION)]), wait([body_row(OUTLOOK_EXPRESSION, True)])))
    assert inbox == [CONNECTION_ID]


def test_wait_lists_the_inbox_of_each_connection(inbox) -> None:
    other = [{"name": "resourceKey", "value": "other-connection"}]
    grader.check_wait(plan(None, wait([body_row(OUTLOOK_EXPRESSION)]), wait([body_row(OUTLOOK_EXPRESSION)], connection=other)))
    assert inbox == [CONNECTION_ID, "other-connection"]


def test_wait_passes_one_deadline_to_every_lookup(monkeypatch) -> None:
    deadlines: list[object] = []

    def lookup(connection_id: str, env=None, deadline=None) -> list[str]:
        deadlines.append(deadline)
        return ["AAMkADInbox="]

    monkeypatch.setattr(grader, "inbox_folder_ids", lookup)
    other = [{"name": "resourceKey", "value": "other-connection"}]
    grader.check_wait(plan(None, wait([body_row(OUTLOOK_EXPRESSION)]), wait([body_row(OUTLOOK_EXPRESSION)], connection=other)), 123.0)
    assert deadlines == [123.0, 123.0]


@pytest.mark.parametrize("operation", ["email-received", "EmailReceived"])
def test_wait_accepts_other_email_received_spellings(operation) -> None:
    grader.check_wait(plan(task=wait([body_row(OUTLOOK_EXPRESSION)], operation=operation)))


@pytest.mark.parametrize("operation", ["EMAIL_SENT", None], ids=["email-sent", "no-operation"])
def test_wait_fails_when_the_wait_is_not_email_received(inbox, operation) -> None:
    fails(lambda: grader.check_wait(plan(task=wait([body_row(OUTLOOK_EXPRESSION)], operation=operation))))
    assert inbox == []


def test_wait_fails_when_a_wrong_event_sits_beside_a_correct_wait() -> None:
    correct = wait([body_row(OUTLOOK_EXPRESSION)])
    wrong = wait([body_row(OUTLOOK_EXPRESSION)], operation="EMAIL_SENT")
    fails(lambda: grader.check_wait(plan(None, correct, wrong)))


def wait_rule(
    rows: list[dict],
    connector: str = OUTLOOK_KEY,
    operation: str | None = "EMAIL_RECEIVED",
    connection: list[dict] | None = None,
) -> dict:
    connection = [{"name": "resourceKey", "value": CONNECTION_ID}] if connection is None else connection
    bag = {"serviceType": "Intsvc.WaitForEvent", "context": context(connector, None, operation) + connection, "inputs": rows}
    return {"rule": "wait-for-connector", "id": "Rule_1", "uipath": bag}


def conditions(rule: dict) -> list[dict]:
    return [{"id": "Condition_1", "rules": [[rule]]}]


def rule_plan(rule: dict, where: str) -> dict:
    """A plan whose only wait is `rule`, placed in the entry/exit conditions of a stage or task, or the case exit rules."""
    task = {"type": "process", "data": {}}
    stage = {"type": "case-management:Stage", "data": {"tasks": [[task]]}}
    case = {"nodes": [stage], "metadata": {}}
    if where == "stage-entry":
        stage["data"]["entryConditions"] = conditions(rule)
    elif where == "stage-exit":
        stage["data"]["exitConditions"] = conditions(rule)
    elif where == "task-entry":
        task["entryConditions"] = conditions(rule)
    else:
        case["metadata"]["caseExitRules"] = conditions(rule)
    return case


RULE_PLACES = ["stage-entry", "stage-exit", "task-entry", "case-exit"]


@pytest.mark.parametrize("where", RULE_PLACES)
def test_wait_rule_passes_with_inbox_and_subject_expression(where) -> None:
    grader.check_wait(rule_plan(wait_rule([body_row(OUTLOOK_EXPRESSION)]), where))


@pytest.mark.parametrize("where", RULE_PLACES)
def test_wait_rule_fails_without_the_expression(where) -> None:
    fails(lambda: grader.check_wait(rule_plan(wait_rule([body_row(None)]), where)))


def test_wait_fails_when_a_rule_is_unfiltered_beside_a_filtered_task() -> None:
    case = plan(task=wait([body_row(OUTLOOK_EXPRESSION)]))
    case["nodes"][0]["data"]["exitConditions"] = conditions(wait_rule([body_row(None)]))
    fails(lambda: grader.check_wait(case))


def test_wait_rule_fails_for_another_event() -> None:
    fails(lambda: grader.check_wait(rule_plan(wait_rule([body_row(OUTLOOK_EXPRESSION)], operation="EMAIL_SENT"), "stage-entry")))


def test_wait_ignores_a_wait_rule_of_another_connector() -> None:
    case = plan(task=wait([body_row(OUTLOOK_EXPRESSION)]))
    case["nodes"][0]["data"]["exitConditions"] = conditions(wait_rule([body_row(None)], connector=SLACK_KEY))
    grader.check_wait(case)
