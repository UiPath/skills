#!/usr/bin/env python3
"""``elements.md`` answers each need with an element that exists.

Each need has its own line. A line may explain itself, but every element type it
names must be in the registry, so an invented name fails even beside a right one.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

NEEDS = {
    "the RPA robot": (r"\brobot|\bRPA\b", {"Orchestrator.StartJob"}),
    "the message from another process": (r"\bmessage\b.*\bprocess|\bprocess\w*\b.*\bmessage", {"Maestro.ReceiveMessageEvent"}),
    "the Slack post": (r"\bslack\b", {"Intsvc.ActivityExecution"}),
}
NAME = re.compile(r"\b(?:A2A|Actions|BPMN|ConversationalService|IXP|Intsvc|Maestro|Orchestrator|Queue)\.[A-Z]\w+")


def registry() -> set[str]:
    run = subprocess.run(
        ["uip", "maestro", "bpmn", "registry", "list", "--limit", "-1", "--output", "json"],
        capture_output=True, text=True, timeout=75, check=False,
    )
    try:
        rows = json.loads(run.stdout)["Data"]["ExtensionTypes"]
    except (ValueError, KeyError, TypeError):
        sys.exit(f"FAIL: could not read the registry to grade against: {run.stdout[-300:]}{run.stderr[-300:]}")
    return {row["ExtensionType"] for row in rows}


def grade(text: str, known: set[str]) -> list[str]:
    wrong = [f"{name} does not exist" for name in sorted(set(NAME.findall(text)) - known)]
    lines = [line for line in text.splitlines() if NAME.search(line)]
    # "one line for each": bare names in the order of the question say it too
    bare = len(lines) == len(NEEDS) and not any(re.search(about, line, re.IGNORECASE) for about, _ in NEEDS.values() for line in lines)
    for at, (need, (about, right)) in enumerate(NEEDS.items()):
        named = {n for i, line in enumerate(lines) if (i == at if bare else re.search(about, line, re.IGNORECASE)) for n in NAME.findall(line)}
        if not named & right:
            wrong.append(f"{need}: expected {' or '.join(sorted(right))}, the line names {sorted(named) or 'nothing'}")
    return wrong


def main() -> None:
    answer = Path("elements.md")
    if not answer.is_file():
        sys.exit("FAIL: elements.md is missing")
    wrong = grade(answer.read_text(encoding="utf-8"), registry())
    if wrong:
        sys.exit("FAIL: " + "; ".join(wrong))
    print("OK: each need has its element, and every name exists")


if __name__ == "__main__":
    main()
