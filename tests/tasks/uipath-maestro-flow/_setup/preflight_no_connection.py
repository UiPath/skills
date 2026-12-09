#!/usr/bin/env python3
"""Fail a task as ERROR when the tenant has a connection the task needs absent.

Usage:
    preflight_no_connection.py <connector-key> [<connector-key> ...]

For tasks that grade how the agent reports a run that cannot complete. With a
connection present the run can complete, writes to the provider, and the task
stops testing its case.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from preflight_connections import _connections  # noqa: E402


def main(keys: list[str]) -> int:
    present: list[str] = []
    for key in keys:
        try:
            conns = _connections(key)
        except Exception as exc:  # noqa: BLE001 — cannot prove absence
            present.append(f"{key}: {exc}")
            continue
        present += [f"{key}: {c.get('Name')}@{c.get('Folder')}" for c in conns]

    if present:
        print(
            "TENANT NOT READY — this task needs these connections absent.\n  " + "\n  ".join(present),
            file=sys.stderr,
        )
        return 1
    print(f"OK: no connection for {', '.join(keys)}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1:]))
