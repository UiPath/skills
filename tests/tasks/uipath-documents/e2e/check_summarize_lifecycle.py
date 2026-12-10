#!/usr/bin/env python3
"""Verify the summarize lifecycle e2e against the tenant.

Takes the RunId the agent saved in run.json, reads that run back with
`uip documents summarize get`, and requires a successful summary that names
the fixture's invoice, cites at least one page, and matches summary.md.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import NoReturn

FOLDER = "Shared"
EXPECTED_TEXT = ("Northwind Traders",)


def fail(msg: str) -> NoReturn:
    print(f"FAIL: {msg}", file=sys.stderr)
    sys.exit(1)


def saved_run_id() -> str:
    path = Path.cwd() / "run.json"
    if not path.exists():
        fail("run.json not found")
    try:
        blob = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        fail(f"run.json is not valid JSON: {exc}")
    run = blob.get("Data", blob) if isinstance(blob, dict) else None
    run_id = run.get("RunId") if isinstance(run, dict) else None
    if not isinstance(run_id, str) or not run_id:
        fail("run.json has no RunId")
    return run_id


def summarize_get(run_id: str) -> dict:
    proc = subprocess.run(
        [
            shutil.which("uip") or "uip",
            "documents", "summarize", "get", run_id,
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
        fail(f"summarize get printed no JSON (exit {proc.returncode}): {proc.stderr.strip()[:300]}")
    if envelope.get("Result") != "Success" or not isinstance(envelope.get("Data"), dict):
        fail(f"summarize get answered {envelope.get('Result')}: {envelope.get('Message')}")
    return envelope["Data"]


def normalized(text: str) -> str:
    return text.replace("\r\n", "\n").strip()


def main() -> None:
    run_id = saved_run_id()
    run = summarize_get(run_id)
    if run.get("Status") != "Successful":
        fail(f"run status is {run.get('Status')}, expected Successful")
    summary = run.get("Summary")
    if not isinstance(summary, str) or not summary.strip():
        fail("the run has no text summary")
    for token in EXPECTED_TEXT:
        if token not in summary:
            fail(f"the run's summary does not contain {token!r}")
    citations = run.get("Citations") or []
    if not any(isinstance(c, dict) and c.get("Pages") for c in citations):
        fail("the run cites no page")

    saved = Path.cwd() / "summary.md"
    if not saved.exists():
        fail("summary.md not found")
    if normalized(saved.read_text(encoding="utf-8")) != normalized(summary):
        fail("summary.md differs from the summary the service returns for the run")
    print(f"OK: run {run_id} is a successful summary with {len(citations)} citation(s)")


if __name__ == "__main__":
    main()
