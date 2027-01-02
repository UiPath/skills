#!/usr/bin/env python3
"""Verify the test set the user asked for (BPMN).

The eval assets are written by the shared eval engine behind
`uip maestro bpmn eval`, so the on-disk JSON shapes match Flow's.
Pass ``--check evaluator|eval-set|data-point`` for one outcome.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _load_jsons() -> list[tuple[Path, dict]]:
    docs = []
    for path in Path(".").rglob("*.json"):
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(value, dict):
            docs.append((path, value))
    return docs


def _evaluator_name(doc: dict) -> str | None:
    # Evaluator files key identity off top-level ``id`` and carry the display
    # name under ``evaluatorConfig.name`` — there is no top-level ``name``.
    config = doc.get("evaluatorConfig")
    if isinstance(config, dict) and config.get("name"):
        return config["name"]
    return doc.get("name") or doc.get("id")


def _find_eval_set(docs: list[tuple[Path, dict]]) -> tuple[Path, dict]:
    match = next(
        (
            (path, doc)
            for path, doc in docs
            if doc.get("name") == "Smoke" and isinstance(doc.get("evaluations"), list)
        ),
        None,
    )
    if match is None:
        sys.exit('FAIL: no eval-set JSON has name="Smoke"')
    return match


def _check_artifact(check: str) -> None:
    docs = _load_jsons()
    if check == "evaluator":
        match = next(
            (
                path
                for path, doc in docs
                if _evaluator_name(doc) == "greeting-match"
                and (
                    doc.get("evaluatorTypeId") == "uipath-exact-match"
                    or (doc.get("category"), doc.get("type")) == (0, 1)
                )
            ),
            None,
        )
        if match is None:
            sys.exit("FAIL: no greeting-match exact-match evaluator artifact")
        print(f"OK: exact-match evaluator at {match}")
        return

    set_path, eval_set = _find_eval_set(docs)
    if check == "eval-set":
        print(f"OK: Smoke eval set at {set_path}")
        return

    cases = eval_set.get("evaluations") or []
    data_point = next(
        (
            case
            for case in cases
            if isinstance(case, dict)
            and "alice" in json.dumps(case.get("inputs")).lower()
            and "Hello, Alice!" in json.dumps(case.get("expectedOutput") or case.get("expected"))
        ),
        None,
    )
    if data_point is None:
        sys.exit(f"FAIL: eval set {set_path} has no test that gives Alice and expects \"Hello, Alice!\"")
    print(f"OK: eval set {set_path} tests Alice and expects her greeting")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", choices=("evaluator", "eval-set", "data-point"), required=True)
    _check_artifact(parser.parse_args().check)


if __name__ == "__main__":
    main()
