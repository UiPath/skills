#!/usr/bin/env python3
"""ClaimsTriage: a case that runs the two-decision ClaimRules rule and gates a stage on one of its decisions.

Offline, from the case plan. ClaimRules is an in-solution sibling with two decisions, `severity`
(column `severity`) and `team` (column `team`); its result is keyed by decision, so a task output
reads `=<decision>.<column>`. The grader checks:

- one business-rule task, version v3, bound to ClaimRules, fed the case's claimAmount and policyTier;
- an output row from the severity decision stored in the case variable named `severity`;
- an output row from the team decision stored in some case variable;
- a stage other than the rule's stores an entry condition reading that variable and the value
  "Specialist";
- the ClaimRules project is unchanged.

Lifecycle warnings `uip maestro case validate` reports are the Case suite's to grade, not this task's.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from _shared.case_check import get_bindings, get_variables, iter_tasks, read_caseplan  # noqa: E402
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


def entry_expressions(stage: dict) -> list[str]:
    return [str(rule.get("conditionExpression") or "")
            for condition in (stage.get("data") or {}).get("entryConditions") or []
            for group in condition.get("rules") or [] for rule in group]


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

    outputs = {bare(o.get("source")): str(o.get("var") or "") for o in data.get("outputs") or []}
    severity_var = outputs.get("severity.severity")
    if not severity_var or names.get(severity_var) != "severity":
        fail(f"no output stores the severity decision's severity in the case variable severity; outputs: {sorted(outputs)}")
    team_var = outputs.get("team.team")
    if not team_var:
        fail(f"no output reads the team decision's team (`=team.team`); outputs: {sorted(outputs)}")

    own = stage_of(plan, str(task.get("id")))
    reads = {f"vars.{team_var}", f"vars.{names.get(team_var, team_var)}"}
    gated = [node for node in plan.get("nodes") or [] if node is not own and any(
        any(re.search(re.escape(r) + r"(?![\w.])", bare(e)) for r in reads) and re.search(r"[\"']Specialist[\"']", e) for e in entry_expressions(node))]
    if not gated:
        fail(f"no stage after the rule's enters on the team being Specialist (reading {sorted(reads)})")
    label = (gated[0].get("data") or {}).get("label")
    print(f"OK: {RULE} v3 feeds severity and team; stage {label!r} enters on team == Specialist")


if __name__ == "__main__":
    main()
