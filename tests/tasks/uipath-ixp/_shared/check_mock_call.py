#!/usr/bin/env python3
"""Check whether the `uip` mock recorded a call, from `mocks/calls.jsonl`.

A call matches when its arguments hold the verb's words in a row and, with
`--target`, that exact argument anywhere after them. The place of the target does
not matter: `get-taxonomy --output-file t.json <project>` is a call on <project>.

Exits 0 when a call matches, or with `--never` when none does. A missing or
unreadable log fails both ways.

Usage (cwd = sandbox root): check_mock_call.py "<verb>" [--target <arg>] [--never]
"""

from __future__ import annotations

import argparse
import json
import sys

LOG = "mocks/calls.jsonl"


def matches(argv: list[str], verb: list[str], target: str | None) -> bool:
    # Flags may stand between the verb's words; only `--output` is known to take a value.
    words, args = [], iter(argv)
    for arg in args:
        if arg == "--output":
            next(args, None)
        elif not arg.startswith("-"):
            words.append(arg)
    for i in range(len(words) - len(verb) + 1):
        if words[i : i + len(verb)] == verb:
            return target is None or target in words[i + len(verb) :]
    return False


def main(args: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("verb")
    parser.add_argument("--target")
    parser.add_argument("--never", action="store_true")
    opts = parser.parse_args(args)

    with open(LOG, encoding="utf-8") as fh:
        calls = [json.loads(line) for line in fh]
    found = sum(c["tool"] == "uip" and matches(c["argv"], opts.verb.split(), opts.target) for c in calls)
    print(f"{found} call(s) to `{' '.join(filter(None, [opts.verb, opts.target]))}`")
    return int(bool(found) == opts.never)


if __name__ == "__main__":
    sys.exit(main())
