"""gate_eval.evaluate against JavaScript's results for the operators it supports.

Expected values are what `node -e` gives for `Boolean(<expr>)` with `vars` as stated
(an absent key is undefined).
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.gate_eval import GateError, evaluate  # noqa: E402

T, F = True, False


@pytest.mark.parametrize("expr,variables,expected", [
    ("vars.a || vars.b && vars.c", {"a": T, "b": F, "c": F}, T),   # && binds tighter
    ("(vars.a || vars.b) && vars.c", {"a": T, "b": F, "c": F}, F),
    ("vars.a || vars.b && !(vars.c)", {"a": T, "b": T, "c": T}, T),  # skip on c does not gate a
    ("(vars.a || vars.b) && !(vars.c)", {"a": T, "b": T, "c": T}, F),
    ("!vars.undeclared", {}, T),
    ("!!vars.undeclared", {}, F),
    ("vars.x == vars.y", {}, T),                                     # undefined == undefined
    ("vars.x === vars.y", {}, T),
    ("vars.x == false", {}, F),                                      # undefined != false
    ("vars.x != false", {}, T),
    ("vars.x === false", {"x": F}, T),
    ("vars.x !== true", {}, T),
    ("vars?.x", {"x": T}, T),
    ("vars['x'] && vars[\"y\"]", {"x": T, "y": T}, T),
    ("vars.a && vars.b", {"a": T}, F),                               # && returns undefined -> falsy
    ("vars.a || vars.b", {"b": T}, T),
    ("!(vars.a && vars.b) || vars.c", {"a": T, "b": T, "c": F}, F),
    ("true && !false", {}, T),
])
def test_matches_javascript(expr, variables, expected):
    assert evaluate("=js:" + expr, variables) is expected


@pytest.mark.parametrize("expr", [
    "vars.a == vars.b == vars.c",
    "vars?.['x']",
    "vars.a ? 1 : 0",
    "vars.a + 1",
    "1 === 1",
    "vars[x]",
    "vars.a;",
    "foo.a",
])
def test_outside_the_grammar_is_refused(expr):
    with pytest.raises(GateError):
        evaluate("=js:" + expr, {"a": True})
