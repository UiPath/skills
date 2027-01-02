#!/usr/bin/env python3
"""Assert that the conversation ended with a process whose steps are all connected.

The first reply to a new process lists what is still to connect; the user answers,
and the agent connects it. ``--open`` names the steps the user said to leave.

Usage: check_connected.py [--open <regex>] [<Name>]
"""

from __future__ import annotations

import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.bpmn_check import fail, open_events, parse_bpmn  # noqa: E402
from _shared.check_no_outline_boxes import findings  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("name", nargs="?", default="")
    parser.add_argument("--open", default="")
    asked = parser.parse_args()
    path, root = parse_bpmn(asked.name)
    lost, left = findings(root)
    left += [event.get("name") or event.get("id") or "?" for event in open_events(root)]
    still = [step for step in lost + left if not (asked.open and re.search(asked.open, step or "", re.IGNORECASE))]
    if still:
        fail(f"{path}: still to connect after the user answered: {', '.join(still)}")
    print(f"OK: {path} has every step connected" + (f", but for {', '.join(lost + left)}" if lost + left else ""))


if __name__ == "__main__":
    main()
