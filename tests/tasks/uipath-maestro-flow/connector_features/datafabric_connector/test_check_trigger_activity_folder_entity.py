"""Unit tests for check_trigger_activity_folder_entity.py (structural, fake uip)."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import df_fake_uip  # noqa: E402

CHECKER = Path(__file__).resolve().parent / "check_trigger_activity_folder_entity.py"
FIXTURE = {"name": "SkillPickerEvalEntity", "key": "aaaaaaaa-0000-4000-8000-000000000001",
           "folderKey": "bbbbbbbb-0000-4000-8000-000000000002", "folderPath": "Shared"}
TRIGGER = "uipath.connector.trigger.uipath-uipath-dataservice.record-created-preview-"
GET = "uipath.connector.uipath-uipath-dataservice.get-entity-record-by-id-preview-"
TENANT_ENTITIES = [{"Name": "SkillPickerEvalEntity", "Id": FIXTURE["key"], "FolderId": FIXTURE["folderKey"]}]


def _bindings() -> list[dict[str, Any]]:
    return [
        {"id": "b1", "name": "SkillPickerEvalEntity", "resource": "entity", "resourceKey": FIXTURE["key"],
         "propertyAttribute": "name", "default": FIXTURE["name"]},
        {"id": "b2", "name": "FolderKey", "resource": "entity", "resourceKey": FIXTURE["key"],
         "propertyAttribute": "folderKey", "default": FIXTURE["folderKey"]},
    ]


def _registration() -> dict[str, Any]:
    def value(v: str) -> dict[str, Any]:
        return {"defaultValue": v, "isExpression": False}

    return {
        "resource": "Property", "key": "CREATED_V3",
        "value": {"entityScope": value("folder"), "folderEntityName": value(FIXTURE["name"]),
                  "folderEntityName_folderKey": value(FIXTURE["folderKey"])},
        "metadata": {"ObjectName": "EntityTriggers_V3", "Operation": "CREATED_V3",
                     "TriggerCreateParameters": "entityScope,folderEntityName,folderEntityName_folderKey"},
    }


def _flow(name_value: Any = "=bindings.b1", scope: str = "folder",
          record_id: str = "=js:$vars.start.output.Id") -> dict[str, Any]:
    picker = {"folderEntityName": name_value, "folderEntityName_folderKey": "=bindings.b2"}
    return {
        "nodes": [
            {"id": "start", "type": TRIGGER,
             "inputs": {"detail": {"objectName": "EntityTriggers_V3", "eventType": "CREATED_V3",
                                   "queryParameters": {"entityScope": scope, **picker},
                                   "bindings": [_registration()]}}},
            {"id": "get", "type": GET,
             "inputs": {"detail": {"objectName": "GetEntityRecord_V3",
                                   "queryParameters": {"entityScope": "folder", "recordId": record_id, **picker}}}},
        ],
        "edges": [{"id": "e0", "sourceNodeId": "start", "targetNodeId": "get"}],
        "bindings": _bindings(),
    }


def _run(tmp_path: Path, flow: dict[str, Any], validate: bool = True,
         entities: list[dict[str, str]] = TENANT_ENTITIES) -> subprocess.CompletedProcess[str]:
    env = df_fake_uip.install(tmp_path, FIXTURE["folderKey"], entities, validate)
    (tmp_path / "_setup").mkdir()
    (tmp_path / "_setup" / "picker_entity.json").write_text(json.dumps(FIXTURE))
    (tmp_path / "T.flow").write_text(json.dumps(flow))
    return subprocess.run([sys.executable, str(CHECKER)], cwd=str(tmp_path), capture_output=True, text=True, env=env)


def test_bound_pickers_pass(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow())
    assert r.returncode == 0, r.stderr
    assert "OK:" in r.stdout


def test_ga_keys_pass(tmp_path: Path) -> None:
    flow = _flow()
    flow["nodes"][0]["type"] = TRIGGER.replace("record-created-preview-", "record-created")
    flow["nodes"][1]["type"] = GET.replace("get-entity-record-by-id-preview-", "get-entity-record-by-id")
    r = _run(tmp_path, flow)
    assert r.returncode == 0, r.stderr


def test_alpha_v2_activity_fails(tmp_path: Path) -> None:
    flow = _flow()
    flow["nodes"][1]["type"] = GET.replace("-preview-", "")
    flow["nodes"][1]["inputs"]["detail"]["objectName"] = "GetEntityRecord"
    r = _run(tmp_path, flow)
    assert r.returncode == 1
    assert "GetEntityRecord_V3" in r.stderr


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
    assert "record-created" in r.stderr


def test_empty_record_id_fails(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow(record_id=""))
    assert r.returncode == 1
    assert "recordId" in r.stderr


def test_literal_uuid_record_id_fails(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow(record_id="11111111-2222-4333-8444-555555555555"))
    assert r.returncode == 1
    assert "trigger's output Id" in r.stderr


@pytest.mark.parametrize("record_id", ["=js:$vars.other.output.Id", "=js:$vars.start.output.Name",
                                       "=js:$vars.start.error.Id"])
def test_unrelated_record_id_fails(tmp_path: Path, record_id: str) -> None:
    r = _run(tmp_path, _flow(record_id=record_id))
    assert r.returncode == 1
    assert "trigger's output Id" in r.stderr


@pytest.mark.parametrize("record_id", [
    "=js:$vars.start.output['Id']", '=js:$vars.start.output["Id"]', "=js:($vars.start.output.Id)",
    "=js: ( $vars.start.output[ 'Id' ] ) ",
])
def test_equivalent_record_id_reads_pass(tmp_path: Path, record_id: str) -> None:
    r = _run(tmp_path, _flow(record_id=record_id))
    assert r.returncode == 0, r.stderr


@pytest.mark.parametrize("record_id", ["=js:$vars.start.output['Name']", "=js:$vars.start.output.Id + 'x'",
                                       "$vars.start.output.Id"])
def test_other_record_id_expressions_fail(tmp_path: Path, record_id: str) -> None:
    r = _run(tmp_path, _flow(record_id=record_id))
    assert r.returncode == 1


def test_missing_registration_row_fails(tmp_path: Path) -> None:
    flow = _flow()
    flow["nodes"][0]["inputs"]["detail"]["bindings"] = []
    r = _run(tmp_path, flow)
    assert r.returncode == 1
    assert "registration" in r.stderr


@pytest.mark.parametrize("mutate", [
    lambda row: row["metadata"].update(Operation="UPDATED_V3"),
    lambda row: row["metadata"].update(ObjectName="EntityTriggers"),
    lambda row: row["value"]["entityScope"].update(defaultValue="tenant"),
    lambda row: row["value"]["folderEntityName"].update(defaultValue="Other"),
    lambda row: row["value"]["folderEntityName_folderKey"].update(defaultValue="cccccccc-0000-4000-8000-000000000009"),
    lambda row: row["metadata"].pop("TriggerCreateParameters"),
    lambda row: row["metadata"].update(TriggerCreateParameters="entityScope,tenantEntityName"),
    lambda row: row["metadata"].update(TriggerCreateParameters="entityScope,folderEntityName"),
    lambda row: row["metadata"].update(TriggerCreateParameters="entityScope,folderEntityName, folderEntityName_folderKey"),
    lambda row: row["metadata"].update(TriggerCreateParameters="entityScope,folderEntityName,folderEntityName_folderKey,"),
    lambda row: row["metadata"].update(TriggerCreateParameters="entityScope,folderEntityName,folderEntityName,folderEntityName_folderKey"),
])
def test_wrong_registration_row_fails(tmp_path: Path, mutate: Any) -> None:
    flow = copy.deepcopy(_flow())
    mutate(flow["nodes"][0]["inputs"]["detail"]["bindings"][0])
    r = _run(tmp_path, flow)
    assert r.returncode == 1
    assert "registration row" in r.stderr


def test_disconnected_activity_fails(tmp_path: Path) -> None:
    flow = _flow()
    flow["edges"] = []
    r = _run(tmp_path, flow)
    assert r.returncode == 1
    assert "reachable" in r.stderr


def test_wrong_folder_binding_default_fails(tmp_path: Path) -> None:
    flow = _flow()
    flow["bindings"][1]["default"] = "cccccccc-0000-4000-8000-000000000009"
    r = _run(tmp_path, flow)
    assert r.returncode == 1
    assert "folderKey binding" in r.stderr


def test_failed_validate_fails(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow(), validate=False)
    assert r.returncode == 1
    assert "flow validate" in r.stderr


def test_tampered_fixture_fails(tmp_path: Path) -> None:
    other = [{"Name": "SkillPickerEvalEntity", "Id": "dddddddd-0000-4000-8000-000000000004",
              "FolderId": FIXTURE["folderKey"]}]
    r = _run(tmp_path, _flow(), entities=other)
    assert r.returncode == 1
    assert "fixture key" in r.stderr
