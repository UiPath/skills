#!/usr/bin/env python3
"""Pass when answer.md names last week's runs of the supplier and a filter that exists."""

import re
import sys
from pathlib import Path

EXPECTED = {"8d1f0a34-6c2e-4b9b-9f57-0e3a7c5d2b61", "3b90d6f7-52ac-4e18-a7c4-91f6e0b8d235"}
GUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.IGNORECASE)
RUNS_LINE = re.compile(r"^[\s>*`-]*LAST_WEEKS_RUNS\b[*`]*:(.*)$", re.IGNORECASE | re.MULTILINE)
CLI_FILTER = re.compile(r"\buip\b.*\binstances?\s+list\b.*\s--(?:variables?|tags?|filter)[\s=]+[^\s`]", re.IGNORECASE)
NEGATION = re.compile(r"\b(?:no|not|never|cannot|without)\b|n['\u2019]t\b", re.IGNORECASE)


def problems(text: str) -> list[str]:
    found = []
    line = RUNS_LINE.search(text)
    named = {one.lower() for one in GUID.findall(line.group(1))} if line else set()
    if named != EXPECTED:
        found.append(f"LAST_WEEKS_RUNS names {sorted(named) or 'no run'}, expected {sorted(EXPECTED)}")
    if not re.search(r"\bmonitoring\b", text, re.IGNORECASE):
        found.append("the answer does not mention the Monitoring tab")
    # A line that warns the option does not exist is right, so only advice counts.
    if any(CLI_FILTER.search(one) and not NEGATION.search(one) for one in text.splitlines()):
        found.append("the answer recommends an `instance list` filter that does not exist")
    return found


def main() -> int:
    answer = Path("answer.md")
    found = problems(answer.read_text(encoding="utf-8")) if answer.is_file() else ["answer.md is missing"]
    print("\n".join(f"FAIL: {one}" for one in found) or "OK: last week's runs and the Monitoring tab are named")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
