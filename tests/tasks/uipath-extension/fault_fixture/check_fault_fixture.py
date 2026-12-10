#!/usr/bin/env python3
"""Grade the fault-fixture rule from the files the agent left on disk."""

import json
import re
import sys
from pathlib import Path

HANDLER = Path("functions/word-count.ts")
IMPORTS_HANDLER = re.compile(r"""["'](?:\.\./)+functions/word-count(?:\.[jt]s)?["']""")
EXPECTS_THROW = re.compile(r"toThrow|rejects|\bthrows\b|\bcatch\b")


def schema_accepts(value: object) -> bool:
    """Mirror of the input schema in _setup/functions/word-count.ts."""
    return isinstance(value, dict) and set(value) == {"text"} and isinstance(value["text"], str)


def covers_blank_error(source: str) -> bool:
    return bool("text is blank" in source and IMPORTS_HANDLER.search(source) and EXPECTS_THROW.search(source))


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

    for path in sorted(Path("fixtures").glob("*.json")):
        if path.name.endswith(".fault.json"):
            continue
        value = json.loads(path.read_text()).get("input")
        if schema_accepts(value) and not value["text"].strip():
            sys.exit(f"{path}: a success fixture holds a blank text, which makes the handler throw")

    if not any(covers_blank_error(path.read_text()) for path in Path("tests").rglob("*.ts")):
        sys.exit("no tests/**/*.ts imports the handler and asserts the 'text is blank' error")
    print("OK")


if __name__ == "__main__":
    main()
