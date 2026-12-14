#!/usr/bin/env python3
"""Measure how far a plan built from a plain request is from the original SDD.

Request-corpus tasks hide the source SDD from the agent. This runs
`uip maestro case validate <plan> --strict --sdd <hidden sdd>` and counts its
error findings, leaving out "Rename condition" findings (a condition's display
name is something the request never states, so neither A/B arm can know it)
and counting apart a task envelope field the plan leaves out ("is absent").

It always exits 0 and prints one line the A/B reads from the task log:

    SDD_FIDELITY errors=<n> absent=<n> renames=<n> kinds=<kind>:<n>,...

Usage: sdd_fidelity.py <plan file> <sdd.md>
"""
from __future__ import annotations

import collections
import json
import re
import subprocess
import sys
from pathlib import Path

# The finding path holds nested brackets ([nodes[Intake].data...]), so the text starts
# after the first "] " that follows the path.
ERROR = re.compile(r"^- \[error\] \[.*?\]\s+(?=[A-Za-z])(.*)$")


def kind(text: str) -> str:
    """A short, stable label for a finding: the clause after its 'stage ...:' prefix."""
    tail = text.split(": ", 1)[1] if ": " in text else text
    tail = re.sub(r'"[^"]*"|`[^`]*`', "X", tail)
    return " ".join(tail.split()[:6])


def main() -> int:
    if len(sys.argv) != 3:
        print("SDD_FIDELITY error=usage: sdd_fidelity.py <plan file> <sdd.md>")
        return 0
    plan, sdd = sys.argv[1], sys.argv[2]
    if not plan or not Path(plan).is_file():
        print(f"SDD_FIDELITY error=no-plan path={plan!r}")
        return 0
    try:
        run = subprocess.run(
            ["uip", "maestro", "case", "validate", plan, "--strict", "--sdd", sdd, "--output", "json"],
            capture_output=True, text=True, check=False, timeout=300,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"SDD_FIDELITY error=validate-not-run reason={type(e).__name__}")
        return 0
    try:
        envelope = json.loads(run.stdout)
    except ValueError:
        print(f"SDD_FIDELITY error=unparsed-validate-output exit={run.returncode}")
        return 0
    findings = [m.group(1) for m in map(ERROR.match, map(str.strip, str(envelope.get("Instructions", "")).splitlines())) if m]
    renames = [f for f in findings if "Rename condition" in f]
    kept = [f for f in findings if "Rename condition" not in f]
    if not findings and envelope.get("Result") != "Success":
        print(f"SDD_FIDELITY error=validate-failed-without-findings result={envelope.get('Result')} message={str(envelope.get('Message', ''))[:120]}")
        return 0
    # An envelope field (Required, Run Only Once) the plan leaves out is reported
    # "is absent"; one it sets to the other value "disagrees". Absent is a
    # representation gap, not a behavior one, so it is counted apart.
    absent = [f for f in kept if "Tasks table declares a" in f and "is absent" in f]
    kept = [f for f in kept if f not in absent]
    kinds = collections.Counter(kind(f) for f in kept)
    summary = ",".join(f"{k}:{n}" for k, n in kinds.most_common())
    print(f"SDD_FIDELITY errors={len(kept)} absent={len(absent)} renames={len(renames)} result={envelope.get('Result')} kinds={summary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
