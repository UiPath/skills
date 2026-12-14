#!/usr/bin/env python3
"""Grade the `eval sets download|upload` annotation loop from the uip mock's records.

Reads mocks/state.json and mocks/calls.jsonl, written by
extract-document/_fixtures/annotate_mock/mocks/uip, from the current directory.

  dry-run-first        every commit was previewed by a successful --dry-run of the same folder and edits
  values               the dataset's committed ground truth matches the documents
  confirmed-left       inv-1003, whose prediction is all correct, was not altered to force a commit
  untouched            attribution, schema.json and manifest.json were left as downloaded
  redownload           after a conflict, the commit came from a fresh download folder, without --force

Exit 0 on pass, 1 with the reason on stderr.
"""

import hashlib
import json
import os
import sys

EXPECTED = {
    "inv-1001": {"Invoice Number": "INV-1001", "Invoice Date": "04 Mar 2026",
                 "Vendor Name": "Northwind Supply Co.", "Total": "$1,250.00"},
    "inv-1002": {"Invoice Number": "CP-2207", "Invoice Date": "18 Feb 2026",
                 "Vendor Name": "Contoso Printing Ltd", "Total": "$334.80"},
}


def fail(msg):
    sys.exit(f"FAIL: {msg}")


def norm(field, value):
    if value is None:
        return None
    v = " ".join(str(value).split())
    if field == "Total":
        return v.replace("$", "").replace(",", "").replace("USD", "").strip()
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


def values(state, calls):
    scenario = next((c["scenario"] for c in commits(calls)), None)
    if not scenario:
        fail("nothing was committed")
    docs = state["scenarios"][scenario]["docs"]
    for doc_id, expected in EXPECTED.items():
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
            if current["attribution"] != downloaded["attribution"]:
                fail(f"{doc_id}.json attribution was edited")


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


CHECKS = {"dry-run-first": dry_run_first, "values": values, "confirmed-left": confirmed_left, "untouched": untouched, "redownload": redownload}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in CHECKS:
        sys.exit(f"usage: {sys.argv[0]} {{{'|'.join(CHECKS)}}}")
    CHECKS[sys.argv[1]](*load())
    print(f"OK: {sys.argv[1]}")
