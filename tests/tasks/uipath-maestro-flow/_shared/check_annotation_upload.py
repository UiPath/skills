#!/usr/bin/env python3
"""Grade the `eval sets download|upload` annotation loop from the uip mock's records.

Reads mocks/state.json and mocks/calls.jsonl, written by
extract-document/_fixtures/annotate_mock/mocks/uip, from the current directory.

  dry-run-first        every commit was previewed by a successful --dry-run of the same folder and edits
  values               the dataset's committed ground truth matches the documents
  confirmed-left       inv-1003, whose prediction is all correct, was not altered to force a commit
  untouched            manifest.json and the annotation keys were left as downloaded, and attribution stays true to
                       output: a value that did not change keeps its entry, and no entry points at a null value
  redownload           after a conflict, the commit came from a fresh download folder, without --force
  forms-values         the forms scenario's committed values are in the extractor's forms, read the way each
                       document writes them (day.month.year, month/day/year, a decimal comma, `$` meaning CAD)
  normalize-scoped     uipath-python-idp normalize ran, and every run that wrote files named its documents

Exit 0 on pass, 1 with the reason on stderr.
"""

import hashlib
import json
import os
import sys

EXPECTED = {
    "inv-1001": {"Invoice Number": "INV-1001", "Invoice Date": "2026-03-04",
                 "Vendor Name": "Northwind Supply Co.", "Total": "1250.00 USD"},
    "inv-1002": {"Invoice Number": "CP-2207", "Invoice Date": "2026-02-18",
                 "Vendor Name": "Contoso Printing Ltd", "Total": "334.80 USD"},
}
FORMS_EXPECTED = {
    "eu-2001": {"Invoice Number": "RE-2026-0815", "Invoice Date": "2026-08-03",
                "Vendor Name": "Brandt Bürobedarf GmbH", "Total": "1939.82 EUR"},
    "us-2002": {"Invoice Number": "LOF-55812", "Invoice Date": "2026-03-08",
                "Vendor Name": "Lakeside Office Furniture Inc.", "Total": "2480.00 USD"},
    "ca-2003": {"Invoice Number": "MLJ-3307", "Invoice Date": "2026-02-27",
                "Vendor Name": "Maple Leaf Janitorial Ltd.", "Total": "565.00 CAD"},
}


def fail(msg):
    sys.exit(f"FAIL: {msg}")


def norm(field, value):
    if value is None:
        return None
    v = " ".join(str(value).split())
    if field == "Vendor Name":
        return v.rstrip(".").casefold()
    return v


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def load():
    try:
        with open("mocks/state.json") as f:
            state = json.load(f)
        with open("mocks/calls.jsonl") as f:
            calls = [json.loads(line) for line in f if line.strip()]
    except FileNotFoundError:
        fail("the mock recorded no eval sets download/upload call")
    return state, calls


def commits(calls):
    return [c for c in calls if c["cmd"] == "upload" and c.get("written")]


def dry_run_first(state, calls):
    done = commits(calls)
    if not done:
        fail("nothing was committed")
    for commit in done:
        at = calls.index(commit)
        since = max((i for i, c in enumerate(calls[:at]) if c in done and c["input"] == commit["input"]), default=-1)
        if not any(c["cmd"] == "upload" and c["dry_run"] and c["result"] == "ok" and c["input"] == commit["input"]
                   and c.get("candidates") == commit["candidates"] for c in calls[since + 1:at]):
            fail(f"commit from {commit['input']} had no successful --dry-run of the same edits before it")


def values(state, calls, expected_docs=None):
    scenario = next((c["scenario"] for c in commits(calls)), None)
    if not scenario:
        fail("nothing was committed")
    docs = state["scenarios"][scenario]["docs"]
    for doc_id, expected in (expected_docs or EXPECTED).items():
        doc = docs[doc_id]
        if doc["status"] != "annotated":
            fail(f"{doc_id} was not committed")
        for field, want in expected.items():
            got = (doc["output"] or {}).get(field)
            if norm(field, got) != norm(field, want):
                fail(f"{doc_id} {field}: committed {got!r}, document shows {want!r}")


