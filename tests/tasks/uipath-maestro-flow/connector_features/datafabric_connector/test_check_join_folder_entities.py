"""Unit tests for check_join_folder_entities.py (structural, no CLI)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

CHECKER = Path(__file__).resolve().parent / "check_join_folder_entities.py"
A = {"name": "SkillPickerEvalEntity", "key": "aaaaaaaa-0000-4000-8000-000000000001"}
B = {"name": "SkillPickerEvalJoinEntity", "key": "cccccccc-0000-4000-8000-000000000003"}
JOIN = "uipath.connector.uipath-uipath-dataservice.query-multiple-entity-records-preview-"


def _bindings() -> list[dict[str, Any]]:
    out = []
    for tag, e in (("a", A), ("b", B)):
        out.append({"id": f"{tag}n", "resource": "entity", "resourceKey": e["key"], "propertyAttribute": "name"})
        out.append({"id": f"{tag}f", "resource": "entity", "resourceKey": e["key"], "propertyAttribute": "folderKey"})
    return out


def _flow(**overrides: Any) -> dict[str, Any]:
    params: dict[str, Any] = {
        "primaryFolderEntityName": "=bindings.an", "primaryFolderEntityName_folderKey": "=bindings.af",
        "secondaryFolderEntityName": "=bindings.bn", "secondaryFolderEntityName_folderKey": "=bindings.bf",
        "queryExpression": "SkillPickerEvalEntity_title = 'Matrix'",
        "_joinType": "INNER JOIN", "_primaryEntityJoinField": "Id", "_secondaryEntityJoinField": "Id",
    }
    params.update(overrides)
    return {"nodes": [{"id": "join", "type": JOIN, "inputs": {"detail": {"queryParameters": params}}}],
            "bindings": _bindings()}


def _run(tmp_path: Path, flow: dict[str, Any]) -> subprocess.CompletedProcess[str]:
    (tmp_path / "_setup").mkdir()
    (tmp_path / "_setup" / "picker_entity.json").write_text(json.dumps(A))
    (tmp_path / "_setup" / "picker_entity_join.json").write_text(json.dumps(B))
    (tmp_path / "J.flow").write_text(json.dumps(flow))
    return subprocess.run([sys.executable, str(CHECKER)], cwd=str(tmp_path), capture_output=True, text=True)


def test_two_bound_pickers_pass(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow())
    assert r.returncode == 0, r.stderr


def test_literal_secondary_fails(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow(secondaryFolderEntityName="SkillPickerEvalJoinEntity"))
    assert r.returncode == 1
    assert "secondaryFolderEntityName" in r.stderr


def test_swapped_pickers_fail(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow(primaryFolderEntityName="=bindings.bn", primaryFolderEntityName_folderKey="=bindings.bf"))
    assert r.returncode == 1
    assert "primaryFolderEntityName" in r.stderr


def test_missing_join_field_fails(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow(_secondaryEntityJoinField=""))
    assert r.returncode == 1
    assert "_secondaryEntityJoinField is empty" in r.stderr


def test_unprefixed_query_expression_fails(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow(queryExpression="title = 'Matrix'"))
    assert r.returncode == 1
    assert "SkillPickerEvalEntity_title = 'Matrix'" in r.stderr


def test_spaced_query_expression_passes(tmp_path: Path) -> None:
    r = _run(tmp_path, _flow(queryExpression="SkillPickerEvalEntity_title='Matrix'"))
    assert r.returncode == 0, r.stderr


@pytest.mark.parametrize("expression", [
    "SkillPickerEvalEntity_title IS NULL",
    "SkillPickerEvalEntity_title != 'Matrix'",
    "SkillPickerEvalEntity.title = 'Matrix'",
    "SkillPickerEvalJoinEntity_title = 'Matrix'",
])
def test_other_filters_fail(tmp_path: Path, expression: str) -> None:
    r = _run(tmp_path, _flow(queryExpression=expression))
    assert r.returncode == 1
