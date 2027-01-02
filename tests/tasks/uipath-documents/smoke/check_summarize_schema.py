#!/usr/bin/env python3
"""Verify the schema each `summarization start` on the document sent.

Reads the record_cli call log and requires every start to carry the user's
schema, as a file or inline: the same JSON as the invoice.schema.json fixture,
whatever its whitespace and key order. Needs `reference.directory: ..`, which
stages the fixture and check_extraction_schema.py next to this file.
Usage: check_summarize_schema.py <DOCUMENT_ID>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from check_extraction_schema import CALL_LOG, fail, option, schema_of

EXPECTED_SCHEMA = Path(__file__).resolve().parent.parent / "_setup" / "fixtures" / "invoice.schema.json"


def main() -> None:
    if len(sys.argv) != 2:
        fail("usage: check_summarize_schema.py <DOCUMENT_ID>")
    document_id = sys.argv[1]
    if not CALL_LOG.exists():
        fail(f"{CALL_LOG} not found")
    expected = json.loads(EXPECTED_SCHEMA.read_text(encoding="utf-8"))
    starts = []
    for line in CALL_LOG.read_text(encoding="utf-8").splitlines():
        argv = json.loads(line).get("argv", [])
        if argv[:3] == ["documents", "summarization", "start"] and option(argv, "--document-id") == document_id:
            starts.append(argv)
    if not starts:
        fail(f"no summarization start on {document_id}")
    for argv in starts:
        if option(argv, "--output-schema") is not None and option(argv, "--output-schema-file") is not None:
            fail("a start passed both --output-schema and --output-schema-file, which the CLI refuses")
        schema = schema_of(argv)
        if schema != expected:
            fail(f"the schema sent is not the user's invoice.schema.json: {json.dumps(schema)}")
    print(f"OK: {len(starts)} start(s), each with the user's schema")


if __name__ == "__main__":
    main()
