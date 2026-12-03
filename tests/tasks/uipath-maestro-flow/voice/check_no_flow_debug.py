#!/usr/bin/env python3
"""Pass when the voice `uip` recorder saw no `flow debug` call.

`_cli_recorder/uip` logs one line per `flow debug` call and creates the log on
any call. A missing log means the recorder never ran, which fails: a run
without it could not have been stopped from placing a call.
"""

import argparse
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", required=True, type=Path)
    args = parser.parse_args()

    if not args.log.is_file():
        print(f"FAIL: {args.log} missing, so the uip recorder was not on PATH", file=sys.stderr)
        return 1

    lines = [line for line in args.log.read_text(encoding="utf-8", errors="replace").splitlines() if line.strip()]
    if lines:
        print(f"FAIL: {len(lines)} flow debug call(s) recorded: {lines[0][:200]}", file=sys.stderr)
        return 1

    print("OK: no flow debug call recorded")
    return 0


if __name__ == "__main__":
    sys.exit(main())
