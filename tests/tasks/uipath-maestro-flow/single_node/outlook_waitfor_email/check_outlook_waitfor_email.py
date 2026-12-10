#!/usr/bin/env python3
"""OutlookWaitForEmail: structural check (no execution).

The flow must be:
  manual start trigger
    -> mid-flow Wait-for-event node (Outlook email-received, Inbox)
       filtered to SUBJECT CONTAINS "TestWaitFor"
    -> End

`flow debug` is intentionally NOT run — the task only requires the flow to
build and validate. So every assertion here is static, read from the `.flow`
source:

  1. The start trigger is preserved (manual/scheduled) — the event node was
     added mid-flow, NOT used to replace the trigger.
  2. A Wait-for-event node of the Outlook email-received connector event exists
     (`uipath.connector.event.uipath-microsoft-outlook365.email-received`).
  3. That node carries a structured `filter` tree with a `subject` / `Contains`
     leaf whose literal value is "TestWaitFor". `node configure` persists this
     tree inside the `inputs.detail.configuration` blob (a `=jsonString:`
     envelope, under `essentialConfiguration.filter`) and compiles the JMESPath
     into `inputs.detail.filterExpression`. We match the structured tree — a
     bare `filterExpression` string (which the CLI rejects as an INPUT field,
     MST-8802) cannot satisfy the check on its own.
  4. The same node's compiled `inputs.detail.filterExpression` carries the
     subject clause and `parentFolderId=='<Inbox id>'`, ANDed (no `||`, `!` or
     `not`). The Inbox id is listed live from the node's bound connection
     (`inputs.detail.connectionId`), so another folder's id does not pass. The
     runtime subscribes with that expression alone, so a tree without them
     waits on every email.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from _shared.filter_expression import unmet_clauses  # noqa: E402
from _shared.flow_check import find_flow_file  # noqa: E402
from _shared.outlook_inbox import inbox_clause, inbox_folder_ids, start_deadline  # noqa: E402

EVENT_MARKERS = (
    "uipath.connector.event",
    "uipath-microsoft-outlook365",
    "email-received",
)
FILTER_VALUE = "TestWaitFor"
SUBJECT_CLAUSE = f"contains(subject,'{FILTER_VALUE}')"
_JSONSTRING_PREFIX = "=jsonString:"


def _fail(msg: str) -> None:
    sys.exit(f"FAIL: {msg}")


def _parse_jsonstring(value: object) -> dict:
    """Decode a `=jsonString:{...}` envelope (or a plain dict) to a dict."""
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value.startswith(_JSONSTRING_PREFIX):
        try:
            parsed = json.loads(value[len(_JSONSTRING_PREFIX):])
        except json.JSONDecodeError:
            return {}
        return parsed if isinstance(parsed, dict) else {}
    return {}


def _filter_trees(detail: dict):
    """Yield every structured filter tree on a configured connector-event node.

    `node configure` stores the tree in `inputs.detail.configuration`
    (`=jsonString:` → `essentialConfiguration.filter`). Older shapes may expose
    `inputs.detail.filter` directly. Yield whatever is present."""
    direct = detail.get("filter")
    if isinstance(direct, dict):
        yield direct
    config = _parse_jsonstring(detail.get("configuration"))
    essential = config.get("essentialConfiguration") or {}
    tree = essential.get("filter") if isinstance(essential, dict) else None
    if isinstance(tree, dict):
        yield tree


def _read_flow() -> dict:
    with open(find_flow_file(flow_glob="OutlookWaitForEmail*.flow")) as f:
        return json.load(f)


def _iter_filter_leaves(node_filter: dict):
    """Yield every leaf condition in a (possibly nested) filter tree."""
    if not isinstance(node_filter, dict):
        return
    for leaf in node_filter.get("filters") or []:
        if isinstance(leaf, dict):
            yield leaf
    for group in node_filter.get("groups") or []:
        yield from _iter_filter_leaves(group)


def _leaf_value(leaf: dict) -> str:
    """Extract the literal value from a WorkflowValue-wrapped leaf, tolerating
    both the wrapped shape and a bare string."""
    v = leaf.get("value")
    if isinstance(v, dict):
        return str(v.get("value", ""))
    return str(v) if v is not None else ""


def _is_subject_leaf(leaf: dict) -> bool:
    field = str(leaf.get("id", "")).lower()
    operator = str(leaf.get("operator", "")).lower()
    return "subject" in field and "contains" in operator and _leaf_value(leaf) == FILTER_VALUE


def unmet_expression_clauses(detail: dict, inbox_ids: dict[str, list[str]], deadline: float) -> list[str]:
    """Clauses the node's filterExpression lacks; the Inbox is listed once per connection and cached in `inbox_ids`."""
    connection_id = detail.get("connectionId")
    connection_id = connection_id if isinstance(connection_id, str) else ""
    if connection_id not in inbox_ids:
        inbox_ids[connection_id] = inbox_folder_ids(connection_id, deadline=deadline)
    inbox = inbox_clause(inbox_ids[connection_id])
    return unmet_clauses(detail.get("filterExpression"), [SUBJECT_CLAUSE, inbox])


def main() -> None:
    deadline = start_deadline()
    flow = _read_flow()
    nodes = flow.get("nodes") or []
    types_seen = sorted({str(n.get("type", "")) for n in nodes})

    # 1. Start trigger preserved.
    if not any(str(n.get("type", "")).startswith("core.trigger.") for n in nodes):
        _fail(
            "no start trigger (core.trigger.*) — the Wait-for-event node must be "
            f"added mid-flow, not replace the start trigger. Types: {types_seen}"
        )

    # 2. Outlook email-received Wait-for-event node present.
    event_nodes = [
        n
        for n in nodes
        if all(m in str(n.get("type", "")).lower() for m in EVENT_MARKERS)
    ]
    if not event_nodes:
        _fail(
            "no Outlook email-received Wait-for-event node "
            f"(type containing {' + '.join(EVENT_MARKERS)}). Types: {types_seen}"
        )

    # 3. Every wait has a subject / Contains / "TestWaitFor" leaf in its structured filter tree.
    details = []
    without_tree = []
    for node in event_nodes:
        detail = (node.get("inputs") or {}).get("detail") or {}
        detail = detail if isinstance(detail, dict) else {}
        details.append(detail)
        if not any(_is_subject_leaf(leaf) for tree in _filter_trees(detail) for leaf in _iter_filter_leaves(tree)):
            without_tree.append(str(node.get("id")))

    if without_tree:
        _fail(
            f"Outlook email-received node(s) {', '.join(without_tree)}: no structured filter leaf matches "
            f"subject / Contains / {FILTER_VALUE!r}. The subject filter must be a "
            "`filter` tree leaf (id=subject, operator=Contains, value=TestWaitFor), "
            "not a bare filterExpression string."
        )

    # 4. Every wait's compiled expression ANDs in the subject and Inbox clauses.
    inbox_ids: dict[str, list[str]] = {}
    for node, detail in zip(event_nodes, details):
        unmet = unmet_expression_clauses(detail, inbox_ids, deadline)
        if unmet:
            _fail(
                f"node {node.get('id')}: the filter tree is set, but `inputs.detail.filterExpression` does not enforce "
                f"{unmet} as ANDed clauses (missing, empty, negated or ORed). The runtime reads only "
                "that expression, so this wait would resume on every email."
            )

    print(
        "OK: start trigger preserved; every mid-flow Outlook email-received "
        f"node filters the live Inbox folder id and subject Contains {FILTER_VALUE!r} in both the filter tree and filterExpression"
    )


if __name__ == "__main__":
    main()
