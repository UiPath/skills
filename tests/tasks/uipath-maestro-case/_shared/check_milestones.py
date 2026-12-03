#!/usr/bin/env python3
"""Claims case waits on an approval milestone (MST-17867).

The SlaResponse plan (Intake -> Review -> Decision) must record a milestone when
Review finishes, and Decision must not start until that milestone is recorded.
Two modelings are correct, and both pass:

- a case milestone (``metadata.milestones[]``) with a ``selected-stage-completed``
  rule naming Review's stage id. ``selected-stage-exited`` does not count: "when
  Review finishes" means Review completed, and an exited stage may not have;
- a Review stage milestone (``nodes[Review].data.milestones[]``) with a
  ``selected-tasks-completed`` rule whose ``selectedTasksIds`` are Review task ids
  (``task.id``; the host ignores ``elementId`` there) and include every task Review's
  completion waits on: its ``required-tasks-completed`` exit means every task marked
  ``isRequired`` (an omitted flag is optional). ``required-tasks-completed`` is not a stage-milestone
  rule (``MILESTONE_RULE_NOT_ALLOWED``), so it does not count.

A milestone's ``rules`` are OR groups of AND rules: it counts only when *every* group
has such a rule, since one group without it can record the milestone before Review
finishes. Only rules that lower to an event count, as the SDK's ``lowersToEvent`` and
the platform converter decide: a ``selected-tasks-completed`` or ``task-exited`` rule
with no tasks, ``sla-status-change`` on ``any`` escalation of an SLA with no at-risk
escalation, and the like drop out of their AND group. A group left with no rule, or
that ANDs ``case-entered`` (true only at case start) with another rule, is dead and
ignored; at least one live group must remain.

Decision gates on it: every rule group of every Decision entry condition carries a
``milestones-recorded`` rule whose ``selectedMilestoneIds`` names such a milestone.
A group without it would let Decision start before the moment is recorded. No
milestone a group waits on may be undeclared, have no live group (it never records),
or record only once Decision has started (a Decision stage milestone, or a case
milestone whose every live group names Decision, its tasks or its SLA, or waits on
``required-stages-completed`` while Decision is a primary stage marked
``isRequired``): that group could never open.
The plan keeps its three stages, Intake, Review and Decision.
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
STAGES = ["Intake", "Review", "Decision"]


def groups_of(rules: object) -> list[list[dict]]:
    """A DNF ``rules`` list (``[[rule, ...], ...]``) as its groups of rule dicts."""
    return [
        [r for r in group if isinstance(r, dict)]
        for group in (rules if isinstance(rules, list) else [])
        if isinstance(group, list)
    ]


def sla_rules(plan: dict) -> list[dict]:
    """Every SLA of the plan, case ones first, then each stage's."""
    out = [s for s in (plan.get("metadata") or {}).get("slaRules") or [] if isinstance(s, dict)]
    for node in stage_nodes(plan):
        out += [s for s in (node.get("data") or {}).get("slaRules") or [] if isinstance(s, dict)]
    return out


def lowers_to_event(rule: dict, plan: dict, owner: dict | None) -> bool:
    """True when the platform converter writes an event for ``rule`` in a milestone owned
    by stage ``owner`` (None for a case milestone). Mirrors the SDK's ``lowersToEvent``
    (builder-sdk ``check-milestones.ts``); kinds with no empty form always lower."""
    kind = rule.get("rule")
    if kind == "case-entered":
        # selectedTriggerIds: [] maps to no trigger; absent means any trigger.
        triggers = rule.get("selectedTriggerIds")
        return triggers is None or bool(triggers)
    if kind in ("selected-tasks-completed", "task-exited"):
        return bool(rule.get("selectedTasksIds"))
    if kind == "current-stage-entered":
        return owner is not None
    if kind == "required-tasks-completed":
        return owner is not None and bool(required_task_ids(owner))
    if kind == "required-stages-completed":
        return any(
            (n.get("data") or {}).get("isRequired") and (n.get("data") or {}).get("stageType") != "secondary"
            for n in stage_nodes(plan)
        )
    if kind == "sla-status-change":
        # "any" expands to one event per at-risk escalation of the SLA (the last one with that id).
        if rule.get("escalationId") != "any":
            return True
        matches = [s for s in sla_rules(plan) if s.get("id") == rule.get("slaId")]
        if not matches:
            return True
        return any(
            ((e or {}).get("triggerInfo") or {}).get("type") == "at-risk"
            for e in matches[-1].get("escalationRule") or []
        )
    if kind == "milestones-recorded":
        named = {
            ms.get("id")
            for _, ms in declared_milestones(plan).values()
            if str(ms.get("displayName") or "").strip()
        }
        return any(mid in named for mid in rule.get("selectedMilestoneIds") or [])
    return True


