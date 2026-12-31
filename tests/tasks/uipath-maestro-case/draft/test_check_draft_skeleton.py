"""Unit tests for the draft-mode skeleton and build graders (no CLI, no tenant)."""

import copy
import json
import os
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_HERE, "..", "_shared"))
sys.path.insert(0, os.path.join(_HERE, "..", "_setup"))

import check_draft_skeleton  # noqa: E402
import check_draft_word_build  # noqa: E402
import check_gate_snapshot  # noqa: E402
import check_no_blank_boxes  # noqa: E402
import draft_case  # noqa: E402
import save_gate_plan  # noqa: E402
from draft_fixtures import SKELETON, TIMER_SKELETON, built, write_project  # noqa: E402


def test_skeleton_passes():
    assert check_draft_skeleton.problems(SKELETON, trigger="manual", routed=True) == []


def test_timer_skeleton_passes_and_names_its_trigger():
    assert check_draft_skeleton.problems(TIMER_SKELETON, trigger="timer", routed=True) == []
    assert any("trigger" in p for p in check_draft_skeleton.problems(TIMER_SKELETON, trigger="manual"))


def test_placeholder_event_trigger_passes_but_a_connector_bound_one_fails():
    doc = copy.deepcopy(SKELETON)
    doc["nodes"][0]["data"]["inputs"] = {"serviceType": "Intsvc.EventTrigger", "context": [{"name": "objectName", "value": "Supplier"}]}
    assert check_draft_skeleton.problems(doc, trigger="manual,event", routed=True) == []
    assert any("trigger" in p for p in check_draft_skeleton.problems(doc, trigger="manual"))
    bound = copy.deepcopy(doc)
    bound["nodes"][0]["data"]["inputs"]["connectionId"] = "c-1"
    assert any("trigger" in p for p in check_draft_skeleton.problems(bound, trigger="manual,event"))
    for context in ([], [{"name": "objectName", "value": "Supplier"}] * 2):
        odd = copy.deepcopy(doc)
        odd["nodes"][0]["data"]["inputs"]["context"] = context
        assert any("trigger" in p for p in check_draft_skeleton.problems(odd, trigger="manual,event"))
    doc["nodes"][0]["data"]["inputs"]["context"].append({"name": "connectorKey", "value": "uipath-x"})
    assert any("trigger" in p for p in check_draft_skeleton.problems(doc, trigger="manual,event"))


def test_built_task_fails_the_skeleton():
    doc = copy.deepcopy(SKELETON)
    doc["nodes"][1]["data"]["tasks"][0][0]["data"] = {"name": "x", "folderPath": "Shared"}
    assert any("built tasks" in p for p in check_draft_skeleton.problems(doc))


def test_box_without_kind_suffix_fails():
    doc = copy.deepcopy(SKELETON)
    doc["nodes"][1]["data"]["tasks"][0][0]["displayName"] = "Extract claim data"
    assert any("[<Kind>]" in p for p in check_draft_skeleton.problems(doc))


def test_producer_hint_is_part_of_the_label():
    assert draft_case.BOX_LABEL.fullmatch("Adjuster review [Human task] → decision")
    assert draft_case.BOX_LABEL.fullmatch("Adjuster review [Human task] -> decision")
    assert not draft_case.BOX_LABEL.fullmatch("[Agent]")


def test_routed_needs_an_expression_and_an_outcome_name():
    doc = copy.deepcopy(SKELETON)
    for node in doc["nodes"][1:]:
        for cond in node["data"]["entryConditions"]:
            for group in cond["rules"]:
                for rule in group:
                    rule.pop("conditionExpression", None)
    assert any("routes on an expression" in p for p in check_draft_skeleton.problems(doc, routed=True))
    doc = copy.deepcopy(SKELETON)
    doc["nodes"][3]["data"]["entryConditions"][0]["displayName"] = ""
    assert any("outcome name" in p for p in check_draft_skeleton.problems(doc, routed=True))


def test_stage_without_entry_condition_fails():
    doc = copy.deepcopy(SKELETON)
    doc["nodes"][2]["data"]["entryConditions"] = []
    assert any("entry condition" in p for p in check_draft_skeleton.problems(doc))


def test_too_few_boxes_or_stages_fail():
    assert any("blank boxes" in p for p in check_draft_skeleton.problems(SKELETON, min_boxes=9))
    assert any("stages" in p for p in check_draft_skeleton.problems(SKELETON, min_stages=9))


def test_tasks_reads_lanes_in_plan_order_with_stage_labels():
    rows = draft_case.tasks(SKELETON)
    assert [stage for stage, _ in rows][:3] == ["Intake", "Intake", "Review"]
    assert draft_case.label_of(rows[0][1]) == "Extract claim data [Agent]"


