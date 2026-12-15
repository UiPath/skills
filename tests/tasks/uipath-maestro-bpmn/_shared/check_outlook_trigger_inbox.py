#!/usr/bin/env python3
"""OutlookTriggerInbox (BPMN): regression port of Flow PR #348 — reference-ID reuse.

Ported from Flow `single_node/outlook_trigger_inbox/outlook_trigger_inbox.yaml`'s
``check_outlook_trigger_inbox.py``: same three-check scenario (trigger node
present; connection + MailFolder reference both bound; the bound
``parentFolderId`` is the LIVE Inbox id on the currently-bound Outlook
connection, not a cached/stale/renamed one), translated from a JSON
``inputs.detail`` walk over a ``.flow`` node to an XML ``uipath:input`` walk
over the registry-driven ``Intsvc.EventTrigger`` startEvent shell (see
classic/skills/uipath-maestro-bpmn/references/registry-workflow.md "Integration
Service triggers" and ``validator/bpmn-spec.json``'s ``Intsvc.EventTrigger``
xmlTemplate).

A ``bpmn debug`` step is intentionally omitted, for the same infrastructure
reason as the Flow original: see this task's YAML description.

Re-homing decisions vs the Flow grader:
  - Flow's ``node.type`` suffix match
    (``uipath.connector.trigger.uipath-microsoft-outlook365.email-received``)
    becomes: a ``bpmn:startEvent`` carrying ``Intsvc.EventTrigger`` +
    ``bpmn:messageEventDefinition``, whose context ``connectorKey`` ==
    ``uipath-microsoft-outlook365`` and whose ``objectName``/``operation``
    (or, failing that, any input value on the node) matches
    ``email[-_ ]?receiv`` case-insensitively — the registry's exact
    operation-string spelling for this event is CLI-owned enrichment, not
    pinned by the skill docs.
  - Flow's direct field read ``trigger.inputs.detail.connectionId`` becomes:
    the startEvent's ``connection`` context input (V1: ``connectionId``),
    resolved through the BPMN connection-binding indirection
    (``=bindings.<id>`` -> process-level
    ``<uipath:binding id="<id>" resource="Connection"
    propertyAttribute="ConnectionId" ...>``, per registry-workflow.md
    section 4 "Bindings") when the value takes that form, or used literally
    when the agent wrote a raw connection id straight into the field.
  - Flow's ``trigger.inputs.detail.eventParameters.parentFolderId`` becomes:
    a ``uipath:input`` named ``parentFolderId`` anywhere under the
    startEvent's ``uipath:event`` payload — the registry's generic
    ``Intsvc.EventTrigger`` schema does not pin where an Outlook-specific
    event field lands once enriched (_porting/BATCH1-ADDENDUM.md's "inputs at any
    depth" tolerance) — with a fallback into a JSON-typed ``filter`` or
    ``parameters`` input if the field was folded into one of those instead
    of emitted as its own input.
  - The live Inbox lookup (Graph's well-known Inbox, verb-tolerant
    ``resources run``/``execute``, PascalCase keys, dead-grant labelling) is
    ``_shared/outlook_inbox.py``, the same helper the Flow grader uses. The
    folder-default fallback via ``Shared/uipath-maestro-flow`` (the tenant
    fixture folder, not the eval suite) and the privacy-safe messages are
    unchanged from Flow.

Assertion map (Flow -> BPMN); F cites the Flow task YAML's success_criteria by
1-based position, which the BPMN YAML keeps:
  F criterion 2 check_trigger_node (trigger node type match)       -> is_email_received_trigger() + _find_email_trigger()
  F criterion 5 check_folder_binding                               -> check_folder_binding()
  F criterion 6 check_folder_id_fresh (bound connection)           -> _bound_connection_value() + _resolve_binding()
  F criterion 6 check_folder_id_fresh (Inbox id)                   -> check_folder_id_fresh() (both read the Inbox through _shared/outlook_inbox.py)
  I                                   locate/parse .bpmn                   -> parse_bpmn()
  I                                   resolve `=bindings.<id>` to a live connection id -> _resolve_binding()
  T                                   connectorKey/objectName/operation match at any input depth, case/hyphen-insensitive -> is_email_received_trigger()
  T                                   parentFolderId input at any depth, or inside a JSON filter/parameters blob or body.queryParams -> find_parent_folder_id()
  T                                   connection (V1: connectionId) as a literal value OR the `=bindings.<id>` indirection -> _bound_connection_value()/_resolve_binding()
  DROPPED  require_no_private_connector_values / require_sequence_integrity / require_di_for_visible_elements  (not in Flow; the `validate` criterion already covers structure)
  DROPPED  "no manual start coexists" / "exactly one trigger start" / "trigger is process entry (no inbound flow)"  (Flow's check_trigger_node only asserts the trigger node exists; it never asserted exclusivity or process-entry position)

Privacy: never logs folder display names, nor the configured reference value
(which may itself be a name). Only counts and lengths — same policy as the
Flow original.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.bpmn_check import (  # noqa: E402
    NS,
    all_node_values,
    attr,
    elements,
    fail,
    has_typed_uipath_extension,
    parse_bpmn,
)
from _shared.outlook_inbox import inbox_folder_ids, start_deadline  # noqa: E402
from _shared.uip_auth import AuthExpired, grader_env  # noqa: E402

BPMN_NS = NS["bpmn"]
CONNECTOR_KEY = "uipath-microsoft-outlook365"
TRIGGER_TYPE = "Intsvc.EventTrigger"
TEST_FOLDER_PATH = "Shared/uipath-maestro-flow"
EMAIL_RECEIVED_RE = re.compile(r"email[-_ ]?receiv", re.IGNORECASE)


# Credential failures of the CLI's own session, not anything the agent built.
# outlook_inbox labels a dead Outlook connection grant itself.
_CONNECTION_DEAD_MARKERS = (
    "invalid_grant",
    "aadsts50173",  # grant revoked
    "aadsts700082",  # refresh token expired
    "reauthorize your account",
)


def _connection_is_dead(blob: str) -> bool:
    lowered = blob.lower()
    return any(marker in lowered for marker in _CONNECTION_DEAD_MARKERS)


def _parse_uip_stdout(args: list[str], result: subprocess.CompletedProcess) -> dict:
    if result.returncode != 0:
        blob = f"{result.stdout}\n{result.stderr}"
        if _connection_is_dead(blob):
            sys.exit(
                f"FAIL (ENVIRONMENT, not a skill regression): {' '.join(args)} "
                f"exit={result.returncode}. The CLI's own session cannot authenticate, so this "
                "checker never reached the MailFolder resolve. Re-run `uip login` and re-run "
                "this task; do not read this as the agent reusing or inventing an ID.\n"
                f"stderr: {result.stderr}\nstdout: {result.stdout}"
            )
        sys.exit(
            f"FAIL: {' '.join(args)} exit={result.returncode}\n"
            f"stderr: {result.stderr}\nstdout: {result.stdout}"
        )
    # Strip any CLI banner lines preceding the JSON body
    out = result.stdout
    idx = out.find("{")
    if idx < 0:
        sys.exit(f"FAIL: no JSON in stdout of {' '.join(args)}\n{out}")
    try:
        return json.loads(out[idx:])
    except json.JSONDecodeError as e:
        sys.exit(f"FAIL: JSON parse error on {' '.join(args)}: {e}\n{out}")


def _uip_json(args: list[str]) -> dict:
    """Run a uip CLI command and return parsed JSON. Fails the test on
    non-zero exit or invalid JSON."""
    return _parse_uip_stdout(args, subprocess.run(args, capture_output=True, text=True, timeout=120, env=grader_env()))


def _find_test_folder_key() -> str:
    resp = _uip_json(["uip", "or", "folders", "get", TEST_FOLDER_PATH, "--output", "json"])
    key = resp.get("Data", {}).get("Key")
    if not key:
        sys.exit(f"FAIL: no '{TEST_FOLDER_PATH}' folder in Orchestrator")
    return key


def _find_default_outlook_connection() -> tuple[str, str, str]:
    """Return (connection_id, folder_key, connection_name) for the default
    enabled Outlook connection in the test folder."""
    folder_key = _find_test_folder_key()
    conns_raw = _uip_json(
        [
            "uip", "is", "connections", "list", CONNECTOR_KEY,
            "--folder-key", folder_key, "--output", "json",
        ]
    ).get("Data", [])
    if not isinstance(conns_raw, list) or not conns_raw:
        sys.exit(
            f"FAIL: no {CONNECTOR_KEY} connection in folder {TEST_FOLDER_PATH}. "
            f"Provision an Outlook connection in the test tenant first."
        )
    defaults = [c for c in conns_raw if c.get("IsDefault") == "Yes" and c.get("State") == "Enabled"]
    chosen = defaults[0] if defaults else conns_raw[0]
    return chosen["Id"], folder_key, chosen.get("Name", "")


# ── XML helpers ──────────────────────────────────────────────────────────
def node_inputs(el: ET.Element) -> list[ET.Element]:
    return el.findall(".//uipath:input", NS)


def node_blob(el: ET.Element) -> str:
    return " ".join(all_node_values(el)).lower()


def context_value(el: ET.Element, name: str) -> str:
    """Case-insensitive input lookup.

    NOT bpmn_check.context_value, which matches the input name exactly. The
    Outlook trigger's registry context fields have been observed re-cased
    between emits, so this grader matches loosely on purpose; keeping it local
    stops that looseness leaking into every other grader.
    """
    for inp in node_inputs(el):
        if inp.attrib.get("name", "").lower() == name.lower():
            return inp.attrib.get("value") or (inp.text or "")
    return ""


def trigger_start_events(root: ET.Element) -> list[ET.Element]:
    return [
        s
        for s in elements(root, "startEvent")
        if has_typed_uipath_extension(s, "event", TRIGGER_TYPE)
        and s.find(f"{{{BPMN_NS}}}messageEventDefinition") is not None
    ]


def is_email_received_trigger(start: ET.Element) -> bool:
    if context_value(start, "connectorKey") != CONNECTOR_KEY:
        return False
    for field in ("objectName", "operation"):
        v = context_value(start, field)
        if v and EMAIL_RECEIVED_RE.search(v):
            return True
    # Tolerant fallback: the event name may land under a different context
    # field name once the CLI enriches the trigger.
    return bool(EMAIL_RECEIVED_RE.search(node_blob(start)))


def _find_email_trigger(root: ET.Element) -> ET.Element:
    starts = trigger_start_events(root)
    candidates = [s for s in starts if is_email_received_trigger(s)]
    if not candidates:
        fail(
            f"no bpmn:startEvent carrying {TRIGGER_TYPE} + messageEventDefinition for "
            f"{CONNECTOR_KEY} email-received; trigger starts seen: {[attr(s, 'id') for s in starts]}"
        )
    return candidates[0]


def _bound_connection_value(trigger: ET.Element) -> str:
    """Mirrors Flow's ``_bound_connection_id``: the connection the trigger is
    actually bound to. In BPMN this is the startEvent's ``connection``
    context input, or V1's ``connectionId`` when ``connection`` is blank (the
    order cli's ``connectionReference`` reads them): either a raw connection
    id, or the standard ``=bindings.<id>`` indirection (registry-workflow.md
    section 4), which ``_resolve_binding`` follows to the process-level
    ``<uipath:binding>``'s real connection id. Unlike Flow (where
    `node configure` requires the field once the flow validates), BPMN's
    `validate` passes even with an unmaterialized connection binding
    (registry-workflow.md: error 102010 is a runtime-only fault) — so
    falling back to the folder default when this is empty is still
    necessary here, not just defensive."""
    for name in ("connection", "connectionId"):
        raw = context_value(trigger, name).strip()
        if raw:
            return raw
    return ""


def _resolve_binding(root: ET.Element, value: str) -> str:
    """Resolve a ``=bindings.<id>`` reference to its declared connection id.
    A literal (non-indirected) value is returned unchanged — Flow's own
    grader never required the bindings indirection, only a bound connection
    (_porting/BATCH1-ADDENDUM.md T: the binding form is CLI/skill plumbing, not a
    Flow-graded fact)."""
    m = re.match(r"^=bindings\.(\S+)$", value.strip())
    if not m:
        return value
    binding_id = m.group(1)
    for binding in root.findall(".//uipath:binding", NS):
        if (
            binding.attrib.get("id") == binding_id
            and binding.attrib.get("propertyAttribute", "").lower() == "connectionid"
        ):
            resolved = binding.attrib.get("resourceKey") or binding.attrib.get("default") or ""
            if resolved:
                return resolved
    sys.exit(
        f"FAIL: the node's connection references binding {binding_id!r}, which has no "
        "resolvable Connection binding declared in the process-level uipath:bindings"
    )


def find_parent_folder_id(trigger: ET.Element) -> str:
    """Mirrors Flow's ``eventParameters.parentFolderId`` read. The registry's
    generic Intsvc.EventTrigger schema does not pin where an Outlook-specific
    event field lands once enriched, so search (in order): a same-named
    ``uipath:input`` anywhere under the node, then a ``filter``/``parameters``
    input whose value/text parses as JSON with that key, or a ``target="body"``
    input with it under ``queryParams`` (the Studio Web shape)."""
    for inp in node_inputs(trigger):
        if inp.attrib.get("name", "").lower() == "parentfolderid":
            v = inp.attrib.get("value") or (inp.text or "")
            if v.strip():
                return v.strip()
    for inp in node_inputs(trigger):
        name = inp.attrib.get("name", "").lower()
        is_body = name == "body" and inp.attrib.get("target") == "body"
        if name not in ("filter", "parameters") and not is_body:
            continue
        raw = inp.attrib.get("value") or (inp.text or "")
        if not raw or not raw.strip():
            continue
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if is_body:
            parsed = parsed.get("queryParams") if isinstance(parsed, dict) else None
        if isinstance(parsed, dict):
            for key, val in parsed.items():
                if key.lower() == "parentfolderid" and isinstance(val, str) and val.strip():
                    return val.strip()
    return ""


# ── subcommand: check_trigger_node ─────────────────────────────────────
def check_trigger_node() -> None:
    _, root = parse_bpmn("OutlookTriggerInbox")
    _find_email_trigger(root)
    print("OK: Outlook email-received trigger start event present")


def check_folder_binding() -> None:
    _, root = parse_bpmn("OutlookTriggerInbox")
    trigger = _find_email_trigger(root)
    connection_value = _bound_connection_value(trigger)
    parent_folder_id = find_parent_folder_id(trigger)
    if not connection_value:
        fail("trigger startEvent has no connection (V1: connectionId) context input")
    if not parent_folder_id:
        fail("trigger startEvent has no parentFolderId event parameter configured")
    print("OK: Outlook connection and MailFolder reference are both bound")


# ── subcommand: check_folder_id_fresh ──────────────────────────────────
def check_folder_id_fresh() -> None:
    deadline = start_deadline()
    _, root = parse_bpmn("OutlookTriggerInbox")
    trigger = _find_email_trigger(root)

    process_folder_id = find_parent_folder_id(trigger)
    if not process_folder_id:
        sys.exit(
            "FAIL: trigger startEvent has no parentFolderId event parameter configured. "
            "The agent did not configure the required reference field."
        )

    # Prefer the trigger's own binding; fall back to the folder default only
    # when the process never persisted one.
    bound = _bound_connection_value(trigger)
    conn_id = _resolve_binding(root, bound) if bound else ""
    if not conn_id:
        conn_id = _find_default_outlook_connection()[0]

    try:
        env = grader_env()
    except AuthExpired as exc:
        fail(str(exc))
    inbox_ids = inbox_folder_ids(conn_id, env, deadline=deadline)
    if process_folder_id in inbox_ids:
        print("OK: parentFolderId is the Inbox id on the bound connection")
        return

    # describe declares Reference{LookupNames:["displayName"], LookupValue:"id"},
    # so the folder's name here means the resolve was skipped, not a stale id.
    if process_folder_id.strip().lower() == "inbox":
        sys.exit(
            "FAIL: parentFolderId holds the folder's displayName, not its id. The field "
            "is a reference (LookupNames=[displayName], LookupValue=id), so the agent "
            "must write the Inbox's `id`, the one `uip is resources run get "
            "uipath-microsoft-outlook365 MailFolder --connection-id <bound connection> "
            "--query id=inbox` returns. This is a skipped or failed resolve, NOT the "
            "PR #348 stale-reference regression."
        )

    # Never echo the configured value: it may be another folder's name. Name no
    # cause either: a stale id, another folder's id and a localized name all land here.
    sys.exit(
        f"FAIL: the configured parentFolderId ({len(process_folder_id)} chars) is not the Inbox id "
        "on the bound connection."
    )


DISPATCH = {
    "check_trigger_node": check_trigger_node,
    "check_folder_binding": check_folder_binding,
    "check_folder_id_fresh": check_folder_id_fresh,
}


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] not in DISPATCH:
        sys.exit(f"usage: {sys.argv[0]} {{{'|'.join(DISPATCH)}}}")
    DISPATCH[sys.argv[1]]()


if __name__ == "__main__":
    main()
