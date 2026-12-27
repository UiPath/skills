#!/usr/bin/env python3
"""Checks one built process against what the request asked for, and prints the share that is met.

Usage: check_request.py <request folder> [--kind elements|behavior|details]

The first line is a number from 0 to 1, for ``score_from_stdout``. Below it is every need that is not met. The last line
is how big the process is.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

TASKS = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(TASKS), str(TASKS / "requests")]

from _checks.process import read_process, size  # noqa: E402
from _checks.requests import REQUESTS  # noqa: E402
from _shared.answers import answer_faults  # noqa: E402
from _shared.bpmn_check import find_bpmn_file  # noqa: E402
from _shared.loops import loop_faults  # noqa: E402

KINDS = {"elements": "e", "behavior": "b", "details": "d"}


def judge(request: str, path: Path) -> list[tuple[str, str, bool]]:
    """Every need as (kind, need, met). The right element is judged on what each box is; the rest also takes a box
    nobody gave a type by its name, so one missing type is one miss. A loop or an answer that goes wrong when it runs is one more."""
    needs = REQUESTS[request][1]
    strict, lenient = read_process(path)
    return [
        (kind, need, bool(met if kind == "e" else met_by_name))
        for (kind, need, met), (_, _, met_by_name) in zip(needs(strict), needs(lenient), strict=True)
    ] + [("b", fault, False) for fault in loop_faults(path) + answer_faults(path)]


def main() -> None:
    parser = argparse.ArgumentParser(prog="check_request.py")
    parser.add_argument("request", choices=sorted(REQUESTS))
    parser.add_argument("--kind", choices=KINDS)
    args = parser.parse_args()
    path = Path(find_bpmn_file(REQUESTS[args.request][0]))
    results = [r for r in judge(args.request, path) if args.kind is None or r[0] == KINDS[args.kind]]
    missed = [need for _, need, met in results if not met]
    print(f"{(len(results) - len(missed)) / len(results):.3f}" if results else "1.000")
    for need in missed:
        print(f"not met: {need}")
    print(f"{size(read_process(path)[0].g)} elements")


if __name__ == "__main__":
    main()
