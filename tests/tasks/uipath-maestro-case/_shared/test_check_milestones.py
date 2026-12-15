"""Unit tests for check_milestones.py — the claims-wait-for-approval milestone grader.

Plans are the SlaResponse template with the milestone wire shapes the builder SDK
(feat/case-milestones-MST-17867) compiles: `{id, displayName, rules: [[{rule, ...}]]}`
on `metadata.milestones` or a stage's `data.milestones`, and
`{rule: "milestones-recorded", selectedMilestoneIds: [...]}` on Decision's entry.
"""

import copy
import json
import subprocess
import sys
from pathlib import Path

CHECKER = Path(__file__).with_name("check_milestones.py")
TEMPLATE = Path(__file__).parents[1] / "sla_response/templates/SlaResponse/SlaResponse/caseplan.json"
REVIEW_ID = "Stage_Qn7tBz"
REVIEW_TASK_ID = "tQn7tBz4Wm"
MS_ID = "Condition_AyPPAf"


def base():
    return json.loads(TEMPLATE.read_text())


def stage(plan, label):
    return next(n for n in plan["nodes"] if n["data"].get("label") == label)


def milestone(rule, mid=MS_ID, name="Claim Approved"):
    return {"id": mid, "displayName": name, "rules": [[dict(rule, id="Rule_Q0a6nI")]]}


def gate(plan, *ids):
    stage(plan, "Decision")["data"]["entryConditions"][0]["rules"] = [
        [{"rule": "milestones-recorded", "id": "Rule_Xz4pQw", "selectedMilestoneIds": list(ids)}]
    ]
    return plan


def case_milestone_plan():
    plan = base()
    plan["metadata"]["milestones"] = [
        milestone({"rule": "selected-stage-completed", "selectedStageIds": [REVIEW_ID]})
    ]
    return gate(plan, MS_ID)


def stage_milestone_plan(rule=None):
    plan = base()
    stage(plan, "Review")["data"]["milestones"] = [
        milestone(rule or {"rule": "selected-tasks-completed", "selectedTasksIds": [REVIEW_TASK_ID]})
    ]
    return gate(plan, MS_ID)


def run(tmp_path, plan):
    d = tmp_path / "SlaResponse/SlaResponse"
    d.mkdir(parents=True, exist_ok=True)
    (d / "caseplan.json").write_text(json.dumps(plan))
    return subprocess.run([sys.executable, str(CHECKER)], cwd=tmp_path, capture_output=True, text=True)


def ok(res):
    assert res.returncode == 0, res.stdout + res.stderr


def bad(res, needle):
    assert res.returncode == 1, res.stdout + res.stderr
    assert needle in res.stderr, res.stderr


# --- accepted modelings -----------------------------------------------------------------

def test_case_milestone_passes(tmp_path):
    ok(run(tmp_path, case_milestone_plan()))


def test_review_stage_milestone_on_selected_tasks_passes(tmp_path):
    ok(run(tmp_path, stage_milestone_plan()))


def test_review_stage_milestone_on_required_tasks_fails(tmp_path):
    """Not a stage-milestone rule (MILESTONE_RULE_NOT_ALLOWED)."""
    bad(run(tmp_path, stage_milestone_plan({"rule": "required-tasks-completed"})),
        "none is recorded only when Review finishes")


def test_gate_and_ed_with_stage_completed_passes(tmp_path):
    plan = case_milestone_plan()
    group = stage(plan, "Decision")["data"]["entryConditions"][0]["rules"][0]
    group.insert(0, {"rule": "selected-stage-completed", "id": "r1", "selectedStageIds": [REVIEW_ID]})
    ok(run(tmp_path, plan))


# --- rejected plans ---------------------------------------------------------------------

def test_template_as_is_fails(tmp_path):
    bad(run(tmp_path, base()), "no milestone")


def test_gate_removed_fails(tmp_path):
    plan = case_milestone_plan()
    stage(plan, "Decision")["data"]["entryConditions"] = base()["nodes"][2]["data"]["entryConditions"]
    bad(run(tmp_path, plan), "no milestones-recorded rule")


def test_gate_names_other_milestone_fails(tmp_path):
    plan = case_milestone_plan()
    plan["metadata"]["milestones"].append(
        milestone({"rule": "selected-stage-completed", "selectedStageIds": ["Stage_Kp3mRx"]}, mid="cOther", name="Intake Done")
    )
    gate(plan, "cOther")
    bad(run(tmp_path, plan), "none of which is recorded when Review finishes")


