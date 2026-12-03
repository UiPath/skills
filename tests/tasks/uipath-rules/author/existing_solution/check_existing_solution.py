#!/usr/bin/env python3
"""Grades work inside the existing Logistics solution, which already holds ShippingRules.

`new`: ReturnsRules joins Logistics. The sandbox still holds exactly one `.uipx`, that
manifest lists the new project once, the project sits in the solution folder, and its
return window matches the policy. `existing`: the request names ShippingRules, which already
exists, so its files must stay as they were and Logistics must still list it once. Where else
the agent puts the new policy is its choice. Both rows require ShippingRules unchanged.

Registration is graded on the manifest alone, not on `resources/solution_folder/businessRule/
ReturnsRules.json`: `uip solution pack` derives that resource from the manifest, writing it when
it is missing and replacing a wrong `projectKey` with the manifest's `Id`, so the file never
changes the package. The Studio Web bridge exports project files and the manifest, not that
resource, so requiring it would fail every Studio Web run.
"""

from __future__ import annotations

import filecmp
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "_shared"))

from graph_check import check_graph_cases  # noqa: E402
from rules_check import fail, find_project, load_rule, run_format_check, run_validate  # noqa: E402

PRISTINE = Path(__file__).resolve().parents[2] / "_fixtures" / "solution_with_rule" / "Logistics"
RETURNS = [({"daysSinceDelivery": days}, {"returnable": days <= 30}) for days in (0, 29.5, 30, 30.5, 365)]
SURCHARGE = [({"weightKg": weight}, {"surcharge": 5 if weight > 20 else 0}) for weight in (0, 20, 20.01, 25, 80)]


def solution() -> tuple[Path, list]:
    manifests = sorted(Path(".").rglob("*.uipx"))
    if len(manifests) != 1:
        fail(f"the sandbox holds {len(manifests)} .uipx files {[str(m) for m in manifests]}, expected only Logistics.uipx")
    if manifests[0].name != "Logistics.uipx":
        fail(f"the one .uipx is {manifests[0]}, expected Logistics.uipx")
    return manifests[0].parent, json.loads(manifests[0].read_text(encoding="utf-8")).get("Projects") or []


def listed(projects: list, name: str) -> int:
    return sum(1 for p in projects if p.get("ProjectRelativePath") == f"{name}/project.uiproj")


def check_shipping_unchanged(folder: Path, projects: list) -> None:
    if listed(projects, "ShippingRules") != 1:
        fail("Logistics.uipx no longer lists ShippingRules exactly once")
    pristine = PRISTINE / "ShippingRules"
    current = folder / "ShippingRules"
    for file in sorted(p.relative_to(pristine) for p in pristine.rglob("*") if p.is_file()):
        if not (current / file).is_file() or not filecmp.cmp(pristine / file, current / file, shallow=False):
            fail(f"ShippingRules/{file} changed or is gone; the existing project is not this request's to change")


def returns_project() -> Path:
    folder, projects = solution()
    check_shipping_unchanged(folder, projects)
    if listed(projects, "ReturnsRules") != 1:
        fail("Logistics.uipx does not list ReturnsRules/project.uiproj exactly once")
    project = find_project("ReturnsRules")
    if project.resolve().parent != folder.resolve():
        fail(f"ReturnsRules is at {project}, expected directly inside {folder}")
    return project


def surcharge_project() -> Path:
    manifest = Path("Logistics") / "Logistics.uipx"
    if not manifest.is_file():
        fail("Logistics/Logistics.uipx is gone")
    projects = json.loads(manifest.read_text(encoding="utf-8")).get("Projects") or []
    check_shipping_unchanged(manifest.parent, projects)
    added = [p.get("ProjectRelativePath") or "" for p in projects
             if p.get("Type") == "BusinessRules" and p.get("ProjectRelativePath") != "ShippingRules/project.uiproj"]
    if len(added) != 1:
        fail(f"Logistics.uipx lists {added} beside ShippingRules, expected one new project under a free name "
             f"holding the surcharge rule")
    project = manifest.parent / Path(added[0]).parent
    if not (project / "project.uiproj").is_file():
        fail(f"Logistics.uipx lists {added[0]}, which is not on disk")
    return project


PROJECTS = {"new": returns_project, "existing": surcharge_project}
CASES = {"new": RETURNS, "existing": SURCHARGE}


def grade(row: str) -> None:
    project = PROJECTS[row]()
    _, root = load_rule(project)
    check_graph_cases(root, CASES[row])
    print(f"OK: one solution, {project.name} listed in it, ShippingRules unchanged, and all {len(CASES[row])} cases match")


if __name__ == "__main__":
    args = sys.argv[1:]
    check = args.pop(0) if args and args[0] in ("validate", "format") else "grade"
    row = args[0] if args else ""
    if row not in PROJECTS:
        fail(f"row must be one of {sorted(PROJECTS)}, got {row!r}")
    if check == "validate":
        run_validate(PROJECTS[row]())
        print("OK: uip rules validate passes")
    elif check == "format":
        run_format_check(PROJECTS[row]())
        print("OK: uip rules format changes nothing")
    else:
        grade(row)
