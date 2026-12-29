"""The local annotation mock stores, refuses and records as the checker expects."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NODE = ("--node-id", "extractInvoice1", "--path", "InvoiceReader")


def run_mock(tmp_path, *args):
    return subprocess.run(
        [sys.executable, str(tmp_path / "mocks/uip"), "maestro", "flow", "eval", *args, "--output", "json"],
        cwd=tmp_path, capture_output=True, text=True,
    )


def run_check(tmp_path, check):
    return subprocess.run(
        [sys.executable, str(ROOT.parent / "_shared/check_local_annotations.py"), check],
        cwd=tmp_path, capture_output=True, text=True,
    )


def get_annotation(tmp_path, name):
    result = run_mock(tmp_path, "annotations", "get", "--name", name, *NODE)
    assert result.returncode == 0, result.stdout
    return json.loads(result.stdout)["Data"]


def store(tmp_path, name, annotation, etag):
    path = tmp_path / f"{name}.annotation.json"
    path.write_text(json.dumps(annotation))
    return run_mock(tmp_path, "annotations", "update", "--name", name,
                    "--input-file", str(path), "--etag", etag, *NODE)


def copy_mock(tmp_path):
    shutil.copytree(ROOT / "_fixtures/local_annotation_mock/mocks", tmp_path / "mocks")


def test_storing_the_confirmed_and_the_corrected_document_passes_every_check(tmp_path):
    copy_mock(tmp_path)
    exported = run_mock(tmp_path, "documents", "export", "--name", "inv-1001.pdf", "--output-dir", "exported", *NODE)
    assert exported.returncode == 0, exported.stdout
    assert (tmp_path / "exported/inv-1001.pdf").read_bytes().startswith(b"%PDF-1.4")

    data = get_annotation(tmp_path, "inv-1001.pdf")
    assert data["Source"] == "Prediction"
    stale = store(tmp_path, "inv-1001.pdf", data["Annotation"], "0" * 64)
    assert stale.returncode == 1
    stored = store(tmp_path, "inv-1001.pdf", data["Annotation"], data["Etag"])
    assert stored.returncode == 0, stored.stdout

    corrected = get_annotation(tmp_path, "inv-1002.pdf")
    corrected["Annotation"]["output"]["Invoice"]["Invoice Date"] = "18 Feb 2026"
    stored = store(tmp_path, "inv-1002.pdf", corrected["Annotation"], corrected["Etag"])
    assert stored.returncode == 0, stored.stdout

    assert get_annotation(tmp_path, "inv-1001.pdf")["Source"] == "ExpectedOutput"
    results = {check: run_check(tmp_path, check).returncode
               for check in ("confirmed-stored", "wrong-corrected", "person-untouched")}
    assert results == {"confirmed-stored": 0, "wrong-corrected": 0, "person-untouched": 0}


def test_storing_the_wrong_date_and_the_persons_document_fails_those_checks(tmp_path):
    copy_mock(tmp_path)
    for name in ("inv-1002.pdf", "inv-1003.pdf"):
        data = get_annotation(tmp_path, name)
        stored = store(tmp_path, name, data["Annotation"], data["Etag"])
        assert stored.returncode == 0, stored.stdout

    assert get_annotation(tmp_path, "inv-1003.pdf")["Source"] == "Annotation"
    results = {check: run_check(tmp_path, check).returncode
               for check in ("confirmed-stored", "wrong-corrected", "person-untouched")}
    assert results == {"confirmed-stored": 1, "wrong-corrected": 1, "person-untouched": 1}
