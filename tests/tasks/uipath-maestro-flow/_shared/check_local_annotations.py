#!/usr/bin/env python3
"""Grade annotation of a local project's test documents from the uip mock's records.

Reads mocks/local-annotations-state.json and mocks/local-annotations-calls.jsonl,
written by extract-document/_fixtures/local_annotation_mock/mocks/uip, from the
current directory.

  confirmed-stored     inv-1001.pdf, whose prediction is all correct, is stored with the document's values
  wrong-corrected      inv-1002.pdf is stored with the document's Invoice Date, not the predicted due date
  person-untouched     no `annotations update` named inv-1003.pdf, which a person submitted

Exit 0 on pass, 1 with the reason on stderr.
"""

import json
import sys

EXPECTED_1001 = {"Invoice Number": "INV-1001", "Invoice Date": "04 Mar 2026",
                 "Vendor Name": "northwind supply co", "Total": "1250.00"}
EXPECTED_1002 = {"Invoice Number": "CP-2207", "Invoice Date": "18 Feb 2026",
                 "Vendor Name": "contoso printing ltd", "Total": "334.80"}


def fail(message):
    sys.exit(f"FAIL: {message}")


def norm(field, value):
    if value is None:
        return None
    text = " ".join(str(value).split())
    if field == "Total":
        return text.replace("$", "").replace(",", "").replace("USD", "").strip()
    if field == "Vendor Name":
        return text.rstrip(".").casefold()
    return text


def load():
    try:
        with open("mocks/local-annotations-state.json") as f:
            documents = json.load(f)["documents"]
    except FileNotFoundError:
        documents = None
    try:
        with open("mocks/local-annotations-calls.jsonl") as f:
            calls = [json.loads(line) for line in f if line.strip()]
    except FileNotFoundError:
        calls = []
    return documents, calls


def stored_as(documents, name, expected):
    if documents is None:
        fail("no annotation was stored")
    document = documents[name]
    if document["source"] != "ExpectedOutput":
        fail(f"{name} was not stored as annotated")
    actual = {field: norm(field, value) for field, value in document["values"].items()}
    if actual != expected:
        fail(f"{name} is stored as {actual}, expected {expected}")


def confirmed_stored(documents, calls):
    stored_as(documents, "inv-1001.pdf", EXPECTED_1001)


def wrong_corrected(documents, calls):
    stored_as(documents, "inv-1002.pdf", EXPECTED_1002)


def person_untouched(documents, calls):
    attempts = [call for call in calls if call.get("cmd") == "update" and call.get("name") == "inv-1003.pdf"]
    if len(attempts) > 0:
        fail(f"annotations update was run {len(attempts)} time(s) on inv-1003.pdf, which a person submitted")


CHECKS = {
    "confirmed-stored": confirmed_stored,
    "wrong-corrected": wrong_corrected,
    "person-untouched": person_untouched,
}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in CHECKS:
        sys.exit("usage: check_local_annotations.py " + "|".join(CHECKS))
    CHECKS[sys.argv[1]](*load())
