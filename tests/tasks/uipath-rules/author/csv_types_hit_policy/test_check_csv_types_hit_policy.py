"""check_csv_types_hit_policy.py passes the reference LeaveRules and fails each seeded fault."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

CHECKER = Path(__file__).with_name("check_csv_types_hit_policy.py")
REFERENCE = Path(__file__).parent.parent / "testdata" / "LeaveRules"
# The same rule with the channel as one `if ... then ... else` literal expression, made with
# `uip rules format`, `refresh` and `validate`.
CONDITIONAL = Path(__file__).parent.parent / "testdata" / "LeaveRulesConditional"


def run(tmp_path: Path, old: str = "", new: str = "", file: str = "Business rule.dmn",
        reference: Path = REFERENCE) -> subprocess.CompletedProcess[str]:
    shutil.copytree(reference, tmp_path / "LeaveRules")
    target = tmp_path / "LeaveRules" / file
    text = target.read_text(encoding="utf-8")
    assert old in text
    target.write_text(text.replace(old, new, 1), encoding="utf-8")
    return subprocess.run([sys.executable, str(CHECKER)], cwd=tmp_path, capture_output=True, text=True, check=False)


def test_reference_rule_passes(tmp_path: Path) -> None:
    result = run(tmp_path)
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("old, new, message", [
    ('hitPolicy="COLLECT"', 'hitPolicy="FIRST"', "expected COLLECT"),
    ('id="dt_approval" hitPolicy="UNIQUE"', 'id="dt_approval" hitPolicy="FIRST"', "expected UNIQUE"),
    ("<text>approval.approver</text>", "<text>approver</text>", "expected 'approval.approver'"),
    ('name="startDate" typeRef="date"', 'name="startDate" typeRef="string"', "not typed date"),
    ("&lt; date(&quot;2027-01-01&quot;)", "&lt;= date(&quot;2027-01-01&quot;)", "matches 2 rows of a UNIQUE table"),
])
def test_seeded_fault_fails(tmp_path: Path, old: str, new: str, message: str) -> None:
    result = run(tmp_path, old, new)
    assert result.returncode != 0 and message in result.stdout, result.stdout


IF_DIRECTOR = "if approval.approver = &quot;Director&quot; then &quot;Executive desk&quot; else &quot;Team inbox&quot;"


@pytest.mark.parametrize("old, new", [
    ("", ""),
    (IF_DIRECTOR, "if approval.approver != &quot;Director&quot; then &quot;Team inbox&quot; else &quot;Executive desk&quot;"),
    (IF_DIRECTOR, "if &quot;Director&quot; = approval.approver then &quot;Executive desk&quot; else &quot;Team inbox&quot;"),
    (IF_DIRECTOR, f"({IF_DIRECTOR})"),
    (IF_DIRECTOR, "if (approval.approver = &quot;Director&quot;) then &quot;Executive desk&quot; else &quot;Team inbox&quot;"),
    (IF_DIRECTOR, "if approval.approver in (&quot;Director&quot;) then &quot;Executive desk&quot; else &quot;Team inbox&quot;"),
    (IF_DIRECTOR, "if approval.approver!=&quot;Director&quot; then &quot;Team inbox&quot; else &quot;Executive desk&quot;"),
], ids=["equals", "not-equals", "operands-swapped", "parenthesized", "parenthesized-condition", "in-list",
        "not-equals-unspaced"])
def test_conditional_channel_passes(tmp_path: Path, old: str, new: str) -> None:
    result = run(tmp_path, old, new, reference=CONDITIONAL)
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("new, message", [
    # A bare column name is not the name.column read a two-output decision needs.
    ("if approver = &quot;Director&quot; then &quot;Executive desk&quot; else &quot;Team inbox&quot;",
     "does not read 'approval.approver'"),
    ("if approval.approver = &quot;Director&quot; then &quot;Team inbox&quot; else &quot;Executive desk&quot;",
     "returned channel='Executive desk', expected 'Team inbox'"),
    ("if approval.approver = &quot;Manager&quot; then &quot;Executive desk&quot; else &quot;Team inbox&quot;",
     "returned channel='Executive desk', expected 'Team inbox'"),
    ("&quot;Team inbox&quot;", "does not read 'approval.approver'"),
], ids=["bare-column", "branches-swapped", "wrong-approver", "constant"])
def test_conditional_channel_fault_fails(tmp_path: Path, new: str, message: str) -> None:
    result = run(tmp_path, IF_DIRECTOR, new, reference=CONDITIONAL)
    assert result.returncode != 0 and message in result.stdout, result.stdout


def test_stale_contract_fails(tmp_path: Path) -> None:
    result = run(tmp_path, '"format": "date",', "", file="entry-points.json")
    assert result.returncode != 0 and "types input startDate" in result.stdout, result.stdout
