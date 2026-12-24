"""ChannelFilterCase: connector event filters reach the compiled `body.filters.expression`.

The runtime reads only that expression. A filter tree, or a payload condition left
out of the expression, subscribes to every event while `validate` still passes.

Modes:
    check_connector_filters.py trigger   Slack event trigger selects channel_id C0123ABCDEF
    check_connector_filters.py wait      Outlook email-received wait-for-connector task or rule filters the Inbox and subject contains 'TestWaitFor'

The wait must name the live Inbox folder id, listed from the task's bound connection
(`resourceKey`, or `connection` through the plan's bindings), not just any folder id.

Only the `body` row of the node's `inputs` list is read: the trigger's `data.inputs`
(`data.uipath` on the legacy trigger), the task's `data`, or a rule's `uipath`. A
wait-for-connector rule sits in a stage's entry or exit conditions, a task's entry
conditions, or `metadata.caseExitRules`. Its `body` is an object or
a JSON string, and the expression must AND in the required clause (no `||`, `!` or `not`).
Every matching node must do so: one unfiltered node still matches every event.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Callable

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.case_check import find_triggers, iter_tasks, read_caseplan  # noqa: E402
from _shared.filter_expression import unmet_clauses  # noqa: E402
from _shared.outlook_inbox import inbox_clause, inbox_folder_ids, start_deadline  # noqa: E402

CHANNEL = "C0123ABCDEF"
SUBJECT = "TestWaitFor"
# Slack names a new channel message either way across its events. BPMN and Case write the
# operation as the Integration Service event operation (message-received-in-slack: SLACK_EVENT_MESSAGE).
MESSAGE_EVENTS = ("messageposted", "messagereceived", "slackeventmessage")
CHANNEL_CLAUSE = f"channel_id=='{CHANNEL}'"
SUBJECT_CLAUSE = f"contains(subject,'{SUBJECT}')"


def _json_value(value: object) -> object:
    if isinstance(value, str):
        text = value.strip()
        if text.startswith("=jsonString:"):
            text = text[len("=jsonString:"):]
        if text.startswith("{"):
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                return value
    return value


def body_expressions(bag: object) -> list[str]:
    """The `filters.expression` of each `body` row in `bag.inputs`; other rows and fields are ignored."""
    rows = bag.get("inputs") if isinstance(bag, dict) else None
    found: list[str] = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict) or "body" not in (row.get("name"), row.get("target")):
            continue
        body = _json_value(row["body"] if "body" in row else row.get("value"))
        filters = _json_value(body.get("filters")) if isinstance(body, dict) else None
        if isinstance(filters, dict) and isinstance(filters.get("expression"), str):
            found.append(filters["expression"])
    return found


def trigger_bag(trigger: dict) -> object:
    data = trigger.get("data") or {}
    return data.get("inputs") or data.get("uipath")


def uses_connector(bag: object, connector_key: str) -> bool:
    """True when the bag's `connectorKey` context row names the connector; mentions elsewhere do not count."""
    rows = bag.get("context") if isinstance(bag, dict) else None
    return any(isinstance(row, dict) and row.get("name") == "connectorKey" and row.get("value") == connector_key for row in rows or [])


def context_value(bag: object, name: str) -> str:
    rows = bag.get("context") if isinstance(bag, dict) else None
    value = next((row.get("value") for row in rows or [] if isinstance(row, dict) and row.get("name") == name), "")
    return value.strip() if isinstance(value, str) else ""


def connection_id(plan: dict, bag: object) -> str:
    """The connection id a task is bound to: its `resourceKey`, else its `connection` binding resolved through the plan's bindings."""
    if direct := context_value(bag, "resourceKey"):
        return direct
    reference = context_value(bag, "connection") or (str(bag.get("connectionId") or "") if isinstance(bag, dict) else "")
    match = re.fullmatch(r"=bindings\.(\w+)", reference)
    if not match:
        return reference
    for binding in plan.get("bindings") or []:
        if isinstance(binding, dict) and binding.get("id") == match.group(1) and binding.get("propertyAttribute") == "ConnectionId":
            return str(binding.get("resourceKey") or "")
    return ""


