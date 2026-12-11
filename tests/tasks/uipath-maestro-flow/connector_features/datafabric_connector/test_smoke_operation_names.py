"""GA and preview operation keys must enforce the same smoke contracts."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ENTITY = "FlowCodeEvalEntity"
PREFIX = "uipath.connector.uipath-uipath-dataservice."


def node(op, suffix, entity=ENTITY, body=None):
    return {"type": PREFIX + op + suffix, "inputs": {"detail": {
        "queryParameters": {"entityScope": "tenant", "tenantEntityName": entity},
        "bodyParameters": body or {},
    }}}


def run(tmp_path, script, nodes, *args):
    (tmp_path / "smoke.flow").write_text(json.dumps({"nodes": nodes}))
    return subprocess.run([sys.executable, str(HERE / script), *args],
                          cwd=tmp_path, capture_output=True, text=True)


@pytest.mark.parametrize("suffix", ["", "-preview-"])
@pytest.mark.parametrize("defect", [None, "wrong-entity", "wrong-type", "missing-field", "wrong-operation"])
def test_create_all_types(tmp_path, suffix, defect):
    body = {"title": "Title", "description": "Description", "score": 7.25,
            "viewCount": 3, "active": True, "releaseDate": "2026-01-01",
            "lastUpdated": "2026-01-01T12:00:00Z",
            "externalId": "ffffffff-aaaa-bbbb-cccc-dddddddddddd"}
    if defect == "wrong-type":
        body["score"] = True
    if defect == "missing-field":
        del body["active"]
    n = node("update-entity-record" if defect == "wrong-operation" else "create-entity-record",
             suffix, "Other" if defect == "wrong-entity" else ENTITY, body)
    result = run(tmp_path, "check_smoke_create_all_types.py", [n])
    assert (result.returncode == 0) == (defect is None), result.stdout + result.stderr


@pytest.mark.parametrize("suffix", ["", "-preview-"])
@pytest.mark.parametrize("defect", [None, "wrong-entity", "missing-query", "wrong-operation"])
def test_error_path(tmp_path, suffix, defect):
    nodes = [node("create-entity-record", suffix,
                  ENTITY if defect == "wrong-entity" else "NonExistentEntity"),
             node("query-multiple-entity-records" if defect == "wrong-operation"
                  else "query-entity-records", suffix),
             node("query-entity-records", suffix)]
    if defect == "missing-query":
        nodes.pop()
    result = run(tmp_path, "check_smoke_error.py", nodes)
    assert (result.returncode == 0) == (defect is None), result.stdout + result.stderr


@pytest.mark.parametrize("suffix", ["", "-preview-"])
@pytest.mark.parametrize("defect", [None, "wrong-score", "extra-field"])
def test_partial_update(tmp_path, suffix, defect):
    body = {"score": 8 if defect == "wrong-score" else 9}
    if defect == "extra-field":
        body["title"] = "Unrequested change"
    result = run(tmp_path, "check_smoke_update_partial.py",
                 [node("update-entity-record", suffix, body=body)])
    assert (result.returncode == 0) == (defect is None), result.stdout + result.stderr


@pytest.mark.parametrize("suffix", ["", "-preview-"])
@pytest.mark.parametrize("defect", [None, "wrong-entity", "missing-operation", "unknown-suffix"])
def test_all_crud_operations(tmp_path, suffix, defect):
    ops = ["create-entity-record", "update-entity-record",
           "get-entity-record-by-id", "delete-entity-record"]
    nodes = [node(op, suffix) for op in ops]
    if defect == "wrong-entity":
        nodes[-1]["inputs"]["detail"]["queryParameters"]["tenantEntityName"] = "Other"
    if defect == "missing-operation":
        nodes.pop()
    if defect == "unknown-suffix":
        nodes[-1]["type"] += "-unknown"
    result = run(tmp_path, "check_ops_present.py", nodes, ENTITY, *ops)
    assert (result.returncode == 0) == (defect is None), result.stdout + result.stderr
