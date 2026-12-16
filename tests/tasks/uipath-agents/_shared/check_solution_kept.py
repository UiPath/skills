#!/usr/bin/env python3
"""Pass when a brownfield task kept the solution its fixture shipped.

Grades the end state instead of the command that would break it. Re-running
`uip solution init` on a solution, or any tool that re-creates one, gives the
`.uipx` a new `SolutionId` and drops its `Projects` rows. A second solution
next to the fixture's means the work went somewhere else. So, from the sandbox
root:

- exactly one `.uipx` is in the workspace (outside the mounted `_setup/`), at
  the fixture's path;
- its `SolutionId` equals the fixture's;
- every project row the fixture shipped (`Id` and `ProjectRelativePath`) is still there.

The grade does not depend on which command did it: `uip solution init` typed
by the agent and the same command run by another tool are caught alike, and an
init that the CLI refuses (newer CLIs refuse a folder that already holds a
`.uipx`; CLI 1.207.0 replaces its `SolutionId` and empties `Projects`) passes,
because it changed nothing.

Usage:
  check_solution_kept.py --fixture $REFERENCE_DIR/lowcode/<task>/_fixtures/<Sol>/<Sol>.uipx
  check_solution_kept.py --fixture <fixture .uipx> --seed deploy_seed.json

`--seed` is for a task whose `pre_run` copies the fixture under a run-unique
name and mints a new `SolutionId` (`solution_deploy_activate`): the seed file
names that solution (`solution_name`) and its id (`solution_id`), and the
project rows still come from the fixture.

The same helper lives in uipath-maestro-flow/inline_agent/_shared (UiPath/skills
#5643); a task's `$REFERENCE_DIR` cannot reach another skill's tree, so each
skill carries a copy until they move to one shared location.

Exit 0 = pass, 1 = fail, with one `FAIL:` line per problem.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

# `_setup/` is grader-owned: tasks mount it at the sandbox root, and
# solution_deploy_activate's holds the fixture `.uipx` its pre_run copies from.
# Only that top-level folder is skipped: a `_setup/` anywhere else is the
# agent's and is searched.
TOP_SKIP_DIRS = {"_setup"}
# Tool-owned folders that never hold a solution the agent made, skipped at any depth.
# Other dot-folders (`.x/Foo/Foo.uipx`) are searched.
SKIP_DIRS = {"node_modules", ".venv", ".git"}


def find_solutions(root: str = ".") -> list[str]:
    """Every `.uipx` under root, as root-relative paths, walking dot-folders too.

    `glob('**')` skips dot-folders, so a second solution under `.x/` would go
    uncounted; `os.walk` sees them.
    """
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        top = os.path.normpath(dirpath) == os.path.normpath(root)
        dirnames[:] = [d for d in dirnames
                       if d not in SKIP_DIRS and not (top and d in TOP_SKIP_DIRS)]
        found += [os.path.relpath(os.path.join(dirpath, f), root)
                  for f in filenames if f.endswith(".uipx")]
    return sorted(found)


def load(path: str):
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def check(fixture_path: str, seed_path: str | None = None) -> list[str]:
    fails: list[str] = []
    fixture = load(fixture_path)
    name = os.path.splitext(os.path.basename(fixture_path))[0]
    if seed_path:
        try:
            seed = load(seed_path)
            name, solution_id = seed["solution_name"], seed["solution_id"]
        except (OSError, ValueError, KeyError) as exc:
            return [f"seed file {seed_path} is missing or lacks solution_name/solution_id: {exc}"]
        fixture = {**fixture, "SolutionId": solution_id}
    want = os.path.join(name, f"{name}.uipx")

    found = find_solutions()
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
    ap.add_argument("--seed", help="pre_run seed file naming a renamed copy: solution_name, solution_id")
    args = ap.parse_args(argv)
    fails = check(args.fixture, args.seed)
    for f in fails:
        print(f"FAIL: {f}")
    print("PASS: the fixture's solution is kept" if not fails else f"{len(fails)} check(s) failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
