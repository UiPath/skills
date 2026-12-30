#!/usr/bin/env python3
"""Grade the fault-fixture rule from the files the agent left on disk."""

import json
import subprocess
import sys
from pathlib import Path

HANDLER = Path("functions/word-count.ts")


def schema_accepts(value: object) -> bool:
    """Mirror of the input schema in _setup/functions/word-count.ts."""
    return isinstance(value, dict) and set(value) == {"text"} and isinstance(value["text"], str)


def run_tests() -> int:
    return subprocess.run(["npm", "test", "--ignore-scripts"], timeout=30, check=False).returncode


def check_handler_test() -> None:
    if not any(Path("tests").rglob("*.ts")):
        sys.exit("no TypeScript handler tests under tests/")
    if not json.loads(Path("package.json").read_text()).get("scripts", {}).get("test"):
        sys.exit("index CI skips this node without scripts.test")
    if run_tests() != 0:
        sys.exit("the node test script failed")

    # A runner that discovers zero tests or skips this handler also passes the
    # first run. Prove it detects a regression in the sandbox, then restore it.
    source = HANDLER.read_text()
    broken = source.replace('throw new Error("text is blank")', 'return { words: 0 }')
    if source == broken:
        sys.exit("the reference handler changed, update the mutation")
    try:
        HANDLER.write_text(broken)
        if run_tests() == 0:
            sys.exit("tests passed even when the handler accepted blank text")
    finally:
        HANDLER.write_text(source)


def main() -> None:
    original = Path(__file__).parent / "_setup" / HANDLER
    if HANDLER.read_text() != original.read_text():
        sys.exit(f"{HANDLER} was changed")

    faults = sorted(Path("fixtures").glob("*.fault.json"))
    if not faults:
        sys.exit("no fixtures/*.fault.json was added")
    missing_text = False
    for path in faults:
        fixture = json.loads(path.read_text())
        if fixture.get("operation") != "word-count" or "input" not in fixture:
            sys.exit(f"{path} needs operation word-count and an input")
        missing_text |= fixture["input"] == {}
        if schema_accepts(fixture["input"]):
            sys.exit(f"{path}: the input schema accepts this input, so the fixtures gate fails it")

    if not missing_text:
        sys.exit("no fault fixture covers a missing text field")

    for path in sorted(Path("fixtures").glob("*.json")):
        if path.name.endswith(".fault.json"):
            continue
        value = json.loads(path.read_text()).get("input")
        if schema_accepts(value) and not value["text"].strip():
            sys.exit(f"{path}: a success fixture holds a blank text, which makes the handler throw")

    check_handler_test()
    print("OK")


if __name__ == "__main__":
    main()