def live_groups(rules: object, plan: dict, owner: dict | None) -> list[list[dict]]:
    """The OR alternatives of ``rules`` that record, each cut to its rules that lower to an
    event. A group with none left, or one that ANDs ``case-entered`` with a later event,
    never fires and is left out."""
    out = []
    for group in groups_of(rules):
        live = [r for r in group if lowers_to_event(r, plan, owner)]
        if not live or (any(r.get("rule") == "case-entered" for r in live) and len(live) > 1):
            continue
        out.append(live)
    return out


def every_live_group(rules: object, plan: dict, owner: dict | None, test) -> bool:
    """True when ``rules`` has a live group and each live group holds a rule passing ``test``."""
    groups = live_groups(rules, plan, owner)
    return bool(groups) and all(any(test(r) for r in group) for group in groups)


def tasks_of(stage: dict) -> list[dict]:
    out: list[dict] = []
    for lane in (stage.get("data") or {}).get("tasks") or []:
        out += [t for t in (lane if isinstance(lane, list) else [lane]) if isinstance(t, dict)]
    return out


def task_ids(stage: dict) -> set[str]:
    return {t["id"] for t in tasks_of(stage) if t.get("id")}


def required_task_ids(stage: dict) -> set[str]:
    """The tasks a ``required-tasks-completed`` exit waits on: those marked ``isRequired`` (omitted is optional)."""
    return {t["id"] for t in tasks_of(stage) if t.get("id") and t.get("isRequired")}


def stage_ids_of(rule: dict) -> list:
    ids = rule.get("selectedStageIds")
    if ids is None and rule.get("selectedStageId"):
        ids = [rule["selectedStageId"]]
    return ids if isinstance(ids, list) else []


def ties_case_milestone_to_review(rule: dict, review_id: str) -> bool:
    return rule.get("rule") == "selected-stage-completed" and review_id in stage_ids_of(rule)


def ties_stage_milestone_to_review(rule: dict, ids: set[str], required: set[str]) -> bool:
    if rule.get("rule") != "selected-tasks-completed":
        return False
    selected = rule.get("selectedTasksIds")
    return isinstance(selected, list) and bool(selected) and required <= set(selected) <= ids


def approval_milestones(plan: dict, review: dict) -> dict[str, str]:
    """``{milestoneId: where}`` for every milestone recorded only once Review finishes."""
    out: dict[str, str] = {}
    review_id = review.get("id")
    for ms in (plan.get("metadata") or {}).get("milestones") or []:
        if ms.get("id") and every_live_group(ms.get("rules"), plan, None, lambda r: ties_case_milestone_to_review(r, review_id)):
            out[ms["id"]] = f"case milestone {ms.get('displayName')!r}"
    ids, required = task_ids(review), required_task_ids(review)
    for ms in (review.get("data") or {}).get("milestones") or []:
        if ms.get("id") and every_live_group(ms.get("rules"), plan, review, lambda r: ties_stage_milestone_to_review(r, ids, required)):
            out[ms["id"]] = f"Review stage milestone {ms.get('displayName')!r}"
    return out


def mentions(value: object, ids: set[str]) -> bool:
    if isinstance(value, str):
        return value in ids
    if isinstance(value, list):
        return any(mentions(v, ids) for v in value)
    if isinstance(value, dict):
        return any(mentions(v, ids) for k, v in value.items() if k != "id")
    return False


def declared_milestones(plan: dict) -> dict[str, tuple[str | None, dict]]:
    """``{milestoneId: (owning stage id or None for the case, milestone)}``."""
    out: dict[str, tuple[str | None, dict]] = {}
    for ms in (plan.get("metadata") or {}).get("milestones") or []:
        if ms.get("id"):
            out[ms["id"]] = (None, ms)
    for node in stage_nodes(plan):
        for ms in (node.get("data") or {}).get("milestones") or []:
            if ms.get("id"):
                out[ms["id"]] = (node.get("id"), ms)
    return out


