#!/usr/bin/env python3
"""LinearThreeStages: 3 regular stages chained linearly behind a manual trigger."""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.gate_eval import GateError, evaluate  # noqa: E402
from _shared.case_check import (  # noqa: E402
    _get_ci,
    assert_count,
    find_node_by_label,
    find_stages,
    find_transitions,
    find_triggers,
    first_rule_of_condition,
    get_variables,
    iter_stage_entry_conditions,
    iter_tasks,
    is_non_required,
    read_caseplan,
    start_debug,
)


# The SDD's Skip Condition (=vars.skipReview) becomes a gate on every entry rule of the
# task: the rule holds only when the task should run. A task `skipCondition` compiles to
# nothing at run time (CASE_MGMT_TASK_SKIP_CONDITION_IGNORED, UiPath/cli#7288). Each gate is
# evaluated (gate_eval.py), not pattern-matched, so `!!vars.skipReview` or
# `!(vars.skipReview) || true` fail and `vars.skipReview !== true` passes.
# Mirrors the strict audit's skip-gate matcher (UiPath/cli case-tool
# strict-sdd-audit/skip-gate.ts, withoutSkipClause): after trimming, the rule is
# `=js:!(<skip>)` or `=js:(<IF>) && !(<skip>)`, each part one balanced expression,
# and <skip> equals the declared skip after removing whitespace and reading `?.`
# as `.` and `'` as `"`. Anything else the audit reports as STRICT_SDD_SKIP_GATE_MISSING.
_DECLARED_SKIP = "vars.skipReview"
_ONLY, _JOIN = "=js:!(", ") && !("


def _comparable(text: str) -> str:
    return re.sub(r"\s+", "", text).replace("?.", ".").replace("'", '"')


def _self_contained(text: str) -> bool:
    depth = 0
    for ch in text:
        depth += {"(": 1, ")": -1}.get(ch, 0)
        if depth < 0:
            return False
    return depth == 0


def _is_skip(body: str) -> bool:
    return _self_contained(body) and _comparable(body) == _comparable(_DECLARED_SKIP)


def _audit_accepts(expr: str) -> bool:
    text = expr.strip()
    if not text.endswith(")"):
        return False
    if text.startswith(_ONLY) and _is_skip(text[len(_ONLY):-1]):
        return True
    if text.startswith("=js:("):
        at = text.find(_JOIN)
        while at != -1:
            if _self_contained(text[len("=js:("):at]) and _is_skip(text[at + len(_JOIN):-1]):
                return True
            at = text.find(_JOIN, at + 1)
    return False


def _gate_value(expr: str, skip_review: bool) -> str:
    """'true' / 'false' for the gate with only skipReview set, or 'error: ...'. Parsed by
    gate_eval's whitelist grammar; no JavaScript runs, so agent-written text cannot execute."""
    if not _audit_accepts(expr):
        return (
            "error: not the shape `validate --strict --sdd` matches "
            "(=js:!(<skip>) or =js:(<existing>) && !(<skip>)); it reports STRICT_SDD_SKIP_GATE_MISSING"
        )
    try:
        return "true" if evaluate(expr.strip(), {"skipReview": skip_review}) else "false"
    except GateError as e:
        return f"error: {e}"


def hold_skip_error(hold: dict) -> str | None:
    """Why 'Hold For 1 Hour' does not skip on skipReview, or None when it does."""
    if "skipCondition" in hold:
        return (
            "'Hold For 1 Hour' carries skipCondition, which the runtime never reads "
            "(CASE_MGMT_TASK_SKIP_CONDITION_IGNORED); put =js:!(vars.skipReview) on each "
            "of its entry rules instead"
        )
    rules = [
        r
        for c in hold.get("entryConditions") or []
        for group in c.get("rules") or []
        for r in group or []
    ]
    if not rules:
        return "'Hold For 1 Hour' has no entry rule to carry the skipReview gate"
    for r in rules:
        expr = (r or {}).get("conditionExpression")
        name = (r or {}).get("rule")
        if not isinstance(expr, str) or "skipReview" not in expr:
            return f"'Hold For 1 Hour' entry rule {name!r} does not gate on skipReview; conditionExpression={expr!r}"
        when_skip, when_run = _gate_value(expr, True), _gate_value(expr, False)
        if (when_skip, when_run) != ("false", "true"):
            return (
                f"'Hold For 1 Hour' entry rule {name!r} gate {expr!r} must be false when skipReview "
                f"is true and true when it is false; got {when_skip} and {when_run}"
            )
    return None


