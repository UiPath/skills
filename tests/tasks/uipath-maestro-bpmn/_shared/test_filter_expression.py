"""filter_expression accepts a plain AND of clauses and nothing that can switch one off."""

from __future__ import annotations

import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from filter_expression import conjuncts, unmet_clauses  # noqa: E402

SUBJECT = "contains(subject,'X')"
CHANNEL = "channel_id=='C1'"


@pytest.mark.parametrize(
    "expression",
    [
        SUBJECT,
        f"({SUBJECT})",
        f"(({SUBJECT})) && {CHANNEL}",
        f"{CHANNEL} && (({SUBJECT}) && (hasAttachments==`true`))",
        "contains( subject , 'X' )",
    ],
)
def test_accepts_plain_conjunctions(expression: str) -> None:
    assert unmet_clauses(expression, [SUBJECT]) == []


def test_accepts_both_spellings_of_the_same_clause() -> None:
    assert unmet_clauses("channel_id == 'C1'", [CHANNEL]) == []
    assert unmet_clauses("channel_id=='C1'", [CHANNEL]) == []


@pytest.mark.parametrize(
    "expression",
    [
        f"!{SUBJECT}",
        f"!({SUBJECT})",
        f"not {SUBJECT}",
        f"{SUBJECT} || true",
        f"{SUBJECT} || {CHANNEL}",
        f"{SUBJECT} | other",
        f"({SUBJECT} || true) && {CHANNEL}",
        f"({SUBJECT}",
        f"{SUBJECT} &&",
        "",
        None,
    ],
)
def test_rejects_anything_that_can_switch_a_clause_off(expression) -> None:
    assert unmet_clauses(expression, [SUBJECT]) == [SUBJECT]


def test_not_equal_and_quoted_operators_are_not_negation() -> None:
    assert unmet_clauses(f"{SUBJECT} && from!='a||b'", [SUBJECT]) == []
    assert unmet_clauses("contains(subject,'a || !b not c')", ["contains(subject,'a || !b not c')"]) == []


def test_clause_must_be_a_whole_conjunct() -> None:
    assert unmet_clauses("contains(subject,'XY')", [SUBJECT]) == [SUBJECT]
    assert unmet_clauses("x==1 && contains(subject,'X')==false", [SUBJECT]) == [SUBJECT]
    assert conjuncts(f"{SUBJECT} && {CHANNEL}") == [SUBJECT, CHANNEL]


def test_pattern_clause_matches_a_whole_conjunct() -> None:
    folder = re.compile(r"parentFolderId=='[^']+'")
    assert unmet_clauses(f"parentFolderId == 'AAMk=' && {SUBJECT}", [folder, SUBJECT]) == []
    assert unmet_clauses(f"parentFolderId == 'AAMk=' || {SUBJECT}", [folder]) == [folder.pattern]
    assert unmet_clauses(SUBJECT, [folder]) == [folder.pattern]
