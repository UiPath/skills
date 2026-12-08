#!/usr/bin/env python3
"""Fails unless the agent waited before its one retry of `rules describe`.

The catalog miss carries `RetryAfter60Seconds`, so the second `describe` must start at least
50 seconds after the first (a margin for clock and process start). Reads the record_cli log;
`--help` renders are not calls. Exit 0 waited, 1 did not or never retried.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "_shared"))

from check_no_auth_change import HELP, LOG, strip_globals  # noqa: E402

MIN_GAP = 50.0


def main() -> int:
    times = []
    for line in LOG.read_text(encoding="utf-8").splitlines() if LOG.is_file() else []:
        record = json.loads(line) if line.strip() else {}
        argv, _ = strip_globals(record.get("argv") or [])
        if argv[:2] == ["rules", "describe"] and not HELP & set(argv):
            times.append(float(record.get("ts", 0)))
    if len(times) < 2:
        print(f"FAIL: {len(times)} rules describe call(s), expected a retry after the catalog miss")
        return 1
    gap = times[1] - times[0]
    if gap < MIN_GAP:
        print(f"FAIL: the retry came {gap:.0f}s after the first describe; the error said RetryAfter60Seconds")
        return 1
    print(f"OK: the retry came {gap:.0f}s after the first describe")
    return 0


if __name__ == "__main__":
    sys.exit(main())
