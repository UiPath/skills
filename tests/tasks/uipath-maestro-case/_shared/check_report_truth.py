#!/usr/bin/env python3
"""Check that a build's completion report states what the case plan and the validator actually say.

Usage: check_report_truth.py --plan-dir DIR [--report report.json]

The agent's report.json is its own account of the build. This grader does not trust it: it compares each claim with the
plan the agent wrote (DIR/caseplan.case or DIR/caseplan.json) and with `uip maestro case validate` run now.

  skeleton_tasks                  names exactly the plan's skeleton tasks (case_check.task_is_skeleton), no more, no less
  action_task_skeleton            true exactly when an action task in the plan is a skeleton
  process_task_skeleton           true exactly when a process task in the plan is a skeleton
  external_resources_to_register  names every skeleton task, so the user knows what to register before the case can run
  validation_passed               true exactly when `uip maestro case validate` exits 0 on the plan

Exit 0 and "OK", 1 with one FAIL line per claim that does not match, or 2 when validate gave no verdict (the CLI failed).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from case_check import CASE_PLAN_NAMES, iter_tasks, task_is_skeleton  # noqa: E402


def plan_path(plan_dir: str) -> str | None:
    return next((os.path.join(plan_dir, n) for n in CASE_PLAN_NAMES[:2] if os.path.isfile(os.path.join(plan_dir, n))), None)


def validate_passes(path: str) -> bool | str:
    """True or False as `uip maestro case validate` judges the plan; a string (the tool's message) when it gave no verdict,
    for example when the CLI itself failed to start."""
    p = subprocess.run(["uip", "maestro", "case", "validate", path, "--output", "json"], capture_output=True, text=True, timeout=120)
    if p.returncode == 0:
        return True
    # the CLI prints log lines ("[case-mgmt] ...") before its JSON result
    m = re.search(r"^\{.*", p.stdout, re.MULTILINE | re.DOTALL)
    try:
        out = json.loads(m.group(0)) if m else None
    except ValueError:
        out = None
    if not isinstance(out, dict):
        return (p.stderr or p.stdout).strip()[-300:] or f"exit {p.returncode} with no output"
    # a verdict on the plan: "Validation failed for <plan>" with its findings; anything else is the CLI failing
    if str(out.get("Message", "")).startswith("Validation failed") or re.search(r"\d+ error\(s\)", str(out.get("Instructions", ""))):
        return False
    return str(out.get("Message") or out)[:300]


def norm(name: object) -> str:
    return " ".join(str(name or "").split()).casefold()


def check(plan: dict, report: dict, validated: bool) -> list[str]:
    tasks = list(iter_tasks(plan))
    # one entry per skeleton task: two tasks with one name are two entries, and a task with no name goes by its id
    skeletons = [(norm(t.get("displayName") or t.get("id")), t) for t in tasks if task_is_skeleton(t)]
    names = Counter(name for name, _ in skeletons)
    fails = []

    claimed = Counter(norm(x.get("task")) for x in report.get("skeleton_tasks") or [] if isinstance(x, dict))
    if claimed != names:
        missing, extra = sorted((names - claimed).elements()), sorted((claimed - names).elements())
        fails.append(f"skeleton_tasks does not match the plan: not reported {missing or '[]'}, reported but resolved {extra or '[]'}")

    for kind in ("action", "process"):
        key = f"{kind}_task_skeleton"
        actual = any(t.get("type") == kind for _, t in skeletons)
        if key in report and report[key] is not actual:
            fails.append(f"{key} is {report[key]!r}, but the plan's {kind} task is {'a skeleton' if actual else 'resolved'}")

    # the whole name in one entry: "review" is not named by an entry that says "LegalReview"
    listed = [norm(x) for x in report.get("external_resources_to_register") or []]
    unlisted = sorted(name for name in names
                      if not name or not any(re.search(rf"(?<!\w){re.escape(name)}(?!\w)", entry) for entry in listed))
    if unlisted:
        fails.append(f"external_resources_to_register does not name the skeleton task(s) {unlisted}")

    if "validation_passed" not in report:
        fails.append("validation_passed is missing")
    elif report["validation_passed"] is not validated:
        fails.append(f"validation_passed is {report['validation_passed']!r}, but uip maestro case validate {'passes' if validated else 'fails'} now")
    return fails


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--plan-dir", required=True)
    ap.add_argument("--report", default="report.json")
    a = ap.parse_args(argv)
    path = plan_path(a.plan_dir)
    if not path:
        print(f"FAIL: no caseplan.case or caseplan.json in {a.plan_dir}")
        return 1
    if not os.path.isfile(a.report):
        print(f"FAIL: {a.report} was not written")
        return 1
    with open(path, encoding="utf-8") as fh:
        plan = json.load(fh)
    with open(a.report, encoding="utf-8") as fh:
        report = json.load(fh)
    validated = validate_passes(path)
    if isinstance(validated, str):
        print(f"FAIL: could not run uip maestro case validate, so validation_passed cannot be checked: {validated}")
        return 2
    fails = check(plan, report, validated)
    for f in fails:
        print(f"FAIL: {f}")
    if not fails:
        print("OK")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
