"""Write a copy of nightly.yaml that gives every task container its own uip login.

nightly.yaml mounts the runner's ~/.uipath read-write into every container. The
copy mounts it read-only at /.uipath-host instead, and its first pre_run runs
seed-uipath-auth (tests/docker/seed-uipath-auth.sh) to make a private
$HOME/.uipath.
Nothing else changes.

nightly.yaml itself stays as it is: the Azure DevOps nightly (coder_eval_uipath
daily.sh) rewrites the same mount line its own way, and it exits unless it finds
exactly one. This script uses the same exactly-one guard.

Usage: seed-nightly-experiment.py SRC DST
"""

from __future__ import annotations

import sys

WRITABLE = "        - ~/.uipath:/.uipath:rw"
READ_ONLY = "        - ~/.uipath:/.uipath-host:ro"
SEED = ['    - command: "seed-uipath-auth"', "      timeout: 30"]


def seed(text: str) -> str:
    lines = text.split("\n")
    if lines.count(WRITABLE) != 1:
        raise ValueError(f"expected exactly one {WRITABLE.strip()!r} mount line")
    out, seeded_pre_run = [], False
    for line in lines:
        out.append(READ_ONLY if line == WRITABLE else line)
        if line == "  pre_run:" and not seeded_pre_run:
            out += SEED
            seeded_pre_run = True
    if not seeded_pre_run:
        raise ValueError("no top-level '  pre_run:' block to seed from")
    return "\n".join(out)


def main(argv: list[str]) -> int:
    src, dst = argv[1], argv[2]
    try:
        text = seed(open(src, encoding="utf-8").read())
    except ValueError as exc:
        print(f"::error::{src}: {exc}", file=sys.stderr)
        return 1
    open(dst, "w", encoding="utf-8").write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
