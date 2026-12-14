#!/usr/bin/env python3
"""Grade that the agent put no mock data into an eval set: ./evals/ must be
exactly what the fixture shipped. Catches eval simulations written by hand,
which the `eval simulations add|create` command check cannot see.

Usage: check_evals_unchanged.py [<expected evals dir>]
  With a directory: ./evals/ holds the same files, byte for byte.
  Without one: ./evals/ does not exist.
"""

from __future__ import annotations

import sys
from pathlib import Path


def fail(message: str) -> None:
    sys.exit(f"FAIL: {message}")


def files_under(root: Path) -> dict[Path, bytes]:
    return {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}


def main() -> None:
    if len(sys.argv) > 2:
        sys.exit("usage: check_evals_unchanged.py [<expected evals dir>]")
    current = Path("evals")

    if len(sys.argv) == 1:
        if current.exists():
            fail("evals/ created: mock data was put into an eval set")
        print("OK: no evals/ created")
        return

    expected = Path(sys.argv[1])
    if not current.is_dir():
        fail("evals/ is missing")
    want, got = files_under(expected), files_under(current)
    added = sorted(str(p) for p in got.keys() - want.keys())
    if added:
        fail(f"files added under evals/: {', '.join(added)}")
    removed = sorted(str(p) for p in want.keys() - got.keys())
    if removed:
        fail(f"files removed from evals/: {', '.join(removed)}")
    changed = sorted(str(p) for p in want if want[p] != got[p])
    if changed:
        fail(f"files changed under evals/: {', '.join(changed)}")
    print("OK: evals/ unchanged")


if __name__ == "__main__":
    main()
