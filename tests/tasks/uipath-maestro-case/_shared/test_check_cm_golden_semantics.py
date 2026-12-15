"""Unit tests for _assert_source in check_cm_golden_semantics.py.

The "greeting" wiring is "Hi " followed by the producer written out as JSON
text. The SDD spells it as a template literal; string concatenation builds the
same string and must pass. Anything that changes the string must still fail.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _shared.check_cm_golden_semantics import _assert_source  # noqa: E402

PRODUCER = "AgentExpenseRequest"


@pytest.mark.parametrize(
    "value",
    [
        "=js:`Hi ${JSON.stringify(vars.AgentExpenseRequest)}`",
        '=js:"Hi " + JSON.stringify(vars.AgentExpenseRequest)',
        "=js:'Hi ' + JSON.stringify(vars.AgentExpenseRequest)",
        '=js: "Hi "+JSON.stringify( vars.AgentExpenseRequest )',
    ],
)
def test_greeting_spellings_that_build_the_same_string_pass(value):
    _assert_source(value, "greeting", PRODUCER, "Manager Approval Content")


@pytest.mark.parametrize(
    "value",
    [
        '=js:"Hi" + JSON.stringify(vars.AgentExpenseRequest)',  # no space
        '=js:"Hello " + JSON.stringify(vars.AgentExpenseRequest)',
        '=js:"Hi " + vars.AgentExpenseRequest',  # not JSON text
        '=js:"Hi \' + JSON.stringify(vars.AgentExpenseRequest)',  # mismatched quotes
        '=js:"Hi " + JSON.stringify(vars.OtherOutput)',
        "=js:`Hi ${JSON.stringify(vars.OtherOutput)}`",
        '=js:JSON.stringify(vars.AgentExpenseRequest) + "Hi "',
        "=vars.AgentExpenseRequest",
    ],
)
def test_wrong_greetings_fail(value):
    with pytest.raises(SystemExit):
        _assert_source(value, "greeting", PRODUCER, "Manager Approval Content")


def test_other_kinds_are_unchanged():
    _assert_source("=vars.AgentExpenseRequest", "direct", PRODUCER, "x")
    _assert_source("=js:JSON.stringify(vars.AgentExpenseRequest)", "json-stringify", PRODUCER, "x")
    with pytest.raises(SystemExit):
        _assert_source('=js:"Hi " + JSON.stringify(vars.AgentExpenseRequest)', "json-stringify", PRODUCER, "x")
