#!/usr/bin/env python3
"""Grades one edit of a rule the Studio Web designer saved, against the pristine fixture.

The fixture is the designer's Insurance premium starter as the designer saved it: its id
suffixes, input allowed values, descriptions, annotation, DMNDI layout and `evals/` folder. The
request moves the young-driver surcharge from under 25 to under 26. Only that one cell of the
surcharge table may change; every other element, shape, entry point and designer file stays.

The surcharge table is COLLECT SUM, which the offline evaluator does not run, so the edited cell is
graded on its own with `unary_test`: a row's contribution depends on that cell alone.
"""

from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "_shared"))
# The one cross-task import in this group: renaming or splitting `narrow_edit` breaks it.
sys.path.insert(0, str(HERE.parent / "narrow_edit"))

from check_narrow_edit import canon, check_rest_unchanged  # noqa: E402
from graph_check import DMNDI_NS, check_entry_points_kept, decision_for_output  # noqa: E402
from rules_check import NS, fail, find_project, load_graph, unary_test  # noqa: E402

PROJECT = "PremiumRules"
SOLUTION = HERE / "fixtures" / "PremiumSolution"
FIXTURE = SOLUTION / PROJECT
# Files with their own check, or that a CLI command writes: the rule, its entry points (graded by
# `check_entry_points_kept`) and `bindings_v2.json`, which `uip rules refresh` regenerates.
OWN_CHECK = {f"{PROJECT}/Business rule.dmn", f"{PROJECT}/entry-points.json", f"{PROJECT}/bindings_v2.json"}
YOUNG_RULE = "RS_R1_4f6903a2"
# Ages either side of both edges: the old one at 25 and the new one at 26.
YOUNG = [(18, True), (24, True), (25, True), (26, False), (40, False)]


def young_cell(decision: ET.Element) -> ET.Element:
    rule = decision.find(f".//dmn:rule[@id='{YOUNG_RULE}']", NS)
    if rule is None:
        fail(f"the young-driver row {YOUNG_RULE} is gone; the request was to change its age, not replace the row")
    return rule.find("dmn:inputEntry/dmn:text", NS)


def check_only_young_cell(before: ET.Element, after: ET.Element) -> None:
    def blanked(decision: ET.Element) -> tuple:
        copy = ET.fromstring(ET.tostring(decision))
        young_cell(copy).text = ""
        return canon(copy)
    if blanked(after) != blanked(before):
        fail("the surcharge decision changed beyond the young-driver age cell: a row, an id, an output or a description")
    cell = young_cell(after).text or ""
    for age, applies in YOUNG:
        if unary_test(cell, age) != applies:
            fail(f"the young-driver cell {cell!r} {'misses' if applies else 'still charges'} a driver aged {age}; "
                 f"the surcharge is for drivers under 26")


def without_solution_id(data: bytes) -> object:
    """The `.uipx` minus its SolutionId: `pre_run` rotates it, and a `rules debug` may rewrite it."""
    manifest = json.loads(data)
    manifest.pop("SolutionId", None)
    return manifest


def check_designer_files_kept(solution: Path) -> None:
    """Every file of the pulled solution the edit had no reason to touch, byte for byte."""
    for source in sorted(SOLUTION.rglob("*")):
        relative = source.relative_to(SOLUTION).as_posix()
        if not source.is_file() or relative in OWN_CHECK:
            continue
        target = solution / relative
        if not target.is_file():
            fail(f"{relative} is gone; it is the designer's and the request did not name it")
        same = (without_solution_id(target.read_bytes()) == without_solution_id(source.read_bytes())
                if source.suffix == ".uipx" else target.read_bytes() == source.read_bytes())
        if not same:
            fail(f"{relative} changed; it is the designer's and the request did not name it")


def check_diagram_unchanged(before: ET.Element, after: ET.Element) -> None:
    """The whole DMNDI subtree: ids, sizes, positions and attributes. The edit adds nothing to draw."""
    tag = f"{{{DMNDI_NS}}}DMNDI"
    old, new = before.find(tag), after.find(tag)
    if new is None or canon(new) != canon(old):
        fail("the diagram (DMNDI) changed: a shape, its id, size or position; the edit moves one cell")


def main() -> None:
    project = find_project(PROJECT)
    dmn_file, after = load_graph(project)
    before = ET.parse(FIXTURE / dmn_file.name).getroot()
    if sorted(after.attrib.items()) != sorted(before.attrib.items()):
        fail("the definitions element's attributes changed: its namespace, name or exporter")
    if canon(after.find("dmn:extensionElements", NS)) != canon(before.find("dmn:extensionElements", NS)):
        fail("the definitions element's extensionElements changed")
    surcharge = decision_for_output(before, "riskSurcharge").get("id")
    check_rest_unchanged(before, after, changed={surcharge}, removed=set())
    check_only_young_cell(decision_for_output(before, "riskSurcharge"), decision_for_output(after, "riskSurcharge"))
    check_diagram_unchanged(before, after)
    check_entry_points_kept(project, FIXTURE)
    check_designer_files_kept(project.parent)
    print("OK: only the young-driver age moved to under 26; designer content, shapes and entry points kept")


if __name__ == "__main__":
    main()
