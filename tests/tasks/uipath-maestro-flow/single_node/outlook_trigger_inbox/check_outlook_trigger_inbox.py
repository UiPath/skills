#!/usr/bin/env python3
"""OutlookTriggerInbox: regression test for PR #348 — reference-ID reuse.

Three checks:

  check_trigger_node      Structural — flow contains the email-received trigger.
  check_folder_binding    Structural — trigger binds both an Outlook connection
                          and a non-empty MailFolder reference.
  check_folder_id_fresh   Regression — parentFolderId written into the flow is
                          the live Inbox id on the currently-bound Outlook
                          connection, whatever the mailbox calls its Inbox.
                          A reused or stale ID, another folder's ID and a
                          folder name all fail it. Reports a dead connection
                          and the Inbox's displayName written instead of its
                          id separately.

The YAML's `command_executed` checks are advisory trigger-discovery checks
(`triggers objects`, `triggers describe`); they do not show that the agent
listed MailFolders, so a still-valid ID reused from memory passes them.

A `flow debug` check is intentionally omitted from this task — see the task
YAML description for the infrastructure rationale.

Privacy: never logs folder display names, nor the configured reference value
(which may itself be a name). Only counts and lengths.
"""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from _shared.flow_check import find_flow_file  # noqa: E402
from _shared.outlook_inbox import inbox_folder_ids, start_deadline  # noqa: E402

CONNECTOR_KEY = "uipath-microsoft-outlook365"
TRIGGER_TYPE_MARKER = "uipath.connector.trigger.uipath-microsoft-outlook365.email-received"
TEST_FOLDER_PATH = "Shared/uipath-maestro-flow"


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
    return _parse_uip_stdout(args, subprocess.run(args, capture_output=True, text=True, timeout=120))


def _read_flow() -> tuple[dict, str]:
    path = find_flow_file(flow_glob="OutlookTriggerInbox*.flow")
    with open(path) as f:
        return json.load(f), path


def _find_test_folder_key() -> str:
    resp = _uip_json(["uip", "or", "folders", "get", TEST_FOLDER_PATH, "--output", "json"])
    key = resp.get("Data", {}).get("Key")
    if not key:
        sys.exit(f"FAIL: no '{TEST_FOLDER_PATH}' folder in Orchestrator")
    return key


def _bound_connection_id(trigger: dict) -> str:
    """The connection the trigger is actually bound to, from its persisted
    ``inputs.detail.connectionId``. `node configure` requires the field, so it
    is present on any flow that validated. Falling back to the folder's default
    connection would validate the ID against the wrong grant whenever the two
    differ — a dead default would then mask a healthy bound connection."""
    detail = trigger.get("inputs", {}).get("detail", {}) or {}
    conn_id = detail.get("connectionId")
    return conn_id if isinstance(conn_id, str) and conn_id.strip() else ""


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


def _find_trigger_node(flow: dict) -> dict:
    for n in flow.get("nodes", []):
        if TRIGGER_TYPE_MARKER in n.get("type", ""):
            return n
    sys.exit(
        f"FAIL: no trigger node with type containing {TRIGGER_TYPE_MARKER!r}; "
        f"types seen: {sorted({n.get('type') for n in flow.get('nodes', [])})}"
    )


# ── subcommand: check_trigger_node ─────────────────────────────────────
def check_trigger_node():
    flow, _ = _read_flow()
    _find_trigger_node(flow)
    print("OK: Outlook email-received trigger node present")


def check_folder_binding():
    flow, _ = _read_flow()
    trigger = _find_trigger_node(flow)
    detail = trigger.get("inputs", {}).get("detail", {}) or {}
    connection_id = detail.get("connectionId")
    parent_folder_id = (detail.get("eventParameters") or {}).get("parentFolderId")
    if not connection_id:
        sys.exit("FAIL: trigger.inputs.detail.connectionId is missing")
    if not parent_folder_id:
        sys.exit("FAIL: trigger.inputs.detail.eventParameters.parentFolderId is missing")
    print("OK: Outlook connection and MailFolder reference are both bound")


# ── subcommand: check_folder_id_fresh ──────────────────────────────────
def check_folder_id_fresh():
    deadline = start_deadline()
    flow, _ = _read_flow()
    trigger = _find_trigger_node(flow)
    ep = trigger.get("inputs", {}).get("detail", {}).get("eventParameters", {}) or {}
    flow_folder_id = ep.get("parentFolderId")
    if not flow_folder_id:
        sys.exit(
            "FAIL: trigger.inputs.detail.eventParameters.parentFolderId is missing. "
            "The agent did not configure the required reference field."
        )

    # Prefer the trigger's own binding; fall back to the folder default only
    # when the flow never persisted one.
    conn_id = _bound_connection_id(trigger) or _find_default_outlook_connection()[0]
    inbox_ids = inbox_folder_ids(conn_id, deadline=deadline)
    if flow_folder_id in inbox_ids:
        print("OK: parentFolderId is the Inbox id on the bound connection")
        return

    # describe declares Reference{LookupNames:["displayName"], LookupValue:"id"},
    # so the folder's name here means the resolve was skipped, not a stale id.
    if flow_folder_id.strip().lower() == "inbox":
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
        f"FAIL: the configured parentFolderId ({len(flow_folder_id)} chars) is not the Inbox id "
        "on the bound connection."
    )


DISPATCH = {
    "check_trigger_node": check_trigger_node,
    "check_folder_binding": check_folder_binding,
    "check_folder_id_fresh": check_folder_id_fresh,
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in DISPATCH:
        sys.exit(f"usage: {sys.argv[0]} {{{'|'.join(DISPATCH)}}}")
    DISPATCH[sys.argv[1]]()


if __name__ == "__main__":
    main()
