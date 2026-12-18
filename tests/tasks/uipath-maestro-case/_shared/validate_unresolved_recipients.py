#!/usr/bin/env python3
"""`uip maestro case validate` for an offline task that names SLA recipients but gives no ids.

The task bans tenant queries, so the agent cannot look up a group or user id. The skill
then keeps an `<UNRESOLVED ...>` marker in the recipient's `target` and reports it. A uip
with UiPath/cli#7277 refuses that marker (CASE_MGMT_ESCALATION_RECIPIENT_UNRESOLVED), so a
plain "validate passes" criterion can never pass. This one passes when validate passes, or
when that code is the only error. It also fails a User or UserGroup target that is not a
marker: the task gave no ids, so any id there was made up.

Usage: validate_unresolved_recipients.py <plan file>
"""

from __future__ import annotations

import json
import re
import subprocess
import sys

ALLOWED = "CASE_MGMT_ESCALATION_RECIPIENT_UNRESOLVED"
# The skill writes `<UNRESOLVED: <name> id>` (or `<UNRESOLVED: recipient N>`), never a bare `<UNRESOLVED>`.
MARKER = re.compile(r"^<UNRESOLVED: [^<>]+>$")


def recipient_targets(plan: dict) -> list[tuple[str, str, object]]:
    """(escalation name, scope, target) for each User/UserGroup recipient, case and stage level."""
    rule_lists = [(plan.get("metadata") or {}).get("slaRules") or []]
    rule_lists += [((n.get("data") or {}).get("slaRules") or []) for n in plan.get("nodes") or []]
    out = []
    for rules in rule_lists:
        for rule in rules:
            for esc in rule.get("escalationRule") or []:
                for r in ((esc.get("action") or {}).get("recipients")) or []:
                    if r.get("scope") in ("User", "UserGroup"):
                        out.append((str(esc.get("displayName")), r["scope"], r.get("target")))
    return out


def judge(result: dict, plan: dict) -> tuple[bool, str]:
    targets = recipient_targets(plan)
    if not targets:
        return False, "no User or UserGroup SLA recipient: the task asks for escalations that notify named recipients"
    missing = [t for t in targets if not isinstance(t[2], str) or not t[2]]
    if missing:
        return False, "recipient(s) with no target: " + "; ".join(f"{e} {s}" for e, s, _ in missing)
    emails = [t for t in targets if "@" in t[2] and not t[2].startswith("<")]
    if emails:
        return False, (
            "email in a recipient target, which Insights cannot address: "
            + "; ".join(f"{e} {s} target={t!r}" for e, s, t in emails)
            + ". Put an <UNRESOLVED: ...> marker in the target (for an email, <UNRESOLVED: recipient N>) and keep the email as the value."
        )
    made_up = [t for t in targets if not MARKER.match(t[2])]
    if made_up:
        return False, (
            "recipient id(s) the task never gave, so they were made up: "
            + "; ".join(f"{e} {s} target={t!r}" for e, s, t in made_up)
            + ". Keep an <UNRESOLVED: <name> id> marker and report it."
        )
    if result.get("Result") == "Success":
        return True, "validate passed"
    issues = (result.get("Data") or {}).get("Issues")
    if not isinstance(issues, list):
        return False, f"validate failed with no Data.Issues to read: {json.dumps(result)[:600]}"
    errors = [i for i in issues if i.get("Severity") == "error"]
    if not errors:
        return False, f"validate failed but reported no error issue: {json.dumps(result)[:600]}"
    other = [i for i in errors if i.get("Code") != ALLOWED]
    if other:
        return False, "validate errors besides the unresolved recipients: " + "; ".join(
            f"{i.get('Code')} at {i.get('Path')}: {str(i.get('Message'))[:200]}" for i in other
        )
    return True, f"validate refused only the {len(errors)} unresolved recipient(s), which this offline task cannot resolve"


def main() -> None:
    if len(sys.argv) != 2 or not sys.argv[1]:
        sys.exit("FAIL: usage: validate_unresolved_recipients.py <plan file> (no plan file was found)")
    path = sys.argv[1]
    proc = subprocess.run(["uip", "maestro", "case", "validate", path, "--output", "json"], capture_output=True, text=True)
    try:
        result = json.loads(proc.stdout)
    except ValueError:
        sys.exit(f"FAIL: validate printed no JSON (exit {proc.returncode}): {proc.stdout[:400]} {proc.stderr[:400]}")
    with open(path) as f:
        plan = json.load(f)
    ok, message = judge(result, plan)
    if not ok:
        sys.exit(f"FAIL: {message}")
    print(f"OK: {message}")


if __name__ == "__main__":
    main()
