#!/usr/bin/env python3
"""Verify the extraction lifecycle e2e against the tenant.

Takes the RunId the agent saved in run.json, reads that run back with
`uip documents runs get`, and requires a succeeded extraction whose values
include the fixture's invoice number and total, and an output.json identical
to the run's Result.Output.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Iterator, NoReturn

FOLDER = "Shared"
EXPECTED_TEXT = "INV-2041"
EXPECTED_TOTAL = 1250


def fail(msg: str) -> NoReturn:
    print(f"FAIL: {msg}", file=sys.stderr)
    sys.exit(1)


def load_json(name: str) -> object:
    path = Path.cwd() / name
    if not path.exists():
        fail(f"{name} not found")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        fail(f"{name} is not valid JSON: {exc}")


def saved_run_id() -> str:
    blob = load_json("run.json")
    run = blob.get("Data", blob) if isinstance(blob, dict) else None
    run_id = run.get("RunId") if isinstance(run, dict) else None
    if not isinstance(run_id, str) or not run_id:
        fail("run.json has no RunId")
    return run_id


def runs_get(run_id: str) -> dict:
    proc = subprocess.run(
        [
            shutil.which("uip") or "uip",
            "documents", "runs", "get", run_id,
            "--folder-path", FOLDER, "--wait", "--timeout", "60", "--output", "json",
        ],
        capture_output=True,
        text=True,
        timeout=90,
        check=False,
    )
    try:
        envelope = json.loads(proc.stdout)
    except json.JSONDecodeError:
        fail(f"runs get printed no JSON (exit {proc.returncode}): {proc.stderr.strip()[:300]}")
    if envelope.get("Result") != "Success" or not isinstance(envelope.get("Data"), dict):
        fail(f"runs get answered {envelope.get('Result')}: {envelope.get('Message')}")
    return envelope["Data"]


def values(node: object) -> Iterator[object]:
    if isinstance(node, dict):
        if "Value" in node and "Attribution" in node:
            yield node["Value"]
            return
        for child in node.values():
            yield from values(child)
    elif isinstance(node, list):
        for child in node:
            yield from values(child)


def main() -> None:
    run_id = saved_run_id()
    run = runs_get(run_id)
    if run.get("Capability") != "Extract" or run.get("Status") != "Succeeded":
        fail(f"run is {run.get('Capability')}/{run.get('Status')}, expected Extract/Succeeded")
    output = (run.get("Result") or {}).get("Output")
    if not isinstance(output, dict) or not output:
        fail("the run has no extracted output")
    found = list(values(output))
    if not any(isinstance(v, str) and EXPECTED_TEXT in v for v in found):
        fail(f"no extracted value contains {EXPECTED_TEXT!r}")
    if not any(isinstance(v, (int, float)) and not isinstance(v, bool) and v == EXPECTED_TOTAL for v in found):
        fail(f"no extracted value equals {EXPECTED_TOTAL}")

    saved = load_json("output.json")
    for key in ("Data", "Result", "Output"):
        if isinstance(saved, dict) and key in saved and saved != output:
            saved = saved[key]
    if saved != output:
        fail("output.json differs from the output the service returns for the run")
    print(f"OK: run {run_id} is a succeeded extraction with {len(found)} value(s)")


if __name__ == "__main__":
    main()
