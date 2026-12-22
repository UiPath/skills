#!/usr/bin/env python3
"""Copy a nightly refresh's output into the checkout, refusing anything not on the allowlist.

Build output is untrusted. Only the catalog rekey job can move command limits.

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
import json
import os
import re
import shutil
import sys
from collections import Counter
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


def check_catalog(snapshot: dict, previous: dict) -> None:
    if snapshot.keys() != previous.keys() or not re.fullmatch(
        r"[a-zA-Z0-9._+-]{1,100}", snapshot["cli_version"]
    ):
        raise ValueError("invalid catalog fields or CLI version")
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", snapshot["generated_at"]):
        raise ValueError("invalid catalog timestamp")
    command = re.compile(r"[\w-]+(?: [\w-]+)*", re.ASCII)
    for field in ("verbs", "unwalkable_groups"):
        names = snapshot[field]
        if not isinstance(names, list) or names != sorted(set(names)):
            raise ValueError(f"expected a sorted list of unique {field}")
        if any(len(name) > 200 or not command.fullmatch(name) for name in names):
            raise ValueError(f"invalid command in {field}")
    if len(snapshot["verbs"]) < max(1000, 0.8 * len(previous["verbs"])):
        raise ValueError("catalog lost too many verbs")
    if not set(snapshot["unwalkable_groups"]).issubset(snapshot["verbs"]):
        raise ValueError("unknown unwalkable group")


def check_ratchet(ratchet: dict, previous: dict, *, rekey: bool) -> None:
    for skill, rule in ratchet.items():
        old = previous[skill]
        if rule.keys() != old.keys() or not isinstance(rule["allow"], list):
            raise ValueError("invalid Studio Web rule")
        counts = rule["ceiling"].values()
        if any(type(n) is not int or n < 0 for n in counts) or sum(counts) > sum(old["ceiling"].values()):
            raise ValueError("Studio Web ceiling increased")
        if not rekey:
            if rule["allow"] != old["allow"] or any(
                n > old["ceiling"].get(command, 0) for command, n in rule["ceiling"].items()
            ):
                raise ValueError("browser refresh may only lower existing ceilings")
            continue
        allowed = Counter((e["file"], e["reason"]) for e in old["allow"])
        proposed = Counter((e["file"], e["reason"]) for e in rule["allow"])
        if proposed - allowed:
            raise ValueError("new Studio Web exception")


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
    catalog = "assets/uip-catalog-snapshot.json"
    ratchet = "tests/scripts/studioweb-browser-commands.json"
    for rel in apply:
        target = repo / rel
        if target.is_symlink() or not target.resolve().is_relative_to(repo):
            problems.append(f"{rel} resolves outside the checkout")
        elif rel in (catalog, ratchet) and not problems:
            try:
                proposed = json.loads((args.source / rel).read_text(encoding="utf-8"))
                previous = json.loads(target.read_text(encoding="utf-8"))
                if rel == catalog:
                    check_catalog(proposed, previous)
                else:
                    check_ratchet(proposed, previous, rekey=catalog in allowed)
            except (ValueError, KeyError, TypeError, AttributeError) as error:
                problems.append(f"invalid {rel}: {error}")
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
