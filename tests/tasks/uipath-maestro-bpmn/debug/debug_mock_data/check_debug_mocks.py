#!/usr/bin/env python3
"""Grade CA-238: did the agent set up designer debug mocks in mocks.json?

The Maestro designer (PO.Frontend src/utils/mocksFileService.ts) keeps debug
mocks in the project-root mocks.json:

    {"version": 1, "canvases": {"<canvasId>": {"<elementId>":
        {"output": {"enabled": true, "value": {...}}}}}}

and sends every enabled output as a Static simulation when Debug starts in the
designer. Pass when every external-call element has an enabled, non-empty mock.

Usage: check_debug_mocks.py [--canvas <id>] <elementId> [<elementId> ...]
  --canvas  require the mocks under this canvas key (the seeded variant's key)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

MOCKS_FILE = Path("mocks.json")


def fail(message: str) -> None:
    sys.exit(f"FAIL: {message}")


def parse_args(argv: list[str]) -> tuple[str | None, list[str]]:
    canvas = None
    if len(argv) >= 2 and argv[0] == "--canvas":
        canvas, argv = argv[1], argv[2:]
    if not argv:
        sys.exit("usage: check_debug_mocks.py [--canvas <id>] <elementId> ...")
    return canvas, argv


def load_canvases() -> dict:
    if not MOCKS_FILE.is_file():
        fail("no mocks.json in the project root")
    try:
        data = json.loads(MOCKS_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        fail(f"mocks.json is not valid JSON: {error}")
    if not isinstance(data, dict) or not data.get("version"):
        fail("mocks.json has no version")
    canvases = data.get("canvases")
    if not isinstance(canvases, dict) or not canvases:
        fail("mocks.json has no canvases")
    return canvases


def main() -> None:
    canvas, element_ids = parse_args(sys.argv[1:])
    canvases = load_canvases()
    if canvas is not None:
        if canvas not in canvases:
            fail(f"canvas {canvas} is gone from mocks.json; keys: {sorted(canvases)}")
        canvases = {canvas: canvases[canvas]}

    elements = {}
    for mocks in canvases.values():
        if isinstance(mocks, dict):
            elements.update(mocks)

    missing = []
    for element_id in element_ids:
        output = (elements.get(element_id) or {}).get("output") or {}
        value = output.get("value")
        if output.get("enabled") is not True or not isinstance(value, dict) or not value:
            missing.append(element_id)
    if missing:
        fail(f"no enabled, non-empty mock for: {', '.join(missing)}")
    print(f"OK: enabled mocks for {', '.join(element_ids)}")


if __name__ == "__main__":
    main()
