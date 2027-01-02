#!/usr/bin/env python3
"""Assert the generated BPMN uses the API workflow service-task contract."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.bpmn_assertions import (  # noqa: E402
    activity_type,
    assert_has_shape,
    assert_package_lifecycle,
    elements,
    fail,
    load_bpmn,
    mapping_inputs,
    mapping_outputs,
    one_element,
    variable_ids,
)
from _shared.bpmn_check import find_bpmn_file  # noqa: E402
from _shared.process_run import finished, process_run  # noqa: E402

BPMN_NAME = "ApiWorkflowDispatch.bpmn"
EXPECTED_TYPE = "Orchestrator.ExecuteApiWorkflowAsync"


def main() -> None:
    # The graded file, wherever the project lives: Studio Web's is Process.bpmn.
    bpmn = Path(find_bpmn_file(Path(BPMN_NAME).stem))
    project, bpmn_name = bpmn.parent, bpmn.name
    root = load_bpmn(str(bpmn))
    service_tasks = [
        task for task in elements(root, "serviceTask") if activity_type(task) == EXPECTED_TYPE
    ]
    if len(service_tasks) != 1:
        fail(f"expected exactly one serviceTask with {EXPECTED_TYPE}, found {len(service_tasks)}")
    task = service_tasks[0]

    wrong_wrappers = []
    for kind in ("businessRuleTask", "callActivity", "scriptTask", "task"):
        wrong_wrappers.extend(
            elem.attrib.get("id", kind)
            for elem in elements(root, kind)
            if activity_type(elem) == EXPECTED_TYPE
        )
    if wrong_wrappers:
        fail(f"{EXPECTED_TYPE} used on wrong BPMN wrapper(s): {wrong_wrappers}")

    if len(mapping_inputs(task)) < 1:
        fail("API workflow task should map a request input")
    outputs = mapping_outputs(task)
    if not outputs:
        fail("the API workflow's result is not kept")

    declared = variable_ids(root)
    output_targets = {out.attrib.get("var") or out.attrib.get("target") for out in outputs}
    missing = sorted(target for target in output_targets if target and target not in declared)
    if missing:
        fail(f"API workflow outputs target undeclared variables: {missing}")

    # The caller gives two values; the sync works, and then it fails.
    who = {"customerId": "C-1", "requestedBy": "ana"}
    ends = {}
    for case, answer in (("the sync works", "({})"), ("the sync fails", "fail('SYNC_FAILED')")):
        run = finished(process_run(root, who, steps={"sync": answer}), case)
        if len(run["ends"]) != 1:
            fail(f"{case}: expected one end, the run reached {run['ends']}")
        ends[case] = run["ends"][0]
    if len(set(ends.values())) < len(ends):
        fail(f"a sync that works and one that fails both end at {ends['the sync works']!r}")
    if not re.search(r"fail|error", ends["the sync fails"], re.IGNORECASE):
        fail(f"the sync fails: the run ends at {ends['the sync fails']!r}, which does not say so")

    assert_has_shape(root, task.attrib["id"])

    start = one_element(root, "startEvent")
    assert_package_lifecycle(project, bpmn_name, start.attrib["id"])
    print("OK: API workflow serviceTask wrapper and package lifecycle are present")


if __name__ == "__main__":
    main()
