#!/usr/bin/env python3
"""Copy every coder-eval run dir under a root to a staging dir for the publication scrub.

A run dir is a directory holding `run.json`. Each one found under <src_root>
(the root itself included) is copied to <dest>/run-<N>, so scrub-run-artifacts.py
can reduce the copy while the job's own gate steps keep reading the originals:
the scrub rewrites task.json to structured fields only.

`artifacts/`, `node_modules` and `.venv` are not copied: the scrub's allow-list
withholds everything under `artifacts/`, and the copy would only cost time.
Run dirs nested inside another run dir's `artifacts/` are therefore never staged.

Prints the staged dirs, one per line. Exits 1 when <src_root> holds no run dir,
so a publication step that depends on this one publishes nothing.

Usage: stage-run-dirs.py <src_root> <dest>
"""

from __future__ import annotations

import pathlib
import shutil
import sys

SKIP = ("artifacts", "node_modules", ".venv")


def find_run_dirs(root: pathlib.Path) -> list[pathlib.Path]:
    found = []
    for manifest in sorted(root.rglob("run.json")):
        rel = manifest.parent.relative_to(root).parts
        if not any(part in SKIP for part in rel):
            found.append(manifest.parent)
    return found


def stage(root: pathlib.Path, dest: pathlib.Path) -> list[pathlib.Path]:
    runs = find_run_dirs(root)
    if not runs:
        raise SystemExit("no run dir (a directory holding run.json) found")
    dest.mkdir(parents=True, exist_ok=True)
    staged = []
    for n, run in enumerate(runs):
        target = dest / f"run-{n}"
        # A run dir nested in another is copied with its parent and again on its own;
        # the scrub's layout rules withhold the nested copy inside the parent.
        shutil.copytree(run, target, ignore=shutil.ignore_patterns(*SKIP), symlinks=True)
        staged.append(target)
    return staged


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    for path in stage(pathlib.Path(argv[1]), pathlib.Path(argv[2])):
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
