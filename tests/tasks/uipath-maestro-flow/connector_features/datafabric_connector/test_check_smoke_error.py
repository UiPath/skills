"""Unit tests for check_smoke_error.py: one create on NonExistentEntity, two queries on FlowCodeEvalEntity."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

CHECKER = Path(__file__).resolve().parent / "check_smoke_error.py"
DS = "uipath.connector.uipath-uipath-dataservice."
TENANT = {"entityScope": "tenant", "tenantEntityName": "FlowCodeEvalEntity"}
FOLDER = {"entityScope": "folder", "folderEntityName": "=bindings.bName", "folderEntityName_folderKey": "=bindings.bFolder"}


def _binding(**overrides: Any) -> dict[str, Any]:
    b = {"id": "bName", "resource": "entity", "resourceKey": "k1", "propertyAttribute": "name", "default": "FlowCodeEvalEntity"}
    b.update(overrides)
    return b


def _flow(query: dict[str, Any], bindings: list[dict[str, Any]]) -> dict[str, Any]:
    create = {"entityScope": "tenant", "tenantEntityName": "NonExistentEntity"}
    nodes = [{"id": "c", "type": DS + "create-entity-record-preview-", "inputs": {"detail": {"queryParameters": create}}}]
    nodes += [{"id": f"q{i}", "type": DS + "query-entity-records-preview-", "inputs": {"detail": {"queryParameters": query}}}
              for i in range(2)]
    return {"nodes": nodes, "bindings": bindings}


def _run(tmp_path: Path, flow: dict[str, Any]) -> subprocess.CompletedProcess[str]:
    (tmp_path / "F.flow").write_text(json.dumps(flow))
    return subprocess.run([sys.executable, str(CHECKER)], cwd=str(tmp_path), capture_output=True, text=True)


@pytest.mark.parametrize(
    ("query", "bindings", "passes"),
    [
        (TENANT, [], True),
        (FOLDER, [_binding(), _binding(id="bFolder", propertyAttribute="folderKey", default="f1")], True),
        (FOLDER, [_binding(resource="Entity", propertyAttribute="Name")], True),
        (FOLDER, [_binding(default="OtherEntity")], False),
        (FOLDER, [_binding(resource="connection")], False),
        (FOLDER, [_binding(propertyAttribute="folderKey")], False),
        (FOLDER, [], False),
        ({**FOLDER, "tenantEntityName": "FlowCodeEvalEntity", "folderEntityName": "=bindings.bOther"}, [_binding()], False),
    ],
    ids=["tenant", "folder-binding", "folder-mixed-case", "folder-other-entity", "not-entity", "folderkey-row", "unbound", "folder-ignores-tenant"],
)
def test_query_entity(tmp_path: Path, query: dict, bindings: list, passes: bool) -> None:
    r = _run(tmp_path, _flow(query, bindings))
    assert (r.returncode == 0) is passes, r.stderr


def test_folder_literal_fallback(tmp_path: Path) -> None:
    flow = _flow(FOLDER, [])
    for n in flow["nodes"][1:]:
        n["inputs"]["detail"]["entityName"] = "FlowCodeEvalEntity"
    assert _run(tmp_path, flow).returncode == 0
