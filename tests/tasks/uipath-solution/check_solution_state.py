#!/usr/bin/env python3
"""Grade a UiPath solution folder by what is on disk, not by the commands that made it.

A correct solution can be built more than one way: typing `uip solution init` and
`uip solution projects add`, letting a member's own `init` register it, or a tool
that runs those commands for the agent. A `command_executed` gate sees only the
first. This checker reads the result every path must leave:

- `<Name>.uipx` parses and has a `SolutionId`.
- Each `Projects` row points at a project manifest that exists.
- `--registered`: each member also has `resources/solution_folder/package/<Name>.json`,
  and no package or process file names a project that is not registered. The CLI
  writes those files when it registers a project and deletes them when it removes
  one, so a hand-edited `.uipx` row (or a hand-deleted one) fails here.

Run from the sandbox root (a run_command criterion's cwd). Exit 0 = pass, 1 = fail;
each failed check prints one `FAIL:` line.

Examples:
  check_solution_state.py --solution MySolution
  check_solution_state.py --solution OrderFlow --min-projects 1 --registered --min-project-dirs 2
  check_solution_state.py --solution TidyDemo --exact-projects 1 --registered --min-project-dirs 2
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

SKIP_DIRS = {"node_modules", ".venv", ".git"}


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


def member_name(sol_dir: str, rel_manifest: str) -> str:
    """The project's name: its manifest's `Name`/`name`, else its folder name."""
    manifest = os.path.join(sol_dir, rel_manifest)
    name = os.path.basename(os.path.dirname(manifest))
    try:
        data = load_json(manifest)
        name = data.get("Name") or data.get("name") or name
    except (OSError, ValueError):
        pass
    return name


def project_dirs() -> set[str]:
    manifests = glob.glob("**/project.uiproj", recursive=True) + glob.glob("**/project.json", recursive=True)
    return {os.path.dirname(p) for p in manifests if not skipped(p)}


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
    names = [member_name(sol_dir, r.get("ProjectRelativePath", "")) for r in rows]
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
        for name in names:
            if not os.path.isfile(os.path.join(res, "package", f"{name}.json")):
                st.fail(f"{name}: resources/solution_folder/package/{name}.json missing")
        stray = glob.glob(os.path.join(res, "package", "*.json")) + glob.glob(os.path.join(res, "process", "*", "*.json"))
        for path in stray:
            stem = os.path.splitext(os.path.basename(path))[0]
            if stem not in names:
                st.fail(f"{path} names {stem}, which is not registered")

    if args.min_project_dirs is not None:
        dirs = project_dirs()
        if len(dirs) < args.min_project_dirs:
            st.fail(f"{len(dirs)} project folder(s) on disk {sorted(dirs)}, want at least {args.min_project_dirs}")

    return st.fails


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--solution", required=True, help="solution name: grades <Name>.uipx")
    ap.add_argument("--min-projects", type=int, help="at least this many registered projects")
    ap.add_argument("--exact-projects", type=int, help="exactly this many registered projects")
    ap.add_argument("--registered", action="store_true",
                    help="each member has its package file; no package or process file is orphaned")
    ap.add_argument("--min-project-dirs", type=int,
                    help="at least this many project folders on disk, registered or not")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    fails = check(parse(argv))
    print("PASS" if not fails else f"{len(fails)} check(s) failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
