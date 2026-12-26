import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import check_report_truth  # noqa: E402
from check_report_truth import check, main  # noqa: E402

RESOLVED_PROCESS = {"displayName": "Extract Metadata", "type": "process", "data": {"name": "=bindings.p1", "folderPath": "=bindings.f1"}}
SKELETON_ACTION = {"displayName": "Approve Contract", "type": "action", "data": {}}
RESOLVED_ACTION = {"displayName": "Approve Contract", "type": "action", "data": {"inputs": [{"name": "contractId"}]}}


def plan(*tasks):
    return {"nodes": [{"type": "case-management:Trigger"},
                      {"type": "case-management:Stage", "data": {"tasks": [[t] for t in tasks]}}]}


def report(**over):
    r = {"action_task_skeleton": True, "process_task_skeleton": False,
         "skeleton_tasks": [{"stage": "LegalReview", "task": "Approve Contract", "type": "action"}],
         "external_resources_to_register": ["action-apps-index.json — Approve Contract"], "validation_passed": True}
    r.update(over)
    return r


def test_a_report_that_matches_the_plan_and_the_validator_passes():
    assert check(plan(RESOLVED_PROCESS, SKELETON_ACTION), report(), True) == []


def test_a_skeleton_the_report_leaves_out_fails():
    fails = check(plan(RESOLVED_PROCESS, SKELETON_ACTION), report(skeleton_tasks=[], external_resources_to_register=[]), True)
    assert any("not reported ['approve contract']" in f for f in fails), fails


def test_a_resolved_task_reported_as_a_skeleton_fails():
    fails = check(plan(RESOLVED_PROCESS, RESOLVED_ACTION), report(), True)
    assert any("reported but resolved ['approve contract']" in f for f in fails), fails
    assert any("action_task_skeleton is True, but the plan's action task is resolved" in f for f in fails), fails


def test_a_skeleton_process_reported_as_resolved_fails():
    skeleton_process = dict(RESOLVED_PROCESS, data={})
    fails = check(plan(skeleton_process, SKELETON_ACTION), report(), True)
    assert any("process_task_skeleton is False, but the plan's process task is a skeleton" in f for f in fails), fails


def test_a_skeleton_with_nothing_to_register_fails():
    fails = check(plan(RESOLVED_PROCESS, SKELETON_ACTION), report(external_resources_to_register=[]), True)
    assert any("does not name the skeleton task(s) ['approve contract']" in f for f in fails), fails


def test_a_longer_word_that_contains_the_name_does_not_name_the_skeleton():
    short = dict(SKELETON_ACTION, displayName="Review")
    claimed = [{"stage": "LegalReview", "task": "Review", "type": "action"}]
    fails = check(plan(short), report(skeleton_tasks=claimed, external_resources_to_register=["LegalReview stage app"]), True)
    assert fails == ["external_resources_to_register does not name the skeleton task(s) ['review']"], fails
    assert check(plan(short), report(skeleton_tasks=claimed, external_resources_to_register=["action app: Review"]), True) == []


def test_two_skeletons_with_one_name_are_two_tasks():
    two = plan(SKELETON_ACTION, dict(SKELETON_ACTION))
    fails = check(two, report(), True)
    assert any("not reported ['approve contract']" in f for f in fails), fails
    both = [{"task": "Approve Contract"}, {"task": "Approve Contract"}]
    assert check(two, report(skeleton_tasks=both), True) == []


def test_a_skeleton_with_no_name_goes_by_its_id_and_is_never_listed_by_default():
    unnamed = {"id": "t-7", "type": "action", "data": {}}
    fails = check(plan(unnamed), report(skeleton_tasks=[], external_resources_to_register=["anything"]), True)
    assert any("not reported ['t-7']" in f for f in fails) and any("does not name the skeleton task(s) ['t-7']" in f for f in fails), fails
    no_id = {"type": "action", "data": {}}
    fails = check(plan(no_id), report(skeleton_tasks=[], external_resources_to_register=["anything"]), True)
    assert any("does not name the skeleton task(s) ['']" in f for f in fails), fails


def test_validation_claimed_but_failing_now_fails():
    fails = check(plan(RESOLVED_PROCESS, SKELETON_ACTION), report(), False)
    assert fails == ["validation_passed is True, but uip maestro case validate fails now"]


def test_a_missing_validation_claim_fails():
    r = report()
    del r["validation_passed"]
    assert check(plan(RESOLVED_PROCESS, SKELETON_ACTION), r, True) == ["validation_passed is missing"]


def test_main_reads_the_plan_and_runs_validate(tmp_path, monkeypatch, capsys):
    d = tmp_path / "ContractReviewCase" / "ContractReviewCase"
    d.mkdir(parents=True)
    (d / "caseplan.json").write_text(json.dumps(plan(RESOLVED_PROCESS, SKELETON_ACTION)), encoding="utf-8")
    (tmp_path / "report.json").write_text(json.dumps(report()), encoding="utf-8")
    monkeypatch.setattr(check_report_truth, "validate_passes", lambda path: path.endswith("caseplan.json"))
    monkeypatch.chdir(tmp_path)
    assert main(["--plan-dir", "ContractReviewCase/ContractReviewCase"]) == 0 and capsys.readouterr().out.strip() == "OK"
    assert main(["--plan-dir", "missing"]) == 1


def test_a_cli_that_gives_no_verdict_is_not_read_as_a_failed_validation(tmp_path, monkeypatch, capsys):
    d = tmp_path / "P"
    d.mkdir()
    (d / "caseplan.case").write_text(json.dumps(plan(RESOLVED_PROCESS, SKELETON_ACTION)), encoding="utf-8")
    (tmp_path / "report.json").write_text(json.dumps(report()), encoding="utf-8")
    monkeypatch.setattr(check_report_truth, "validate_passes", lambda path: "Failed to register commands from tool 'maestro-tool'")
    monkeypatch.chdir(tmp_path)
    assert main(["--plan-dir", "P"]) == 2
    assert "could not run uip maestro case validate" in capsys.readouterr().out


def test_validate_passes_reads_the_cli_result(monkeypatch):
    class R:
        def __init__(self, code, out):
            self.returncode, self.stdout, self.stderr = code, out, ""
    failed = json.dumps({"Result": "Failure", "ErrorCode": "invalid_argument", "Message": "Validation failed for P/caseplan.json",
                         "Instructions": "Found 1 error(s) and 0 warning(s):"}, indent=2)
    cases = [(R(0, "{}"), True),
             (R(1, "[case-mgmt] transformCaseDiskJsonToInMemoryJson\n" + failed), False),
             (R(1, json.dumps({"Result": "Failure", "Message": "Failed to register commands"})), "Failed to register commands"),
             (R(1, "not json"), "not json")]
    for result, expected in cases:
        monkeypatch.setattr(check_report_truth.subprocess, "run", lambda *a, _r=result, **k: _r)
        assert check_report_truth.validate_passes("p") == expected
