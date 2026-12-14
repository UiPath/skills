"""Unit tests for df_entity.entity_name, the entity every Data Fabric connector checker reads."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from df_entity import entity_name  # noqa: E402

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
