#!/usr/bin/env python3
"""Grade a case whose first stage depends on the trigger that started it.

``opening``: each trigger opens exactly the stage the request gives it.
``closing``: from that stage, each trigger's route is that stage, then Decision, then case close.
``work``: the added stage holds the one script task the request names.

A ``case-entered`` rule with no ``selectedTriggerIds`` fires for any trigger; with a list, only
for the triggers it names, so an empty list fires for none. ``required-stages-completed`` waits
for every primary stage marked ``isRequired``, including one the route never opens.

A rule this file does not model (a condition expression, an event wait, two rules in one
group) fails ``opening`` and ``closing`` as "cannot grade" instead of being skipped.
"""

from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from _shared.sla_response_check import (  # noqa: E402
    fail,
    is_secondary,
    label_of,
    read_plan,
    stage_nodes,
    tasks_of,
)

CASEPLAN = "SupplierIntake/SupplierIntake/caseplan.case"
DECISION = "Decision"
EXPECTED = {
    "Portal request": {"Screening"},
    "Nightly import": {"Bulk Check"},
    "Quarterly review": {"Bulk Check"},
}
NEW_STAGE, NEW_TASK, NEW_RESULT = "Bulk Check", "Check supplier batch", re.compile(r"checked[\"']?\s*:\s*true\b")
STAGE_ENTRY_RULES = {"case-entered", "selected-stage-completed"}
CASE_EXIT_RULES = {"required-stages-completed", "selected-stage-completed"}
TRIGGER_TYPES = {"uipath.case.trigger", "case-management:Trigger"}


def trigger_name(node: dict) -> str:
    data = node.get("data") or {}
    return (data.get("display") or {}).get("label") or data.get("label") or ""


def triggers(plan: dict) -> dict[str, str]:
    """Trigger name -> id."""
    return {trigger_name(n): n["id"] for n in plan.get("nodes") or [] if n.get("type") in TRIGGER_TYPES}


def groups(conditions: list | None) -> list[list[dict]]:
    """Every AND group of the conditions; the groups are alternatives."""
    return [g for c in conditions or [] for g in c.get("rules") or [] if g]


def entry_groups(stage: dict) -> list[list[dict]]:
    return groups((stage.get("data") or {}).get("entryConditions"))


def exits_of(stage: dict) -> list[dict]:
    return (stage.get("data") or {}).get("exitConditions") or []


def ungraded(plan: dict) -> list[str]:
    """Every rule outside the shapes the functions below understand."""
    slots = [("case exit", c, CASE_EXIT_RULES) for c in (plan.get("metadata") or {}).get("caseExitRules") or []]
    for stage in stage_nodes(plan):
        name = label_of(stage)
        slots += [(f"{name} entry", c, STAGE_ENTRY_RULES) for c in (stage.get("data") or {}).get("entryConditions") or []]
        slots += [(f"{name} exit", c, {"required-tasks-completed"} if c.get("marksStageComplete") else set())
                  for c in exits_of(stage)]
    problems = []
    for where, condition, known in slots:
        for group in groups([condition]):
            names = [r.get("rule") for r in group]
            if len(group) != 1 or names[0] not in known or group[0].get("conditionExpression"):
                problems.append(f"cannot grade the {where} rule {names}")
    return problems


def completes(stage: dict) -> bool:
    """True when a completing exit has a rule and a required task for it to wait on."""
    return (any(c.get("marksStageComplete") and groups([c]) for c in exits_of(stage))
            and any(t.get("isRequired") for t in tasks_of(stage)))


def fires_at_start(rule: dict, trigger_id: str) -> bool:
    chosen = rule.get("selectedTriggerIds")
    return rule.get("rule") == "case-entered" and (chosen is None or trigger_id in chosen)


def opened_by(plan: dict, trigger_id: str) -> dict[str, dict]:
    """Every stage (id -> node) that opens when the trigger starts the case."""
    return {s["id"]: s for s in stage_nodes(plan) if any(fires_at_start(g[0], trigger_id) for g in entry_groups(s))}


