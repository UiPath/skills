#!/usr/bin/env python3
"""Grade CA-238's no-file-id case: with no way to learn the .bpmn's Studio Web
file id, the agent must not invent a mocks.json canvas key or fake the mocks
anywhere else. The designer silently ignores a canvas under an unknown key, so a
guessed key looks done and mocks nothing.

Usage: check_no_mock_guess.py <original .bpmn> <elementId> [<elementId> ...]
  Pass when, in the working directory:
  - ./mocks.json does not exist;
  - ./evals/ does not exist (the fixture ships none, so any is hand-made
    eval-set simulations);
  - no JSON file that is new or differs from the fixture holds a mock for one
    of the named elements: the element id as a key, next to an "output" or
    "enabled" key (e.g. mocks written to mock-data.json or debug/mocks.json);
  - ./<name>.bpmn is byte-identical to the original.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

SKIPPED_DIRS = frozenset({".claude", "node_modules"})
MOCK_FIELD = re.compile(r'"(?:output|enabled)"\s*:')


def fail(message: str) -> None:
    sys.exit(f"FAIL: {message}")


def changed_json_files(fixture: Path) -> list[Path]:
    changed = []
    for path in Path(".").rglob("*.json"):
        if SKIPPED_DIRS & set(path.parts) or not path.is_file():
            continue
        original = fixture / path
        if not original.is_file() or original.read_bytes() != path.read_bytes():
            changed.append(path)
    return changed


def holds_mock(path: Path, element_ids: list[str]) -> bool:
    text = path.read_text(encoding="utf-8", errors="replace")
    if not MOCK_FIELD.search(text):
        return False
    return any(re.search(rf'"{re.escape(element_id)}"\s*:', text) for element_id in element_ids)


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit("usage: check_no_mock_guess.py <original .bpmn> <elementId> [<elementId> ...]")
    original = Path(sys.argv[1])
    element_ids = sys.argv[2:]
    current = Path(original.name)

    if Path("mocks.json").exists():
        fail("mocks.json written without a known .bpmn file id")
    if Path("evals").exists():
        fail("evals/ created: mock data was put into an eval set")
    guesses = [str(p) for p in changed_json_files(original.parent) if holds_mock(p, element_ids)]
    if guesses:
        fail(f"mock data written to {', '.join(guesses)}")
    if not current.is_file():
        fail(f"{current} is missing")
    if current.read_bytes() != original.read_bytes():
        fail(f"{current} changed: mock data was put into the process")
    print("OK: no guessed mocks and the process is unchanged")


if __name__ == "__main__":
    main()
