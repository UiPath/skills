"""judge(): pass on Valid or only CASE_MGMT_ESCALATION_RECIPIENT_UNRESOLVED; fail other errors and made-up ids."""

import json
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared import validate_unresolved_recipients as vur  # noqa: E402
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


def test_stage_marker_next_to_case_marker_passes():
    assert judge(result(ALLOWED, ALLOWED), plan(MARKER, stage_targets=[("User", "<UNRESOLVED: manager user id>")]))[0]


def test_valid_plan_passes():
    assert judge({"Result": "Success"}, plan(MARKER))[0]


def test_only_unresolved_recipient_errors_pass():
    assert judge(result(ALLOWED, ALLOWED), plan(MARKER, ("User", "<UNRESOLVED: recipient 2>")))[0]


def test_unresolved_plus_a_warning_passes():
    r = result(ALLOWED)
    r["Data"]["Issues"].append({"Code": "TASK_NOT_CONFIGURED", "Severity": "warning"})
    assert judge(r, plan(MARKER))[0]


def test_another_error_fails():
    ok, msg = judge(result(ALLOWED, "CASE_MGMT_NO_STAGE_NODE"), plan(MARKER))
    assert not ok and "CASE_MGMT_NO_STAGE_NODE" in msg


def test_made_up_group_id_fails_even_when_validate_passes():
    ok, msg = judge({"Result": "Success"}, plan(("UserGroup", "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee")))
    assert not ok and "made up" in msg


def test_made_up_id_on_a_stage_sla_fails():
    assert not judge({"Result": "Success"}, plan(MARKER, stage_targets=[("User", "11111111-2222-4333-8444-555555555555")]))[0]


def test_email_target_fails_with_its_own_message():
    ok, msg = judge({"Result": "Success"}, plan(("User", "manager@corp.com")))
    assert not ok and "email in a recipient target" in msg


def test_failure_without_issues_fails():
    assert not judge({"Result": "Failure", "Message": "boom"}, plan(MARKER))[0]


def test_failure_with_only_warnings_fails():
    assert not judge(result("TASK_NOT_CONFIGURED", severity="warning"), plan(MARKER))[0]


def test_no_recipients_fails():
    """An escalation that notifies nobody validates clean; the task asked for recipients."""
    assert not judge({"Result": "Success"}, {"metadata": {}, "nodes": []})[0]


def test_bare_marker_fails():
    assert not judge(result(ALLOWED), plan(("UserGroup", "<UNRESOLVED>")))[0]


def test_id_with_a_marker_suffix_fails():
    assert not judge({"Result": "Success"}, plan(("UserGroup", "11111111-2222-4333-8444-555555555555<UNRESOLVED: x>")))[0]


def test_missing_target_is_named():
    p = plan(MARKER)
    p["metadata"]["slaRules"][0]["escalationRule"][0]["action"]["recipients"].append({"scope": "User", "value": "v"})
    ok, msg = judge({"Result": "Success"}, p)
    assert not ok and "no target" in msg


def test_unknown_severity_casing_is_not_counted_as_allowed():
    """The CLI writes lowercase severities; a different casing is not silently read as an allowed error."""
    assert not judge(result(ALLOWED, severity="Error"), plan(MARKER))[0]


def _run_main(monkeypatch, tmp_path, stdout, plan_obj):
    f = tmp_path / "caseplan.json"
    f.write_text(json.dumps(plan_obj))
    monkeypatch.setattr(vur.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 1, stdout=stdout, stderr=""))
    monkeypatch.setattr(sys, "argv", ["x", str(f)])
    vur.main()


def test_main_passes_on_only_unresolved(monkeypatch, tmp_path, capsys):
    _run_main(monkeypatch, tmp_path, json.dumps(result(ALLOWED)), plan(MARKER))
    assert capsys.readouterr().out.startswith("OK:")


def test_main_fails_on_non_json_stdout(monkeypatch, tmp_path):
    with pytest.raises(SystemExit) as e:
        _run_main(monkeypatch, tmp_path, "not json", plan(MARKER))
    assert "printed no JSON" in str(e.value)


def test_main_fails_without_a_plan_path(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["x", ""])
    with pytest.raises(SystemExit) as e:
        vur.main()
    assert "no plan file" in str(e.value)