def stage_node(plan: dict, stage_id: str | None) -> dict | None:
    return next((n for n in stage_nodes(plan) if n.get("id") == stage_id), None) if stage_id else None


def blocked_by_decision(plan: dict, owner: str | None, ms: dict, decision: dict) -> bool:
    """A milestone that cannot record before Decision starts."""
    if owner == decision.get("id"):
        return True
    ids = {decision.get("id")} | task_ids(decision)
    ids |= {sla["id"] for sla in (decision.get("data") or {}).get("slaRules") or [] if sla.get("id")}
    # required-stages-completed waits only on primary stages marked isRequired (omitted is optional).
    data = decision.get("data") or {}
    decision_required = bool(data.get("isRequired")) and data.get("stageType") != "secondary"

    def waits_on_decision(rule: dict) -> bool:
        if rule.get("rule") == "required-stages-completed" and decision_required:
            return True
        return mentions(rule, ids)

    return every_live_group(ms.get("rules"), plan, stage_node(plan, owner), waits_on_decision)


def all_milestones(plan: dict) -> list[str]:
    found = [f"case:{m.get('displayName')}" for m in (plan.get("metadata") or {}).get("milestones") or []]
    for node in stage_nodes(plan):
        found += [f"{label_of(node)}:{m.get('displayName')}" for m in (node.get("data") or {}).get("milestones") or []]
    return found


def main() -> None:
    plan = read_plan()
    labels = [label_of(n) for n in stage_nodes(plan)]
    if sorted(labels) != sorted(STAGES):
        fail(f"expected exactly the stages {STAGES}, found {labels}")
    review = stage_by_label(plan, "Review")
    decision = stage_by_label(plan, "Decision")

    present = all_milestones(plan)
    if not present:
        fail("no milestone in metadata.milestones or any stage's data.milestones")
    approval = approval_milestones(plan, review)
    if not approval:
        fail(
            f"milestones {present} exist, but none is recorded only when Review finishes: need a case milestone "
            f"whose every rule group has selected-stage-completed naming {review.get('id')!r}, or a Review stage "
            f"milestone whose every rule group has selected-tasks-completed naming Review task ids, including "
            f"{sorted(required_task_ids(review))}"
        )
    declared = declared_milestones(plan)

    conditions = (decision.get("data") or {}).get("entryConditions") or []
    if not conditions:
        fail("Decision has no entry conditions")
    for cond in conditions:
        name = cond.get("displayName")
        groups = cond.get("rules") if isinstance(cond.get("rules"), list) else []
        if not groups:
            fail(f"Decision entry condition {name!r} has no rules")
        for group in groups:
            waits = [
                r for r in (group if isinstance(group, list) else [])
                if isinstance(r, dict) and r.get("rule") == MILESTONES_RECORDED
            ]
            if not waits:
                kinds = [r.get("rule") for r in group if isinstance(r, dict)] if isinstance(group, list) else group
                fail(
                    f"Decision entry condition {name!r} has a rule group {kinds} with no "
                    f"{MILESTONES_RECORDED} rule, so Decision can start before the approval is recorded"
                )
            named = {mid for r in waits for mid in (r.get("selectedMilestoneIds") or [])}
            if not named & approval.keys():
                fail(
                    f"Decision entry condition {name!r} waits on milestone ids {sorted(named)}, "
                    f"none of which is recorded when Review finishes ({sorted(approval)})"
                )
            for mid in sorted(named):
                if mid not in declared:
                    fail(f"Decision entry condition {name!r} waits on milestone id {mid!r}, which the plan does not declare")
                owner, ms = declared[mid]
                if not live_groups(ms.get("rules"), plan, stage_node(plan, owner)):
                    fail(
                        f"Decision entry condition {name!r} also waits on milestone {ms.get('displayName')!r}, "
                        f"which never records (no rule group lowers to an event), so Decision can never start"
                    )
                if blocked_by_decision(plan, owner, ms, decision):
                    fail(
                        f"Decision entry condition {name!r} also waits on milestone {ms.get('displayName')!r}, "
                        f"which records only once Decision has started, so Decision can never start"
                    )

    print(f"PASS: Decision waits on {', '.join(approval.values())}; stages {STAGES}")


if __name__ == "__main__":
    main()
