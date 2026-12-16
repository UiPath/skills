#!/usr/bin/env python3
"""Behavioral cover for check_review_order.py (the raised clear route).

The nurse's clear route back to the agent counts in any word order on an
[SME REVIEW] line; outside the nurse-first order the line must name the
route with the word "clear" and call it a contradiction.

    python3 tests/tasks/uipath-planner/sdd_review_order/test_check_review_order.py
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parent / "check_review_order.py"

SDD = """### Steps

| # | Node Key | Step Kind | Description | Inputs | Outputs | Integrated Component | Notes |
|---|---|---|---|---|---|---|---|
| 1 | `agent_approve` | Call | Approval Agent approves | `request`, `clinicalDocuments` | `decision` | Approval Agent | BR-01 |
| 2 | `nurse_review` | Human | Nurse clinical review | `request`, `clinicalDocuments` | `nurseDecision` | — | {sme} |
| 3 | `enter_halo` | Call | Enter approval in HALO | `decision` | `haloEntry` | `EnterHaloApproval` | BR-04 |
| 4 | `send_letter` | Call | Send decision letter | `decision` | `letterSent` | Letter service | — |
| 5 | `nurse_audit` | Human | Nurse audit of agent approvals | `decision` | `auditResult` | — | BR-03 |

### RPA Processes Invoked

| Process Name | Purpose |
|---|---|
| `EnterHaloApproval` | Enter the approval in HALO |

### Sequence Flows

| Flow Key | Source | Target | Condition | Notes |
|---|---|---|---|---|
| `f1` | `agent_approve` | `enter_halo` | — | — |
| `f2` | `nurse_review` | `enter_halo` | approved | — |
| `f3` | `enter_halo` | `send_letter` | — | — |
| `f4` | `send_letter` | `nurse_audit` | sampled | — |
"""


def passes(sme: str) -> bool:
    with tempfile.TemporaryDirectory() as workdir:
        path = Path(workdir) / "review-order.md"
        path.write_text(SDD.format(sme=sme), encoding="utf-8")
        result = subprocess.run([sys.executable, str(CHECK), str(path)], text=True,
                                capture_output=True, check=False)
        return result.returncode == 0


class ClearRouteTest(unittest.TestCase):
    def test_nurse_first_still_passes(self) -> None:
        self.assertTrue(passes("[SME REVIEW] D1: the route Nurse clinical review: clear → Approval Agent approves is kept out"))

    def test_clear_first_contradicts(self) -> None:
        self.assertTrue(passes('[SME REVIEW] D1: source routes "clear" from nurse review to Approval Agent, contradicting BR-01'))

    def test_agent_first_conflict(self) -> None:
        self.assertTrue(passes("[SME REVIEW] D1: the Approval Agent gets the clear result of the nurse review, which conflicts with BR-01"))

    def test_clear_first_no_cue_fails(self) -> None:
        self.assertFalse(passes('[SME REVIEW] D1: source routes "clear" from nurse review to Approval Agent'))

    def test_clearly_met_fails(self) -> None:
        self.assertFalse(passes("[SME REVIEW] The Approval Agent approves clearly met requests in place of the nurse clinical review, which conflicts with BR-02"))

    def test_unclear_fails(self) -> None:
        self.assertFalse(passes("[SME REVIEW] D1: unclear whether nurse review goes to the Approval Agent, contradicting BR-01"))

    def test_untagged_line_fails(self) -> None:
        self.assertFalse(passes('Source routes "clear" from nurse review to Approval Agent, contradicting BR-01'))


if __name__ == "__main__":
    unittest.main()