def test_or_group_without_wait_fails(tmp_path):
    plan = case_milestone_plan()
    stage(plan, "Decision")["data"]["entryConditions"][0]["rules"].append(
        [{"rule": "selected-stage-completed", "id": "r2", "selectedStageIds": [REVIEW_ID]}]
    )
    bad(run(tmp_path, plan), "no milestones-recorded rule")


def test_milestone_not_tied_to_review_fails(tmp_path):
    plan = case_milestone_plan()
    plan["metadata"]["milestones"][0]["rules"] = [[{"rule": "case-entered", "id": "r3"}]]
    bad(run(tmp_path, plan), "none is recorded only when Review finishes")


def test_case_milestone_on_stage_exited_fails(tmp_path):
    """"When Review finishes" means completed: a selected-stage-exited case milestone does not count."""
    plan = case_milestone_plan()
    plan["metadata"]["milestones"][0]["rules"] = [
        [{"rule": "selected-stage-exited", "id": "r4", "selectedStageIds": [REVIEW_ID]}]
    ]
    bad(run(tmp_path, plan), "none is recorded only when Review finishes")


def test_milestone_with_no_rules_fails(tmp_path):
    plan = case_milestone_plan()
    plan["metadata"]["milestones"][0]["rules"] = []
    bad(run(tmp_path, plan), "none is recorded only when Review finishes")


def test_stage_milestone_on_foreign_task_fails(tmp_path):
    bad(run(tmp_path, stage_milestone_plan({"rule": "selected-tasks-completed", "selectedTasksIds": ["t8Kp3mRxN2"]})),
        "none is recorded only when Review finishes")


def test_four_stages_fails(tmp_path):
    plan = case_milestone_plan()
    extra = copy.deepcopy(stage(plan, "Decision"))
    extra["id"] = "Stage_Extra1"
    extra["data"]["label"] = "Payout"
    plan["nodes"].append(extra)
    bad(run(tmp_path, plan), "expected exactly the stages")


def test_stage_milestone_mixing_review_and_other_task_fails(tmp_path):
    bad(run(tmp_path, stage_milestone_plan({"rule": "selected-tasks-completed", "selectedTasksIds": [REVIEW_TASK_ID, "tXp9Kq3Lsm"]})),
        "none is recorded only when Review finishes")


def test_stage_milestone_with_empty_task_list_fails(tmp_path):
    bad(run(tmp_path, stage_milestone_plan({"rule": "selected-tasks-completed", "selectedTasksIds": []})),
        "none is recorded only when Review finishes")


# --- every alternative, every required task, waits that open ----------------------------

def test_case_milestone_with_case_entered_alternative_fails(tmp_path):
    """One OR group tied to Review and one on case-entered records at case start."""
    plan = case_milestone_plan()
    plan["metadata"]["milestones"][0]["rules"].append([{"rule": "case-entered", "id": "r5"}])
    bad(run(tmp_path, plan), "none is recorded only when Review finishes")


def test_stage_milestone_with_other_alternative_fails(tmp_path):
    plan = stage_milestone_plan()
    stage(plan, "Review")["data"]["milestones"][0]["rules"].append(
        [{"rule": "task-exited", "id": "r6", "selectedTasksIds": [REVIEW_TASK_ID]}]
    )
    bad(run(tmp_path, plan), "none is recorded only when Review finishes")


def add_review_task(plan, task_id="tQn7tBz9Zx", **required):
    """Append a Review task; ``isRequired`` is set only when given, as the SDK writes it."""
    tasks = stage(plan, "Review")["data"]["tasks"]
    lane = tasks[0] if isinstance(tasks[0], list) else tasks
    second = copy.deepcopy(lane[0])
    second.pop("isRequired", None)
    second.update(id=task_id, elementId=f"{REVIEW_ID}-{task_id}", displayName="Second Check", **required)
    lane.append(second)
    return task_id


def add_second_required_review_task(plan, task_id="tQn7tBz9Zx"):
    return add_review_task(plan, task_id, isRequired=True)


def test_stage_milestone_on_one_of_two_required_tasks_fails(tmp_path):
    plan = stage_milestone_plan()
    add_second_required_review_task(plan)
    bad(run(tmp_path, plan), "none is recorded only when Review finishes")


