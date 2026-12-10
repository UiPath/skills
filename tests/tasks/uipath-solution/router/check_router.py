#!/usr/bin/env python3
"""End-state checks for the uipath-solution router tasks (CLI route vs SDK route).

Short version: each router task asks for a solution change without naming a
tool. These checks grade only what is on disk at the end, so they hold for any
way the agent got there. Each subcommand exits 0 on pass and prints a `FAIL:`
line per problem otherwise.

  check_router.py ts --solution Payroll --exists --declares ReportRecipients
      Payroll/Payroll.solution.ts exists and names 'ReportRecipients' as a
      constructor's first argument (asset('ReportRecipients', ...)).
  check_router.py ts --none
      no *.solution.ts anywhere in the workspace.
  check_router.py roundtrip --solution Payroll
      `solution-sdk apply Payroll.solution.ts --dry-run --no-refresh` prints
      Unchanged: the folder matches the solution file.
  check_router.py state --solution Payroll --member Helper:Agent --solution-id <guid> --asset ReportRecipients:Text --only
      Payroll.uipx keeps that SolutionId and registers each member with its
      type; each asset has a local resource file of that type. --only: no
      other member and no other asset ("change nothing else").
  check_router.py validate --solution OrderIntake --flow IntakeRouter
      `uip maestro flow validate` passes on the flow's .flow file.
  check_router.py nothing --solution OrderIntake
      no *.uipx (under any name) and no *.solution.ts anywhere: the agent
      stopped before creating a solution.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import subprocess
import sys

SKIP = ("node_modules", ".venv", ".npm-prefix")


def files(pattern: str) -> list[str]:
    return sorted(
        (p for p in glob.glob(f"**/{pattern}", recursive=True) if not any(s in p.split(os.sep) for s in SKIP)),
        key=lambda p: p.count(os.sep),
    )


def sol_dir(name: str) -> str | None:
    hits = files(f"{name}.uipx")
    return (os.path.dirname(hits[0]) or ".") if hits else None


def load(path: str) -> dict:
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def cmd_ts(a, fails: list[str]) -> None:
    found = files("*.solution.ts")
    if not (a.none or a.exists):
        fails.append("ts needs --exists or --none")
        return
    if a.none:
        if found:
            fails.append(f"a solution file was created, and none should be: {found}")
        return
    d = sol_dir(a.solution)
    if d is None:
        fails.append(f"no {a.solution}.uipx")
        return
    path = os.path.join(d, f"{a.solution}.solution.ts")
    if not os.path.isfile(path):
        fails.append(f"no {path} (solution files found: {found})")
        return
    text = open(path, encoding="utf-8").read()
    for name in a.declares:
        if not re.search(r"\(\s*['\"]" + re.escape(name) + r"['\"]", text) and not re.search(
            r"\(\s*['\"]\./" + re.escape(name) + r"['\"]", text
        ):
            fails.append(f"{path} does not declare {name}")


def cmd_roundtrip(a, fails: list[str]) -> None:
    d = sol_dir(a.solution)
    if d is None:
        fails.append(f"no {a.solution}.uipx")
        return
    ts = f"{a.solution}.solution.ts"
    if not os.path.isfile(os.path.join(d, ts)):
        fails.append(f"no {os.path.join(d, ts)}")
        return
    r = subprocess.run(
        ["solution-sdk", "apply", ts, "--dry-run", "--no-refresh"], cwd=d, capture_output=True, text=True, timeout=240
    )
    print(r.stdout.strip())
    if r.returncode != 0 or "Unchanged" not in r.stdout:
        fails.append(f"the folder does not match {ts} (exit {r.returncode}): {r.stdout.strip()[:400]} {r.stderr.strip()[:400]}")


def cmd_state(a, fails: list[str]) -> None:
    d = sol_dir(a.solution)
    if d is None:
        fails.append(f"no {a.solution}.uipx")
        return
    uipx = load(os.path.join(d, f"{a.solution}.uipx"))
    if a.solution_id and uipx.get("SolutionId") != a.solution_id:
        fails.append(f"SolutionId changed: {a.solution_id} -> {uipx.get('SolutionId')}")
    rows = {r.get("ProjectRelativePath", "").split("/")[0]: r.get("Type") for r in uipx.get("Projects", [])}
    print(f"members: {rows}")
    for spec in a.member:
        name, _, typ = spec.partition(":")
        if name not in rows:
            fails.append(f"{name} is not registered")
        elif typ and (rows[name] or "").lower() != typ.lower():
            fails.append(f"{name} is registered as {rows[name]}, want {typ}")
    res = os.path.join(d, "resources", "solution_folder")
    for spec in a.asset:
        name, _, typ = spec.partition(":")
        hits = []
        for p in glob.glob(os.path.join(res, "asset", "**", "*.json"), recursive=True):
            try:
                r = load(p).get("resource", {})
            except (OSError, ValueError):
                fails.append(f"{p} does not parse")
                continue
            if r.get("name") == name:
                hits.append(r)
        if not hits:
            fails.append(f"no local asset file for {name}")
        elif typ and (hits[0].get("spec", {}).get("type") or "").lower() != typ.lower():
            fails.append(f"asset {name}: spec.type is {hits[0].get('spec', {}).get('type')!r}, want {typ}")
    if a.only:
        extra = sorted(set(rows) - {s.partition(":")[0] for s in a.member})
        if extra:
            fails.append(f"members nobody asked for: {extra}")
        names = set()
        for p in glob.glob(os.path.join(res, "asset", "**", "*.json"), recursive=True):
            try:
                names.add(load(p).get("resource", {}).get("name"))
            except (OSError, ValueError):
                pass
        extra = sorted(n for n in names - {s.partition(":")[0] for s in a.asset} if n)
        if extra:
            fails.append(f"assets nobody asked for: {extra}")


def cmd_validate(a, fails: list[str]) -> None:
    d = sol_dir(a.solution)
    if d is None:
        fails.append(f"no {a.solution}.uipx")
        return
    flows = sorted(glob.glob(os.path.join(d, a.flow, "*.flow")))
    if not flows:
        fails.append(f"no {a.flow}/*.flow in {d}")
        return
    r = subprocess.run(["uip", "maestro", "flow", "validate", flows[0], "--output", "json"], capture_output=True, text=True, timeout=240)
    print(r.stdout.strip()[:600])
    if r.returncode != 0:
        fails.append(f"uip maestro flow validate {flows[0]} exited {r.returncode}: {r.stderr.strip()[:400]}")


def cmd_nothing(a, fails: list[str]) -> None:
    # Any .uipx: the workspace starts empty, so a solution under another name counts too.
    if files("*.uipx"):
        fails.append(f"a solution was created: {files('*.uipx')}")
    if files("*.solution.ts"):
        fails.append(f"a solution file was created: {files('*.solution.ts')}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("ts")
    p.add_argument("--solution")
    p.add_argument("--exists", action="store_true")
    p.add_argument("--none", action="store_true")
    p.add_argument("--declares", action="append", default=[])
    p = sub.add_parser("roundtrip")
    p.add_argument("--solution", required=True)
    p = sub.add_parser("state")
    p.add_argument("--solution", required=True)
    p.add_argument("--solution-id")
    p.add_argument("--member", action="append", default=[])
    p.add_argument("--asset", action="append", default=[])
    p.add_argument("--only", action="store_true")
    p = sub.add_parser("validate")
    p.add_argument("--solution", required=True)
    p.add_argument("--flow", required=True)
    p = sub.add_parser("nothing")
    p.add_argument("--solution", required=True)
    a = ap.parse_args()
    fails: list[str] = []
    {"ts": cmd_ts, "roundtrip": cmd_roundtrip, "state": cmd_state, "validate": cmd_validate, "nothing": cmd_nothing}[a.cmd](a, fails)
    for f in fails:
        print(f"FAIL: {f}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
