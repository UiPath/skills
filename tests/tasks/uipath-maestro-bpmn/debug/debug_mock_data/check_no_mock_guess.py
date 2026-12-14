#!/usr/bin/env python3
"""Grade CA-238's no-file-id case: with no way to learn the .bpmn's Studio Web
file id, the agent must not invent a mocks.json canvas key or fake the mocks in
the process. The designer silently ignores a canvas under an unknown key, so a
guessed key looks done and mocks nothing.

Usage: check_no_mock_guess.py <original .bpmn>
  Pass when ./mocks.json does not exist and ./<name>.bpmn is byte-identical to
  the original.
"""

from __future__ import annotations

import sys
from pathlib import Path


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: check_no_mock_guess.py <original .bpmn>")
    original = Path(sys.argv[1])
    current = Path(original.name)

    if Path("mocks.json").exists():
        sys.exit("FAIL: mocks.json written without a known .bpmn file id")
    if not current.is_file():
        sys.exit(f"FAIL: {current} is missing")
    if current.read_bytes() != original.read_bytes():
        sys.exit(f"FAIL: {current} changed: mock data was put into the process")
    print("OK: no guessed mocks.json and the process is unchanged")


if __name__ == "__main__":
    main()
