"""Regression tests for the exact conditional-SLA expression matcher."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from _shared.check_sla_with_escalation import _matches_priority_expression, _notifies_manager  # noqa: E402


def test_priority_expression_accepts_only_the_requested_equality():
    assert _matches_priority_expression(
        '=js:vars.priority === "Urgent"', "Urgent"
    )
    assert _matches_priority_expression(
        "=js: vars.priority === 'Standard' ", "Standard"
    )


def test_priority_expression_rejects_lookalike_predicates():
    assert not _matches_priority_expression(
        '=js:vars.otherPriority === "Urgent"', "Urgent"
    )
    assert not _matches_priority_expression(
        '=js:vars.priority !== "Urgent" && "==="', "Urgent"
    )
    assert not _matches_priority_expression(
        '=js:vars.priority === "Urgent" || true', "Urgent"
    )


def test_manager_email_kept_as_value_passes():
    assert _notifies_manager([{"scope": "User", "target": "<UNRESOLVED: manager user id>", "value": "manager@corp.com"}])


def test_skill_recipient_n_marker_without_value_passes():
    assert _notifies_manager([{"scope": "User", "target": "<UNRESOLVED: recipient 2>"}])


def test_user_behind_an_unrelated_marker_fails():
    assert not _notifies_manager([{"scope": "User", "target": "<UNRESOLVED: someone id>", "value": "someone"}])
