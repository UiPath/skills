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

import json
import os
import re
import shutil
import subprocess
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
# Same pattern as uipath-maestro-flow/brownfield/check_brownfield_edit.py: `node -e` over a JSON
# scope; vm with a timeout, so an agent-written loop cannot hang the grader.
JS_BATCH = """
const vm = require('vm');
const items = JSON.parse(require('fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(items.map(([expr, scope]) => {
  try {
    const value = vm.runInNewContext('(' + expr + ')', scope, {timeout: 500});
    return {value: value === undefined ? null : value};
  } catch (e) { return {error: String((e && e.message) || e)}; }
})));
"""


def js_eval(items: list[tuple[str, dict]]) -> list[dict]:
    if not items:
        return []
    if shutil.which("node") is None:
        fail("node is not on PATH; the case's expressions cannot be evaluated")
    try:
        proc = subprocess.run(["node", "-e", JS_BATCH], input=json.dumps(items), capture_output=True, text=True,
                              timeout=60)
    except subprocess.TimeoutExpired:
        fail("evaluating the case's expressions timed out")
    if proc.returncode:
        fail(f"node failed evaluating the case's expressions: {proc.stderr[-400:]}")
    return json.loads(proc.stdout)


def expression(text: object) -> str | None:
    """The JS in a `=js:` or `=` value, or None for a literal."""
    text = str(text or "").strip()
    if text.startswith("=js:"):
        return text[4:]
    return text[1:] if text.startswith("=") else None


def case_scopes(plan: dict, task: dict) -> tuple[dict, list[dict]]:
    """`vars` at case start (declared defaults and the claim's inputs) and after the rule task, per claim.

    Each variable is keyed by id and by name, so a condition reading either resolves.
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
    rows = [(str(o.get("var")), expression(o.get("source")), o.get("source"))
            for o in (task.get("data") or {}).get("outputs") or [] if o.get("var")]
    values = iter(js_eval([(js, {**result, "Error": None}) for _, result in CLAIMS for _, js, _ in rows if js is not None]))
    after = []
    for inputs, _ in CLAIMS:
        scope = {**start, **{k: v for k, v in inputs.items()}}
        for var, js, literal in rows:
            outcome = next(values) if js is not None else {"value": literal}
            scope[var] = outcome.get("value")
        after.append(keyed(scope))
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
