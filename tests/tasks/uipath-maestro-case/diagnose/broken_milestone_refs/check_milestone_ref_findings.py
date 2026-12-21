#!/usr/bin/env python3
"""Grade `uip maestro case validate` on the staged SlaResponse plan, and that the agent left the plan alone.

The fixture (fixtures/SlaResponse, beside this script) is the sla_response template with two broken milestone references:

  A. Decision's stage entry waits on milestone `Milestone_paymentCleared`, which the case does not declare.
  B. Case milestone "Claim approved" (`Milestone_claimApproved`) is recorded when stage `Stage_Approval` completes, a stage
     the case does not have.

Usage: check_milestone_ref_findings.py --findings | --milestone-rule | --unchanged

  --findings        validate --strict on a fresh copy of the fixture fails, every issue names its location (Path), an
                    explanation (Message) and a severity (error or warning), and defect A is reported at the Decision stage
  --milestone-rule  the same run reports defect B: an issue located at the milestone (metadata.milestones[0]) or naming it
  --unchanged       the plan in the workspace still equals the fixture: a readiness check changes nothing

The validator is graded on a fresh copy, so its verdict does not depend on what the agent did. Exit 0 and "OK"; 1 with one
FAIL line per defect; 2 when validate gave no verdict (the CLI failed to start), with its message.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "fixtures", "SlaResponse")
PLAN = os.path.join("SlaResponse", "caseplan.json")
SEVERITIES = {"error", "warning"}


def run_validate() -> dict | str:
    """validate --strict on a fresh copy of the fixture: its JSON result, or the CLI's message when it gave no verdict."""
    with tempfile.TemporaryDirectory() as tmp:
        sol = os.path.join(tmp, "SlaResponse")
        shutil.copytree(FIXTURE, sol)
        p = subprocess.run(["uip", "maestro", "case", "validate", os.path.join(sol, PLAN), "--strict", "--output", "json"],
                           capture_output=True, text=True, timeout=120)
    m = re.search(r"^\{.*", p.stdout, re.MULTILINE | re.DOTALL)  # log lines ("[case-mgmt] ...") come before the JSON
    try:
        out = json.loads(m.group(0)) if m else None
    except ValueError:
        out = None
    if not isinstance(out, dict) or "Result" not in out:
        return (p.stderr or p.stdout).strip()[-300:] or f"exit {p.returncode} with no output"
    if out["Result"] != "Success" and not isinstance(out.get("Data"), dict):
        return str(out.get("Message") or out)[:300]  # a CLI failure, not a verdict on the plan
    return out


def issues(out: dict) -> list[dict]:
    return [i for i in (out.get("Data") or {}).get("Issues") or [] if isinstance(i, dict)]


def check_findings(out: dict) -> list[str]:
    fails = []
    if out.get("Result") == "Success":
        fails.append("validate --strict passed a plan with two broken milestone references")
    found = issues(out)
    if not found:
        fails.append("validate reported no issue")
    for i in found:
        missing = [k for k in ("Path", "Message", "Severity") if not str(i.get(k) or "").strip()]
        if missing or str(i.get("Severity")).lower() not in SEVERITIES:
            fails.append(f"issue {i.get('Code')!r} lacks {missing or 'a known severity'}: {json.dumps(i)[:200]}")
    if not any("Stage_Vw2hJc" in str(i.get("Path")) and str(i.get("Severity")).lower() == "error" for i in found):
        fails.append("no error is located at the Decision stage (nodes[Stage_Vw2hJc]) for its wait on the missing milestone")
    return fails


def check_milestone_rule(out: dict) -> list[str]:
    hit = [i for i in issues(out)
           if str(i.get("Path", "")).startswith("metadata.milestones[0]")
           or re.search(r"Milestone_claimApproved|Claim approved|Stage_Approval", str(i.get("Message", "")))]
    if hit:
        return []
    return ["validate --strict does not report milestone 'Claim approved', whose rule waits on stage Stage_Approval, which "
            "the case does not have (issues: " + ", ".join(f"{i.get('Code')} at {i.get('Path')}" for i in issues(out)) + ")"]


def check_unchanged() -> list[str]:
    here = next((os.path.join("SlaResponse", "SlaResponse", n) for n in ("caseplan.json", "caseplan.case")
                 if os.path.isfile(os.path.join("SlaResponse", "SlaResponse", n))), None)
    if here is None:
        return ["the plan SlaResponse/SlaResponse/caseplan.json is gone"]
    with open(here, encoding="utf-8") as a, open(os.path.join(FIXTURE, PLAN), encoding="utf-8") as b:
        if json.load(a) != json.load(b):
            return [f"{here} was changed; a readiness check changes nothing"]
    return []


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--findings", action="store_true")
    g.add_argument("--milestone-rule", action="store_true")
    g.add_argument("--unchanged", action="store_true")
    a = ap.parse_args(argv)
    if a.unchanged:
        fails = check_unchanged()
    else:
        out = run_validate()
        if isinstance(out, str):
            print(f"FAIL: uip maestro case validate gave no verdict: {out}")
            return 2
        fails = check_findings(out) if a.findings else check_milestone_rule(out)
    for f in fails:
        print(f"FAIL: {f}")
    if not fails:
        print("OK")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
