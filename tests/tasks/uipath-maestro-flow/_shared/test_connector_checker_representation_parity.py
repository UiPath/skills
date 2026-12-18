"""Regression tests for semantic parity across live and SDK Flow artifacts."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest


TASK_ROOT = Path(__file__).resolve().parent.parent


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _run(relative: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(TASK_ROOT / relative)],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def _filter_tree() -> dict:
    return {
        "groupOperator": 1,
        "index": 0,
        "filters": [
            {"id": "active", "operator": "Equals", "value": {"value": True}},
            {"id": "score", "operator": "GreaterThanOrEqual", "value": {"value": 8.5}},
            {"id": "viewCount", "operator": "GreaterThanOrEqual", "value": {"value": 1000}},
            {"id": "title", "operator": "Equals", "value": {"value": "FilterFixture-Matrix"}},
            {"id": "description", "operator": "Contains", "value": {"value": "sci-fi"}},
            {"id": "releaseDate", "operator": "LessThan", "value": {"value": "2025-01-01"}},
            {"id": "lastUpdated", "operator": "GreaterThanOrEqual", "value": {"value": "2024-01-01"}},
            {"id": "externalId", "operator": "Equals", "value": {"value": "7f4d8f1e-5c2b-4a6e-9d31-2b7c8e0f1a45"}},
            {"id": "description", "operator": "IsNull", "value": {"value": None}},
        ],
        "groups": [],
    }


def _query_detail(representation: str, *, start: int, ascending: bool) -> dict:
    detail = {
        "bodyParameters": {"_sortFieldName": "score"},
        "queryParameters": {
            "queryExpression": (
                "active = true OR score >= 8.5 OR viewCount >= 1000 OR "
                "title = 'FilterFixture-Matrix' OR description LIKE '%sci-fi%' OR "
                "releaseDate < '2025-01-01' OR lastUpdated >= '2024-01-01' OR "
                "externalId = '7f4d8f1e-5c2b-4a6e-9d31-2b7c8e0f1a45' OR description IS NULL"
            ),
            "start": start,
            "limit": 2,
            "isAscending": ascending,
        },
    }
    if representation == "sdk":
        detail["filter"] = _filter_tree()
    elif representation == "live":
        detail["configuration"] = "=jsonString:" + json.dumps(
            {"essentialConfiguration": {"savedFilterTrees": {"queryExpression": _filter_tree()}}}
        )
    return detail


@pytest.mark.parametrize("suffix", ["", "-preview-"])
@pytest.mark.parametrize("representation", ["live", "sdk"])
def test_smoke_query_accepts_both_filter_tree_locations(
    tmp_path: Path, representation: str, suffix: str
) -> None:
    details = [
        _query_detail(representation, start=0, ascending=True),
        _query_detail(representation, start=2, ascending=True),
        _query_detail(representation, start=0, ascending=False),
    ]
    _write_json(
        tmp_path / "queries.flow",
        {
            "nodes": [
                {
                    "type": "uipath.connector.uipath-uipath-dataservice.query-entity-records" + suffix,
                    "inputs": {"detail": detail},
                }
                for detail in details
            ]
        },
    )

    result = _run("connector_features/datafabric_connector/check_smoke_query_filter.py", tmp_path)

    assert result.returncode == 0, result.stderr or result.stdout


@pytest.mark.parametrize("suffix", ["", "-preview-"])
def test_smoke_query_rejects_runtime_text_without_contains_operator(tmp_path: Path, suffix: str) -> None:
    details = [
        _query_detail("runtime-only", start=0, ascending=True),
        _query_detail("runtime-only", start=2, ascending=True),
        _query_detail("runtime-only", start=0, ascending=False),
    ]
    _write_json(
        tmp_path / "queries.flow",
        {
            "nodes": [
                {
                    "type": "uipath.connector.uipath-uipath-dataservice.query-entity-records" + suffix,
                    "inputs": {"detail": detail},
                }
                for detail in details
            ]
        },
    )

    result = _run("connector_features/datafabric_connector/check_smoke_query_filter.py", tmp_path)

    assert result.returncode != 0
    assert "multiline" in result.stderr


def _entity_detail(representation: str, name: str, extra: dict | None = None) -> dict:
    extra = dict(extra or {})
    if representation.startswith("v3"):  # V3 names a tenant entity in queryParameters (data-fabric.md)
        query = {"entityScope": "tenant", "tenantEntityName": name, **extra.pop("queryParameters", {})}
        return {"objectName": "V3", "queryParameters": query, **extra}
    value = ({"entityName": name} if representation == "sdk"
             else {"pathParameters": {"entityName": name}})
    value.update(extra)
    return value


def _ds_type(representation: str, op: str) -> str:
    # "v3" carries the `-preview-` key; "v3-ga" is the GA name of the same V3 operation.
    return f"uipath.connector.uipath-uipath-dataservice.{op}" + ("-preview-" if representation == "v3" else "")


def _contract_poll_flow(representation: str, *, query_entity: str = "ContractRegistry") -> dict:
    return {
        "nodes": [
            {"id": "schedule1", "type": "core.trigger.scheduled"},
            {
                "id": "query",
                "type": _ds_type(representation, "query-entity-records"),
                "inputs": {"detail": _entity_detail(representation, query_entity, {"queryParameters": {
                    "queryExpression": "dueDate < '2026-08-04'", "limit": 100,
                }})},
            },
        ]
    }


def _file_poll_flow(representation: str) -> dict:
    return {
        "nodes": [
            {"id": "schedule2", "type": "core.trigger.scheduled"},
            {
                "id": "filequery",
                "type": _ds_type(representation, "query-entity-records"),
                "inputs": {"detail": _entity_detail(representation, "FileUploadVerify_20260618", {
                    "queryParameters": {"limit": 1},
                })},
            },
            {
                "id": "get",
                "type": _ds_type(representation, "get-entity-record-by-id"),
                "inputs": {"detail": _entity_detail(representation, "FileUploadVerify_20260618", {
                    "queryParameters": {"recordId": "=js:$vars.filequery.output.value[0].Id"},
                })},
            },
            {
                "id": "delete",
                "type": _ds_type(representation, "delete-entity-record"),
                "inputs": {"detail": _entity_detail(representation, "FileUploadVerify_20260618", {
                    "queryParameters": {"recordId": "=js:$vars.get.output.Id"},
                })},
            },
        ]
    }


def _write_poll_solution(tmp_path: Path, representation: str, **kwargs) -> None:
    _write_json(tmp_path / "contract.flow", _contract_poll_flow(representation, **kwargs))
    _write_json(tmp_path / "file.flow", _file_poll_flow(representation))


CHECK_POLL = "connector_features/datafabric_connector/check_scheduled_poll_lifecycle.py"


@pytest.mark.parametrize("representation", ["live", "sdk", "v3", "v3-ga"])
def test_scheduled_poll_lifecycle_accepts_both_entity_locations(
    tmp_path: Path, representation: str
) -> None:
    _write_poll_solution(tmp_path, representation)

    result = _run(CHECK_POLL, tmp_path)

    assert result.returncode == 0, result.stderr or result.stdout


@pytest.mark.parametrize("representation", ["sdk", "v3"])
def test_scheduled_poll_lifecycle_rejects_wrong_query_entity(tmp_path: Path, representation: str) -> None:
    _write_poll_solution(tmp_path, representation, query_entity="Other")

    result = _run(CHECK_POLL, tmp_path)

    assert result.returncode != 0
    assert "Query Entity Records" in result.stderr


def test_scheduled_poll_lifecycle_rejects_v3_multiple_entity_query(tmp_path: Path) -> None:
    _write_poll_solution(tmp_path, "v3")
    contract = _contract_poll_flow("v3")
    contract["nodes"][1]["type"] = _ds_type("v3", "query-multiple-entity-records")
    _write_json(tmp_path / "contract.flow", contract)

    result = _run(CHECK_POLL, tmp_path)

    assert result.returncode != 0
    assert "Query Entity Records on ContractRegistry missing" in result.stderr


def test_scheduled_poll_lifecycle_rejects_v3_folder_scope(tmp_path: Path) -> None:
    _write_poll_solution(tmp_path, "v3")
    contract = _contract_poll_flow("v3")
    contract["nodes"][1]["inputs"]["detail"]["queryParameters"]["entityScope"] = "folder"
    _write_json(tmp_path / "contract.flow", contract)

    result = _run(CHECK_POLL, tmp_path)

    assert result.returncode != 0
    assert "Query Entity Records on ContractRegistry missing" in result.stderr


def test_scheduled_poll_lifecycle_rejects_both_entities_in_one_flow(tmp_path: Path) -> None:
    merged = _contract_poll_flow("sdk")
    merged["nodes"].extend(_file_poll_flow("sdk")["nodes"][1:])
    _write_json(tmp_path / "merged.flow", merged)
    _write_json(tmp_path / "spare.flow", {"nodes": [{"id": "schedule3", "type": "core.trigger.scheduled"}]})

    result = _run(CHECK_POLL, tmp_path)

    assert result.returncode != 0
    assert "separate flows" in result.stderr


def test_scheduled_poll_lifecycle_rejects_merged_flow_beside_duplicate_file_query(tmp_path: Path) -> None:
    merged = _contract_poll_flow("sdk")
    merged["nodes"].extend(_file_poll_flow("sdk")["nodes"][1:])
    _write_json(tmp_path / "merged.flow", merged)
    duplicate = _file_poll_flow("sdk")
    duplicate["nodes"] = duplicate["nodes"][:2]
    duplicate["nodes"][1]["id"] = "filequery2"
    _write_json(tmp_path / "duplicate.flow", duplicate)

    result = _run(CHECK_POLL, tmp_path)

    assert result.returncode != 0
    assert "separate flows" in result.stderr


def test_scheduled_poll_lifecycle_rejects_file_chain_split_across_flows(tmp_path: Path) -> None:
    second = _file_poll_flow("sdk")
    second["nodes"] = second["nodes"][:2]
    second["nodes"][1]["id"] = "filequery2"
    _write_poll_solution(tmp_path, "sdk")
    _write_json(tmp_path / "file2.flow", second)

    result = _run(CHECK_POLL, tmp_path)

    assert result.returncode != 0
    assert "must live in exactly one flow" in result.stderr


def test_scheduled_poll_lifecycle_rejects_get_delete_in_the_contract_flow(tmp_path: Path) -> None:
    file_nodes = _file_poll_flow("sdk")["nodes"]
    contract = _contract_poll_flow("sdk")
    contract["nodes"].extend(file_nodes[2:])
    _write_json(tmp_path / "contract.flow", contract)
    _write_json(tmp_path / "file.flow", {"nodes": file_nodes[:2]})

    result = _run(CHECK_POLL, tmp_path)

    assert result.returncode != 0
    assert "same flow as the query they bind to" in result.stderr


def test_scheduled_poll_lifecycle_rejects_delete_bound_to_query(tmp_path: Path) -> None:
    file_flow = _file_poll_flow("sdk")
    file_flow["nodes"][3]["inputs"]["detail"]["queryParameters"]["recordId"] = (
        "=js:$vars.filequery.output.value[0].Id"
    )
    _write_json(tmp_path / "contract.flow", _contract_poll_flow("sdk"))
    _write_json(tmp_path / "file.flow", file_flow)

    result = _run(CHECK_POLL, tmp_path)

    assert result.returncode != 0
    assert "Delete recordId is not bound to the Get output" in result.stderr


def test_scheduled_poll_lifecycle_rejects_manual_trigger(tmp_path: Path) -> None:
    flow = _contract_poll_flow("sdk")
    flow["nodes"][0] = {"id": "manual", "type": "core.trigger.manual"}
    _write_json(tmp_path / "contract.flow", flow)
    _write_json(tmp_path / "file.flow", _file_poll_flow("sdk"))

    result = _run(CHECK_POLL, tmp_path)

    assert result.returncode != 0
    assert "core.trigger.manual" in result.stderr


def _where_plan() -> dict:
    return {
        "filter": {
            "groupOperator": 0,
            "filters": [
                {"id": "displayName", "operator": "Equals", "value": {"value": "active"}}
            ],
        }
    }


@pytest.mark.parametrize("representation", ["live", "sdk", "sdk-legacy"])
def test_ceql_where_accepts_curated_and_generic_groups_operations(
    tmp_path: Path, representation: str
) -> None:
    if representation == "live":
        connector = {
            "type": "uipath.connector.uipath-microsoft-azureactivedirectory.list-groups",
            "inputs": {"detail": {}},
        }
    else:
        slug = "list-records" if representation == "sdk" else "list-all-records"
        connector = {
            "type": f"uipath.connector.uipath-microsoft-azureactivedirectory.{slug}",
            "inputs": {"detail": {"objectName": "groups", "endpoint": "/groups"}},
        }
    _write_json(tmp_path / "where_detail.json", _where_plan())
    _write_json(
        tmp_path / "CeqlWhereTest.flow",
        {"nodes": [connector, {"type": "core.logic.terminate"}], "edges": []},
    )

    result = _run("connector_features/check_ceql_where_flow.py", tmp_path)

    assert result.returncode == 0, result.stderr or result.stdout


@pytest.mark.parametrize("slug", ["list-records", "list-all-records"])
def test_ceql_where_rejects_generic_operation_for_another_object(tmp_path: Path, slug: str) -> None:
    _write_json(tmp_path / "where_detail.json", _where_plan())
    _write_json(
        tmp_path / "CeqlWhereTest.flow",
        {
            "nodes": [
                {
                    "type": f"uipath.connector.uipath-microsoft-azureactivedirectory.{slug}",
                    "inputs": {"detail": {"objectName": "users", "endpoint": "/users"}},
                },
                {"type": "core.logic.terminate"},
            ],
            "edges": [],
        },
    )

    result = _run("connector_features/check_ceql_where_flow.py", tmp_path)

    assert result.returncode != 0
    assert "list-groups" in result.stderr
