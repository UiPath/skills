#!/usr/bin/env python3
"""Check that a DU modern migration put its flow in a new solution named after the project.

  check_du_migration_solution.py <SOLUTION> <FLOW>

Passes when the one `<FLOW>.flow` outside `mocks/` and `.flow-sdk/` sits in
<FLOW>/ of a solution folder named <SOLUTION>. Bridged into Studio Web (the
uip mock logs host "studioweb" in mocks/calls.jsonl), a migration builds in the
open solution, so the check passes.

Exit 0 on pass, 1 with the reason on stderr, 2 on a usage error.
"""

import json
import os
import sys

CALLS = os.path.join("mocks", "calls.jsonl")


def fail(message):
    sys.exit(f"FAIL: {message}")


def in_studio_web():
    if not os.path.isfile(CALLS):
        return False
    with open(CALLS, encoding="utf-8") as fh:
        return any(json.loads(line).get("host") == "studioweb" for line in fh if line.strip())


def find_flow(flow):
    found = []
    for root, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if d not in (".flow-sdk", "mocks", "node_modules", ".git")]
        if f"{flow}.flow" in files:
            found.append(os.path.realpath(os.path.join(root, f"{flow}.flow")))
    if len(found) != 1:
        fail(f"expected one {flow}.flow, found {len(found)}: {found}")
    return found[0]


def solution_of(flow_path):
    folder = os.path.dirname(flow_path)
    while True:
        if any(name.endswith(".uipx") for name in os.listdir(folder)):
            return folder
        parent = os.path.dirname(folder)
        if parent == folder:
            fail(f"{flow_path} is in no solution: no folder above it holds a .uipx")
        folder = parent


def check_solution(solution, flow):
    flow_path = find_flow(flow)
    folder = solution_of(flow_path)
    if os.path.basename(folder) != solution:
        fail(f"{flow}.flow is in the solution folder {os.path.basename(folder)!r}, not {solution!r}")
    project = os.path.dirname(flow_path)
    if os.path.dirname(project) != folder or os.path.basename(project) != flow:
        fail(f"{flow_path} is not in the project folder {flow}/ directly under {folder}")
    print(f"OK: {flow}.flow is in the new solution {solution!r}")


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    if in_studio_web():
        print("OK: Studio Web builds in the open solution")
        return
    check_solution(*argv)


if __name__ == "__main__":
    main(sys.argv[1:])
