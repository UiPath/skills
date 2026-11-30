#!/usr/bin/env python3
"""Claims case waits on an approval milestone (MST-17867).

The SlaResponse plan (Intake -> Review -> Decision) must record a milestone when
Review finishes, and Decision must not start until that milestone is recorded.
Two modelings are correct, and both pass:

- a case milestone (``metadata.milestones[]``) with a ``selected-stage-completed``
  rule naming Review's stage id. ``selected-stage-exited`` does not count: "when
  Review finishes" means Review completed, and an exited stage may not have;
- a Review stage milestone (``nodes[Review].data.milestones[]``) with a
  ``selected-tasks-completed`` rule whose non-empty ``selectedTasksIds`` are all Review
  tasks. ``required-tasks-completed`` is not a stage-milestone rule
  (``MILESTONE_RULE_NOT_ALLOWED``), so it does not count.

Decision gates on it: every rule group of every Decision entry condition carries a
``milestones-recorded`` rule whose ``selectedMilestoneIds`` names such a milestone.
A group without it would let Decision start before the moment is recorded.
The plan keeps its three stages.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.sla_response_check import (  # noqa: E402
    fail,
    label_of,
    read_plan,
    stage_by_label,
    stage_nodes,
)

MILESTONES_RECORDED = "milestones-recorded"


def iter_rules(rules: object):
    """Every rule dict in a DNF ``rules`` list (``[[rule, ...], ...]``)."""
    for group in rules if isinstance(rules, list) else []:
        for rule in group if isinstance(group, list) else []:
            if isinstance(rule, dict):
                yield rule


def review_task_ids(review: dict) -> set[str]:
    ids: set[str] = set()
    for lane in (review.get("data") or {}).get("tasks") or []:
        for task in lane if isinstance(lane, list) else [lane]:
            if isinstance(task, dict):
                ids.update(v for v in (task.get("id"), task.get("elementId")) if v)
    return ids


def ties_case_milestone_to_review(rule: dict, review_id: str) -> bool:
    if rule.get("rule") != "selected-stage-completed":
        return False
    ids = rule.get("selectedStageIds")
    if ids is None and rule.get("selectedStageId"):
        ids = [rule["selectedStageId"]]
    return isinstance(ids, list) and review_id in ids


def ties_stage_milestone_to_review(rule: dict, task_ids: set[str]) -> bool:
    if rule.get("rule") != "selected-tasks-completed":
        return False
    ids = rule.get("selectedTasksIds")
    return isinstance(ids, list) and bool(ids) and set(ids) <= task_ids


def approval_milestones(plan: dict, review: dict) -> dict[str, str]:
    """``{milestoneId: where}`` for every milestone recorded when Review finishes."""
    out: dict[str, str] = {}
    review_id = review.get("id")
    for ms in (plan.get("metadata") or {}).get("milestones") or []:
        if ms.get("id") and any(ties_case_milestone_to_review(r, review_id) for r in iter_rules(ms.get("rules"))):
            out[ms["id"]] = f"case milestone {ms.get('displayName')!r}"
    task_ids = review_task_ids(review)
    for ms in (review.get("data") or {}).get("milestones") or []:
        if ms.get("id") and any(ties_stage_milestone_to_review(r, task_ids) for r in iter_rules(ms.get("rules"))):
            out[ms["id"]] = f"Review stage milestone {ms.get('displayName')!r}"
    return out


def all_milestones(plan: dict) -> list[str]:
    found = [f"case:{m.get('displayName')}" for m in (plan.get("metadata") or {}).get("milestones") or []]
    for node in stage_nodes(plan):
        found += [f"{label_of(node)}:{m.get('displayName')}" for m in (node.get("data") or {}).get("milestones") or []]
    return found


def main() -> None:
    plan = read_plan()
    stages = stage_nodes(plan)
    if len(stages) != 3:
        fail(f"expected 3 stages (Intake, Review, Decision), found {len(stages)}: {[label_of(n) for n in stages]}")
    review = stage_by_label(plan, "Review")
    decision = stage_by_label(plan, "Decision")

    present = all_milestones(plan)
    if not present:
        fail("no milestone in metadata.milestones or any stage's data.milestones")
    approval = approval_milestones(plan, review)
    if not approval:
        fail(
            f"milestones {present} exist, but none is recorded when Review finishes: need a case milestone "
            f"with selected-stage-completed naming {review.get('id')!r}, or a Review stage milestone with "
            f"selected-tasks-completed naming only Review tasks"
        )

    conditions = (decision.get("data") or {}).get("entryConditions") or []
    if not conditions:
        fail("Decision has no entry conditions")
    for cond in conditions:
        groups = cond.get("rules") if isinstance(cond.get("rules"), list) else []
        if not groups:
            fail(f"Decision entry condition {cond.get('displayName')!r} has no rules")
        for group in groups:
            waits = [
                r for r in (group if isinstance(group, list) else [])
                if isinstance(r, dict) and r.get("rule") == MILESTONES_RECORDED
            ]
            if not waits:
                kinds = [r.get("rule") for r in group if isinstance(r, dict)] if isinstance(group, list) else group
                fail(
                    f"Decision entry condition {cond.get('displayName')!r} has a rule group {kinds} with no "
                    f"{MILESTONES_RECORDED} rule, so Decision can start before the approval is recorded"
                )
            named = {mid for r in waits for mid in (r.get("selectedMilestoneIds") or [])}
            if not named & approval.keys():
                fail(
                    f"Decision entry condition {cond.get('displayName')!r} waits on milestone ids {sorted(named)}, "
                    f"none of which is recorded when Review finishes ({sorted(approval)})"
                )

    print(f"PASS: Decision waits on {', '.join(approval.values())}; 3 stages")


if __name__ == "__main__":
    main()
