#!/usr/bin/env python3
"""Deletes only the Studio Web solutions a `uip rules debug` run created.

`rules debug` uploads a solution per run, so an e2e task has to clean up after itself or they
accumulate on the tenant. An id is deleted only when neither its manifest's path nor the id
itself was on disk when `record` ran before the agent -- so a manifest that was already there,
copied to a new path, is not a new solution.

The record is the whole of the evidence, deliberately. Scoping by a directory name was tried and
was worse than useless: `uip rules init <NAME>` writes the manifest to
`<NAME>Solution/<NAME>Solution.uipx`, beside the project rather than inside it, so a filter on
the project name matched nothing and the cleanup deleted nothing at all. A path an agent writes
is not proof of anything; the before-and-after record is.

Ownership is inferred from that record, not proven: only `uip rules debug` knows which solution
it made, and `post_run` never sees its output. Where ownership is unknown the id is left on the
tenant, and no record at all deletes nothing -- a leftover solution is tidied by hand, a deleted
one is not. Narrowing this to a trusted create record is MST-18847.

`rotate` replaces `record` for a task that ships a solution fixture. `record` spares the
fixture's path, and a debug repoints that same `.uipx` to the solution it uploads (Studio Web
assigns its own SolutionId; uipath-solution `develop-solution.md`, "`upload` decides import or
overwrite"), so with `record` that upload is never deleted. `rotate` records no path for a
manifest that has an id: it gives each one a fresh id and spares only the original ids, so
`delete` removes whatever solution the `.uipx` names after the run.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import uuid
from pathlib import Path

STATE = Path(".rules-e2e-solutions.json")
SOLUTION_ID = re.compile(r'("SolutionId"\s*:\s*")([0-9a-fA-F-]{36})(")')


def manifests() -> list[Path]:
    """Every `.uipx` in the sandbox, wherever the agent or the CLI put it."""
    return sorted(Path().rglob("*.uipx"))


def solution_id(path: Path) -> str | None:
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("SolutionId") or None
    except (OSError, ValueError):
        return None


def save(paths: dict[str, str | None], ids: set[str]) -> None:
    STATE.write_text(json.dumps({"paths": paths, "ids": sorted(ids)}), encoding="utf-8")


def record() -> None:
    """What is on disk before the agent runs: these are not ours to delete."""
    found = {str(path): solution_id(path) for path in manifests()}
    save(found, {value for value in found.values() if value})
    print(f"recorded {len(found)} pre-existing manifest(s): {sorted(found)}")


def rotate() -> None:
    """Give each manifest on disk a fresh SolutionId; spare only the ids it had."""
    kept, spared = {}, set()
    for path in manifests():
        text = path.read_text(encoding="utf-8")
        match = SOLUTION_ID.search(text)
        if match is None:
            kept[str(path)] = None
            continue
        spared.add(match.group(2))
        new = str(uuid.uuid4())
        path.write_text(text[:match.start(2)] + new + text[match.end(2):], encoding="utf-8")
        print(f"rotated {path}: {match.group(2)} -> {new}")
    save(kept, spared)


def delete() -> None:
    # No record is no evidence. Treating a missing state file as "nothing was here before" is
    # exactly the glob this replaces, so a `pre_run` that was dropped or failed would silently
    # restore the behaviour rather than show itself.
    if not STATE.exists():
        print(f"no {STATE} written by `solution_cleanup.py record` or `rotate`; deleting nothing")
        return
    state = json.loads(STATE.read_text(encoding="utf-8"))
    before, known_ids = state["paths"], set(state["ids"])
    deleted, failed, absent, skipped = [], [], [], []
    for path in manifests():
        found = solution_id(path)
        if not found:
            continue
        if str(path) in before or found in known_ids:
            skipped.append(f"{path} ({found})")
            continue
        completed = subprocess.run(["uip", "solution", "delete", found, "--yes", "--output", "json"],
                                   capture_output=True, text=True, timeout=120)
        # A manifest the run never uploaded (a rotated fixture no debug used, a local `rules init`)
        # names no tenant solution: Studio Web answers 404, which is nothing left behind.
        if completed.returncode == 0:
            deleted.append(found)
        elif "Delete failed (404)" in (completed.stdout or ""):
            absent.append(found)
        else:
            failed.append(found)
            print((completed.stdout or completed.stderr or "")[-600:])
    print(f"deleted {deleted or 'nothing'}")
    if failed:
        print(f"FAILED to delete, still on the tenant: {failed}")
    if absent:
        print(f"not on the tenant, never uploaded: {absent}")
    if skipped:
        print(f"left alone, not this run's: {skipped}")


if __name__ == "__main__":
    # A project name used to scope the search and no longer does; it is still accepted so a task
    # that passes one is not an error, and ignored.
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    modes = {"record": record, "rotate": rotate, "delete": delete}
    if mode in modes:
        modes[mode]()
    else:
        sys.exit("usage: solution_cleanup.py record|rotate|delete")
