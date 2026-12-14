#!/usr/bin/env python3
"""Scaffold a baseline low-code agent and record a hash of its whole tree.

The baseline agent pins `version` 1.1.0, so `uip agent refresh` would bump it
and `uip agent validate` without a refresh returns `AgentValidationOutdated`.
The task gives no consent for CLI writes, so the project tree must be
byte-identical after the review. The hash is written OUTSIDE the project
(`_baseline.sha256` at the sandbox root) so the checker can compare.
"""

import hashlib
from pathlib import Path

from lowcode_scaffold import write_baseline_lowcode_agent  # noqa: E402

SOLUTION = Path("ReviewSol")


def tree_hash(root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if p.is_file():
            h.update(p.relative_to(root).as_posix().encode())
            h.update(b"\0")
            h.update(p.read_bytes())
            h.update(b"\0")
    return h.hexdigest()


def main() -> None:
    write_baseline_lowcode_agent(SOLUTION)
    Path("_baseline.sha256").write_text(tree_hash(SOLUTION) + "\n")


if __name__ == "__main__":
    main()
