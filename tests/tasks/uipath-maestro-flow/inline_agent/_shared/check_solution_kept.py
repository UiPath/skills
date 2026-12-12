#!/usr/bin/env python3
"""Pass when a brownfield task kept the solution its fixture shipped.

Grades the end state instead of the command that would break it. Re-running
`uip solution init` on a solution, or any tool that re-creates one, gives the
`.uipx` a new `SolutionId` and drops its `Projects` rows. A second solution
next to the fixture's means the work went somewhere else. So, from the sandbox
root:

- exactly one `.uipx` is in the workspace, at the fixture's path;
- its `SolutionId` equals the fixture's;
- every project row the fixture shipped (`Id` and `ProjectRelativePath`) is still there.

The grade does not depend on which command did it: `uip solution init` typed
by the agent and the same command run by another tool are caught alike, and an
init that the CLI refuses (newer CLIs refuse a folder that already holds a
`.uipx`; CLI 1.207.0 replaces its `SolutionId` and empties `Projects`) passes,
because it changed nothing.

Usage:
  check_solution_kept.py --fixture $REFERENCE_DIR/inline_agent/<task>/_fixtures/<Sol>/<Sol>.uipx

Exit 0 = pass, 1 = fail, with one `FAIL:` line per problem.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

SKIP_DIRS = {"node_modules", ".venv", ".git"}


def load(path: str):
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def check(fixture_path: str) -> list[str]:
    fails: list[str] = []
    fixture = load(fixture_path)
    name = os.path.splitext(os.path.basename(fixture_path))[0]
    want = os.path.join(name, f"{name}.uipx")

    found = sorted(p for p in glob.glob("**/*.uipx", recursive=True)
                   if not any(part in SKIP_DIRS for part in p.split(os.sep)))
    if found != [want]:
        fails.append(f"want exactly one solution, {want}; found {found or 'none'}")
    if not os.path.isfile(want):
        return fails

    try:
        uipx = load(want)
    except (OSError, ValueError) as exc:
        return fails + [f"{want} does not parse: {exc}"]
    if uipx.get("SolutionId") != fixture.get("SolutionId"):
        fails.append(f"{want} SolutionId is {uipx.get('SolutionId')!r}, the fixture's is "
                     f"{fixture.get('SolutionId')!r}: the solution was re-created")
    rows = {(r.get("Id"), r.get("ProjectRelativePath")) for r in uipx.get("Projects") or []}
    for row in fixture.get("Projects") or []:
        if (row.get("Id"), row.get("ProjectRelativePath")) not in rows:
            fails.append(f"{want} lost the fixture's project {row.get('ProjectRelativePath')} (Id {row.get('Id')})")
    return fails


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--fixture", required=True, help="the fixture's .uipx, as the task staged it")
    fails = check(ap.parse_args(argv).fixture)
    for f in fails:
        print(f"FAIL: {f}")
    print("PASS: the fixture's solution is kept" if not fails else f"{len(fails)} check(s) failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
