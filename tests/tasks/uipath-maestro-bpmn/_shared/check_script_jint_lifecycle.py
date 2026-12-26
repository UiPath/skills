#!/usr/bin/env python3
"""Assert the generated BPMN covers the script/Jint full lifecycle path."""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.bpmn_assertions import (  # noqa: E402
    BPMN_NS,
    UIPATH_NS,
    assert_generated_project_scaffold,
    assert_has_shape,
    fail,
    load_bpmn,
    mapping_inputs,
    mapping_outputs,
    one_element,
    variable_ids,
)
from _shared.bpmn_check import find_bpmn_file  # noqa: E402
from _shared.process_run import finished, process_run  # noqa: E402

BPMN_NAME = "ScriptNormalizer.bpmn"
FORBIDDEN_JS = ("require(", "fetch(", "XMLHttpRequest", "window.", "document.", "process.", "fs.")


def main() -> None:
    # The graded file, wherever the project lives: Studio Web's is Process.bpmn.
    bpmn = Path(find_bpmn_file(Path(BPMN_NAME).stem))
    project, bpmn_name = bpmn.parent, bpmn.name
    root = load_bpmn(str(bpmn))
    task = one_element(root, "scriptTask")

    if task.attrib.get("scriptFormat") != "JavaScript":
        fail('scriptTask must set scriptFormat="JavaScript"')

    script = task.find(f"{{{BPMN_NS}}}script")
    if script is None or not (script.text or "").strip():
        fail("scriptTask must include bpmn:script source")
    source = script.text or ""
    forbidden = [token for token in FORBIDDEN_JS if token in source]
    if forbidden:
        fail(f"script source uses non-Jint runtime APIs: {forbidden}")
    if "return" not in source and "response" not in source:
        fail("script source should return or produce an explicit response value")

    version = task.find(f"./{{{BPMN_NS}}}extensionElements/{{{UIPATH_NS}}}scriptVersion")
    if version is None or version.attrib.get("value") != "v3":
        fail('scriptTask must include uipath:scriptVersion value="v3"')

    if len(mapping_inputs(task)) < 1:
        fail("scriptTask should map declared input data into the script")
    outputs = mapping_outputs(task)
    if len(outputs) < 1:
        fail("scriptTask should map a response/output variable")

    declared = variable_ids(root)
    output_targets = {out.attrib.get("var") or out.attrib.get("target") for out in outputs}
    missing = sorted(target for target in output_targets if target and target not in declared)
    if missing:
        fail(f"script outputs target undeclared variables: {missing}")

    for given, wanted in (("  ACME Order 12 ", "acme order 12"), ("done", "done"), ("   ", "")):
        case = f"rawRequest {given!r}"
        got = finished(process_run(root, {"rawRequest": given}), case)["outputs"].get("normalizedRequest")
        if got != wanted:
            fail(f"{case}: expected normalizedRequest {wanted!r}, the process returns {got!r}")

    assert_has_shape(root, task.attrib["id"])
    start = one_element(root, "startEvent")
    entry_point = start.find(
        f"./{{{BPMN_NS}}}extensionElements/{{{UIPATH_NS}}}entryPointId"
    )
    if entry_point is None or not entry_point.attrib.get("value"):
        fail("manual start must declare uipath:entryPointId")
    assert_generated_project_scaffold(
        project,
        "ScriptNormalizer",
        bpmn_name,
        start.attrib["id"],
        entry_point_id=entry_point.attrib["value"],
        expected_resource_count=0,
    )
    print("OK: scriptTask uses JavaScript/v3 Jint-safe source and package lifecycle files")


if __name__ == "__main__":
    main()