def main():
    plan = read_caseplan()

    triggers = find_triggers(plan)
    assert_count(len(triggers), 1, "trigger node(s)")

    stages = find_stages(plan, include_exception=False)
    assert_count(len(stages), 3, "regular stage(s)")

    intake = find_node_by_label(plan, "Intake")
    review = find_node_by_label(plan, "Review")
    decision = find_node_by_label(plan, "Decision")

    # Reachability is condition-driven (edges retired): Intake is the case start
    # via case-entered; Review and Decision are reached via selected-stage-*
    # entry rules naming the upstream stage. No trigger→stage edge.
    if not find_transitions(plan, source=intake["id"], target=review["id"]):
        sys.exit(
            "FAIL: no Intake → Review transition; Review's entry condition must "
            "name Intake (selected-stage-completed/-exited selectedStageIds=[Intake])"
        )
    if not find_transitions(plan, source=review["id"], target=decision["id"]):
        sys.exit(
            "FAIL: no Review → Decision transition; Decision's entry condition must "
            "name Review (selected-stage-completed/-exited selectedStageIds=[Review])"
        )

    intake_entry = list(iter_stage_entry_conditions(intake))
    if not intake_entry:
        sys.exit("FAIL: Intake has no entryConditions; expected explicit case-entered rule")
    rule = first_rule_of_condition(intake_entry[0])
    if not rule or rule.get("rule") != "case-entered":
        sys.exit(
            f"FAIL: Intake entry rule should be 'case-entered'; "
            f"got {rule and rule.get('rule')!r}"
        )

    timer_tasks = [t for t in iter_tasks(plan) if t.get("type") == "wait-for-timer"]
    if not timer_tasks:
        types_seen = sorted({t.get("type", "?") for t in iter_tasks(plan)})
        sys.exit(f"FAIL: no wait-for-timer task in caseplan. Types seen: {types_seen}")

    review_lanes = (review.get("data") or {}).get("tasks") or []
    review_task_ids = {t.get("id") for lane in review_lanes for t in (lane or [])}
    review_timers = [t for t in timer_tasks if t.get("id") in review_task_ids]
    if len(review_timers) < 2:
        labels = [(t or {}).get("displayName") or (t or {}).get("label") for t in review_timers]
        sys.exit(
            f"FAIL: Review should have ≥2 parallel wait-for-timer tasks "
            f"('Hold For 1 Hour' + 'Notify Reviewer'); got {len(review_timers)} ({labels})"
        )
    # [[A, B]] and [[A], [B]] serialize to identical rulesJson; only the entry
    # rules decide whether the timers run in parallel, so grade the rules, not
    # set placement. Every rule in every group must be current-stage-entered: a
    # runs-sequentially rule, or an AND with selected-tasks-completed on the
    # sibling, would make one timer wait for the other.
    for t in review_timers:
        other = [
            (r or {}).get("rule")
            for cond in (t.get("entryConditions") or [])
            for group in (cond.get("rules") or [])
            for r in (group or [])
            if (r or {}).get("rule") != "current-stage-entered"
        ]
        if other:
            label = t.get("displayName") or t.get("label")
            sys.exit(
                f"FAIL: Review timer {label!r} has entry rule(s) {other} besides "
                f"current-stage-entered; both Review timers must activate on "
                f"current-stage-entered alone (parallel)"
            )

    def _by_label(label: str) -> dict | None:
        for t in review_timers:
            if (t.get("displayName") or t.get("label")) == label:
                return t
        return None

    hold = _by_label("Hold For 1 Hour")
    notify = _by_label("Notify Reviewer")
    if not hold or not notify:
        labels = [(t.get("displayName") or t.get("label")) for t in review_timers]
        sys.exit(
            f"FAIL: Review timers must include 'Hold For 1 Hour' and "
            f"'Notify Reviewer'; got {labels}"
        )

    if hold.get("shouldRunOnlyOnce") is not True:
        sys.exit(
            f"FAIL: 'Hold For 1 Hour' should have shouldRunOnlyOnce=true; "
            f"got {hold.get('shouldRunOnlyOnce')!r}"
        )
    skip_error = hold_skip_error(hold)
    if skip_error:
        sys.exit(f"FAIL: {skip_error}")
    if not is_non_required(notify):
        sys.exit(
            f"FAIL: 'Notify Reviewer' should have isRequired=false (task-level "
            f"flag explicitly set); got {notify.get('isRequired')!r}"
        )

    for label, task in (("Hold For 1 Hour", hold), ("Notify Reviewer", notify)):
        conds = task.get("entryConditions") or []
        if not conds:
            sys.exit(
                f"FAIL: {label!r} has no entryConditions; expected "
                f"current-stage-entered task-entry condition"
            )
        rule = first_rule_of_condition(conds[0])
        if not rule or rule.get("rule") != "current-stage-entered":
            sys.exit(
                f"FAIL: {label!r} task-entry rule should be "
                f"'current-stage-entered'; got {rule and rule.get('rule')!r}"
            )

    variables = get_variables(plan)
    io_vars = variables.get("inputOutputs") or []
    in_vars = variables.get("inputs") or []
    out_vars = variables.get("outputs") or []

    if not any(v.get("id") == "skipReview" or v.get("name") == "skipReview" for v in io_vars):
        names = [v.get("name") for v in io_vars]
        sys.exit(
            f"FAIL: variables.inputOutputs missing 'skipReview' Variable; "
            f"got {names}"
        )

    if not any(v.get("name") == "caseRef" and v.get("type") == "string" for v in in_vars):
        names = [(v.get("name"), v.get("type")) for v in in_vars]
        sys.exit(
            f"FAIL: variables.inputs missing string In argument 'caseRef'; "
            f"got {names}"
        )
    if not any(v.get("name") == "caseRef" for v in io_vars):
        sys.exit(
            "FAIL: In argument 'caseRef' is missing its inputOutputs companion entry"
        )

    trigger_outputs = ((triggers[0].get("data") or {}).get("inputs") or {}).get("outputs") or []
    bridge = next(
        (o for o in trigger_outputs if o.get("name") == "caseRef" and o.get("var") == "caseRef"),
        None,
    )
    if bridge is None:
        sys.exit(
            f"FAIL: trigger node missing data.inputs.outputs entry for In argument "
            f"'caseRef'; got {[(o.get('name'), o.get('var')) for o in trigger_outputs]}"
        )
    # name/var alone are satisfied by a bridge that copies nothing: {name, var, type, value}
    # with no source validates clean and leaves =vars.caseRef undefined at run time. The
    # bridge must carry `source` NAMING a real formal slot.
    #
    # Referential, not pattern-based. The v+8 id shape is a convention, not the contract:
    # matching `=vars\.v[A-Za-z0-9]{8}` rejected 27 corpus plans with hand-minted ids
    # (=vars.pQr7Ks2Wm, =vars.vCaseRef, =vars.vSerial001) and ACCEPTED a transposed id
    # that fits the shape and names nothing. Resolving the id is what matters.
    #
    # A bridge with NO source is not universally defective — the Pattern C trigger-sourced
    # Variable shape carries `value` and must not carry `source`. This assertion is about a
    # Category=In argument, which does require the bridge, so no-source fails HERE. Do not
    # generalise it to other tasks without that distinction.
    src = str(bridge.get("source") or "")
    slot_ids = {v.get("id") for v in (plan.get("variables") or {}).get("inputs") or []}
    ref = src[len("=vars."):] if src.startswith("=vars.") else src
    if not src or ref not in slot_ids:
        sys.exit(
            f"FAIL: trigger bridge for 'caseRef' has source {src!r}, which names no id in "
            f"variables.inputs[] (slots: {sorted(i for i in slot_ids if i)}). A bridge whose "
            f"source does not resolve copies nothing at run time and still validates clean."
        )

    if not any(v.get("name") == "finalDecision" and v.get("type") == "string" for v in out_vars):
        names = [(v.get("name"), v.get("type")) for v in out_vars]
        sys.exit(
            f"FAIL: variables.outputs missing string Out argument 'finalDecision'; "
            f"got {names}"
        )
    if not any(v.get("name") == "finalDecision" for v in io_vars):
        sys.exit(
            "FAIL: Out argument 'finalDecision' is missing its inputOutputs companion entry"
        )

    def _find_io(var_name: str) -> dict | None:
        return next(
            (v for v in io_vars if v.get("name") == var_name or v.get("id") == var_name),
            None,
        )

    # Top-level `type` field (platform enum: string/integer/float/double/
    # boolean/datetime/date/jsonSchema/file). `object` and `array` are NOT
    # top-level types — object/array-shaped variables are type='jsonSchema'
    # with the shape carried in body.type (asserted below).
    expected_top_types = {
        "dueDate": "date",
    }
    for var_name, want_type in expected_top_types.items():
        match = _find_io(var_name)
        if not match:
            names = [(v.get("name"), v.get("type")) for v in io_vars]
            sys.exit(
                f"FAIL: missing root variable {var_name!r} (expected type {want_type!r}); "
                f"got {names}"
            )
        if match.get("type") != want_type:
            sys.exit(
                f"FAIL: variable {var_name!r} should be type={want_type!r}; "
                f"got {match.get('type')!r}"
            )

    # Structured variables: type='jsonSchema', object vs array distinction
    # lives in the body schema (body.type), not the top-level type.
    expected_schema_body_types = {
        "caseMetadata": "object",
        "attachments": "array",
        "caseSchema": "object",
    }
    for var_name, want_body_type in expected_schema_body_types.items():
        match = _find_io(var_name)
        if not match:
            names = [(v.get("name"), v.get("type")) for v in io_vars]
            sys.exit(
                f"FAIL: missing root variable {var_name!r} "
                f"(expected jsonSchema with body.type={want_body_type!r}); got {names}"
            )
        if match.get("type") != "jsonSchema":
            sys.exit(
                f"FAIL: variable {var_name!r} should be type='jsonSchema' "
                f"(object/array shape lives in body.type); got {match.get('type')!r}"
            )
        body = match.get("body") or {}
        if isinstance(body, str):
            sys.exit(
                f"FAIL: variable {var_name!r} body is a JSON-encoded string "
                f"({body!r}); body must be a JSON object. Only `default` is "
                "string-encoded — see global-vars/impl-json.md § jsonSchema type."
            )
        if body.get("type") != want_body_type:
            sys.exit(
                f"FAIL: variable {var_name!r} jsonSchema body.type should be "
                f"{want_body_type!r}; got {body.get('type')!r}"
            )

    payload = start_debug(timeout=540)
    status = _get_ci(payload, "finalStatus", "FinalStatus", "status", "Status")

    print(
        "OK: 3 stages (Intake → Review → Decision) chained via condition-driven "
        "transitions (Review←Intake, Decision←Review via selected-stage-completed); "
        "case-entered on Intake; "
        "TWO parallel wait-for-timer tasks on Review (current-stage-entered only) — "
        "'Hold For 1 Hour' (shouldRunOnlyOnce, entry gated on !skipReview) "
        "and 'Notify Reviewer' (isRequired=false) — both carrying "
        "current-stage-entered task-entry; root has all 7 variables "
        "(boolean skipReview, string caseRef In + finalDecision Out, date "
        "dueDate, jsonSchema caseMetadata[body=object], attachments[body=array], "
        "caseSchema[body=object]) "
        f"with caseRef bridged through trigger output mapping; debug payload "
        f"returned (status={status})"
    )


if __name__ == "__main__":
    main()
