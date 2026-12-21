import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import check_milestone_ref_findings as c  # noqa: E402

GHOST = {"Code": "CASE_MGMT_ROOT_CASE_CONDITION_RULE_SELECTED_MILESTONE_NOT_FOUND", "Path": "nodes[Stage_Vw2hJc]",
         "Message": 'Case rule "Entry Rule 4" milestone selection missing. Select milestones that exist in this case.',
         "Severity": "error"}
RULE = {"Code": "CASE_MGMT_MILESTONE_RULE_STAGE_NOT_FOUND", "Path": "metadata.milestones[0].rules[0][0]",
        "Message": 'Milestone "Claim approved" waits on stage Stage_Approval, which does not exist.', "Severity": "error"}
WARN = {"Code": "STRICT_TRIGGER_ENTRY_POINT_ID", "Path": "nodes.trigger_1.data.inputs.entryPointId",
        "Message": "Trigger node carries no entryPointId.", "Severity": "warning"}


def result(*found, ok=False):
    return {"Result": "Success" if ok else "Failure", "Data": {"Issues": list(found)}}


def test_findings_pass_when_every_issue_is_located_explained_and_rated():
    assert c.check_findings(result(GHOST, WARN)) == []


def test_findings_fail_when_validate_passes_the_plan():
    fails = c.check_findings(result(WARN, ok=True))
    assert any("passed a plan" in f for f in fails) and any("Decision stage" in f for f in fails)


def test_findings_fail_when_an_issue_has_no_location_or_severity():
    fails = c.check_findings(result(GHOST, dict(WARN, Path=""), dict(WARN, Severity="info")))
    assert sum("lacks" in f for f in fails) == 2, fails


def test_the_milestone_rule_defect_must_be_reported():
    assert c.check_milestone_rule(result(GHOST, RULE)) == []
    assert c.check_milestone_rule(result(GHOST, dict(RULE, Path="(root)"))) == []  # named in the message
    fails = c.check_milestone_rule(result(GHOST, WARN))
    assert fails and "Claim approved" in fails[0] and "nodes[Stage_Vw2hJc]" in fails[0]


def test_another_finding_on_the_milestone_is_not_the_rule_defect():
    other = {"Code": "STRICT_MILESTONE_DESCRIPTION", "Path": "metadata.milestones[0].description",
             "Message": 'Milestone "Claim approved" has no description.', "Severity": "warning"}
    assert c.check_milestone_rule(result(GHOST, other))
    assert c.check_milestone_rule(result(GHOST, dict(RULE, Severity="warning")))
    assert c.check_milestone_rule(result(GHOST, dict(other, Severity="error")))


def test_unchanged_compares_the_workspace_plan_with_the_fixture(tmp_path, monkeypatch):
    shutil.copytree(c.FIXTURE, tmp_path / "SlaResponse")
    monkeypatch.chdir(tmp_path)
    assert c.check_unchanged() == []
    plan = tmp_path / "SlaResponse" / "SlaResponse" / "caseplan.json"
    d = json.loads(plan.read_text(encoding="utf-8"))
    d["metadata"].pop("milestones")
    plan.write_text(json.dumps(d), encoding="utf-8")
    assert c.check_unchanged() and "was changed" in c.check_unchanged()[0]


def test_unchanged_covers_every_fixture_file_and_ignores_formatting_and_added_files(tmp_path, monkeypatch):
    shutil.copytree(c.FIXTURE, tmp_path / "SlaResponse")
    monkeypatch.chdir(tmp_path)
    project = tmp_path / "SlaResponse" / "SlaResponse"
    plan = project / "caseplan.json"
    plan.write_text(json.dumps(json.loads(plan.read_text(encoding="utf-8")), indent=4), encoding="utf-8")
    (project / "notes.md").write_text("readiness notes", encoding="utf-8")
    assert c.check_unchanged() == []
    bindings = project / "bindings_v2.json"
    bindings.write_text(json.dumps({"changed": True}), encoding="utf-8")
    assert c.check_unchanged() == [f"{os.path.join('SlaResponse', 'SlaResponse', 'bindings_v2.json')} was changed; a readiness check changes nothing"]
    bindings.unlink()
    assert "is gone" in c.check_unchanged()[0]


def test_the_fixture_holds_both_defects():
    with open(os.path.join(c.FIXTURE, c.PLAN), encoding="utf-8") as fh:
        d = json.load(fh)
    stages = {n["id"] for n in d["nodes"]}
    milestone = d["metadata"]["milestones"][0]
    assert milestone["rules"][0][0]["selectedStageIds"] == ["Stage_Approval"] and "Stage_Approval" not in stages
    waits = [r for n in d["nodes"] if n["id"] == "Stage_Vw2hJc" for g in n["data"]["entryConditions"][0]["rules"] for r in g
             if r["rule"] == "milestones-recorded"]
    assert waits and waits[0]["selectedMilestoneIds"] == ["Milestone_paymentCleared"]
    assert "Milestone_paymentCleared" not in {m["id"] for m in d["metadata"]["milestones"]}


def test_a_cli_that_hangs_or_is_missing_gives_no_verdict(monkeypatch):
    def hang(*args, **kwargs):
        raise c.subprocess.TimeoutExpired(cmd="uip", timeout=120)

    def missing(*args, **kwargs):
        raise FileNotFoundError("uip")

    for fake, word in ((hang, "timed out"), (missing, "uip")):
        monkeypatch.setattr(c.subprocess, "run", fake)
        out = c.run_validate()
        assert isinstance(out, str) and word in out, out


def test_a_cli_that_gives_no_verdict_exits_2(monkeypatch, capsys):
    monkeypatch.setattr(c, "run_validate", lambda: "Failed to register commands from tool 'maestro-tool'")
    assert c.main(["--findings"]) == 2 and "gave no verdict" in capsys.readouterr().out
