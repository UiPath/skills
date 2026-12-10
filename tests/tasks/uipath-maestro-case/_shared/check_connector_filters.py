"""ChannelFilterCase: connector event filters reach the compiled `body.filters.expression`.

The runtime reads only that expression. A filter tree, or a payload condition left
out of the expression, subscribes to every event while `validate` still passes.

Modes:
    check_connector_filters.py trigger   Slack event trigger selects channel_id C0123ABCDEF
    check_connector_filters.py wait      Outlook wait-for-connector task filters the Inbox and subject contains 'TestWaitFor'

The wait must name the live Inbox folder id, listed from the task's bound connection
(`resourceKey`, or `connection` through the plan's bindings), not just any folder id.

Only the `body` row of the node's `inputs` list is read: the trigger's `data.inputs`
(`data.uipath` on the legacy trigger) or the task's `data`. Its `body` is an object or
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
from _shared.outlook_inbox import inbox_clause, inbox_folder_ids  # noqa: E402

CHANNEL = "C0123ABCDEF"
SUBJECT = "TestWaitFor"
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


def check_trigger(plan: dict) -> None:
    bags = [trigger_bag(t) for t in find_triggers(plan)]
    check([b for b in bags if uses_connector(b, "uipath-salesforce-slack")], lambda _: [CHANNEL_CLAUSE], "Slack event trigger")


def check_wait(plan: dict) -> None:
    bags = [t.get("data") for t in iter_tasks(plan) if t.get("type") == "wait-for-connector"]
    check(
        [b for b in bags if uses_connector(b, "uipath-microsoft-outlook365")],
        lambda bag: [SUBJECT_CLAUSE, inbox_clause(inbox_folder_ids(connection_id(plan, bag)))],
        "Outlook wait-for-connector task",
    )


def main() -> None:
    modes = {"trigger": check_trigger, "wait": check_wait}
    if len(sys.argv) != 2 or sys.argv[1] not in modes:
        fail(f"usage: check_connector_filters.py {{{'|'.join(modes)}}}")
    modes[sys.argv[1]](read_caseplan())


if __name__ == "__main__":
    main()
