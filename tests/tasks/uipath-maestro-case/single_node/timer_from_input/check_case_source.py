#!/usr/bin/env python3
"""Advisory: `uip maestro case check --source` on the .case.ts behind the graded plan.

The skill writes `<Name>.case.ts` in the solution folder, the parent of the Case
project folder that holds the plan (SKILL.md steps 1, 2 and 5). The source is
looked for there and in the project folder itself; `.flow-sdk/` copies are not
read. A source named after the project wins; otherwise exactly one candidate
must exist, and several are named rather than guessed between.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from _shared.case_check import find_caseplan  # noqa: E402


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    sys.exit(1)


def pick_source(plan: Path) -> Path:
    project = plan.resolve().parent
    candidates = sorted({p for folder in (project.parent, project) for p in folder.glob("*.case.ts")})
    named = [p for p in candidates if p.name == f"{project.name}.case.ts"]
    if len(named) == 1:
        return named[0]
    if len(candidates) == 1:
        return candidates[0]
    fail(
        f"expected the plan's source beside {project.name}/ or in it; found {len(candidates)}: "
        f"{[str(p) for p in candidates]}"
    )
    raise AssertionError("unreachable")


def run_check(plan: Path) -> int:
    source = pick_source(plan)
    print(f"checking {source}")
    return subprocess.run(["uip", "maestro", "case", "check", source.name, "--source"], cwd=source.parent).returncode


if __name__ == "__main__":
    sys.exit(run_check(Path(find_caseplan())))
