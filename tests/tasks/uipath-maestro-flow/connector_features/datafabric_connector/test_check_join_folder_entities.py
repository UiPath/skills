"""Unit tests for check_join_folder_entities.py (structural, fake uip)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import df_fake_uip  # noqa: E402

CHECKER = Path(__file__).resolve().parent / "check_join_folder_entities.py"
FOLDER = "bbbbbbbb-0000-4000-8000-000000000002"
A = {"name": "SkillPickerEvalEntity", "key": "aaaaaaaa-0000-4000-8000-000000000001", "folderKey": FOLDER}
B = {"name": "SkillPickerEvalJoinEntity", "key": "cccccccc-0000-4000-8000-000000000003", "folderKey": FOLDER}
JOIN = "uipath.connector.uipath-uipath-dataservice.query-multiple-entity-records-preview-"
TENANT_ENTITIES = [{"Name": e["name"], "Id": e["key"], "FolderId": FOLDER} for e in (A, B)]


def _bindings() -> list[dict[str, Any]]:
    out = []
    for tag, e in (("a", A), ("b", B)):
        out.append({"id": f"{tag}n", "resource": "entity", "resourceKey": e["key"], "propertyAttribute": "name",
                    "default": e["name"]})
        out.append({"id": f"{tag}f", "resource": "entity", "resourceKey": e["key"], "propertyAttribute": "folderKey",
                    "default": FOLDER})
    return out


def _flow(body: dict[str, Any] | None = None, **overrides: Any) -> dict[str, Any]:
    params: dict[str, Any] = {
        "primaryFolderEntityName": "=bindings.an", "primaryFolderEntityName_folderKey": "=bindings.af",
        "secondaryFolderEntityName": "=bindings.bn", "secondaryFolderEntityName_folderKey": "=bindings.bf",
        "queryExpression": "SkillPickerEvalEntity_title = 'Matrix'",
    }
    params.update(overrides)
    body_params = {"_joinType": "INNER JOIN", "_primaryEntityJoinField": "Id", "_secondaryEntityJoinField": "Id"}
    body_params.update(body or {})
    return {
        "nodes": [
            {"id": "start", "type": "core.trigger.manual", "inputs": {}},
            {"id": "join", "type": JOIN,
             "inputs": {"detail": {"objectName": "QueryMultipleEntityRecords_V3",
                                   "queryParameters": params, "bodyParameters": body_params}}},
        ],
        "edges": [{"id": "e0", "sourceNodeId": "start", "targetNodeId": "join"}],
        "bindings": _bindings(),
    }


def _run(tmp_path: Path, flow: dict[str, Any], validate: bool = True,
         entities: list[dict[str, str]] = TENANT_ENTITIES) -> subprocess.CompletedProcess[str]:
    env = df_fake_uip.install(tmp_path, FOLDER, entities, validate)
    (tmp_path / "_setup").mkdir()
    (tmp_path / "_setup" / "picker_entity.json").write_text(json.dumps(A))
    (tmp_path / "_setup" / "picker_entity_join.json").write_text(json.dumps(B))
    (tmp_path / "J.flow").write_text(json.dumps(flow))
    return subprocess.run([sys.executable, str(CHECKER)], cwd=str(tmp_path), capture_output=True, text=True, env=env)


def test_two_bound_pickers_pass(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow())
    assert r.returncode == 0, r.stderr


def test_ga_key_passes(tmp_path: Path) -> None:
    flow = _flow()
    flow["nodes"][1]["type"] = JOIN.replace("-preview-", "")
    r = _run(tmp_path, flow)
    assert r.returncode == 0, r.stderr


def test_alpha_v2_node_fails(tmp_path: Path) -> None:
    flow = _flow()
    flow["nodes"][1]["type"] = JOIN.replace("-preview-", "")
    flow["nodes"][1]["inputs"]["detail"]["objectName"] = "QueryMultipleEntityRecords"
    r = _run(tmp_path, flow)
    assert r.returncode == 1
    assert "QueryMultipleEntityRecords_V3" in r.stderr


def test_literal_secondary_fails(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow(secondaryFolderEntityName="SkillPickerEvalJoinEntity"))
    assert r.returncode == 1
    assert "secondaryFolderEntityName" in r.stderr


def test_swapped_pickers_fail(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow(primaryFolderEntityName="=bindings.bn", primaryFolderEntityName_folderKey="=bindings.bf"))
    assert r.returncode == 1
    assert "primaryFolderEntityName" in r.stderr


def test_wrong_folder_uuid_fails(tmp_path: Path) -> None:
    flow = _flow()
    flow["bindings"][1]["default"] = "dddddddd-0000-4000-8000-000000000004"
    r = _run(tmp_path, flow)
    assert r.returncode == 1
    assert "folderKey binding" in r.stderr


def test_wrong_resource_kind_fails(tmp_path: Path) -> None:
    flow = _flow()
    flow["bindings"][1]["resource"] = "connection"
    r = _run(tmp_path, flow)
    assert r.returncode == 1
    assert "folderKey binding" in r.stderr


def test_wrong_name_default_fails(tmp_path: Path) -> None:
    flow = _flow()
    flow["bindings"][0]["default"] = "Other"
    r = _run(tmp_path, flow)
    assert r.returncode == 1
    assert "name binding" in r.stderr


def test_missing_join_field_fails(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow(body={"_secondaryEntityJoinField": ""}))
    assert r.returncode == 1
    assert "_secondaryEntityJoinField" in r.stderr


def test_left_join_fails(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow(body={"_joinType": "LEFT JOIN"}))
    assert r.returncode == 1
    assert "INNER JOIN" in r.stderr


def test_title_join_fields_fail(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow(body={"_primaryEntityJoinField": "title", "_secondaryEntityJoinField": "title"}))
    assert r.returncode == 1
    assert "not 'Id'" in r.stderr


def test_quoted_join_values_pass(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow(body={"_joinType": "=js:`INNER JOIN`", "_primaryEntityJoinField": '"Id"'}))
    assert r.returncode == 0, r.stderr


def test_unprefixed_query_expression_fails(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow(queryExpression="title = 'Matrix'"))
    assert r.returncode == 1
    assert "SkillPickerEvalEntity_title = 'Matrix'" in r.stderr


@pytest.mark.parametrize("expression", [
    "SkillPickerEvalEntity_title='Matrix'",
    "(SkillPickerEvalEntity_title = 'Matrix')",
    "=js:(`SkillPickerEvalEntity_title = 'Matrix'`)",
])
def test_equivalent_query_expressions_pass(tmp_path: Path, expression: str) -> None:
    r = _run(tmp_path, _flow(queryExpression=expression))
    assert r.returncode == 0, r.stderr


@pytest.mark.parametrize("expression", [
    "SkillPickerEvalEntity_title IS NULL",
    "SkillPickerEvalEntity_title != 'Matrix'",
    "SkillPickerEvalEntity.title = 'Matrix'",
    "SkillPickerEvalJoinEntity_title = 'Matrix'",
    "SkillPickerEvalEntity_title = 'Matrix' OR SkillPickerEvalEntity_title = 'Alien'",
    "(SkillPickerEvalEntity_title = 'Matrix') OR (SkillPickerEvalEntity_title = 'Alien')",
])
def test_other_filters_fail(tmp_path: Path, expression: str) -> None:
    r = _run(tmp_path, _flow(queryExpression=expression))
    assert r.returncode == 1


def test_disconnected_join_fails(tmp_path: Path) -> None:
    flow = _flow()
    flow["edges"] = []
    r = _run(tmp_path, flow)
    assert r.returncode == 1
    assert "reachable" in r.stderr


def test_failed_validate_fails(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow(), validate=False)
    assert r.returncode == 1
    assert "flow validate" in r.stderr


def test_tampered_fixture_fails(tmp_path: Path) -> None:
    other = [{**TENANT_ENTITIES[0], "Id": "eeeeeeee-0000-4000-8000-000000000005"}, TENANT_ENTITIES[1]]
    r = _run(tmp_path, _flow(), entities=other)
    assert r.returncode == 1
    assert "fixture key" in r.stderr