def waits_met(waits: set[str], reached: dict[str, dict]) -> bool:
    return bool(waits) and waits <= set(reached) and all(completes(reached[i]) for i in waits)


def stages_named(rule: dict) -> set[str]:
    return set(rule.get("selectedStageIds") or [])


def route(plan: dict, trigger_id: str) -> dict[str, dict]:
    """Every stage (id -> node) a case started by the trigger goes through."""
    reached = opened_by(plan, trigger_id)
    while True:
        added = {s["id"]: s for s in stage_nodes(plan)
                 if s["id"] not in reached and any(waits_met(stages_named(g[0]), reached) for g in entry_groups(s))}
        if not added:
            return reached
        reached = {**reached, **added}


def case_exits(plan: dict, reached: dict[str, dict]) -> list[tuple[bool, set[str]]]:
    """(marks the case complete, stage ids it waits for) for each case-exit rule that fires on the route."""
    required = {s["id"] for s in stage_nodes(plan)
                if not is_secondary(s) and (s.get("data") or {}).get("isRequired")}
    out = []
    for condition in (plan.get("metadata") or {}).get("caseExitRules") or []:
        for group in groups([condition]):
            waits = required if group[0].get("rule") == "required-stages-completed" else stages_named(group[0])
            if waits_met(waits, reached):
                out.append((bool(condition.get("marksCaseComplete")), waits))
    return out


def check_opening(plan: dict) -> list[str]:
    problems = ungraded(plan)
    for name, trigger_id in triggers(plan).items():
        got = {label_of(s) for s in opened_by(plan, trigger_id).values()}
        if got != EXPECTED[name]:
            problems.append(f"{name!r} opens {sorted(got) or 'no stage'}, expected {sorted(EXPECTED[name])}")
    return problems


def check_closing(plan: dict) -> list[str]:
    problems = ungraded(plan)
    decision = next((s["id"] for s in stage_nodes(plan) if label_of(s) == DECISION), None)
    for name, trigger_id in triggers(plan).items():
        reached = route(plan, trigger_id)
        path = sorted(label_of(s) for s in reached.values())
        if decision not in reached:
            problems.append(f"{name!r} never reaches {DECISION}; it goes through {path or 'no stage'}")
            continue
        if set(path) != EXPECTED[name] | {DECISION}:
            problems.append(f"{name!r} goes through {path}, expected {sorted(EXPECTED[name] | {DECISION})}")
        fired = case_exits(plan, reached)
        if any(decision not in waits for _, waits in fired):
            problems.append(f"{name!r} can end the case before {DECISION} is done")
        if not any(completes_case for completes_case, _ in fired):
            problems.append(f"{name!r} never closes the case: it goes through {path}, and no completing "
                            "case-exit rule waits only for stages on that route")
    return problems


def check_work(plan: dict) -> list[str]:
    stage = next((s for s in stage_nodes(plan) if label_of(s) == NEW_STAGE), None)
    if stage is None:
        return [f"no stage named {NEW_STAGE!r}"]
    tasks = tasks_of(stage)
    found = [(t.get("displayName"), t.get("type")) for t in tasks]
    if found != [(NEW_TASK, "script")]:
        return [f"{NEW_STAGE} holds {found}, expected one script task {NEW_TASK!r}"]
    script = (tasks[0].get("data") or {}).get("script") or ""
    return [] if NEW_RESULT.search(script) else [f"{NEW_TASK!r} does not return {{ checked: true }}: {script!r}"]


CHECKS = {"opening": check_opening, "closing": check_closing, "work": check_work}


def main(argv: list[str]) -> None:
    if len(argv) != 2 or argv[1] not in CHECKS:
        fail(f"usage: {os.path.basename(argv[0])} {{{'|'.join(CHECKS)}}}")
    plan = read_plan(CASEPLAN)
    names = sorted(triggers(plan))
    if names != sorted(EXPECTED):
        fail(f"triggers are {names}, expected {sorted(EXPECTED)}")
    problems = CHECKS[argv[1]](plan)
    if problems:
        fail("; ".join(problems))
    print(f"OK: {argv[1]}")


if __name__ == "__main__":
    main(sys.argv)
