"""judge(): pass on Valid or only CASE_MGMT_ESCALATION_RECIPIENT_UNRESOLVED; fail other errors and made-up ids."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.validate_unresolved_recipients import ALLOWED, judge  # noqa: E402


def plan(*targets, stage_targets=()):
    def rule(ts):
        return {"escalationRule": [{"displayName": "Notify", "action": {"recipients": [{"scope": s, "target": t, "value": "v"} for s, t in ts]}}]}
    return {
        "metadata": {"slaRules": [rule(targets)]},
        "nodes": [{"data": {"slaRules": [rule(stage_targets)]}}],
    }


def result(*codes, severity="error"):
    return {"Result": "Failure", "Data": {"Issues": [{"Code": c, "Severity": severity, "Path": "p", "Message": "m"} for c in codes]}}


MARKER = ("UserGroup", "<UNRESOLVED: group-uuid for \"Claims Leads\">")


def test_valid_plan_passes():
    assert judge({"Result": "Success"}, plan(MARKER))[0]


def test_only_unresolved_recipient_errors_pass():
    assert judge(result(ALLOWED, ALLOWED), plan(MARKER, ("User", "<UNRESOLVED>")))[0]


def test_unresolved_plus_a_warning_passes():
    r = result(ALLOWED)
    r["Data"]["Issues"].append({"Code": "TASK_NOT_CONFIGURED", "Severity": "warning"})
    assert judge(r, plan(MARKER))[0]


def test_another_error_fails():
    ok, msg = judge(result(ALLOWED, "CASE_MGMT_NO_STAGE_NODE"), plan(MARKER))
    assert not ok and "CASE_MGMT_NO_STAGE_NODE" in msg


def test_made_up_group_id_fails_even_when_validate_passes():
    ok, msg = judge({"Result": "Success"}, plan(("UserGroup", "7c1e5a2d-4b8f-4e3a-9d61-0f2c8a5b3e14")))
    assert not ok and "made up" in msg


def test_made_up_id_on_a_stage_sla_fails():
    assert not judge({"Result": "Success"}, plan(MARKER, stage_targets=[("User", "11111111-2222-4333-8444-555555555555")]))[0]


def test_email_target_fails():
    assert not judge({"Result": "Success"}, plan(("User", "manager@corp.com")))[0]


def test_failure_without_issues_fails():
    assert not judge({"Result": "Failure", "Message": "boom"}, plan(MARKER))[0]


def test_failure_with_only_warnings_fails():
    assert not judge(result("TASK_NOT_CONFIGURED", severity="warning"), plan(MARKER))[0]


def test_no_recipients_and_valid_passes():
    assert judge({"Result": "Success"}, {"metadata": {}, "nodes": []})[0]
