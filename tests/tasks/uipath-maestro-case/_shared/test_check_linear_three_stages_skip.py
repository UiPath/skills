"""hold_skip_error: the SDD Skip Condition is an evaluated gate on every entry rule, never skipCondition."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.check_linear_three_stages import hold_skip_error  # noqa: E402



def hold(*exprs, **extra):
    rules = [{"rule": "current-stage-entered", **({"conditionExpression": e} if e is not None else {})} for e in exprs]
    return {"displayName": "Hold For 1 Hour", "entryConditions": [{"rules": [rules]}], **extra}


@pytest.mark.parametrize("expr", [
    "=js:!(vars.skipReview)",
    "=js:!(vars?.skipReview)",
    "=js:!( vars.skipReview )",
    "=js:!(vars.skipReview)\n",
    "=js:(vars.ready || true) && !(vars.skipReview)",
])
def test_gate_that_skips_passes(expr):
    assert hold_skip_error(hold(expr)) is None


@pytest.mark.parametrize("expr", [
    "=js:!!vars.skipReview",
    "=js:!vars.skipReview === false",
    "=js:!(vars.skipReview) || true",
    "=js:vars.skipReview",
    "=js:!(vars.skipReviewed)",
    "=js:vars.ready",
    "=js:!(vars.skipReview",
    "=js:vars.skipReview && true",
    "=js:(() => { require('fs'); return !vars.skipReview; })()",
    "=js:!(vars.skipReview) && process.exit(0)",
    "=js:!(vars.skipReview) && (this.constructor.constructor('return process')(), true)",
    "=js:!(vars.skipReview) && vars['con'+'structor']['con'+'structor']('return process')()",
    "=js:!(vars['\\x73kipReview'])",
    "=js:!(vars.skipReview);",
    "!(vars.skipReview)",
    "=!(vars.skipReview)",
    "=js:!vars.skipReview",
    "=js:vars.skipReview === false",
    "=js:vars.skipReview !== true",
    "=js:vars.ready || true && !(vars.skipReview)",
    "=js:!((vars.skipReview))",
    "=js:!(vars['skipReview'])",
    "=js:!(vars.skipReview) && !(vars.other)",
    "=js:(vars.a) || (vars.b) && !(vars.skipReview)",
    None,
])
def test_gate_that_does_not_skip_fails(expr):
    assert hold_skip_error(hold(expr)) is not None


def test_skip_condition_fails_even_with_a_gate():
    assert "CASE_MGMT_TASK_SKIP_CONDITION_IGNORED" in hold_skip_error(hold("=js:!(vars.skipReview)", skipCondition="=vars.skipReview"))


def test_old_shape_fails():
    """The shape the old checker required: skipCondition and no gate."""
    assert hold_skip_error(hold(None, skipCondition="=vars.skipReview")) is not None


def test_every_entry_rule_needs_the_gate():
    assert hold_skip_error(hold("=js:!(vars.skipReview)", None)) is not None


def test_no_entry_rule_fails():
    assert hold_skip_error({"displayName": "Hold For 1 Hour"}) is not None


def test_main_calls_the_skip_check():
    """main() must run hold_skip_error on the Hold task; the unit tests above call it directly."""
    import inspect
    from _shared import check_linear_three_stages as c
    assert "hold_skip_error(hold)" in inspect.getsource(c.main)