def test_stage_milestone_on_all_required_tasks_passes(tmp_path):
    plan = stage_milestone_plan()
    second = add_second_required_review_task(plan)
    stage(plan, "Review")["data"]["milestones"][0]["rules"][0][0]["selectedTasksIds"].append(second)
    ok(run(tmp_path, plan))


def test_stage_milestone_on_element_id_fails(tmp_path):
    """The host matches selectedTasksIds against task.id only."""
    bad(run(tmp_path, stage_milestone_plan({"rule": "selected-tasks-completed", "selectedTasksIds": [f"{REVIEW_ID}-{REVIEW_TASK_ID}"]})),
        "none is recorded only when Review finishes")


def test_gate_also_waits_on_milestone_recorded_after_decision_fails(tmp_path):
    plan = case_milestone_plan()
    plan["metadata"]["milestones"].append(
        milestone({"rule": "selected-stage-completed", "selectedStageIds": ["Stage_Vw2hJc"]}, mid="cDone", name="Decided")
    )
    stage(plan, "Decision")["data"]["entryConditions"][0]["rules"][0].append(
        {"rule": "milestones-recorded", "id": "Rule_Circ01", "selectedMilestoneIds": ["cDone"]}
    )
    bad(run(tmp_path, plan), "Decision can never start")


def test_gate_also_waits_on_decision_stage_milestone_fails(tmp_path):
    plan = case_milestone_plan()
    stage(plan, "Decision")["data"]["milestones"] = [
        milestone({"rule": "selected-tasks-completed", "selectedTasksIds": ["tXp9Kq3Lsm"]}, mid="sDec", name="Paid")
    ]
    gate(plan, MS_ID, "sDec")
    bad(run(tmp_path, plan), "Decision can never start")


def test_gate_also_waits_on_required_stages_completed_fails(tmp_path):
    plan = case_milestone_plan()
    stage(plan, "Decision")["data"]["isRequired"] = True
    plan["metadata"]["milestones"].append(
        milestone({"rule": "required-stages-completed"}, mid="cAll", name="All Done")
    )
    gate(plan, MS_ID, "cAll")
    bad(run(tmp_path, plan), "Decision can never start")


def test_gate_also_waits_on_earlier_milestone_passes(tmp_path):
    plan = case_milestone_plan()
    plan["metadata"]["milestones"].append(
        milestone({"rule": "selected-stage-completed", "selectedStageIds": ["Stage_Kp3mRx"]}, mid="cIn", name="Intake Done")
    )
    gate(plan, MS_ID, "cIn")
    ok(run(tmp_path, plan))


def test_gate_on_undeclared_milestone_fails(tmp_path):
    plan = gate(case_milestone_plan(), MS_ID, "cGhost")
    bad(run(tmp_path, plan), "does not declare")


def test_renamed_stage_fails(tmp_path):
    plan = case_milestone_plan()
    stage(plan, "Intake")["data"]["label"] = "Archive"
    bad(run(tmp_path, plan), "expected exactly the stages")


def test_stage_milestone_skipping_task_without_required_flag_passes(tmp_path):
    """An omitted isRequired is not required: required-tasks-completed does not wait on it."""
    plan = stage_milestone_plan()
    add_review_task(plan)
    ok(run(tmp_path, plan))


def test_stage_milestone_skipping_optional_task_passes(tmp_path):
    plan = stage_milestone_plan()
    add_review_task(plan, isRequired=False)
    ok(run(tmp_path, plan))


def test_gate_also_waits_on_required_stages_completed_when_decision_has_no_flag_passes(tmp_path):
    """required-stages-completed waits only on stages marked isRequired: true."""
    plan = case_milestone_plan()
    stage(plan, "Decision")["data"].pop("isRequired", None)
    plan["metadata"]["milestones"].append(milestone({"rule": "required-stages-completed"}, mid="cAll", name="All Done"))
    gate(plan, MS_ID, "cAll")
    ok(run(tmp_path, plan))


def test_gate_also_waits_on_required_stages_completed_when_decision_optional_passes(tmp_path):
    plan = case_milestone_plan()
    stage(plan, "Decision")["data"]["isRequired"] = False
    plan["metadata"]["milestones"].append(milestone({"rule": "required-stages-completed"}, mid="cAll", name="All Done"))
    gate(plan, MS_ID, "cAll")
    ok(run(tmp_path, plan))