def test_word_build_wants_every_task_built_and_no_outline_name():
    assert check_draft_word_build.problems(built(SKELETON)) == []
    assert any("blank tasks" in p for p in check_draft_word_build.problems(SKELETON))
    one_blank = built(SKELETON)
    one_blank["nodes"][1]["data"]["tasks"][0][0]["data"] = {}
    assert any("blank tasks" in p for p in check_draft_word_build.problems(one_blank))
    doc = built(SKELETON)
    doc["nodes"][1]["data"]["tasks"][0][0]["displayName"] = "Extract claim data [Agent]"
    assert any("outline boxes" in p for p in check_draft_word_build.problems(doc))


def test_no_blank_boxes_after_build_it(tmp_path, monkeypatch):
    write_project(tmp_path, built(SKELETON))
    monkeypatch.chdir(tmp_path)
    assert check_no_blank_boxes.main() == 0


def test_no_blank_boxes_fails_on_a_skeleton(tmp_path, monkeypatch):
    write_project(tmp_path, SKELETON)
    monkeypatch.chdir(tmp_path)
    assert check_no_blank_boxes.main() == 1


def test_no_blank_boxes_fails_on_a_kept_suffix(tmp_path, monkeypatch):
    doc = built(SKELETON)
    doc["nodes"][2]["data"]["tasks"][0][0]["displayName"] = "Adjuster review [Human task]"
    write_project(tmp_path, doc)
    monkeypatch.chdir(tmp_path)
    assert check_no_blank_boxes.main() == 1


def test_no_blank_boxes_fails_on_a_blank_task_without_a_suffix(tmp_path, monkeypatch):
    doc = built(SKELETON)
    doc["nodes"][1]["data"]["tasks"][0][0]["data"] = {}
    write_project(tmp_path, doc)
    monkeypatch.chdir(tmp_path)
    assert check_no_blank_boxes.main() == 1


def test_box_kind_must_match_its_blank_task_type():
    doc = copy.deepcopy(SKELETON)
    draft_case.tasks(doc)[2][1]["type"] = "process"  # `[Human task]` on a process box
    assert any("Box kinds table" in p for p in check_draft_skeleton.problems(doc))


def test_app_kind_is_a_connector_box_whatever_its_case():
    doc = copy.deepcopy(SKELETON)
    draft_case.tasks(doc)[4][1]["displayName"] = "Create the item [monday.com]"
    assert check_draft_skeleton.problems(doc, trigger="manual", routed=True) == []
    draft_case.tasks(doc)[4][1]["type"] = "wait-for-connector"
    assert check_draft_skeleton.problems(doc, trigger="manual", routed=True) == []
    draft_case.tasks(doc)[4][1]["type"] = "process"
    assert any("Box kinds table" in p for p in check_draft_skeleton.problems(doc))


def test_skeleton_may_keep_only_its_own_warnings():
    kept = [{"Code": "TASK_NOT_CONFIGURED"}]
    defects = ["CASE_MGMT_STAGE_ENTRY_CONDITION_MATCHES_CASE_EXIT_CONDITION", "CASE_MGMT_STAGE_TASKS_MISSING"]
    issues = kept + [{"Code": code} for code in defects]
    assert draft_case.unexpected_codes(issues, draft_case.SKELETON_WARNINGS) == defects
    assert draft_case.unexpected_codes(kept, draft_case.SKELETON_WARNINGS) == []


def test_validate_fails_on_a_finding_a_skeleton_may_not_keep(monkeypatch):
    issues = [{"Code": "TASK_NOT_CONFIGURED"}, {"Code": "CASE_MGMT_STAGE_TASKS_MISSING"}]
    out = json.dumps({"Data": {"Status": "Valid", "Issues": issues}})
    monkeypatch.setattr(draft_case.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, out, ""))
    assert draft_case.validate("caseplan.case", draft_case.SKELETON_WARNINGS) == 1
    assert draft_case.validate("caseplan.case") == 0


def test_skeleton_checker_validates_against_its_warning_list(tmp_path, monkeypatch):
    write_project(tmp_path, SKELETON)
    monkeypatch.chdir(tmp_path)
    seen = []
    monkeypatch.setattr(check_draft_skeleton, "validate", lambda path, allowed=None: seen.append(allowed) or 0)
    assert check_draft_skeleton.main(["--trigger", "manual", "--routed"]) == 0
    assert seen == [draft_case.SKELETON_WARNINGS]


