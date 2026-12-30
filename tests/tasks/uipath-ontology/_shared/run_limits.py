#!/usr/bin/env python3
"""The limits of one operation run, as the operations SDK declares them.

`RUN_LIMITS`, exported by `@uipath/ontology-operations-sdk`, is the declaration:
what the platform's sandbox holds a run to, and a mock run holds it to too.
`run_limits.json` beside this file is a snapshot of it;
scripts/refresh-cli-declarations.py refreshes it nightly from the latest
published SDK, and `test_run_limits.py` holds the operations guide's
§ Run limits table to it.
"""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SNAPSHOT = HERE / "run_limits.json"
GUIDE = HERE.parents[3] / "skills" / "uipath-ontology" / "references" / "resource" / "operations-guide.md"
PACKAGE = "@uipath/ontology-operations-sdk"

# The guide's row label for each RUN_LIMITS key, and how its value is written there.
ROWS = {
    "maxStatements": ("Reads and writes one run sends", lambda n: f"{n}"),
    "maxWaitingCalls": ("Calls waiting for their answer at once", lambda n: f"{n}"),
    "memoryBytes": ("Memory the operation uses", lambda n: f"{n / 1024 / 1024:g} MiB"),
    "cpuTimeMs": ("CPU time", lambda n: f"{n / 1000:g} s"),
    "maxResultBytes": ("Size of the answer", lambda n: f"{n / 1024 / 1024:g} MiB"),
    "maxBytesRead": ("Size of the records its reads answer", lambda n: f"{n / 1024 / 1024:g} MiB"),
}

READ = 'const { RUN_LIMITS } = await import("@uipath/ontology-operations-sdk"); console.log(JSON.stringify(RUN_LIMITS));'


def load() -> dict:
    return json.loads(SNAPSHOT.read_text())["Data"]


def limits(data: dict) -> dict:
    """Every limit, one list per key so a drift report names the one that moved."""
    return {key: [value] for key, value in sorted(data["RUN_LIMITS"].items())}


def from_cli() -> dict | None:
    """RUN_LIMITS of the latest published SDK, or None when it cannot be installed or read.

    The SDK is a package, not a CLI command: it is installed into a throwaway
    folder from the registry npm is configured for, without install scripts.
    """
    with tempfile.TemporaryDirectory() as folder:
        try:
            install = subprocess.run(
                ["npm", "install", "--no-save", "--ignore-scripts", "--no-audit", "--no-fund", "--prefix", folder, f"{PACKAGE}@latest"],
                capture_output=True, text=True, timeout=300,
            )
            if install.returncode != 0:
                return None
            read = subprocess.run(["node", "--input-type=module", "-e", READ], cwd=folder, capture_output=True, text=True, timeout=60)
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return None
        if read.returncode != 0:
            return None
        try:
            run_limits = json.loads(read.stdout)
            version = json.loads((Path(folder) / "node_modules" / PACKAGE / "package.json").read_text())["version"]
        except (json.JSONDecodeError, OSError, KeyError):
            return None
    if not isinstance(run_limits, dict) or not all(isinstance(v, int) for v in run_limits.values()):
        return None
    return {"version": version, "RUN_LIMITS": run_limits}


def guide_rows() -> dict[str, str]:
    """§ Run limits as {row label: value cell}."""
    text = GUIDE.read_text()
    start = text.find("### Run limits")
    assert start >= 0, "the operations guide has no '### Run limits' heading"
    end = re.search(r"\n#{2,3} ", text[start + 1:])
    section = text[start:] if end is None else text[start:start + 1 + end.start()]
    return {label: value for label, value in re.findall(r"^\| ([^|]+?) \| ([^|]+?) \|$", section, re.M) if label not in ("Limit", "---")}


def expected_rows(data: dict | None = None) -> dict[str, str]:
    run_limits = (data or load())["RUN_LIMITS"]
    unknown = sorted(set(run_limits) - set(ROWS))
    assert not unknown, f"RUN_LIMITS has {unknown}, which the guide does not list: add a row to § Run limits and to ROWS"
    return {ROWS[key][0]: ROWS[key][1](value) for key, value in run_limits.items()}