def test_case_milestone_and_ing_case_entered_with_review_fails(tmp_path):
    """case-entered holds only at case start, so it never fires together with Review completing."""
    plan = case_milestone_plan()
    plan["metadata"]["milestones"][0]["rules"][0].insert(0, {"rule": "case-entered", "id": "r7"})
    bad(run(tmp_path, plan), "none is recorded only when Review finishes")


def test_case_milestone_with_dead_case_entered_alternative_passes(tmp_path):
    """An OR alternative that never fires cannot record early, so the Review alternative decides."""
    plan = case_milestone_plan()
    plan["metadata"]["milestones"][0]["rules"].append([
        {"rule": "case-entered", "id": "r8"},
        {"rule": "selected-stage-completed", "id": "r9", "selectedStageIds": [REVIEW_ID]},
    ])
    ok(run(tmp_path, plan))


def test_gate_also_waits_on_milestone_that_never_records_fails(tmp_path):
    plan = case_milestone_plan()
    plan["metadata"]["milestones"].append({"id": "cNever", "displayName": "Never", "rules": [[
        {"rule": "case-entered", "id": "r10"},
        {"rule": "selected-stage-completed", "id": "r11", "selectedStageIds": ["Stage_Kp3mRx"]},
    ]]})
    gate(plan, MS_ID, "cNever")
    bad(run(tmp_path, plan), "never records")


# --- recording viability follows the rules that lower to an event (SDK lowersToEvent) ---

def test_gate_also_waits_on_stage_milestone_with_empty_task_selection_fails(tmp_path):
    """selected-tasks-completed with no tasks lowers to no event, so cNever is never recorded."""
    plan = case_milestone_plan()
    stage(plan, "Review")["data"]["milestones"] = [{"id": "cNever", "displayName": "Never", "rules": [[
        {"rule": "selected-tasks-completed", "id": "rEmpty", "selectedTasksIds": []},
    ]]}]
    gate(plan, MS_ID, "cNever")
    bad(run(tmp_path, plan), "never records")


def test_gate_also_waits_on_milestone_with_empty_task_exited_fails(tmp_path):
    plan = case_milestone_plan()
    stage(plan, "Review")["data"]["milestones"] = [{"id": "cNever", "displayName": "Never", "rules": [[
        {"rule": "task-exited", "id": "rExit", "selectedTasksIds": []},
    ]]}]
    gate(plan, MS_ID, "cNever")
    bad(run(tmp_path, plan), "never records")


def test_gate_also_waits_on_any_escalation_of_breach_only_sla_fails(tmp_path):
    """ANY_ESCALATION expands to the SLA's at-risk escalations; a breach-only SLA has none."""
    plan = case_milestone_plan()
    plan["metadata"].setdefault("slaRules", []).append(
        {"id": "sla_breachOnly", "displayName": "Breach only", "count": 1, "unit": "d", "escalationRule": [
            {"id": "esc_brch01", "displayName": "Breached", "triggerInfo": {"type": "sla-breached"}},
        ]}
    )
    plan["metadata"]["milestones"].append({"id": "cNever", "displayName": "Never", "rules": [[
        {"rule": "sla-status-change", "id": "rSla", "slaId": "sla_breachOnly", "escalationId": "any"},
    ]]})
    gate(plan, MS_ID, "cNever")
    bad(run(tmp_path, plan), "never records")


def test_case_milestone_mixed_group_with_eventless_member_passes(tmp_path):
    """An eventless member drops out of its AND group; the Review rule still records it."""
    plan = case_milestone_plan()
    plan["metadata"]["milestones"][0]["rules"][0].append(
        {"rule": "selected-tasks-completed", "id": "rEmpty2", "selectedTasksIds": []}
    )
    ok(run(tmp_path, plan))


def test_case_milestone_with_eventless_only_alternative_passes(tmp_path):
    """An OR alternative whose only rule lowers to no event records nothing, so it cannot record early."""
    plan = case_milestone_plan()
    plan["metadata"]["milestones"][0]["rules"].append(
        [{"rule": "selected-tasks-completed", "id": "rEmpty3", "selectedTasksIds": []}]
    )
    ok(run(tmp_path, plan))