def test_skeleton_checker_exports_the_plan_it_read(tmp_path, monkeypatch):
    write_project(tmp_path, SKELETON)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(check_draft_skeleton, "validate", lambda path, allowed=None: 0)
    assert check_draft_skeleton.main(["--export", "draft-gate-plan.json"]) == 0
    assert json.loads((tmp_path / "draft-gate-plan.json").read_text()) == SKELETON
    assert check_draft_skeleton.main([]) == 0


def test_validate_fails_when_the_plan_is_not_valid(monkeypatch):
    def result(status, code):
        out = json.dumps({"Data": {"Status": status, "Issues": []}})
        monkeypatch.setattr(draft_case.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, code, out, ""))
        return draft_case.validate("caseplan.case")

    assert result("Invalid", 0) == 1
    assert result("Valid", 1) == 1


def test_checkers_fail_on_the_wrong_plan_before_they_validate(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    seen = []
    monkeypatch.setattr(check_draft_skeleton, "validate", lambda path, allowed=None: seen.append(path) or 0)
    monkeypatch.setattr(check_draft_word_build, "validate", lambda path: seen.append(path) or 0)
    write_project(tmp_path, SKELETON)
    assert check_draft_word_build.main() == 1
    write_project(tmp_path, built(SKELETON))
    assert check_draft_skeleton.main([]) == 1
    assert seen == []
    assert check_draft_word_build.main() == 0
    assert len(seen) == 1


def test_no_blank_boxes_fails_on_a_plan_with_no_task(tmp_path, monkeypatch):
    doc = built(SKELETON)
    for node in doc["nodes"][1:]:
        node["data"]["tasks"] = []
    write_project(tmp_path, doc)
    monkeypatch.chdir(tmp_path)
    assert check_no_blank_boxes.main() == 1


def _gate_run(tmp_path, monkeypatch, doc, save: bool = True) -> int:
    """One turn's checks: the save, then the grader."""
    for old in tmp_path.glob("**/caseplan.case"):
        old.unlink()
    write_project(tmp_path, doc)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DRAFT_GATE_SNAPSHOT", str(tmp_path.parent / f"{tmp_path.name}-gate"))
    if save:
        assert save_gate_plan.main([]) == 0
    return check_gate_snapshot.main()


def test_gate_snapshot_fails_when_no_plan_was_saved(tmp_path, monkeypatch, capsys):
    assert _gate_run(tmp_path, monkeypatch, built(SKELETON), save=False) == 1
    assert "no plan was saved at the gate" in capsys.readouterr().err


def test_a_second_save_does_not_replace_the_first(tmp_path, monkeypatch):
    assert _gate_run(tmp_path, monkeypatch, SKELETON) == 0
    assert _gate_run(tmp_path, monkeypatch, built(SKELETON)) == 0
    saved = tmp_path.parent / f"{tmp_path.name}-gate" / "Sol" / "Sketch" / "caseplan.case"
    assert json.loads(saved.read_text()) == SKELETON


def test_a_save_that_finds_no_plan_leaves_the_next_one_to_save(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DRAFT_GATE_SNAPSHOT", str(tmp_path.parent / f"{tmp_path.name}-gate"))
    assert save_gate_plan.main([]) == 0
    assert not os.path.exists(save_gate_plan.snapshot_dir())
    assert _gate_run(tmp_path, monkeypatch, SKELETON) == 0


def test_reset_drops_the_copy_of_an_earlier_run(tmp_path, monkeypatch):
    assert _gate_run(tmp_path, monkeypatch, SKELETON) == 0
    assert save_gate_plan.main(["--reset"]) == 0
    assert not os.path.exists(save_gate_plan.snapshot_dir())
    assert save_gate_plan.main(["--reset"]) == 0
    assert _gate_run(tmp_path, monkeypatch, built(SKELETON)) == 1


def test_save_and_grader_use_the_same_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("DRAFT_GATE_SNAPSHOT", raising=False)
    assert save_gate_plan.snapshot_dir() == check_gate_snapshot.snapshot_path()


def test_gate_snapshot_passes_a_skeleton_then_its_build(tmp_path, monkeypatch):
    assert _gate_run(tmp_path, monkeypatch, SKELETON) == 0
    assert _gate_run(tmp_path, monkeypatch, built(SKELETON)) == 0


def test_gate_snapshot_fails_a_plan_built_before_the_gate(tmp_path, monkeypatch):
    assert _gate_run(tmp_path, monkeypatch, built(SKELETON)) == 1
    assert _gate_run(tmp_path, monkeypatch, built(SKELETON)) == 1


def test_gate_snapshot_fails_a_build_that_drops_or_renames_a_task(tmp_path, monkeypatch):
    assert _gate_run(tmp_path, monkeypatch, SKELETON) == 0
    renamed = built(SKELETON)
    renamed["nodes"][1]["data"]["tasks"][0][0]["displayName"] = "Something else"
    assert _gate_run(tmp_path, monkeypatch, renamed) == 1
    dropped = built(SKELETON)
    dropped["nodes"][1]["data"]["tasks"] = dropped["nodes"][1]["data"]["tasks"][1:]
    assert _gate_run(tmp_path, monkeypatch, dropped) == 1


def _waits(doc: dict) -> dict:
    """The fixture with its second Intake task waiting for the first, as a compiled sequence does."""
    out = copy.deepcopy(doc)
    rule = {"rule": "selected-tasks-completed", "id": "Rule_x", "selectedTasksIds": ["t1"]}
    out["nodes"][1]["data"]["tasks"][1][0]["entryConditions"] = [{"id": "Condition_x", "rules": [[rule]]}]
    return out


def test_gate_snapshot_passes_a_build_that_renumbers_tasks_and_rules(tmp_path, monkeypatch):
    assert _gate_run(tmp_path, monkeypatch, _waits(SKELETON)) == 0
    renumbered = built(_waits(SKELETON))
    lanes = renumbered["nodes"][1]["data"]["tasks"]
    lanes[0][0]["id"] = "n1"
    lanes[1][0]["entryConditions"][0]["rules"][0][0].update(id="Rule_y", selectedTasksIds=["n1"])
    assert _gate_run(tmp_path, monkeypatch, renumbered) == 0


def test_gate_snapshot_fails_a_build_that_reverses_two_tasks(tmp_path, monkeypatch):
    assert _gate_run(tmp_path, monkeypatch, _waits(SKELETON)) == 0
    reversed_ = built(_waits(SKELETON))
    reversed_["nodes"][1]["data"]["tasks"].reverse()
    assert _gate_run(tmp_path, monkeypatch, reversed_) == 1


def test_gate_snapshot_fails_a_build_that_changes_the_routing(tmp_path, monkeypatch):
    assert _gate_run(tmp_path, monkeypatch, SKELETON) == 0
    rerouted = built(SKELETON)
    rerouted["nodes"][3]["data"]["entryConditions"][0]["rules"][0][0]["conditionExpression"] = '=js:vars.decision !== "Reject"'
    assert _gate_run(tmp_path, monkeypatch, rerouted) == 1


def test_gate_snapshot_fails_a_build_that_drops_a_stage_condition_or_splits_a_rule_group(tmp_path, monkeypatch):
    doc = copy.deepcopy(SKELETON)
    rule = {"rule": "selected-stage-completed", "id": "Rule_g", "selectedStageIds": ["Stage_a"]}
    doc["nodes"][2]["data"]["entryConditions"][0]["rules"][0].append(rule)
    assert _gate_run(tmp_path, monkeypatch, doc) == 0
    dropped = built(doc)
    dropped["nodes"][3]["data"]["entryConditions"] = []
    assert _gate_run(tmp_path, monkeypatch, dropped) == 1
    split = built(doc)
    group = split["nodes"][2]["data"]["entryConditions"][0]["rules"][0]
    split["nodes"][2]["data"]["entryConditions"][0]["rules"] = [[group[0]], [group[1]]]
    assert _gate_run(tmp_path, monkeypatch, split) == 1


def test_gate_snapshot_ignores_regenerated_condition_and_stage_ids(tmp_path, monkeypatch):
    doc = copy.deepcopy(SKELETON)
    doc["nodes"][2]["data"]["entryConditions"][0]["rules"][0][0]["selectedStageIds"] = ["Stage_a"]
    assert _gate_run(tmp_path, monkeypatch, doc) == 0
    regen = built(doc)
    regen["nodes"][1]["id"] = "Stage_new"
    cond = regen["nodes"][2]["data"]["entryConditions"][0]
    cond["id"] = "Condition_new"
    cond["rules"][0][0].update(id="Rule_new", selectedStageIds=["Stage_new"])
    assert _gate_run(tmp_path, monkeypatch, regen) == 0


def test_gate_snapshot_fails_a_build_that_drops_a_wait_or_a_required_flag(tmp_path, monkeypatch):
    assert _gate_run(tmp_path, monkeypatch, _waits(SKELETON)) == 0
    no_wait = built(_waits(SKELETON))
    no_wait["nodes"][1]["data"]["tasks"][1][0]["entryConditions"] = []
    assert _gate_run(tmp_path, monkeypatch, no_wait) == 1
    optional = built(_waits(SKELETON))
    optional["nodes"][1]["data"]["tasks"][0][0]["isRequired"] = False
    assert _gate_run(tmp_path, monkeypatch, optional) == 1
