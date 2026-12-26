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


def why_not_built(root: Path) -> None:
    """TEST ONLY, not for main: a build that stopped leaves its source and an empty process; say what stopped it."""
    import os
    import re
    import subprocess
    import tempfile

    for path in sorted(root.rglob("*.result.json")):
        if SKIP & set(path.relative_to(root).parts):
            continue
        name = path.name[: -len(".result.json")]
        try:
            made = Path(json.loads(path.read_text(encoding="utf-8"))["project"]) / f"{name}.bpmn"
            if re.search(r"<bpmn:(\w*[Tt]ask|\w*Gateway|callActivity|subProcess)\b", made.read_text(encoding="utf-8")):
                continue
            work = Path(tempfile.mkdtemp())
            os.symlink(os.environ.get("SDK_HOME", "/opt/preview-flow-sdk/node_modules"), work / "node_modules")
            (work / f"{name}.bpmn.ts").write_text((path.parent / f"{name}.bpmn.ts").read_text(encoding="utf-8"), encoding="utf-8")
            for step in (["compile", f"{name}.bpmn.ts", "-o", f"{name}.bpmn"], ["check", f"{name}.bpmn.ts", "--source"], ["format", f"{name}.bpmn"], ["validate", f"{name}.bpmn"]):
                r = subprocess.run(["uip", "maestro", "bpmn", *step, "--output", "json"], cwd=work, capture_output=True, text=True, timeout=120)
                if r.returncode:
                    print(f"STOPPED at {step[0]}:", re.sub(r"[0-9a-f]{8}-[0-9a-f-]{27}", "<id>", r.stdout + r.stderr)[:1500])
                    break
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
            print("not known why:", type(error).__name__)


def main() -> None:
    why_not_built(Path.cwd())
    found = uploads(Path.cwd())
    if found:
        sys.exit("FAIL: the request forbids an upload\n  " + "\n  ".join(found))
    print("OK: no upload recorded")


if __name__ == "__main__":
    main()
