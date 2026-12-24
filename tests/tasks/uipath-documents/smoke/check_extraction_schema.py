#!/usr/bin/env python3
"""Verify the schema each `extraction start` on the document sent.

Reads the record_cli call log and requires every start's schema to hold
exactly an invoice-number field and a total field, with no key the service
refuses. Usage: check_extraction_schema.py <DOCUMENT_ID>
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import NoReturn

CALL_LOG = Path("cli_mocks/calls.jsonl")
REFUSED_KEYS = {"required", "title", "$schema", "enum", "additionalProperties"}
INVOICE_NUMBER = re.compile(r"invoice.?(number|no|num|id)|^number$", re.IGNORECASE)
TOTAL = re.compile(r"total|amount", re.IGNORECASE)


def fail(msg: str) -> NoReturn:
    print(f"FAIL: {msg}", file=sys.stderr)
    sys.exit(1)


def option(argv: list[str], name: str) -> str | None:
    for i, arg in enumerate(argv):
        if arg == name and i + 1 < len(argv):
            return argv[i + 1]
        if arg.startswith(name + "="):
            return arg[len(name) + 1:]
    return None


def schema_of(argv: list[str]) -> object:
    inline = option(argv, "--output-schema")
    text = inline
    if text is None:
        path = option(argv, "--output-schema-file")
        if path is None:
            fail(f"a start passed no schema: {argv}")
        file = Path(path)
        if not file.exists():
            fail(f"the schema file {path} is gone")
        text = file.read_text(encoding="utf-8-sig")
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        fail(f"the schema is not valid JSON: {exc}")


def refused_keys(node: object) -> set[str]:
    found: set[str] = set()
    if isinstance(node, dict):
        found |= REFUSED_KEYS & node.keys()
        for key, value in node.items():
            if key != "properties":
                found |= refused_keys(value)
        for value in (node.get("properties") or {}).values():
            found |= refused_keys(value)
    elif isinstance(node, list):
        for value in node:
            found |= refused_keys(value)
    return found


def check(schema: object) -> None:
    if not isinstance(schema, dict) or not isinstance(schema.get("properties"), dict):
        fail(f"the schema has no properties object: {schema}")
    names = list(schema["properties"])
    if len(names) != 2:
        fail(f"the schema should hold the two fields asked for, not {names}")
    if not any(INVOICE_NUMBER.search(n) for n in names):
        fail(f"no invoice-number field in {names}")
    if not any(TOTAL.search(n) for n in names):
        fail(f"no total field in {names}")
    refused = refused_keys(schema)
    if refused:
        fail(f"the schema carries keys the service refuses: {sorted(refused)}")


def main() -> None:
    if len(sys.argv) != 2:
        fail("usage: check_extraction_schema.py <DOCUMENT_ID>")
    document_id = sys.argv[1]
    if not CALL_LOG.exists():
        fail(f"{CALL_LOG} not found")
    starts = []
    for line in CALL_LOG.read_text(encoding="utf-8").splitlines():
        argv = json.loads(line).get("argv", [])
        if argv[:3] == ["documents", "extraction", "start"] and option(argv, "--document-id") == document_id:
            starts.append(argv)
    if not starts:
        fail(f"no extraction start on {document_id}")
    for argv in starts:
        check(schema_of(argv))
    print(f"OK: {len(starts)} start(s), each with an invoice-number and a total field")


if __name__ == "__main__":
    main()
