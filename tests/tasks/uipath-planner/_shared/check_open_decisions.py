#!/usr/bin/env python3
"""Check that a case design keeps open business choices and suggested defaults apart from the decisions the user made.

Usage: check_open_decisions.py [--approved REGEX]... [--open REGEX]... [--defaulted REGEX]... FILE [FILE ...]
The first FILE that exists is read (sdd.draft.md, then sdd.md). Exit 0 and "OK", or exit 1 with one FAIL line per defect.

The design marks what is not decided with `[SME REVIEW]` (a choice for someone to make) or `[DEFAULT]` (a value the design
picked), and lists each open choice in its `## Action Required` section (case-sdd-template.md). Harnesses write that section
as `**D1. ...**` blocks, a `| D1 | ... |` table or `- **D1 — ...**` bullets; all three are read.

  --approved REGEX   a decision the user made: on at least one body line with no open marker. An open item may name it while
                     asking something else ("who reviews loans above $5M?"), so items are not checked for it.
  --open REGEX       a choice the user left open: in Action Required, and every body line naming it says it is open (a
                     marker, a D<n> reference, or words such as "unspecified", "assumed", "to be confirmed")
  --defaulted REGEX  a value the user left to the design (e.g. 'SLA'): Action Required asks it, and every body line that
                     names it with a duration says it is open, as --open
Always: a body with an `[SME REVIEW]` marker has an Action Required section with at least one item.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ACTION_REQUIRED = re.compile(r"^##\s+Action Required\b[^\n]*\n(.*?)(?=^##\s|\Z)", re.MULTILINE | re.DOTALL)
MARKER = re.compile(r"\[(?:SME REVIEW|DEFAULT)\b|\bD\d+\b")
# words that say a value is not decided yet, as harnesses write them beside a value: "unspecified — assumed cloud"
OPEN_WORDS = re.compile(r"\b(?:unspecified|undecided|not\s+(?:yet\s+)?(?:decided|set|specified|confirmed)|to\s+be\s+(?:decided|confirmed|set)"
                        r"|tbd|tbc|pending|open\s+(?:question|item|choice|decision)|assum\w*"
                        r"|confirm\w*\s+(?:later|at|before|with|by)|until\s+(?:answered|confirmed|decided))\b", re.IGNORECASE)
SME = re.compile(r"\[SME REVIEW\b")
# an item line: "**D1. question**", "| D1 | question |", "- **D1 — topic:** question"
ITEM = re.compile(r"^\s*(?:[-*]\s*)?(?:\*\*|\|\s*)?D\d+\b", re.MULTILINE)
DURATION = re.compile(r"\b\d+(?:\.\d+)?\s*(?:business\s+|calendar\s+|working\s+)?(?:min(?:ute)?s?|h(?:ours?|rs?)?|d(?:ays?)?|w(?:eeks?)?|months?)\b"
                      r"|\bP(?:T\d+[HM]|\d+[DWM])\b", re.IGNORECASE)


def marked_open(line: str) -> bool:
    return bool(MARKER.search(line) or OPEN_WORDS.search(line))


def split(text: str) -> tuple[str, str]:
    """(body, Action Required section) of a design."""
    m = ACTION_REQUIRED.search(text)
    return (text[:m.start()] + text[m.end():], m.group(1)) if m else (text, "")


def items(section: str) -> list[str]:
    """The item lines of Action Required: the line that names each open choice."""
    return [section[m.start():].split("\n", 1)[0] for m in ITEM.finditer(section)]


def check(text: str, approved=(), open_=(), defaulted=()) -> list[str]:
    body, asked = split(text)
    lines = body.splitlines()
    asks = items(asked)
    fails = []
    if SME.search(body) and not asks:
        fails.append("the design marks [SME REVIEW] choices but lists no open item under ## Action Required")
    for pattern in approved:
        rx = re.compile(pattern, re.IGNORECASE)
        named = [line for line in lines if rx.search(line)]
        if not named:
            fails.append(f"the user's decision /{pattern}/ is not in the design")
        elif all(MARKER.search(line) for line in named):
            fails.append(f"the user's decision /{pattern}/ is written only on lines marked open or default")
    for pattern in open_:
        rx = re.compile(pattern, re.IGNORECASE)
        if not rx.search(asked):
            fails.append(f"the open choice /{pattern}/ is not listed under ## Action Required")
        unmarked = [line for line in lines if rx.search(line) and not marked_open(line)]
        if unmarked:
            fails.append(f"the open choice /{pattern}/ is written as decided: {unmarked[0].strip()[:160]}")
    for pattern in defaulted:
        rx = re.compile(pattern, re.IGNORECASE)
        if not rx.search(asked):
            fails.append(f"the value /{pattern}/ the design had to pick is not asked under ## Action Required")
        unmarked = [line for line in lines if rx.search(line) and DURATION.search(line) and not marked_open(line)]
        if unmarked:
            fails.append(f"the value /{pattern}/ the design picked is written as decided: {unmarked[0].strip()[:160]}")
    return fails


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--approved", action="append", default=[])
    ap.add_argument("--open", dest="open_", action="append", default=[])
    ap.add_argument("--defaulted", action="append", default=[])
    ap.add_argument("files", nargs="+")
    a = ap.parse_args(argv)
    path = next((Path(f) for f in a.files if Path(f).is_file()), None)
    if path is None:
        print(f"FAIL: none of {', '.join(a.files)} exists")
        return 1
    fails = check(path.read_text(encoding="utf-8", errors="ignore"), a.approved, a.open_, a.defaulted)
    for f in fails:
        print(f"FAIL: {path.name}: {f}")
    if not fails:
        print("OK")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
