#!/usr/bin/env python3
"""Grade CA-238: did the agent set up designer debug mocks in mocks.json?

The Maestro designer (PO.Frontend src/utils/mocksFileService.ts) keeps debug
mocks in the project-root mocks.json:

    {"version": 1, "canvases": {"<canvasId>": {"<elementId>":
        {"output": {"enabled": true, "mode": "fields", "value": {...}}}}}}

and sends every enabled output as a Static simulation when Debug starts in the
designer. In fields mode (the default, also when `mode` is absent) the value
holds one key per output name; the designer drops any other key, so a mock
keyed by anything else mocks nothing.

Pass when every named element has an enabled fields-mode mock whose keys are
its output names: all of them but `Error`, and no other key.

Usage: check_debug_mocks.py --bpmn <file> [--canvas <id>] [--keep <mocks.json>]
                            <elementId> [<elementId> ...]
  --bpmn    the process, to read each element's output names
  --canvas  require the mocks under this canvas key
  --keep    every entry in this mocks.json must be in the result unchanged
"""

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

MOCKS_FILE = Path("mocks.json")
OPTIONAL_OUTPUTS = frozenset({"Error"})


def fail(message: str) -> None:
    sys.exit(f"FAIL: {message}")


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def output_names(bpmn: Path, element_id: str) -> frozenset[str]:
    root = ET.parse(bpmn).getroot()
    element = next((e for e in root.iter() if e.get("id") == element_id), None)
    if element is None:
        fail(f"{element_id} is not an element of {bpmn}")
    return frozenset(o.get("name") for o in element.iter() if local_name(o.tag) == "output" and o.get("name"))


def load_canvases(path: Path) -> dict:
    if not path.is_file():
        fail(f"no {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        fail(f"{path} is not valid JSON: {error}")
    if not isinstance(data, dict) or not data.get("version"):
        fail(f"{path} has no version")
    canvases = data.get("canvases")
    if not isinstance(canvases, dict) or not canvases:
        fail(f"{path} has no canvases")
    return canvases


def check_kept(canvases: dict, kept: dict) -> None:
    for canvas, entries in kept.items():
        for element_id, entry in entries.items():
            if canvases.get(canvas, {}).get(element_id) != entry:
                fail(f"the existing mock for {element_id} under {canvas} changed")


def mock_problem(entry: dict, names: frozenset[str]) -> str | None:
    output = entry.get("output") or {}
    value = output.get("value")
    if output.get("enabled") is not True:
        return "not enabled"
    if output.get("mode", "fields") != "fields" or not isinstance(value, dict):
        return "not a fields-mode value"
    unknown = sorted(set(value) - names)
    missing = sorted(names - OPTIONAL_OUTPUTS - set(value))
    if unknown or missing:
        return f"keys are not its outputs (unknown {unknown}, missing {missing})"
    return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bpmn", type=Path, required=True)
    parser.add_argument("--canvas")
    parser.add_argument("--keep", type=Path)
    parser.add_argument("element_ids", nargs="+")
    args = parser.parse_args()

    canvases = load_canvases(MOCKS_FILE)
    if args.keep is not None:
        check_kept(canvases, load_canvases(args.keep))
    if args.canvas is not None:
        if args.canvas not in canvases:
            fail(f"canvas {args.canvas} is not in mocks.json; keys: {sorted(canvases)}")
        canvases = {args.canvas: canvases[args.canvas]}

    elements = {}
    for mocks in canvases.values():
        if isinstance(mocks, dict):
            elements.update(mocks)

    problems = []
    for element_id in args.element_ids:
        problem = mock_problem(elements.get(element_id) or {}, output_names(args.bpmn, element_id))
        if problem:
            problems.append(f"{element_id}: {problem}")
    if problems:
        fail("; ".join(problems))
    print(f"OK: enabled mocks for {', '.join(args.element_ids)}")


if __name__ == "__main__":
    main()
