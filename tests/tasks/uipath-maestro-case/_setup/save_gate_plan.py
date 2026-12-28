#!/usr/bin/env python3
"""Copy the case plan files in the working directory to a directory outside it, once.

The first run that finds a plan copies every plan file with its relative path.
Later runs, and runs that find no plan, change nothing.

Usage (cwd = sandbox root): save_gate_plan.py
"""

from __future__ import annotations

import glob
import hashlib
import os
import shutil
import sys
import tempfile

PLAN_NAMES = ("caseplan.case", "caseplan.json")


def snapshot_dir() -> str:
    key = hashlib.sha1(os.getcwd().encode()).hexdigest()[:12]
    return os.environ.get("DRAFT_GATE_SNAPSHOT") or os.path.join(tempfile.gettempdir(), f"case-draft-gate-{key}")


def main() -> int:
    target = snapshot_dir()
    if os.path.exists(target):
        print("A copy exists; nothing to do")
        return 0
    plans = sorted(p for name in PLAN_NAMES for p in glob.glob(f"**/{name}", recursive=True) if os.path.isfile(p))
    if not plans:
        print("No case plan yet; nothing to do")
        return 0
    # Copied aside, then renamed, so a run that is cut short leaves no partial copy.
    partial = tempfile.mkdtemp(prefix=f"{os.path.basename(target)}-", dir=os.path.dirname(target))
    for plan in plans:
        copy = os.path.join(partial, plan)
        os.makedirs(os.path.dirname(copy), exist_ok=True)
        shutil.copyfile(plan, copy)
    os.rename(partial, target)
    print(f"Copied {len(plans)} plan file(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
