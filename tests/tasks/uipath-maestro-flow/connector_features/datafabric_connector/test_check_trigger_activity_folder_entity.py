"""Unit tests for check_trigger_activity_folder_entity.py (structural, no CLI)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

CHECKER = Path(__file__).resolve().parent / "check_trigger_activity_folder_entity.py"
FIXTURE = {"name": "SkillPickerEvalEntity", "key": "aaaaaaaa-0000-4000-8000-000000000001",
           "folderKey": "bbbbbbbb-0000-4000-8000-000000000002", "folderPath": "Shared"}
TRIGGER = "uipath.connector.trigger.uipath-uipath-dataservice.record-created-preview-"
GET = "uipath.connector.uipath-uipath-dataservice.get-entity-record-by-id-preview-"


def _bindings() -> list[dict[str, Any]]:
    return [
        {"id": "b1", "name": "SkillPickerEvalEntity", "resource": "entity", "resourceKey": FIXTURE["key"],
         "propertyAttribute": "name"},
        {"id": "b2", "name": "FolderKey", "resource": "entity", "resourceKey": FIXTURE["key"],
         "propertyAttribute": "folderKey"},
    ]


def _flow(name_value: Any = "=bindings.b1", scope: str = "folder", record_id: str = "=js:$vars.trigger.output.Id") -> dict[str, Any]:
    picker = {"folderEntityName": name_value, "folderEntityName_folderKey": "=bindings.b2"}
    return {
        "nodes": [
            {"id": "trigger", "type": TRIGGER,
             "inputs": {"detail": {"bodyParameters": {"entityScope": scope, **picker}}}},
            {"id": "get", "type": GET,
             "inputs": {"detail": {"queryParameters": {"recordId": record_id, **picker}}}},
        ],
        "bindings": _bindings(),
    }


def _run(tmp_path: Path, flow: dict[str, Any]) -> subprocess.CompletedProcess[str]:
    (tmp_path / "_setup").mkdir()
    (tmp_path / "_setup" / "picker_entity.json").write_text(json.dumps(FIXTURE))
    (tmp_path / "T.flow").write_text(json.dumps(flow))
    return subprocess.run([sys.executable, str(CHECKER)], cwd=str(tmp_path), capture_output=True, text=True)


def test_bound_pickers_pass(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow())
    assert r.returncode == 0, r.stderr
    assert "OK:" in r.stdout


def test_literal_entity_name_fails(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow(name_value={"name": "SkillPickerEvalEntity", "folder": "Shared"}))
    assert r.returncode == 1
    assert "not a `=bindings.<id>` read" in r.stderr


def test_tenant_scope_fails(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow(scope="tenant"))
    assert r.returncode == 1
    assert "entityScope is 'tenant'" in r.stderr


def test_missing_trigger_fails(tmp_path: Path) -> None:
    flow = _flow()
    flow["nodes"] = flow["nodes"][1:]
    r = _run(tmp_path, flow)
    assert r.returncode == 1
    assert "record-created-preview-" in r.stderr


def test_empty_record_id_fails(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow(record_id=""))
    assert r.returncode == 1
    assert "non-empty recordId" in r.stderr