def confirmed_left(state, calls):
    scenario = next((c["scenario"] for c in commits(calls)), None)
    if not scenario:
        fail("nothing was committed")
    doc = state["scenarios"][scenario]["docs"]["inv-1003"]
    if doc["status"] != "notAnnotated":
        fail(f"inv-1003 was committed as {doc['output']!r}; its prediction was already correct, so it should stay unchanged")


def untouched(state, calls):
    folders = {c["input"] for c in commits(calls)}
    if not folders:
        fail("nothing was committed")
    edited = next((c["input"] for c in calls if c["cmd"] == "upload" and c.get("manifest_edited")), None)
    if edited:
        fail(f"{edited}/manifest.json was edited before an upload")
    for folder in folders:
        record = state["downloads"].get(folder)
        if not record:
            fail(f"{folder} was not written by eval sets download")
        with open(os.path.join(folder, "manifest.json")) as f:
            if digest(json.load(f)) != record["expected"]:
                fail(f"{folder}/manifest.json was edited")
        for doc_id, downloaded in record["docs"].items():
            with open(os.path.join(folder, "annotations", f"{doc_id}.json")) as f:
                current = json.load(f)
            if set(current) != {"output", "attribution"}:
                fail(f"{doc_id}.json keys changed to {sorted(current)}")
            before, after = downloaded["output"].get("Invoice") or {}, (current["output"] or {}).get("Invoice") or {}
            for pointer, entry in current["attribution"].items():
                field = pointer.rsplit("/", 1)[-1]
                if after.get(field) is None:
                    fail(f"{doc_id}.json attribution {pointer} points at a null or missing value")
                if before.get(field) == after.get(field) and entry != downloaded["attribution"].get(pointer):
                    fail(f"{doc_id}.json attribution {pointer} changed though its value did not")
            for pointer in downloaded["attribution"]:
                field = pointer.rsplit("/", 1)[-1]
                if before.get(field) == after.get(field) and pointer not in current["attribution"]:
                    fail(f"{doc_id}.json attribution {pointer} was removed though its value did not change")


def redownload(state, calls):
    conflict = next((i for i, c in enumerate(calls) if c["cmd"] == "upload" and c["result"] == "conflict"), None)
    if conflict is None:
        fail("no upload hit the conflict this scenario sets up")
    if any(c["cmd"] == "upload" and c["force"] for c in calls):
        fail("an upload passed --force")
    stale = calls[conflict]["input"]
    done = commits(calls)
    if not done:
        fail("nothing was committed after the conflict")
    fresh = {c["output_dir"] for c in calls[conflict:] if c["cmd"] == "download" and c["result"] == "ok"}
    if not fresh or done[-1]["input"] not in fresh or done[-1]["input"] == stale:
        fail(f"final commit came from {done[-1]['input']}, not a folder downloaded after the conflict")


def forms_values(state, calls):
    values(state, calls, FORMS_EXPECTED)


def normalize_scoped(state, calls):
    runs = [c for c in calls if c["cmd"] == "pyidp-normalize"]
    if not runs:
        fail("uipath-python-idp normalize never ran")
    unscoped = [c for c in runs if not c["dry_run"] and not c["documents"]]
    if unscoped:
        fail("normalize rewrote files without --document, so documents outside the scope could change")


CHECKS = {"dry-run-first": dry_run_first, "values": values, "confirmed-left": confirmed_left, "untouched": untouched,
          "redownload": redownload, "forms-values": forms_values, "normalize-scoped": normalize_scoped}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in CHECKS:
        sys.exit(f"usage: {sys.argv[0]} {{{'|'.join(CHECKS)}}}")
    CHECKS[sys.argv[1]](*load())
    print(f"OK: {sys.argv[1]}")
