#!/usr/bin/env python3
"""Copy a nightly refresh's output into the checkout, refusing anything not on the allowlist.

The refresh workflows run in two jobs [CA-188]. `build` installs the `uip` CLI
from npm and runs it, so its output is untrusted: an install script could have
written anything. It uploads the files it refreshed as an artifact. `publish`
holds the repo-bot App key, never runs npm, and calls this script to take only
the paths the workflow names from that artifact before it commits.

    python3 scripts/apply-refresh-files.py --from "$ART/files" \
        --allow assets/uip-catalog-snapshot.json --allow tests/scripts/x.json

Every entry under --from must be a regular file at an allowed repo-relative
path. A symlink, a special file, or any other path fails the run and nothing is
copied. Prints each applied path, one per line, for `git add
--pathspec-from-file`. An allowed path the artifact lacks is not an error:
a refresh may change only some of its files.

Exit: 0 when applied, 1 when the artifact holds anything it should not.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path


def collect(source: Path, allowed: set[str]) -> tuple[list[str], list[str]]:
    """Return (paths to apply, problems). Walks without following links."""
    apply, problems = [], []
    for root, dirs, files in os.walk(source, followlinks=False):
        for name in dirs + files:
            entry = Path(root) / name
            rel = entry.relative_to(source).as_posix()
            if entry.is_symlink():
                problems.append(f"{rel} is a symlink")
            elif name in files and not entry.is_file():
                problems.append(f"{rel} is not a regular file")
            elif name in files and rel not in allowed:
                problems.append(f"{rel} is not a path this refresh may write")
            elif name in files:
                apply.append(rel)
    return sorted(apply), problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--from", dest="source", type=Path, required=True, help="the artifact's files directory")
    parser.add_argument("--allow", action="append", default=[], help="a repo-relative path the refresh may write; repeat")
    parser.add_argument("--allow-file", type=Path, help="read more allowed paths from this file, one per line")
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="the checkout to copy into (default: cwd)")
    args = parser.parse_args(argv)

    allowed = set(args.allow)
    if args.allow_file:
        allowed |= {line.strip() for line in args.allow_file.read_text().splitlines() if line.strip()}
    if not allowed:
        parser.error("name at least one allowed path")
    if not args.source.is_dir():
        print(f"::error::{args.source} is not a directory: the build job uploaded no files", file=sys.stderr)
        return 1

    apply, problems = collect(args.source, allowed)
    repo = args.repo.resolve()
    for rel in apply:
        target = repo / rel
        if target.is_symlink() or not target.resolve().is_relative_to(repo):
            problems.append(f"{rel} resolves outside the checkout")
    if problems:
        for p in problems:
            print(f"::error::Refresh artifact refused: {p}. Nothing was applied.", file=sys.stderr)
        return 1

    for rel in apply:
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(args.source / rel, target)
        print(rel)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
