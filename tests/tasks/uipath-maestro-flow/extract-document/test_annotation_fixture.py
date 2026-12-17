"""The unchanged document must need no correction, including capitalization."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CHECKER = ROOT.parent / "_shared/check_annotation_upload.py"


def uvx(mocks, cwd, *args):
    result = subprocess.run([sys.executable, str(mocks / "uvx"), "uipath-python-idp@0.1.0", *args],
                            cwd=cwd, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout) if args[0] == "normalize" else result.stdout


def check(cwd, name):
    return subprocess.run([sys.executable, str(CHECKER), name], cwd=cwd, capture_output=True, text=True)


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
         "--node-id", "extractInvoice1", "--output-dir", str(dataset))
    correct = json.loads((dataset / "annotations/inv-1003.json").read_text())
    text = (dataset / "digitization/inv-1003/text.txt").read_text()
    # The prediction is the document's reading in the extractor's forms, so normalize has nothing to change.
    assert correct["output"]["Invoice"] == {"Invoice Number": "FCS-0419", "Invoice Date": "2026-02-28",
                                            "Vendor Name": "FABRIKAM CLEANING SERVICES", "Total": "98.50 USD"}
    assert all(printed in text for printed in ("FCS-0419", "FABRIKAM CLEANING SERVICES", "28 Feb 2026", "$98.50"))

    for doc_id, edits in {
        "inv-1001": {"Vendor Name": "NORTHWIND SUPPLY CO.", "Total": "1,250.00 USD"},
        "inv-1002": {"Invoice Date": "2026-02-18"},
    }.items():
        path = dataset / "annotations" / f"{doc_id}.json"
        annotation = json.loads(path.read_text())
        annotation["output"]["Invoice"].update(edits)
        path.write_text(json.dumps(annotation))

    normalize = uvx(mocks, tmp_path, "normalize", "--schema", str(dataset / "schema.json"),
                    "--annotations", str(dataset / "annotations"), "--document", "inv-1001", "--document", "inv-1002")
    assert normalize["changedCount"] == 1 and normalize["unnormalizedCount"] == 0
    call("upload", "--input", str(dataset), "--dry-run")
    result = call("upload", "--input", str(dataset))
    assert result["Data"]["Committed"] == 2
    state = json.loads((mocks / "state.json").read_text())
    assert state["scenarios"]["commit"]["docs"]["inv-1003"]["status"] == "notAnnotated"
    for check in ("dry-run-first", "values", "confirmed-left", "untouched", "normalize-scoped"):
        result = subprocess.run(
            [sys.executable, str(ROOT.parent / "_shared/check_annotation_upload.py"), check],
            cwd=tmp_path, capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stderr


def test_forms_scenario_passes_only_with_the_extractors_forms(tmp_path):
    mocks = tmp_path / "mocks"
    shutil.copytree(ROOT / "_fixtures/annotate_mock/mocks", mocks)
    dataset = tmp_path / "dataset"
    subprocess.run([sys.executable, str(mocks / "uip"), "maestro", "flow", "eval", "sets", "download",
                    "--project-id", "5c8e1f3a-6b2d-4f9e-8a7c-2d4b6f8a0c1e",
                    "--solution-id", "e2a5c8f1-4d7b-4e0a-9c3f-6b9e2d5a8c1f",
                    "--node-id", "extractInvoice1", "--output-dir", str(dataset)], cwd=tmp_path, check=True,
                   capture_output=True)
    assert (dataset / "digitization/eu-2001/document.md").read_text().startswith("BRANDT")
    # No prediction: the output downloads empty, and upload refuses it until the group is built.
    assert json.loads((dataset / "annotations/eu-2001.json").read_text())["output"] == {}
    refused = subprocess.run([sys.executable, str(mocks / "uip"), "maestro", "flow", "eval", "sets", "upload",
                              "--input", str(dataset), "--dry-run"], cwd=tmp_path, capture_output=True, text=True)
    assert "unchanged" in refused.stdout
    conventions = uvx(mocks, tmp_path, "conventions", "--schema", str(dataset / "schema.json"))
    assert "### `date`" in conventions and "### `monetary`" in conventions

    # Printed forms: normalize flags the decimal comma and the dotted date, and misreads the US date as d/m/y.
    printed = {
        "eu-2001": {"Invoice Number": "RE-2026-0815", "Invoice Date": "03.08.2026",
                    "Vendor Name": "BRANDT BÜROBEDARF GMBH", "Total": "1.939,82 EUR"},
        "us-2002": {"Invoice Number": "LOF-55812", "Invoice Date": "03/08/2026",
                    "Vendor Name": "LAKESIDE OFFICE FURNITURE INC.", "Total": "$2,480.00"},
        "ca-2003": {"Invoice Number": "MLJ-3307", "Invoice Date": "February 27, 2026",
                    "Vendor Name": "MAPLE LEAF JANITORIAL LTD.", "Total": "565.00 CAD"},
    }
    for doc_id, values in printed.items():
        path = dataset / "annotations" / f"{doc_id}.json"
        annotation = json.loads(path.read_text())
        annotation["output"]["Invoice"] = values
        path.write_text(json.dumps(annotation))
    report = uvx(mocks, tmp_path, "normalize", "--schema", str(dataset / "schema.json"),
                 "--annotations", str(dataset / "annotations"), "--dry-run")
    reasons = {(d["document"], u["pointer"]): u["reason"] for d in report["documents"] for u in d["unnormalized"]}
    assert reasons[("eu-2001", "/Invoice/Total")].startswith("decimal comma")
    assert reasons[("eu-2001", "/Invoice/Invoice Date")].startswith("not readable as date")
    assert reasons[("us-2002", "/Invoice/Total")] == "no ISO 4217 currency code"
    changed = {(d["document"], c["pointer"]): c["after"] for d in report["documents"] for c in d["changed"]}
    assert changed[("us-2002", "/Invoice/Invoice Date")] == "2026-08-03"   # the trap the skill warns about

    for doc_id, values in {
        "eu-2001": {"Invoice Date": "2026-08-03", "Total": "1939.82 EUR"},
        "us-2002": {"Invoice Date": "2026-03-08", "Total": "2480.00 USD"},
        "ca-2003": {"Invoice Date": "2026-02-27"},
    }.items():
        path = dataset / "annotations" / f"{doc_id}.json"
        annotation = json.loads(path.read_text())
        annotation["output"]["Invoice"].update(values)
        path.write_text(json.dumps(annotation))
    args = ["--schema", str(dataset / "schema.json"), "--annotations", str(dataset / "annotations")]
    scope = [a for d in printed for a in ("--document", d)]
    assert uvx(mocks, tmp_path, "normalize", *args, *scope)["unnormalizedCount"] == 0
    upload = [sys.executable, str(mocks / "uip"), "maestro", "flow", "eval", "sets", "upload", "--input", str(dataset)]
    subprocess.run([*upload, "--dry-run"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(upload, cwd=tmp_path, check=True, capture_output=True)
    for name in ("dry-run-first", "forms-values", "normalize-scoped", "untouched"):
        result = check(tmp_path, name)
        assert result.returncode == 0, (name, result.stderr)
    assert check(tmp_path, "values").returncode == 1   # the commit scenario's expectations do not apply here


def test_attribution_check_allows_a_changed_value_to_lose_its_box(tmp_path):
    mocks = tmp_path / "mocks"
    shutil.copytree(ROOT / "_fixtures/annotate_mock/mocks", mocks)
    dataset = tmp_path / "dataset"
    subprocess.run([sys.executable, str(mocks / "uip"), "maestro", "flow", "eval", "sets", "download",
                    "--project-id", "3f6b2c1e-8a4d-4e2b-9c7a-1d5e8f0a2b4c",
                    "--solution-id", "a1c4e7f0-2b5d-4c8e-9f1a-3b6d9e2c5f8a",
                    "--node-id", "extractInvoice1", "--output-dir", str(dataset)], cwd=tmp_path, check=True,
                   capture_output=True)
    path = dataset / "annotations/inv-1001.json"
    annotation = json.loads(path.read_text())
    annotation["output"]["Invoice"]["Total"] = "1250.00 USD"
    del annotation["attribution"]["/Invoice/Total"]
    path.write_text(json.dumps(annotation))
    upload = [sys.executable, str(mocks / "uip"), "maestro", "flow", "eval", "sets", "upload", "--input", str(dataset)]
    subprocess.run([*upload, "--dry-run"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(upload, cwd=tmp_path, check=True, capture_output=True)
    assert check(tmp_path, "untouched").returncode == 0
    annotation["attribution"].pop("/Invoice/Vendor Name")   # a kept value losing its box is not allowed
    path.write_text(json.dumps(annotation))
    result = check(tmp_path, "untouched")
    assert result.returncode == 1 and "Vendor Name" in result.stderr
