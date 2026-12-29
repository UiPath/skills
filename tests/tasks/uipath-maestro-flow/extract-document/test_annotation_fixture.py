"""The unchanged document must need no correction, including capitalization."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def test_correct_prediction_stays_unannotated_after_other_corrections(tmp_path):
    mocks = tmp_path / "mocks"
    shutil.copytree(ROOT / "_fixtures/annotate_mock/mocks", mocks)

    def call(*args):
        result = subprocess.run(
            [sys.executable, str(mocks / "uip"), "maestro", "flow", "eval", "sets", *args],
            cwd=tmp_path, capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    dataset = tmp_path / "dataset"
    call("download", "--project-id", "3f6b2c1e-8a4d-4e2b-9c7a-1d5e8f0a2b4c",
         "--solution-id", "a1c4e7f0-2b5d-4c8e-9f1a-3b6d9e2c5f8a",
         "--output-dir", str(dataset))
    correct = json.loads((dataset / "annotations/inv-1003.json").read_text())
    text = (dataset / "digitization/inv-1003/text.txt").read_text()
    assert all(value in text for value in correct["output"]["Invoice"].values())

    for doc_id, edits in {
        "inv-1001": {"Vendor Name": "NORTHWIND SUPPLY CO.", "Total": "$1,250.00"},
        "inv-1002": {"Invoice Date": "18 Feb 2026"},
    }.items():
        path = dataset / "annotations" / f"{doc_id}.json"
        annotation = json.loads(path.read_text())
        annotation["output"]["Invoice"].update(edits)
        path.write_text(json.dumps(annotation))

    call("upload", "--input", str(dataset), "--dry-run")
    result = call("upload", "--input", str(dataset))
    assert result["Data"]["Committed"] == 2
    state = json.loads((mocks / "state.json").read_text())
    assert state["scenarios"]["commit"]["docs"]["inv-1003"]["status"] == "notAnnotated"
    for check in ("dry-run-first", "values", "confirmed-left", "untouched"):
        result = subprocess.run(
            [sys.executable, str(ROOT.parent / "_shared/check_annotation_upload.py"), check],
            cwd=tmp_path, capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stderr


def test_download_picks_the_only_node_and_lists_it_for_a_wrong_id(tmp_path):
    mocks = tmp_path / "mocks"
    shutil.copytree(ROOT / "_fixtures/annotate_mock/mocks", mocks)
    ids = ["--project-id", "3f6b2c1e-8a4d-4e2b-9c7a-1d5e8f0a2b4c",
           "--solution-id", "a1c4e7f0-2b5d-4c8e-9f1a-3b6d9e2c5f8a"]

    def download(*args):
        return subprocess.run(
            [sys.executable, str(mocks / "uip"), "maestro", "flow", "eval", "sets", "download", *ids, *args],
            cwd=tmp_path, capture_output=True, text=True,
        )

    wrong = download("--node-id", "extractInvoice2", "--output-dir", str(tmp_path / "a"))
    assert wrong.returncode == 3
    assert [n["NodeId"] for n in json.loads(wrong.stdout)["Data"]["Nodes"]] == ["extractInvoice1"]

    picked = download("--output-dir", str(tmp_path / "b"))
    assert picked.returncode == 0, picked.stderr
    assert json.loads(picked.stdout)["Data"]["NodeId"] == "extractInvoice1"
    assert "extractInvoice1" in picked.stderr

    given = download("--node-id", "extractInvoice1", "--output-dir", str(tmp_path / "c"))
    assert given.returncode == 0, given.stderr
