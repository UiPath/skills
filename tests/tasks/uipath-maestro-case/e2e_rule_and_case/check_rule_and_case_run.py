#!/usr/bin/env python3
"""ClaimsDesk: a business rule and the case that calls it, both built by the agent, graded by running them.

The policy: severity is Low below 1000, Medium from 1000 below 10000, High from 10000; the team is
Specialist for High, Fast track for Medium on a Gold policy, Standard otherwise. The case starts
with claimAmount 15000 and policyTier Gold when none are given, which is what a debug run does.

`run`: one `uip maestro case debug`; a business-rule task bound to ClaimRules, its inputs mapped
from the case variables claimAmount and policyTier, completed with 15000 and Gold; its own run
Outputs answer High and Specialist; and after the run the case variables severity and team hold them.
The prompt fixes only the case variable names, so the rule's decision and column names are the agent's.
Provenance is evaluated, not pattern-matched: each output row that writes severity or team is run with
node against the task's decision-keyed run Outputs and must give the expected value, and against a
result with other values must not (a literal or a `vars` read gives the same answer either way); no
other task writes either variable. `rule`: the rules engine is asked for four more claims, and the same
rows, evaluated against its decision-keyed result, must give the policy's severity and team, so a rule
that answers High and Specialist for everything fails.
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
from _shared.js_eval import expression, js_eval  # noqa: E402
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


def declared(plan: dict, name: str) -> list[dict]:
    return [v for group in get_variables(plan).values() for v in group or [] if str(v.get("name")) == name]


def result_rows(plan: dict, task: dict) -> dict[str, list[str]]:
    """For severity and team: the sources of the rule task's rows that write it. Fails when the case
    declares it with the answer as a default, no row of the rule task writes it, or another task does."""
    rows: dict[str, list[str]] = {}
    for name in EXPECTED:
        variables = declared(plan, name)
        if not variables:
            fail(f"the case declares no variable {name}")
        if any(str(v.get("default") or "") == EXPECTED[name] for v in variables):
            fail(f"the case variable {name} defaults to {EXPECTED[name]!r}; it must come from the rule")
        ids = {str(v.get("id")) for v in variables}
        rows[name] = [str(o.get("source")) for o in (task.get("data") or {}).get("outputs") or []
                      if str(o.get("var")) in ids]
        if not rows[name]:
            fail(f"no output of the rule task writes {name}")
        others = [str(t.get("displayName") or t.get("id")) for t in iter_tasks(plan) if t is not task
                  and any(str(o.get("var")) in ids for o in (t.get("data") or {}).get("outputs") or [])]
        if others:
            fail(f"{name} is also written by {others}; only the rule task may set it")
    return rows


def unrelated(result: object, path: str = "") -> object:
    """`result` with every leaf replaced by a marker no rule answers."""
    if isinstance(result, dict):
        return {k: unrelated(v, f"{path}.{k}") for k, v in result.items()}
    return f"<not the rule's answer{path}>"


def check_rows(rows: dict[str, list[str]], results: list[tuple[str, object, dict]]) -> None:
    """Each row, evaluated against each (label, result, expected), gives the expected value."""
    def scope(result: object) -> dict:
        return {**(result if isinstance(result, dict) else {}), "result": result, "Error": None}
    items = [(label, name, source, result, expected[name]) for label, result, expected in results
             for name, sources in rows.items() for source in sources if name in expected]
    answers = iter(js_eval([(expression(source) or "null", scope(result)) for *_, source, result, _ in items]))
    for label, name, source, result, value in items:
        got = next(answers)
        if expression(source) is None or got.get("value") != value:
            fail(f"{name} is written by {source!r}, which gives {got.get('value', got.get('error'))!r} {label}, "
                 f"not {value!r}; result: {json.dumps(result)[:400]}")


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
    rows = result_rows(plan, task)
    for name, value in EXPECTED.items():
        if evidence.value(name) != value:
            fail(f"{name} is {evidence.value(name)!r} after the run, expected {value!r} for {DEFAULTS}; "
                 f"written by {rows[name]}; the rule task's run outputs: {text_of(outputs)[:400]}")
    check_rows(rows, [("from the rule task's run outputs", outputs, EXPECTED)])
    marked = unrelated(outputs)
    answers = iter(js_eval([(expression(s) or "null", {**marked, "result": marked, "Error": None})
                            for sources in rows.values() for s in sources]))
    for name, sources in rows.items():
        for source in sources:
            if next(answers).get("value") == EXPECTED[name]:
                fail(f"{name} is written by {source!r}, which gives {EXPECTED[name]!r} whatever the rule "
                     f"answers; it must read the rule's result")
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


def engine_result(project: Path, inputs: dict) -> dict:
    """The decision-keyed result `uip rules debug` returns for `inputs`: {decision: {column: value}}.

    Kept per decision: two decisions may share a column name (v3 keeps them apart by decision).
    """
    completed = subprocess.run(["uip", "rules", "debug", str(project), "--inputs", json.dumps(inputs), "--output", "json"],
                               capture_output=True, text=True, timeout=240)
    text = completed.stdout or ""
    try:
        result = (json.loads(text[text.find("{"):]).get("Data") or {}).get("result") or {}
    except ValueError:
        result = {}
    if completed.returncode != 0 or not result:
        fail(f"`uip rules debug` failed for {inputs}: {(text or completed.stderr)[-1200:]}")
    return {d.get("decisionName"): d.get("outputs") for d in result.get("decisions") or []}


def check_rule() -> None:
    plan = read_caseplan()
    rows = result_rows(plan, rule_task(plan))
    project = rule_project()
    check_rows(rows, [(f"from {RULE}'s answer for {inputs}", engine_result(project, inputs), expected)
                      for inputs, expected in ENGINE_CASES])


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
