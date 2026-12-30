#!/usr/bin/env python3
"""Behavioral cover for check_case_reasoning_regressions.py (rejection routing).

Only condition tables count as authored rules: a rejected option named in an
Alternatives table passes, a picker in any condition table still fails.

    python3 tests/tasks/uipath-planner/case/design_delegation_regressions/test_check_case_reasoning.py
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parent / "check_case_reasoning_regressions.py"

TASKS = """
##### Task 2.2: Wait for Payment Confirmation
**Activation Mode:** parallel-after-predecessor

##### Task 2.3: Payment Deadline
**Activation Mode:** parallel-after-predecessor

##### Task 2.4: Generate Permit
**Entry Condition:**

| WHEN | IF | Display Name |
|---|---|---|
| selected-tasks-completed("Wait for Payment Confirmation") | — | Paid |

##### Task 2.5: Internal Notes
**Activation Mode:** adhoc
"""

GUARDED = '| selected-stage-completed("Intake") | =js:vars.decision === "Rejected" | Yes | Rejected |'
PICKER = "| user-selected-stage | — | Yes | Worker picks |"
ALT = "| `user-selected-stage` entry on Application Rejected | The review decision routes it. |"


def sdd(entry: str = GUARDED, alt: str = ALT, header: str = "WHEN", extra: str = "") -> str:
    return (f"# SDD\n\n### Alternatives Considered\n\n| Alternative | Why not picked |\n|---|---|\n{alt}\n"
            f"\n### Stage 2: Issuing Permit\n{TASKS}\n### Secondary Stage: Application Rejected\n\n"
            f"#### Stage Entry Conditions\n\n| {header} | IF | Interrupting | Display Name |\n"
            f"|---|---|---|---|\n{entry}\n{extra}")


def run(text: str) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as workdir:
        (Path(workdir) / "sdd.md").write_text(text, encoding="utf-8")
        return subprocess.run([sys.executable, str(CHECK)], cwd=workdir, text=True,
                              capture_output=True, check=False)


class RejectRouteTest(unittest.TestCase):
    def assert_fails(self, text: str, message: str) -> None:
        result = run(text)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(message, result.stderr)

    def test_alternatives_row_passes(self) -> None:
        result = run(sdd())
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_dangling_picker_fails(self) -> None:
        self.assert_fails(sdd(entry=PICKER), "without an upstream wait-for-user")

    def test_decoy_wait_fails(self) -> None:
        self.assert_fails(sdd(entry=PICKER, alt="| `wait-for-user` exit | Not needed. |"),
                          "without an upstream wait-for-user")

    def test_non_when_header_fails(self) -> None:
        self.assert_fails(sdd(entry=PICKER, header="Rule"), "without an upstream wait-for-user")

    def test_stage_picker_fails(self) -> None:
        exit_row = "\n### Stage 1: Intake\n\n| WHEN | IF |\n|---|---|\n| wait-for-user | — |\n"
        self.assert_fails(sdd(entry=PICKER, extra=exit_row), "Application Rejected uses")

    def test_outside_row_fails(self) -> None:
        rows = "\n### Transitions\n\n| WHEN | IF |\n|---|---|\n| user-selected-stage | Application Rejected |\n| wait-for-user | — |\n"
        self.assert_fails(sdd(extra=rows), "Application Rejected uses")

    def test_h2_stage_picker_fails(self) -> None:
        text = sdd(entry=PICKER, extra="\n| WHEN | IF |\n|---|---|\n| wait-for-user | — |\n")
        text = text.replace("### Secondary Stage", "## Secondary Stage").replace("#### Stage Entry", "### Stage Entry")
        self.assert_fails(text, "Application Rejected uses")

    def test_no_heading_alt_passes(self) -> None:
        result = run(sdd().replace("### Secondary Stage: Application Rejected", "### Rejection"))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_no_stage_heading_fails(self) -> None:
        text = sdd().replace("### Secondary Stage: Application Rejected", "### Rejection")
        rows = "\n| WHEN | IF |\n|---|---|\n| user-selected-stage | Application Rejected |\n| wait-for-user | — |\n"
        self.assert_fails(text + rows, "Application Rejected uses")


if __name__ == "__main__":
    unittest.main()