def iter_wait_rules(plan: dict):
    """Yield every wait-for-connector rule in stage and task entry conditions, stage exit conditions and the case exit rules."""

    def in_conditions(conditions: object):
        for condition in conditions if isinstance(conditions, list) else []:
            groups = condition.get("rules") if isinstance(condition, dict) else None
            for group in groups if isinstance(groups, list) else []:
                for rule in group if isinstance(group, list) else [group]:
                    if isinstance(rule, dict) and rule.get("rule") == "wait-for-connector":
                        yield rule

    for node in plan.get("nodes") or []:
        data = node.get("data") if isinstance(node, dict) else None
        if not isinstance(data, dict):
            continue
        yield from in_conditions(data.get("entryConditions"))
        yield from in_conditions(data.get("exitConditions"))
    for task in iter_tasks(plan):
        yield from in_conditions(task.get("entryConditions"))
    metadata = plan.get("metadata")
    yield from in_conditions(metadata.get("caseExitRules") if isinstance(metadata, dict) else None)


def fail(message: str) -> None:
    sys.exit(f"FAIL: {message}")


def check(bags: list[object], required: Callable[[object], list[str | re.Pattern[str]]], what: str) -> None:
    if not bags:
        fail(f"no {what} in the case plan")
    for bag in bags:
        clauses = required(bag)
        seen = body_expressions(bag)
        if not any(not unmet_clauses(e, clauses) for e in seen):
            wanted = ", ".join(c if isinstance(c, str) else c.pattern for c in clauses)
            fail(
                f"a {what}'s body input has no filters.expression that enforces {wanted} (expressions found: {seen}): "
                "the runtime reads only that expression, so it would match every event"
            )
    print(f"OK: every {what} carries its filter in filters.expression")


def is_message_posted(trigger: dict) -> bool:
    """The event name sits in the context `operation`/`objectName` (spelling varies), else somewhere in the node."""
    bag = trigger_bag(trigger)
    names = [context_value(bag, "operation"), context_value(bag, "objectName")]
    text = " ".join(n for n in names if n) or json.dumps(trigger)
    return any(e in re.sub(r"[^a-z]", "", text.lower()) for e in MESSAGE_EVENTS)


def check_trigger(plan: dict) -> None:
    slack = [t for t in find_triggers(plan) if uses_connector(trigger_bag(t), "uipath-salesforce-slack")]
    other = [str(t.get("id")) for t in slack if not is_message_posted(t)]
    if other:
        fail(f"Slack event trigger(s) {', '.join(other)} in the case plan are not a message-posted event")
    check([trigger_bag(t) for t in slack], lambda _: [CHANNEL_CLAUSE], "Slack event trigger")


def is_email_received(bag: object) -> bool:
    return re.sub(r"[^a-z]", "", context_value(bag, "operation").lower()) == "emailreceived"


def check_wait(plan: dict, deadline: float | None = None) -> None:
    """Every Outlook wait, task or rule, must filter the Inbox; each connection's Inbox is listed once, all within the grader-wide `deadline`."""
    deadline = start_deadline() if deadline is None else deadline
    inbox_ids: dict[str, list[str]] = {}

    def required(bag: object) -> list[str | re.Pattern[str]]:
        connection = connection_id(plan, bag)
        if connection not in inbox_ids:
            inbox_ids[connection] = inbox_folder_ids(connection, deadline=deadline)
        return [SUBJECT_CLAUSE, inbox_clause(inbox_ids[connection])]

    bags = [t.get("data") for t in iter_tasks(plan) if t.get("type") == "wait-for-connector"]
    bags += [r.get("uipath") for r in iter_wait_rules(plan)]
    outlook = [b for b in bags if uses_connector(b, "uipath-microsoft-outlook365")]
    other = [context_value(b, "operation") or "(none)" for b in outlook if not is_email_received(b)]
    if other:
        fail(f"Outlook wait-for-connector task(s) wait on {', '.join(other)}, not the email-received event")
    check(outlook, required, "Outlook wait-for-connector task or rule")


def main() -> None:
    deadline = start_deadline()
    modes = {"trigger": check_trigger, "wait": lambda plan: check_wait(plan, deadline)}
    if len(sys.argv) != 2 or sys.argv[1] not in modes:
        fail(f"usage: check_connector_filters.py {{{'|'.join(modes)}}}")
    modes[sys.argv[1]](read_caseplan())


if __name__ == "__main__":
    main()
