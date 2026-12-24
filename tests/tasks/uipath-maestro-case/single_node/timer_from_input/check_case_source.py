#!/usr/bin/env python3
"""Advisory: `uip maestro case check --source` on the .case.ts behind the graded plan.

The skill (default flavor) writes `<Name>.case.ts` in the solution folder, the
parent of the Case project folder that holds the plan (SKILL.md steps 1 and 5).
The source is looked for there and in the project folder; `.flow-sdk/` copies
are not read, and the solution folder is searched only when it is inside the
working directory. A source named after the project wins (the solution-folder
one when both folders have it); otherwise exactly one candidate must exist, and
several are named.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import NoReturn

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from _shared.case_check import find_caseplan  # noqa: E402


def fail(message: str) -> NoReturn:
    print(f"FAIL: {message}", file=sys.stderr)
    sys.exit(1)


def pick_source(plan: Path, root: Path | None = None) -> Path:
    root = (root or Path.cwd()).resolve()
    project = plan.resolve().parent
    folders = [project.parent, project] if project.parent.is_relative_to(root) else [project]
    candidates = [p for folder in folders for p in sorted(folder.glob("*.case.ts"))]
    named = [p for p in candidates if p.name == f"{project.name}.case.ts"]
    if named:
        return named[0]
    if len(candidates) == 1:
        return candidates[0]
    fail(
        f"expected the plan's source beside {project.name}/ or in it; found {len(candidates)}: "
        f"{[str(p) for p in candidates]} (a Studio Web run keeps its source under .flow-sdk/, which this check skips)"
    )


def run_check(plan: Path, root: Path | None = None) -> int:
    source = pick_source(plan, root)
    print(f"checking {source}")
    try:
        done = subprocess.run(["uip", "maestro", "case", "check", source.name, "--source"], cwd=source.parent)
    except FileNotFoundError:
        fail("uip is not on PATH: install @uipath/cli (npm install -g @uipath/cli), then rerun")
    except OSError as exc:
        fail(f"could not run uip ({exc}): fix or reinstall @uipath/cli, then rerun")
    return done.returncode


if __name__ == "__main__":
    sys.exit(run_check(Path(find_caseplan())))
