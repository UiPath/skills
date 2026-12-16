"""hold_skip_error: the SDD's Skip Condition is a negated gate on every entry rule, never skipCondition."""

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
    "=js:!vars.skipReview",
    "=js:vars.ready && !(vars.skipReview)",
    "=js:vars.skipReview === false",
])
def test_negated_gate_passes(expr):
    assert hold_skip_error(hold(expr)) is None


def test_skip_condition_fails_even_with_a_gate():
    assert "CASE_MGMT_TASK_SKIP_CONDITION_IGNORED" in hold_skip_error(hold("=js:!(vars.skipReview)", skipCondition="=vars.skipReview"))


def test_skip_condition_alone_fails():
    """The old fixture shape: validate on a uip with UiPath/cli#7288 refuses it."""
    assert hold_skip_error(hold(None, skipCondition="=vars.skipReview")) is not None


@pytest.mark.parametrize("expr", [None, "=js:vars.skipReview", "=js:!(vars.skipReviewed)", "=js:vars.ready"])
def test_missing_or_unnegated_gate_fails(expr):
    assert hold_skip_error(hold(expr)) is not None


def test_every_entry_rule_needs_the_gate():
    assert hold_skip_error(hold("=js:!(vars.skipReview)", None)) is not None


def test_no_entry_rule_fails():
    assert hold_skip_error({"displayName": "Hold For 1 Hour"}) is not None
