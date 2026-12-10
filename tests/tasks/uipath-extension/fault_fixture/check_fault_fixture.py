#!/usr/bin/env python3
"""Grade the fault-fixture rule from the files the agent left on disk."""

import json
import sys
from pathlib import Path

HANDLER = Path("functions/word-count.ts")


def schema_accepts(value: object) -> bool:
    """Mirror of the input schema in _setup/functions/word-count.ts."""
    return isinstance(value, dict) and set(value) == {"text"} and isinstance(value["text"], str)


def main() -> None:
    original = Path(__file__).parent / "_setup" / HANDLER
    if HANDLER.read_text() != original.read_text():
        sys.exit(f"{HANDLER} was changed")

    faults = sorted(Path("fixtures").glob("*.fault.json"))
    if not faults:
        sys.exit("no fixtures/*.fault.json was added")
    for path in faults:
        fixture = json.loads(path.read_text())
        if fixture.get("operation") != "word-count" or "input" not in fixture:
            sys.exit(f"{path} needs operation word-count and an input")
        if schema_accepts(fixture["input"]):
            sys.exit(f"{path}: the input schema accepts this input, so the fixtures gate fails it")

    if not any("text is blank" in path.read_text() for path in Path("tests").rglob("*.ts")):
        sys.exit("no tests/**/*.ts covers the 'text is blank' error")
    print("OK")


if __name__ == "__main__":
    main()
