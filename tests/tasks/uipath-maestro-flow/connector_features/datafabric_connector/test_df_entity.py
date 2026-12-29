"""Unit tests for df_entity.entity_name, the entity every Data Fabric connector checker reads."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from df_entity import entity_name, plain_type  # noqa: E402

ENTITY = "FlowCodeEvalEntity"


@pytest.mark.parametrize(
    ("detail", "expected"),
    [
        ({"pathParameters": {"entityName": ENTITY}}, ENTITY),
        ({"queryParameters": {"entityScope": "tenant", "tenantEntityName": ENTITY}}, ENTITY),
        ({"pathParameters": {}, "queryParameters": {"tenantEntityName": ENTITY}}, ENTITY),
        ({"queryParameters": {"entityScope": "folder", "folderEntityName": "=bindings.e", "tenantEntityName": ENTITY}}, None),
        ({"entityName": ENTITY}, ENTITY),
        ({}, None),
    ],
    ids=["v2-path", "v3-tenant", "v3-tenant-no-scope", "v3-folder", "top-level", "empty"],
)
def test_entity_name(detail: dict, expected: str | None) -> None:
    assert entity_name(detail) == expected


B = {"id": "e", "resource": "entity", "propertyAttribute": "name", "default": ENTITY}


@pytest.mark.parametrize(("ref", "bindings", "expected"), [
    ("=bindings.e", [B], ENTITY), ("=bindings.e", [{**B, "resource": "Entity", "propertyAttribute": "Name"}], ENTITY),
    ("e", [B], None), ("=bindings.e", [{**B, "id": "x", "name": "e"}], None),
    ("=bindings.e", [{**B, "resource": "connection"}], None), ("=bindings.e", [{**B, "propertyAttribute": "folderKey"}], None),
], ids=["bound", "upper-case", "bare-id", "name-not-id", "wrong-resource", "folder-key"])
def test_folder_entity_name(ref: str, bindings: list, expected: str | None) -> None:
    assert entity_name({"queryParameters": {"entityScope": "folder", "folderEntityName": ref}}, bindings) == expected


DS = "uipath.connector.uipath-uipath-dataservice."
CHECKER_DIR = Path(__file__).resolve().parent


@pytest.mark.parametrize(
    ("node", "expected"),
    [
        ({"type": DS + "create-entity-record-preview-"}, DS + "create-entity-record"),
        ({"type": DS + "create-entity-record"}, DS + "create-entity-record"),
        ({"type": None}, ""),
        ({}, ""),
    ],
    ids=["alpha-v3", "v2-or-ga", "null", "missing"],
)
def test_plain_type(node: dict, expected: str) -> None:
    assert plain_type(node) == expected


def test_every_op_checker_reads_plain_type() -> None:
    op_match = re.compile(r"endswith\(\"\.[a-z-]+-(record|records|field|by-id)\"\)|\"\.[a-z-]+-record-field\"")
    raw = [
        p.name
        for p in CHECKER_DIR.glob("check_*.py")
        if op_match.search(p.read_text(encoding="utf-8")) and "plain_type(" not in p.read_text(encoding="utf-8")
    ]
    assert raw == [], f"match the op on plain_type(node), not node['type']: {raw}"
