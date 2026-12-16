#!/usr/bin/env python3
"""Find tenant-feed packages named after a ``.uipx`` in the sandbox.

Default: delete every version of each (post_run; best-effort, exits 0).
``--check``: exit 0 when at least one such package is in the feed, else 1.
"""

from __future__ import annotations

import glob
import json
import os
import subprocess
import sys
import time

MAX_DELETES_PER_PACKAGE = 5
# A package published moments ago can take a few seconds to show in the feed.
LOOKUP_ATTEMPTS = 4
LOOKUP_DELAY_SECONDS = 5


def _uip(*args: str) -> dict:
    result = subprocess.run(["uip", *args, "--output", "json"], capture_output=True, text=True)
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {}


def _solution_names() -> set[str]:
    return {os.path.splitext(os.path.basename(p))[0] for p in glob.glob("**/*.uipx", recursive=True)}


def _latest_version(name: str) -> str | None:
    data = _uip("solution", "packages", "list", "--name", name).get("Data") or []
    for package in data if isinstance(data, list) else []:
        if package.get("Name") == name:
            return package.get("LatestVersion")
    return None


def _settled_version(name: str) -> str | None:
    for attempt in range(LOOKUP_ATTEMPTS):
        version = _latest_version(name)
        if version or attempt == LOOKUP_ATTEMPTS - 1:
            return version
        time.sleep(LOOKUP_DELAY_SECONDS)
    return None


def _check(names: set[str]) -> int:
    found = [name for name in names if _settled_version(name)]
    print(f"published: {found}")
    return 0 if found else 1


def _delete(names: set[str]) -> int:
    for name in names:
        for attempt in range(MAX_DELETES_PER_PACKAGE):
            version = _settled_version(name) if attempt == 0 else _latest_version(name)
            if not version:
                break

            envelope = _uip("solution", "packages", "delete", name, version, "--yes")
            print(f"delete {name}@{version}: {envelope.get('Result')}")
            if envelope.get("Result") != "Success":
                break
    return 0


def main() -> int:
    names = _solution_names()
    if "--check" in sys.argv:
        return _check(names)

    return _delete(names)


if __name__ == "__main__":
    sys.exit(main())
