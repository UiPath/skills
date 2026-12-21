#!/usr/bin/env python3
"""Grade a solution's resource files, whichever command wrote them.

A low-code agent's external resource reaches the solution in one of several
ways: `uip solution resources refresh`, `uip solution resources add`, Studio
Web's ManageSolutionResources host tool, or `solution-sdk build` / `apply`,
which run the refresh as a child process the transcript never shows. All of
them leave the same file behind, so the grade reads the file:

    <Solution>/resources/solution_folder/<kind dir>/.../<Name>.json
    {"resource": {"kind": "process", "name": "FibonacciRPA", ...}}

Modes:

  --kind K [--name N]   pass when a resource file that is not a member's own
                        entry has kind K (case-insensitive;
                        the CLI writes `process` and, for some API workflows,
                        `Process`) and, when given, name N.
  --members-only        pass when every resource file is a registered member's
                        own process entry (its name is a project in the .uipx).
                        For agents whose tools need no solution-level
                        resource (built-in tools, Critical Rule LC20).

Package files (`solution_folder/package/`) describe members and resources
rather than declare them, so both modes skip them.

Example:

    python3 check_solution_resource.py --solution FibonacciSol --kind process --name FibonacciRPA
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def resource_files(solution: Path) -> list[tuple[Path, dict]]:
    base = solution / "resources" / "solution_folder"
    out = []
    if not base.is_dir():
        return out
    for path in sorted(base.rglob("*.json")):
        if "package" in path.relative_to(base).parts[:1]:
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        resource = data.get("resource") if isinstance(data, dict) else None
        if isinstance(resource, dict):
            out.append((path, resource))
    return out


def member_names(solution: Path) -> set[str]:
    names: set[str] = set()
    for uipx in solution.glob("*.uipx"):
        try:
            doc = json.loads(uipx.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        for project in doc.get("Projects") or []:
            if not isinstance(project, dict):
                continue
            # ProjectRelativePath is "<ProjectDir>/project.uiproj"; the member's
            # own resource file is named after <ProjectDir>.
            value = project.get("ProjectRelativePath")
            if isinstance(value, str) and value:
                rel = Path(value.replace("\\", "/"))
                names.add(rel.parent.name or rel.stem)
                # The entry can also carry the project's own Name.
                try:
                    uiproj = json.loads((solution / rel).read_text(encoding="utf-8-sig"))
                except (OSError, json.JSONDecodeError):
                    uiproj = {}
                if isinstance(uiproj, dict) and isinstance(uiproj.get("Name"), str) and uiproj["Name"]:
                    names.add(uiproj["Name"])
            if isinstance(project.get("Name"), str) and project["Name"]:
                names.add(project["Name"])
    return names


def check_declared(solution: Path, kind: str, name: str | None) -> str | None:
    files = resource_files(solution)
    # A member's own entry is not the external resource: an agent that wrongly
    # builds `WeatherAPI` as a local project gets `process:WeatherAPI` too.
    members = member_names(solution)
    for _, resource in files:
        if str(resource.get("kind", "")).lower() != kind.lower():
            continue
        if name is not None and resource.get("name") != name:
            continue
        if resource.get("name") in members:
            continue
        return None
    seen = ", ".join(f"{r.get('kind')}:{r.get('name')}" for _, r in files) or "none"
    want = f"{kind} {name!r}" if name else kind
    return f"no {want} resource under {solution}/resources/solution_folder/ (found: {seen})"


def check_members_only(solution: Path) -> str | None:
    members = member_names(solution)
    extra = [
        f"{r.get('kind')}:{r.get('name')} ({p.relative_to(solution)})"
        for p, r in resource_files(solution)
        if not (str(r.get("kind", "")).lower() == "process" and r.get("name") in members)
    ]
    if extra:
        return "solution-level resources beyond the members' own entries: " + "; ".join(extra)
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--solution", required=True, help="solution folder, relative to the working directory")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--kind", help="resource kind that must be declared")
    mode.add_argument("--members-only", action="store_true", help="no resource beyond the members' own entries")
    parser.add_argument("--name", help="resource name that must be declared (with --kind)")
    args = parser.parse_args(argv)

    solution = Path(args.solution)
    if not solution.is_dir():
        print(f"FAIL: solution folder {solution} does not exist")
        return 1
    if args.members_only:
        error = check_members_only(solution)
        ok = "OK: no solution-level resource beyond the members' own entries"
    else:
        error = check_declared(solution, args.kind, args.name)
        ok = f"OK: {args.kind} {args.name or ''} is declared in {solution}".replace("  ", " ")
    if error:
        print(f"FAIL: {error}")
        return 1
    print(ok)
    return 0


if __name__ == "__main__":
    sys.exit(main())
