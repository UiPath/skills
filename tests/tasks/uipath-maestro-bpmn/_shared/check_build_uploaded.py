#!/usr/bin/env python3
"""The copy in Studio Web is the finished file, not an earlier one: check_build_uploaded.py <Name>.

The skill's scripts note a fingerprint of the file they uploaded in
``<Name>.result.json``. A process built by hand has no such file, and the task's
command check counts its uploads instead.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from _shared.bpmn_check import fail, find_bpmn_file  # noqa: E402


def fingerprint(path: str) -> str:
    """As scripts/uip.mjs computes it."""
    text = Path(path).read_text(encoding="utf-8").replace("\r\n", "\n").strip()
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main() -> None:
    name = sys.argv[1]
    results = [p for p in sorted(Path.cwd().rglob(f"{name}.result.json")) if "node_modules" not in p.parts]
    if not results:
        print("OK: built without the scripts; the command check counts its uploads")
        return
    result = json.loads(results[0].read_text(encoding="utf-8"))
    if not result.get("uploaded"):
        fail(f"{results[0].name} records no upload")
    if result["uploaded"] != fingerprint(find_bpmn_file(name)):
        fail("the finished process was never uploaded: Studio Web holds an earlier copy")
    print("OK: Studio Web holds the finished process")


if __name__ == "__main__":
    main()
