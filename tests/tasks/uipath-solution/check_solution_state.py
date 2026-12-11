#!/usr/bin/env python3
"""Grade a UiPath solution folder by what is on disk, not by the commands that made it.

A correct solution can be built more than one way: typing `uip solution init` and
`uip solution projects add`, letting a member's own `init` register it, or a tool
that runs those commands for the agent. A `command_executed` gate sees only the
first. This checker reads the result every path must leave:

- `<Name>.uipx` parses and has a `SolutionId`.
- Each `Projects` row points at a project manifest that exists.
- `--registered`: each member of a type that registration packages (see
  PACKAGED_TYPES) has `resources/solution_folder/package/<Name>.json`, and no package
  or process file is left for a project folder on disk that is not registered. The
  CLI writes those files when it registers a project and deletes them when it removes
  one, so a hand-typed `.uipx` row (or a hand-deleted one) fails here. Other member
  types (a business rule, an entity, a coded app whose package file is named after
  its app title) are reported and not checked for a package file.

Run from the sandbox root (a run_command criterion's cwd). Exit 0 = pass, 1 = fail;
each failed check prints one `FAIL:` line.

Examples:
  check_solution_state.py --solution MySolution
  check_solution_state.py --solution OrderFlow --min-projects 1 --registered --min-project-dirs 2
  check_solution_state.py --solution TidyDemo --exact-projects 1 --registered --min-member-dirs 2
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

SKIP_DIRS = {"node_modules", ".venv", ".git"}

# `.uipx` `Type`s whose registration writes `package/<project Name>.json` (lower-cased).
# Seen on CLI 1.207.0 for every one of these in the 2026-12-08 A/B run artifacts. Not in
# the set, so not checked for a package file: BusinessRules and Entity (no package file),
# AppV2 (package file named after the app's AppVersionTitle), and any type not seen yet.
PACKAGED_TYPES = {"process", "flow", "agent", "api", "webapp", "processorchestration", "casemanagement"}


class State:
    def __init__(self) -> None:
        self.fails: list[str] = []

    def fail(self, msg: str) -> None:
        self.fails.append(msg)
        print(f"FAIL: {msg}")


def load_json(path: str):
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def skipped(path: str) -> bool:
    return any(part in SKIP_DIRS for part in path.split(os.sep))


def find_solution_dir(name: str) -> str | None:
    """`<name>/<name>.uipx` under the cwd, else the shallowest `**/<name>.uipx`."""
    if os.path.isfile(os.path.join(name, f"{name}.uipx")):
        return name
    hits = sorted(
        (h for h in glob.glob(f"**/{name}.uipx", recursive=True) if not skipped(h)),
        key=lambda p: p.count(os.sep),
    )
    if not hits:
        return None
    return os.path.dirname(hits[0]) or "."


def project_name(manifest: str) -> str:
    """The project's name: its manifest's `Name`/`name`, else its folder name."""
    name = os.path.basename(os.path.dirname(manifest))
    try:
        data = load_json(manifest)
        name = data.get("Name") or data.get("name") or name
    except (OSError, ValueError):
        pass
    return name


def project_dirs(root: str = ".") -> set[str]:
    """Folders under `root` that hold a project manifest."""
    manifests = (glob.glob(os.path.join(root, "**", "project.uiproj"), recursive=True)
                 + glob.glob(os.path.join(root, "**", "project.json"), recursive=True))
    return {os.path.normpath(os.path.dirname(p)) for p in manifests if not skipped(p)}


def manifest_in(folder: str) -> str:
    for leaf in ("project.uiproj", "project.json"):
        if os.path.isfile(os.path.join(folder, leaf)):
            return os.path.join(folder, leaf)
    return os.path.join(folder, "project.uiproj")


def check(args: argparse.Namespace) -> list[str]:
    st = State()
    sol_dir = find_solution_dir(args.solution)
    if sol_dir is None:
        st.fail(f"no {args.solution}.uipx in the workspace")
        return st.fails
    uipx_path = os.path.join(sol_dir, f"{args.solution}.uipx")
    try:
        uipx = load_json(uipx_path)
    except (OSError, ValueError) as exc:
        st.fail(f"{uipx_path} does not parse: {exc}")
        return st.fails
    if not isinstance(uipx, dict) or not uipx.get("SolutionId"):
        st.fail(f"{uipx_path} has no SolutionId")
        return st.fails

    rows = uipx.get("Projects") or []
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        st.fail(f"{uipx_path} Projects is not a list of rows")
        return st.fails
    names = [project_name(os.path.join(sol_dir, r.get("ProjectRelativePath", ""))) for r in rows]
    print(f"solution {uipx_path}: {len(rows)} registered project(s) {names}")

    if args.min_projects is not None and len(rows) < args.min_projects:
        st.fail(f"{len(rows)} registered project(s), want at least {args.min_projects}")
    if args.exact_projects is not None and len(rows) != args.exact_projects:
        st.fail(f"{len(rows)} registered project(s), want exactly {args.exact_projects}")

    for name, row in zip(names, rows):
        rel = row.get("ProjectRelativePath", "")
        if not rel or not os.path.isfile(os.path.join(sol_dir, rel)):
            st.fail(f"{name}: manifest {rel!r} is registered but missing")

    if args.registered:
        res = os.path.join(sol_dir, "resources", "solution_folder")
        for name, row in zip(names, rows):
            ptype = str(row.get("Type") or "")
            if ptype.lower() not in PACKAGED_TYPES:
                print(f"note: {name} ({ptype or 'no Type'}) is not checked for a package file")
            elif not os.path.isfile(os.path.join(res, "package", f"{name}.json")):
                st.fail(f"{name}: resources/solution_folder/package/{name}.json missing")
        unregistered = {project_name(manifest_in(d)) for d in project_dirs()} - set(names)
        for name in sorted(unregistered):
            left = glob.glob(os.path.join(res, "package", f"{name}.json")) + glob.glob(os.path.join(res, "process", "*", f"{name}.json"))
            for path in left:
                st.fail(f"{path} is left for {name}, which is not registered")

    if args.min_project_dirs is not None:
        dirs = project_dirs()
        if len(dirs) < args.min_project_dirs:
            st.fail(f"{len(dirs)} project folder(s) on disk {sorted(dirs)}, want at least {args.min_project_dirs}")
    if args.min_member_dirs is not None:
        dirs = project_dirs(sol_dir)
        if len(dirs) < args.min_member_dirs:
            st.fail(f"{len(dirs)} project folder(s) in {sol_dir} {sorted(dirs)}, want at least {args.min_member_dirs}")

    return st.fails


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--solution", required=True, help="solution name: grades <Name>.uipx")
    ap.add_argument("--min-projects", type=int, help="at least this many registered projects")
    ap.add_argument("--exact-projects", type=int, help="exactly this many registered projects")
    ap.add_argument("--registered", action="store_true",
                    help="each packaged member has its package file; none is left for an unregistered project")
    ap.add_argument("--min-project-dirs", type=int,
                    help="at least this many project folders anywhere on disk, registered or not")
    ap.add_argument("--min-member-dirs", type=int,
                    help="at least this many project folders inside the solution folder, registered or not")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    fails = check(parse(argv))
    print("PASS" if not fails else f"{len(fails)} check(s) failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
