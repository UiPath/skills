"""Unit tests for check_linear_three_stages.py: the skipReview gate on 'Hold For 1 Hour'.

Each plan is a minimal LinearThreeStages caseplan that passes every structural check of
the shipped checker; only Hold's entry rules and skipCondition vary. start_debug is
stubbed, so no CLI runs.
"""

import contextlib
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import check_linear_three_stages as grader  # noqa: E402

HOLD_FAIL = "'Hold For 1 Hour' needs skipCondition"
GATE = "=js:!(vars.skipReview)"


def timer(tid, name, exprs, **extra):
    """A Review timer with one current-stage-entered OR group per expression
    (None = a rule without conditionExpression)."""
    groups = []
    for i, expr in enumerate(exprs):
        rule = {"rule": "current-stage-entered", "id": f"Rule_{tid}{i}"}
        if expr is not None:
            rule["conditionExpression"] = expr
        groups.append([rule])
    conds = [{"id": f"Condition_{tid}", "rules": groups}] if groups else []
    return dict({"id": tid, "displayName": name, "type": "wait-for-timer",
                 "entryConditions": conds}, **extra)


def stage(sid, label, entry_rule, tasks=()):
    return {"id": sid, "type": "case-management:Stage",
            "data": {"label": label, "tasks": [list(tasks)],
                     "entryConditions": [{"id": f"Condition_{sid}", "rules": [[entry_rule]]}]}}


def plan(*exprs, skip=None):
    hold = timer("tHold", "Hold For 1 Hour", exprs, shouldRunOnlyOnce=True)
    if skip is not None:
        hold["skipCondition"] = skip
    notify = timer("tNotify", "Notify Reviewer", [None], isRequired=False)
    after = lambda sid: {"rule": "selected-stage-completed", "id": f"Rule_{sid}", "selectedStageIds": [sid]}  # noqa: E731
    jschema = lambda name, body: {"id": name, "name": name, "type": "jsonSchema", "body": {"type": body}}  # noqa: E731
    return {
        "variables": {
            "inputOutputs": [
                {"id": "skipReview", "name": "skipReview", "type": "boolean"},
                {"id": "caseRef", "name": "caseRef", "type": "string"},
                {"id": "finalDecision", "name": "finalDecision", "type": "string"},
                {"id": "dueDate", "name": "dueDate", "type": "date"},
                jschema("caseMetadata", "object"),
                jschema("attachments", "array"),
                jschema("caseSchema", "object"),
            ],
            "inputs": [{"id": "vCaseRef1", "name": "caseRef", "type": "string"}],
            "outputs": [{"id": "vFinal01", "name": "finalDecision", "type": "string"}],
        },
        "nodes": [
            {"id": "trigger_1", "type": "uipath.case.trigger", "data": {"inputs": {"outputs": [
                {"name": "caseRef", "type": "string", "source": "=vars.vCaseRef1", "var": "caseRef"}]}}},
            stage("S_intake", "Intake", {"rule": "case-entered", "id": "Rule_ce"}),
            stage("S_review", "Review", after("S_intake"), [hold, notify]),
            stage("S_decision", "Decision", after("S_review")),
        ],
        "edges": [],
    }


def run(case_plan):
    """None when the shipped checker passes, else its FAIL message."""
    saved = grader.read_caseplan, grader.start_debug
    grader.read_caseplan = lambda: case_plan
    grader.start_debug = lambda **_: {}
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            grader.main()
        return None
    except SystemExit as e:
        return str(e.code)
    finally:
        grader.read_caseplan, grader.start_debug = saved


def fails_gate(case_plan):
    msg = run(case_plan)
    assert msg is not None and HOLD_FAIL in msg, msg


# --- accepted -----------------------------------------------------------------------------

def test_entry_gate_passes():
    assert run(plan(GATE)) is None


def test_bare_negation_passes():
    assert run(plan("=js:!vars.skipReview")) is None


def test_anded_gate_passes():
    assert run(plan("=js:(vars.caseRef !== '') && !(vars.skipReview)")) is None


def test_gate_on_both_rules_passes():
    assert run(plan(GATE, GATE)) is None


def test_skip_condition_passes():
    assert run(plan(None, skip="=vars.skipReview")) is None


# --- near misses: each pins one clause of the entry-rule form ----------------------------

def test_no_gate_fails():
    fails_gate(plan(None))


def test_no_entry_rules_fails():
    """Pins `bool(rules) and`: all() of an empty list is True."""
    fails_gate(plan())


def test_one_of_two_gated_fails():
    """Pins `all`: `any` would pass a second, ungated OR group."""
    fails_gate(plan(GATE, None))


def test_not_negated_fails():
    """Pins the `!`: the inverted gate runs Hold only when skipReview is true."""
    fails_gate(plan("=js:vars.skipReview"))


def test_skip_reviewer_fails():
    """Pins the word boundary: a longer variable name is another variable."""
    fails_gate(plan("=js:!(vars.skipReviewer)"))


def test_skip_other_var_fails():
    fails_gate(plan(None, skip="=vars.caseRef"))
