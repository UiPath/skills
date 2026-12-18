#!/usr/bin/env python3
"""Which route file each router-task run read: the CLI route, the SDK route, both or neither.

Short version: the router tasks grade end state only. This script adds the "how":
for each run under a coder-eval run directory, it lists whether the agent loaded
the uipath-solution skill, which route file it read (references/cli-route.md,
references/sdk-route.md), and which authoring commands it typed.

  python3 tests/tasks/uipath-solution/router/route_reads.py <run-dir> [<run-dir> ...]

*Example output:*

  task                                         rep  skill  route  authoring commands
  skill-solution-router-agents-only-cli        00   yes    cli    uip solution resources add
  skill-solution-router-brownfield-flow-adopt  00   yes    sdk    solution-sdk apply, solution-sdk decompile

A read counts whether the agent used the Read tool or a shell command (`cat`,
`sed -n`, `grep`) that names the file.

Running the router tasks (they are `skip: true` for the nightly, which runs the
main skill): point coder-eval at the preview plugin root (`preview/`, with
`preview/skills/*` symlinks resolved) and pass `--include-skipped`. Tasks (a)-(d)
need `solution-sdk` installed in the sandbox (npm install -g of the package
tarball, UiPath/builder-sdk#2357); task (e) needs an experiment that neither
installs it nor mounts its tarball.
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys

AUTHORING = re.compile(
    r"uip solution (?:init|new|projects (?:add|import|remove)|resources (?:add|edit|remove|refresh))\b(?![^;&|\n]*--help)"
    r"|solution-sdk (?:apply|build|check|decompile|compile|validate)\b"
)
ROUTES = {"cli": "cli-route.md", "sdk": "sdk-route.md"}


def runs(root: str):
    for path in sorted(glob.glob(os.path.join(root, "**", "task.json"), recursive=True)):
        try:
            with open(path, encoding="utf-8") as fh:
                yield path, json.load(fh)
        except (OSError, ValueError):
            continue


def summarize(data: dict) -> dict:
    loaded, read, typed = False, set(), set()
    for it in data.get("iterations", []):
        for c in it.get("commands", []):
            tool, params = c.get("tool_name"), json.dumps(c.get("parameters", {}))
            if tool == "Skill" and "uipath-solution" in params:
                loaded = True
            if tool in ("Read", "Bash", "Grep", "Glob"):
                for key, name in ROUTES.items():
                    if name in params:
                        read.add(key)
            if tool == "Bash":
                typed.update(m.group(0) for m in AUTHORING.finditer(params))
    return {"skill": loaded, "route": "+".join(sorted(read)) or "none", "typed": sorted(typed)}


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    print(f"{'task':<46} {'rep':<4} {'skill':<6} {'route':<8} authoring commands")
    for root in argv:
        for path, data in runs(root):
            s = summarize(data)
            parts = path.split(os.sep)
            task, rep = parts[-3], parts[-2]
            print(f"{task:<46} {rep:<4} {'yes' if s['skill'] else 'no':<6} {s['route']:<8} {', '.join(s['typed']) or '-'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
