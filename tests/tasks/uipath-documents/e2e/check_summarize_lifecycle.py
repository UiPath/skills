#!/usr/bin/env python3
"""Verify the summarize lifecycle e2e against the tenant.

Takes the RunId the agent saved in run.json, reads that run back with
`uip documents runs get`, and requires a succeeded Summarize run whose summary
names the fixture's customer, total due, and currency, cites at least one page,
and matches summary.md.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import NoReturn

FOLDER = "Shared"
EXPECTED_TEXT = ("Northwind Traders",)
# The fixture's total due is 1,250.00 EUR. The model may write it with other
# separators (1.250,00, 1 250, 1250.00) and the currency as EUR, euros, or €.
TOTAL_DUE = re.compile(r"(?<![\d.,])1[.,'’\s]?250(?:[.,]0{1,2})?(?![.,]?\d)")
CURRENCY = re.compile(r"€|(?<![a-z])(?:eur|euros?)(?![a-z])", re.IGNORECASE)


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


def normalized(text: str) -> str:
    return text.replace("\r\n", "\n").strip()


def cites_a_page(citation: object) -> bool:
    if not isinstance(citation, dict):
        return False
    attribution = citation.get("Attribution") or []
    return any(isinstance(a, dict) and isinstance(a.get("Page"), int) for a in attribution)


def main() -> None:
    run_id = saved_run_id()
    run = runs_get(run_id)
    if run.get("Capability") != "Summarize":
        fail(f"run {run_id} is a {run.get('Capability')} run, expected Summarize")
    if run.get("Status") != "Succeeded":
        fail(f"run status is {run.get('Status')}, expected Succeeded")
    result = run.get("Result")
    if not isinstance(result, dict):
        fail("the run has no Result")
    summary = result.get("Summary")
    if not isinstance(summary, str) or not summary.strip():
        fail("the run has no text summary")
    for token in EXPECTED_TEXT:
        if token not in summary:
            fail(f"the run's summary does not contain {token!r}")
    if not TOTAL_DUE.search(summary):
        fail("the run's summary does not give the total due, 1,250.00")
    if not CURRENCY.search(summary):
        fail("the run's summary does not give the total's currency, EUR")
    citations = result.get("Citations") or []
    if not any(cites_a_page(c) for c in citations):
        fail("the run cites no page")

    saved = Path.cwd() / "summary.md"
    if not saved.exists():
        fail("summary.md not found")
    if normalized(saved.read_text(encoding="utf-8")) != normalized(summary):
        fail("summary.md differs from the summary the service returns for the run")
    print(f"OK: run {run_id} is a succeeded summary with {len(citations)} citation(s)")


if __name__ == "__main__":
    main()
