#!/usr/bin/env python3
"""Checks a changed process against the request, and against the process it was.

Usage: check_change.py <change> --kind asked|kept|picture

``asked`` prints the share of what the request asks for that is met. ``kept`` prints 1 when nothing else changed, else 0.
``picture`` prints the share that holds for the picture. Below it, everything that doesn't.
"""

from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

TASKS = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(TASKS), str(TASKS / "changes")]

from _change_checks.changes import CHANGES, judge  # noqa: E402
from _change_checks.kept import picture  # noqa: E402
from _shared.bpmn_check import find_bpmn_file  # noqa: E402

PROCESSES = Path(__file__).resolve().parents[1] / "_processes"


def original(process: str) -> ET.Element:
    return ET.parse(PROCESSES / process / process / f"{process}.bpmn").getroot()


def main() -> None:
    parser = argparse.ArgumentParser(prog="check_change.py")
    parser.add_argument("change", choices=sorted(CHANGES))
    parser.add_argument("--kind", choices=("asked", "kept", "picture"), required=True)
    args = parser.parse_args()
    process = CHANGES[args.change][0]
    before, after = original(process), ET.parse(find_bpmn_file(process)).getroot()
    if args.kind == "kept":
        faults = judge(args.change, before, after)[1]
        print("0.000" if faults else "1.000")
    else:
        needs = judge(args.change, before, after)[0] if args.kind == "asked" else picture(before, after)
        faults = [need for need, met in needs if not met]
        print(f"{(len(needs) - len(faults)) / len(needs):.3f}")
    for fault in faults:
        print(f"{'changed' if args.kind == 'kept' else 'not met'}: {fault}")


if __name__ == "__main__":
    main()
