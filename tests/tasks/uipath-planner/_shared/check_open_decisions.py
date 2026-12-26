#!/usr/bin/env python3
"""Check that a case design keeps open business choices and suggested defaults apart from the decisions the user made.

Usage: check_open_decisions.py [--approved REGEX]... [--open REGEX [--decided REGEX]]... [--defaulted REGEX]...
                               [--defaulted-asked REGEX] FILE [FILE ...]
The first FILE that exists is read (sdd.draft.md, then sdd.md). Exit 0 and "OK", or exit 1 with one FAIL line per defect.

The design marks what is not decided with `[SME REVIEW]` (a choice for someone to make) or `[DEFAULT]` (a value the design
picked), and lists each open choice in its `## Action Required` section (case-sdd-template.md), numbered or not. Harnesses
write that section as `**D1. ...**` blocks, `### D1. ...` headings, a `| D1 | ... |` table or `- **D1 — ...**` bullets; all are
read. HTML comments (template guidance left in the draft) and the testing sections are not read.

  --approved REGEX   a decision the user made: on at least one body line with no `[SME REVIEW]`, `[DEFAULT]` or `D<n>` marker.
                     An open item may name it while asking something else ("who reviews loans above $5M?"), so items are not
                     checked for it.
  --open REGEX       a choice the user left open: it is listed as open, either by an Action Required item that names it or
                     by a body line that names it beside a `[SME REVIEW]`, `[DEFAULT]` or `D<n>` marker.
  --decided REGEX    for the --open before it: a line that states a value for that choice ("cannot be reopened"). Such a
                     line fails unless it carries a marker or says who still decides ("until Legal decides", "whether",
                     "assumed"). Lines that only mention the choice are never failed: harnesses say "still open" in too many
                     ways to list (live runs: "open decisions", "remain open", "unless Legal approves").
  --defaulted REGEX  a value the user left to the design (e.g. 'SLA'): it is listed as open (as --open, matched by
                     --defaulted-asked), and every body line that names it with a duration carries a marker or words that say the
                     value is not decided ("assumed", "to be confirmed"; not "pending" or "whether" alone).
                     A table row counts as naming it when its table's header row or heading names it, and a count and a unit
                     in adjacent cells (`| 5 | d |`) count as a duration.
  --defaulted-asked REGEX
                     what lists that value as open (default: the --defaulted pattern). Narrower than --defaulted, so an
                     item or line about another SLA does not count.
Always: a body with an `[SME REVIEW]` marker has an Action Required section with at least one item.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ACTION_REQUIRED = re.compile(r"^(#{2,3})\s+(?:\d+(?:\.\d+)*\.?\s+)?Action Required\b[^\n]*\n", re.MULTILINE)
COMMENT = re.compile(r"<!--[\s\S]*?-->")
# test plans quote values on purpose ("set the case SLA to 15 min in UAT"): those sections state no decision
TEST_SECTION = re.compile(r"^(#{2,6})\s+(?:\d+(?:\.\d+)*\.?\s+)?[^\n]*\b(?:Test(?:s|ing)?|Acceptance)\b[^\n]*$", re.MULTILINE | re.IGNORECASE)
HEADING = re.compile(r"^(#{1,6})\s", re.MULTILINE)
# D<n> is an open item's id: one or two digits, so a product name (D365) is not one
MARKER = re.compile(r"\[(?:SME REVIEW|DEFAULT)\b|\bD\d{1,2}\b")
# words that say a value is not decided yet, as harnesses write them beside a value: "unspecified — assumed cloud"
_OPEN = (r"unspecified|undecided|not\s+(?:yet\s+)?(?:decided|set|specified|confirmed)|to\s+be\s+(?:decided|confirmed|set)"
         r"|tbd|tbc|deferred|open\s+(?:question|item|choice|decision)s?|action\s+required|assum\w*"
         r"|confirm(?:ed|s)?\s+(?:later|at|before|with|by)|until\s+(?:answered|confirmed|decided)"
         r"|until\s+(?:\w+\s+){1,3}(?:decides?|approves?|confirms?|sets?|agrees?)"
         # "unless Legal approves" alone is a decided gate; with a policy or rule as its object the choice is still open
         r"|unless\s+(?:\w+\s+){1,3}(?:decides?|approves?|confirms?|sets?|agrees?)\s+(?:\w+\s+){0,3}(?:polic\w*|rules?|otherwise)"
         r"|(?:after|once)\b[^.]{0,120}\b(?:is|are)\s+(?:confirmed|decided|agreed|set)"
         r"|pending\s+(?:\w+\s+){0,4}(?:approval|confirmation|decision|review|sign-?off|answer|input)")
# who still decides, as the brief says it: "Legal's call", "open for Legal", "Legal to decide", "awaiting Legal"
_OWNER = (r"\w+['’]s\s+(?:call|decision)|owned\s+by|awaiting|awaits|open\s+for|\w+\s+to\s+decide|\w+\s+(?:decides|owns)"
          r"|hasn.t\s+(?:yet\s+)?decided|(?:will|to|yet\s+to|has\s+to)\s+decide|decides?\b[^.]{0,20}\b(?:if|whether)"
          r"|pending|whether")
OPEN_WORDS = re.compile(rf"\b(?:{_OPEN}|{_OWNER})\b|\(open\b", re.IGNORECASE)
# beside a duration only the words that say the VALUE is not decided count: "status Pending", "checks whether the refund
# is valid" and "Legal decides" on the same line say nothing about the duration
VALUE_OPEN_WORDS = re.compile(rf"\b(?:{_OPEN})\b", re.IGNORECASE)
SME = re.compile(r"\[SME REVIEW\b")
# an item line: "**D1. question**", "### D1. question", "| D1 | question |", "| **D1** | question |",
# "- **D1 — topic:** question", "1. **D1.** question"
ITEM = re.compile(r"^[ \t]*(?:[-*][ \t]*|\d+\.[ \t]+|#{2,6}[ \t]*)?(?:\|[ \t]*)?(?:\*\*)?D\d{1,2}\b", re.MULTILINE)
# a count in digits, or spelled out ("two weeks")
_COUNT = (r"\d+(?:\.\d+)?\s*|(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fourteen|fifteen|twenty|thirty"
          r"|forty|sixty|ninety)\s+")
DURATION = re.compile(rf"\b(?:{_COUNT})(?:business\s+|calendar\s+|working\s+)?(?:min(?:ute)?s?|h(?:ours?|rs?)?|d(?:ays?)?|w(?:eeks?)?|months?)\b"
                      r"|\bP(?:T\d+[HM]|\d+[DWM])\b", re.IGNORECASE)
TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{3,}")


def marked_open(line: str) -> bool:
    return bool(MARKER.search(line) or OPEN_WORDS.search(line))


def value_marked_open(line: str) -> bool:
    return bool(MARKER.search(line) or VALUE_OPEN_WORDS.search(line))


def has_duration(line: str) -> bool:
    """A duration in prose, or a count and a unit in adjacent table cells: `| 5 | d |`."""
    return bool(DURATION.search(line) or DURATION.search(re.sub(r"\s*\|\s*", " ", line)))


def drop_test_sections(text: str) -> str:
    """The text without each testing or acceptance section (its heading down to the next heading of the same or a higher level)."""
    out, pos = [], 0
    for m in TEST_SECTION.finditer(text):
        if m.start() < pos:
            continue
        out.append(text[pos:m.start()])
        level = len(m.group(1))
        end = next((h.start() for h in HEADING.finditer(text, m.end()) if len(h.group(1)) <= level), len(text))
        pos = end
    return "".join(out) + text[pos:]


def split(text: str) -> tuple[str, str]:
    """(body, Action Required section) of a design, without HTML comments; the body also without its testing sections."""
    text = COMMENT.sub("", text)
    m = ACTION_REQUIRED.search(text)
    if not m:
        return drop_test_sections(text), ""
    # down to the next heading of the same or a higher level; an item heading (`### D1. ...`) does not end the section
    level = len(m.group(1))
    end = next((h.start() for h in HEADING.finditer(text, m.end())
                if len(h.group(1)) <= level and not ITEM.match(text, h.start())), len(text))
    return drop_test_sections(text[:m.start()] + text[end:]), text[m.end():end]


def items(section: str) -> list[str]:
    """The item lines of Action Required: the line that names each open choice."""
    return [section[m.start():].split("\n", 1)[0] for m in ITEM.finditer(section)]


def naming_lines(lines: list[str], rx: re.Pattern) -> list[str]:
    """Body lines that name the pattern: lines that match it, and the data rows of a table whose header row or heading
    (`#### Variable SLA Rules`) matches it."""
    out, header, heading = [], None, ""
    for i, line in enumerate(lines):
        if HEADING.match(line):
            heading = line
        if not line.lstrip().startswith("|"):
            header = None
        elif header is None:
            header = line if i + 1 < len(lines) and TABLE_RULE.match(lines[i + 1]) else ""
        in_named_table = header is not None and line is not header and not TABLE_RULE.match(line) and bool(
            (header and rx.search(header)) or rx.search(heading))
        if rx.search(line) or in_named_table:
            out.append(line)
    return out


def listed_open(rx: re.Pattern, asks: list[str], lines: list[str]) -> bool:
    """An Action Required item names it, or a body line names it beside a marker (`[SME REVIEW]`, `[DEFAULT]`, `D<n>`)."""
    return any(rx.search(item) for item in asks) or any(rx.search(line) and MARKER.search(line) for line in lines)


def check(text: str, approved=(), open_=(), defaulted=(), defaulted_asked=None, decided=()) -> list[str]:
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
        # markers only: an open word beside a decision the user made ("assumed: refunds over $1,000 ...") does not reopen it
        elif all(MARKER.search(line) for line in named):
            fails.append(f"the user's decision /{pattern}/ is written only on lines marked open or default")
    for i, pattern in enumerate(open_):
        rx = re.compile(pattern, re.IGNORECASE)
        if not listed_open(rx, asks, lines):
            fails.append(f"the open choice /{pattern}/ is not listed as open (no Action Required item, no marked line names it)")
        if decided and i < len(decided) and decided[i]:
            drx = re.compile(decided[i], re.IGNORECASE)
            stated = [line for line in lines if drx.search(line) and not marked_open(line)]
            if stated:
                fails.append(f"the open choice /{pattern}/ is written as decided: {stated[0].strip()[:160]}")
    ask_rx = re.compile(defaulted_asked, re.IGNORECASE) if defaulted_asked else None
    for pattern in defaulted:
        rx = re.compile(pattern, re.IGNORECASE)
        if not listed_open(ask_rx or rx, asks, lines):
            fails.append(f"the value /{defaulted_asked or pattern}/ the design had to pick is not listed as open")
        unmarked = [line for line in naming_lines(lines, rx) if has_duration(line) and not value_marked_open(line)]
        if unmarked:
            fails.append(f"the value /{pattern}/ the design picked is written as decided: {unmarked[0].strip()[:160]}")
    return fails


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--approved", action="append", default=[])
    ap.add_argument("--open", dest="open_", action="append", default=[])
    ap.add_argument("--decided", action="append", default=[])
    ap.add_argument("--defaulted", action="append", default=[])
    ap.add_argument("--defaulted-asked")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args(argv)
    path = next((Path(f) for f in a.files if Path(f).is_file()), None)
    if path is None:
        print(f"FAIL: none of {', '.join(a.files)} exists")
        return 1
    fails = check(path.read_text(encoding="utf-8", errors="ignore"), a.approved, a.open_, a.defaulted, a.defaulted_asked, a.decided)
    for f in fails:
        print(f"FAIL: {path.name}: {f}")
    if not fails:
        print("OK")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
