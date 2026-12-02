#!/usr/bin/env python3
"""ClaimsDesk: a business rule and the case that calls it, both built by the agent, graded by running them.

The policy: severity is Low below 1000, Medium from 1000 below 10000, High from 10000; the team is
Specialist for High, Fast track for Medium on a Gold policy, Standard otherwise. The case starts
with claimAmount 15000 and policyTier Gold when none are given, which is what a debug run does.

`run`: one `uip maestro case debug`; a business-rule task bound to ClaimRules, its inputs mapped
from the case variables claimAmount and policyTier, completed with 15000 and Gold; its own run
Outputs carry High and Specialist; and after the run the case variables severity and team hold them,
each written by an output row of that task that reads its result (not a literal, not `vars`). The prompt
fixes only the case variable names, so the rule's decision and column names, and the row's exact path,
are the agent's: the run decides. `rule`: the rules engine names the columns that answer High and
Specialist for the defaults, then, asked for four more claims, must return the policy's severity and team
in them, so a rule that answers High and Specialist for everything fails.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.case_check import find_caseplan, get_bindings, get_variables, iter_tasks, read_caseplan, run_debug  # noqa: E402
from _shared.case_run_evidence import (  # noqa: E402
    RunEvidence,
    assert_completed,
    fail,
    leaf_values,
    read_run,
    since_iso,
    text_of,
)

RULE = "ClaimRules"
DEFAULTS = {"claimAmount": 15000, "policyTier": "Gold"}
# A read of the rule's result: an identifier path, not a literal and not another case variable.
RESULT_READ = re.compile(r"(?!vars\.)[A-Za-z_$][\w$]*(\.[A-Za-z_$][\w$]*)*")
EXPECTED = {"severity": "High", "team": "Specialist"}
# The other two teams across each severity edge, and the Gold-only Fast track.
ENGINE_CASES = [
    ({"claimAmount": 1000, "policyTier": "Gold"}, {"severity": "Medium", "team": "Fast track"}),
    ({"claimAmount": 999.99, "policyTier": "Gold"}, {"severity": "Low", "team": "Standard"}),
    ({"claimAmount": 5000, "policyTier": "Silver"}, {"severity": "Medium", "team": "Standard"}),
    ({"claimAmount": 10000, "policyTier": "Silver"}, {"severity": "High", "team": "Specialist"}),
]


def bare(text: object) -> str:
    """An expression without `=js:`/`=`, whitespace, or quoted property access (`a["b"]` -> `a.b`)."""
    text = re.sub(r"\s+", "", str(text or "")).removeprefix("=js:").removeprefix("=")
    return re.sub(r"\[([\"'])(\w+)\1\]", r".\2", text)


def bound_rule(plan: dict, task: dict) -> str:
    name = str((task.get("data") or {}).get("name") or "")
    if not name.startswith("=bindings."):
        return name
    binding = next((b for b in get_bindings(plan) if b.get("id") == name.removeprefix("=bindings.")), {})
    return str(binding.get("default") or str(binding.get("resourceKey") or "").rsplit(".", 1)[-1])


def scalars(value: object) -> list:
    if isinstance(value, dict):
        return [x for v in value.values() for x in scalars(v)]
    if isinstance(value, list):
        return [x for v in value for x in scalars(v)]
    return [value]


def declared(plan: dict, name: str) -> list[dict]:
    return [v for group in get_variables(plan).values() for v in group or [] if str(v.get("name")) == name]


def check_from_result(plan: dict, task: dict, name: str) -> None:
    """`name` is not handed its value: no literal default, and the task writes it from its result."""
    variables = declared(plan, name)
    if not variables:
        fail(f"the case declares no variable {name}")
    if any(str(v.get("default") or "") == EXPECTED[name] for v in variables):
        fail(f"the case variable {name} defaults to {EXPECTED[name]!r}; it must come from the rule")
    ids = {str(v.get("id")) for v in variables}
    rows = [o for o in (task.get("data") or {}).get("outputs") or [] if str(o.get("var")) in ids]
    if not rows or any(not RESULT_READ.fullmatch(bare(o.get("source"))) for o in rows):
        fail(f"no output of the rule task sets {name} from the rule's result; rows: "
             f"{[(o.get('var'), o.get('source')) for o in rows]}")


def check_input_mapping(plan: dict, task: dict) -> None:
    """Each rule input reads the case variable of the same name, not a literal or another variable."""
    names = {str(v.get("id")): str(v.get("name") or "") for g in get_variables(plan).values() for v in g or []}
    fed = {str(i.get("name")): bare(i.get("value")) for i in (task.get("data") or {}).get("inputs") or []}
    for field in DEFAULTS:
        value = fed.get(field, "")
        read = value.removeprefix("vars.")
        if not value.startswith("vars.") or names.get(read) != field:
            fail(f"the rule's input {field} is {value!r}, not the case's {field}")


def rule_task(plan: dict) -> dict:
    tasks = [t for t in iter_tasks(plan) if t.get("type") == "business-rule" and bound_rule(plan, t) == RULE]
    if len(tasks) != 1:
        fail(f"expected one business-rule task bound to {RULE}, found "
             f"{[bound_rule(plan, t) for t in iter_tasks(plan) if t.get('type') == 'business-rule']}")
    return tasks[0]


def check_run(plan: dict, payload: dict, evidence: RunEvidence) -> str:
    task = rule_task(plan)
    assert_completed(payload, task)
    check_input_mapping(plan, task)
    inputs, outputs = evidence.task_io(str(task.get("id")))
    for field, value in DEFAULTS.items():
        if value not in list(leaf_values(inputs, field)):
            fail(f"the rule task ran with {field}={list(leaf_values(inputs, field)) or 'unset'}, expected {value!r}; "
                 f"inputs: {text_of(inputs)[:400]}")
    for name, value in EXPECTED.items():
        if evidence.value(name) != value:
            rows = [o.get("source") for o in (task.get("data") or {}).get("outputs") or []]
            fail(f"{name} is {evidence.value(name)!r} after the run, expected {value!r} for {DEFAULTS}; "
                 f"rule task output sources: {rows}; its run outputs: {text_of(outputs)[:400]}")
        check_from_result(plan, task, name)
        if value not in scalars(outputs):
            fail(f"the rule task's run outputs do not hold {value!r}, so {name} did not come from it; "
                 f"outputs: {text_of(outputs)[:400]}")
    return str(task.get("displayName"))


def rule_project() -> Path:
    """The ClaimRules project in the case's own solution: the copy the case calls.

    A stray `uip rules init` outside the solution leaves a second, scaffolded ClaimRules in
    `ClaimRulesSolution/`; grading that one would judge a rule the case never runs.
    """
    solution = Path(find_caseplan()).resolve().parent.parent
    for uiproj in sorted(solution.glob("*/project.uiproj")):
        try:
            manifest = json.loads(uiproj.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if manifest.get("ProjectType") == "BusinessRules" and manifest.get("Name") == RULE:
            return uiproj.parent
    fail(f"no BusinessRules project named {RULE} in the case's solution {solution}")
    raise AssertionError


def engine_outputs(project: Path, inputs: dict) -> dict:
    """The column values `uip rules debug` returns for `inputs`, across every decision."""
    completed = subprocess.run(["uip", "rules", "debug", str(project), "--inputs", json.dumps(inputs), "--output", "json"],
                               capture_output=True, text=True, timeout=240)
    text = completed.stdout or ""
    try:
        result = (json.loads(text[text.find("{"):]).get("Data") or {}).get("result") or {}
    except ValueError:
        result = {}
    if completed.returncode != 0 or not result:
        fail(f"`uip rules debug` failed for {inputs}: {(text or completed.stderr)[-1200:]}")
    outputs: dict = {}
    owner: dict[str, str] = {}
    for decision in result.get("decisions") or []:
        name = decision.get("decisionName")
        value = decision.get("outputs")
        for key, item in (value if isinstance(value, dict) else {name: value}).items():
            if key in owner:
                fail(f"the engine returned a column {key!r} for both {owner[key]!r} and {name!r}; "
                     f"the case's read of it cannot say which decision it grades")
            owner[key] = name
            outputs[key] = item
    return outputs


def check_rule() -> None:
    project = rule_project()
    defaults = engine_outputs(project, DEFAULTS)
    columns = {}
    for name, value in EXPECTED.items():
        found = [k for k, v in defaults.items() if v == value]
        if len(found) != 1:
            fail(f"for {DEFAULTS} {RULE} must answer {name} {value!r} in one column; it returned {defaults}")
        columns[name] = found[0]
    for inputs, expected in ENGINE_CASES:
        actual = engine_outputs(project, inputs)
        for name, value in expected.items():
            if actual.get(columns[name]) != value:
                fail(f"for {inputs} {RULE} returns {name} ({columns[name]})={actual.get(columns[name])!r}, "
                     f"expected {value!r}; it returned {actual}")


def main(mode: str) -> None:
    if mode == "run":
        plan = read_caseplan()
        since = since_iso()
        payload = run_debug(timeout=840)
        name = check_run(plan, payload, read_run(payload, since))
        print(f"OK: debug Completed; {RULE} task {name!r} ran on {DEFAULTS}; severity=High, team=Specialist")
    elif mode == "rule":
        check_rule()
        print(f"OK: {RULE} returns the policy's severity and team for {len(ENGINE_CASES)} more claims")
    else:
        fail(f"mode must be run or rule, got {mode!r}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
