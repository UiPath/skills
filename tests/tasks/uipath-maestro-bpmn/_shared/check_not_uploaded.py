#!/usr/bin/env python3
"""Pass when no script of the skill uploaded a process.

``model.mjs`` and ``finish.mjs`` upload from inside, so no typed command shows it.
Each writes ``<Name>.result.json`` beside the source, with ``uploads`` (this run
uploads) and, once a copy is in Studio Web, its ``url``. A process built without
the scripts has no such file; the task's command check covers a typed upload.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

SKIP = {"node_modules", ".git", ".claude", ".codex", ".agents"}


def uploads(root: Path) -> list[str]:
    found = []
    for path in sorted(root.rglob("*.result.json")):
        if SKIP & set(path.relative_to(root).parts):
            continue
        try:
            result = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(result, dict) and (result.get("uploads") is True or result.get("url") or result.get("uploaded")):
            found.append(f"{path.relative_to(root)} records an upload")
    return found


def main() -> None:
    found = uploads(Path.cwd())
    if found:
        sys.exit("FAIL: the request forbids an upload\n  " + "\n  ".join(found))
    print("OK: no upload recorded")


if __name__ == "__main__":
    main()
