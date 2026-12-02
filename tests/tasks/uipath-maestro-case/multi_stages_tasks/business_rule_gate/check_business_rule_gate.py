#!/usr/bin/env python3
"""ClaimsTriage: a case that runs the two-decision ClaimRules rule and gates a stage on one of its decisions.

Offline, from the case plan. ClaimRules is an in-solution sibling with two decisions, `severity`
(column `severity`) and `team` (column `team`); its result is keyed by decision, so a task output
reads `=<decision>.<column>`. The grader checks:

- one business-rule task, version v3, bound to ClaimRules, fed the case's claimAmount and policyTier;
- simulated with one claim per team (output rows and entry conditions evaluated with node), the
  case variable `severity` holds the severity decision's severity after the rule;
- some other stage opens for a Specialist claim once the rule's stage is done, and that stage
  opens neither for a Fast track or Standard claim nor at case start, whatever team is in vars;
- the ClaimRules project is unchanged.

Lifecycle warnings `uip maestro case validate` reports are the Case suite's to grade, not this task's.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from _shared.case_check import (  # noqa: E402
    get_bindings,
    get_variables,
    iter_stage_entry_conditions,
    iter_tasks,
    read_caseplan,
    selected_stage_ids,
)
from _shared.case_run_evidence import fail  # noqa: E402
from _shared.js_eval import expression, js_eval  # noqa: E402

RULE = "ClaimRules"
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "ClaimsTriage" / RULE
INPUTS = ("claimAmount", "policyTier")


def bare(text: str) -> str:
    return re.sub(r"\s+", "", str(text or "")).removeprefix("=js:").removeprefix("=")


def bound_rule(plan: dict, task: dict) -> str:
    name = str((task.get("data") or {}).get("name") or "")
    if not name.startswith("=bindings."):
        return name
    binding = next((b for b in get_bindings(plan) if b.get("id") == name.removeprefix("=bindings.")), {})
    return str(binding.get("default") or str(binding.get("resourceKey") or "").rsplit(".", 1)[-1])


def variables_by_id(plan: dict) -> dict[str, str]:
    groups = get_variables(plan)
    return {str(v.get("id")): str(v.get("name") or "") for group in groups.values() for v in group or [] if v.get("id")}


def stage_of(plan: dict, task_id: str) -> dict:
    for node in plan.get("nodes") or []:
        for lane in (node.get("data") or {}).get("tasks") or []:
            if any(t.get("id") == task_id for t in lane):
                return node
    return {}


# One claim per team, as the rule's decision-keyed result for it.
CLAIMS = [
    ({"claimAmount": 25000, "policyTier": "Gold"}, {"severity": {"severity": "High"}, "team": {"team": "Specialist"}}),
    ({"claimAmount": 5000, "policyTier": "Gold"}, {"severity": {"severity": "Medium"}, "team": {"team": "Fast track"}}),
    ({"claimAmount": 500, "policyTier": "Silver"}, {"severity": {"severity": "Low"}, "team": {"team": "Standard"}}),
]
CASE_START, RULE_STAGE_DONE = "case start", "rule stage done"


def case_scopes(plan: dict, task: dict) -> tuple[dict, list[dict]]:
    """`vars` at case start (declared defaults) and after the rule task, per claim.

    The claim's values go into the variables the task's inputs read (`=vars.<id or name>`), by id;
    the task's output rows then run in order. Each variable is also keyed by name, so a condition
    reading either resolves.
    """
    declared = [v for group in get_variables(plan).values() for v in group or [] if v.get("id")]
    names = {str(v["id"]): str(v.get("name") or v["id"]) for v in declared}

    def keyed(values: dict) -> dict:
        return {**values, **{names[k]: v for k, v in values.items() if k in names}}

    def default(v: dict) -> object:
        raw = v.get("default")
        try:
            return float(raw) if v.get("type") in ("number", "double", "integer") and raw not in (None, "") else raw
        except ValueError:
            return raw
    start = {str(v["id"]): default(v) for v in declared}
    ids = {**{n: i for i, n in names.items()}, **{i: i for i in names}}
    fed = {str(i.get("name")): ids.get(bare(i.get("value")).removeprefix("vars."))
           for i in (task.get("data") or {}).get("inputs") or []}
    # Output rows run in order; each reads the result and the `vars` earlier rows wrote.
    after = [keyed({**start, **{fed[k]: v for k, v in inputs.items() if fed.get(k)}}) for inputs, _ in CLAIMS]
    for row in (task.get("data") or {}).get("outputs") or []:
        var, js = str(row.get("var") or ""), expression(row.get("source"))
        if not var:
            continue
        # Rows read the result's fields; only the bare `=result` row reads the whole result.
        answers = js_eval([(js, {**result, "Error": None, "vars": scope, **({"result": result} if js == "result" else {})})
                           for (_, result), scope in zip(CLAIMS, after)]) if js is not None else []
        for i, scope in enumerate(after):
            scope[var] = answers[i].get("value") if js is not None else row.get("source")
            after[i] = keyed(scope)
    return keyed(start), after


def entry_groups(stage: dict) -> list[list[dict]]:
    return [group or [] for condition in iter_stage_entry_conditions(stage) for group in condition.get("rules") or []]


def opens(stages: list[dict], rule_stage_id: str, moments: list[tuple[str, dict]]) -> list[set[str]]:
    """For each (moment, vars), the stage ids whose entry holds: some group whose every rule holds.

    `case-entered` holds at case start; `selected-stage-completed`/`-exited` naming the rule's stage
    when it is done; any other rule type is assumed to hold, so an unknown gate cannot hide an entry.
    A rule's conditionExpression must also be truthy.
    """
    checks = [(m, s, stage, g) for m, s in moments for stage in stages for g in entry_groups(stage)]
    pending = [(expression(r.get("conditionExpression")), {"vars": s})
               for _, s, _, g in checks for r in g if expression(r.get("conditionExpression")) is not None]
    answers = iter(js_eval(pending))
    result = [set() for _ in moments]
    for index, (moment, scope) in enumerate(moments):
        for m, s, stage, group in checks:
            if s is not scope or m != moment:
                continue
            holds = True
            for r in group:
                kind = r.get("rule")
                if kind == "case-entered":
                    holds &= moment == CASE_START
                elif kind in ("selected-stage-completed", "selected-stage-exited"):
                    holds &= moment == RULE_STAGE_DONE and rule_stage_id in selected_stage_ids(r)
                if expression(r.get("conditionExpression")) is not None:
                    holds &= bool(next(answers).get("value"))
            if holds:
                result[index].add(str(stage.get("id")))
    return result


def check_rule_unchanged(plan_dir: Path) -> None:
    project = next((p.parent for p in plan_dir.rglob("project.uiproj")
                    if p.parent.name == RULE and (p.parent / "Business rule.dmn").is_file()), None)
    if project is None:
        fail(f"the {RULE} project is gone from the solution")
    for name in ("Business rule.dmn", "entry-points.json"):
        if (project / name).read_bytes() != (FIXTURE / name).read_bytes():
            fail(f"{RULE}/{name} changed; the request was to call the rule, not edit it")


def main() -> None:
    check_rule_unchanged(Path("."))
    plan = read_caseplan()
    tasks = [t for t in iter_tasks(plan) if t.get("type") == "business-rule"]
    bound = [t for t in tasks if bound_rule(plan, t) == RULE]
    if len(bound) != 1:
        fail(f"expected one business-rule task bound to {RULE}, found {[bound_rule(plan, t) for t in tasks]}")
    task = bound[0]
    data = task.get("data") or {}
    if data.get("version") != "v3":
        fail(f"the rule task is version {data.get('version')!r}; an in-solution rule needs v3")

    names = variables_by_id(plan)
    fed = {str(i.get("name")): bare(i.get("value")) for i in data.get("inputs") or []}
    for field in INPUTS:
        value = fed.get(field, "")
        read = value.removeprefix("vars.")
        if not value.startswith("vars.") or names.get(read, read) != field:
            fail(f"the rule's input {field} is {value!r}, not the case's {field}")

    own = stage_of(plan, str(task.get("id")))
    start, after = case_scopes(plan, task)
    severity_ids = [i for i, n in names.items() if n == "severity"]
    for (_, result), scope in zip(CLAIMS, after):
        if not severity_ids or scope.get(severity_ids[0]) != result["severity"]["severity"]:
            fail(f"the case variable severity is {scope.get(severity_ids[0]) if severity_ids else None!r} after the rule "
                 f"decides {result['severity']['severity']!r}; it must hold the severity decision's severity")

    stages = [n for n in plan.get("nodes") or [] if n is not own and n.get("type") != "uipath.case.trigger"]
    # Case start is tried with every team already in vars, so a default or an early gate cannot pass.
    moments = [(RULE_STAGE_DONE, s) for s in after] + [(CASE_START, start)] + [(CASE_START, s) for s in after]
    opened = opens(stages, str(own.get("id")), moments)
    specialist = opened[0]
    labels = {str(n.get("id")): (n.get("data") or {}).get("label") for n in stages}
    if not specialist:
        fail("no stage after the rule's opens for a Specialist claim once the rule's stage is done")
    for (moment, scope), ids in zip(moments[1:], opened[1:]):
        leaked = specialist & ids
        if leaked:
            who = "a claim at case start" if moment == CASE_START else "a non-Specialist claim"
            fail(f"stage {[labels[i] for i in leaked]} also opens for {who} (vars {scope}); "
                 "it must open only for Specialist claims after the rule's stage")
    print(f"OK: {RULE} v3 feeds severity and team; {[labels[i] for i in specialist]} opens only for Specialist")


if __name__ == "__main__":
    main()
