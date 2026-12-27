from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_managed_http_fallback as checker  # noqa: E402

HTTP_TYPE = "core.action.http.v2"
HOST = {"url": "https://tasks.googleapis.com"}
REQUEST = {"path": "/tasks/v1/lists/@default/tasks", "method": "GET", "query": {"showHidden": True}}


def _flow(*inputs: dict) -> dict:
    return {"nodes": [{"type": HTTP_TYPE, "inputs": node_inputs} for node_inputs in inputs]}


def test_query_params_split_url_on_one_node_passes() -> None:
    checker._check_query_params(_flow({**HOST, **REQUEST}))


def test_query_params_evidence_across_two_nodes_fails() -> None:
    with pytest.raises(SystemExit, match="any one HTTP node"):
        checker._check_query_params(_flow(HOST, REQUEST))


def _connection_node(**overrides: object) -> dict:
    params = {
        "authentication": "connector",
        "targetConnector": "uipath-uipath-http",
        "connection": "googleTasksHttp",
        "method": "GET",
        "url": "=js:`/tasks/v1/lists/${$vars.start.output.taskListId}/tasks`",
        "query": {"showHidden": "true"},
    }
    params.update(overrides)
    return {"detail": {"bodyParameters": params}}


@pytest.mark.parametrize(
    "overrides",
    [
        {},  # shape of the stored connection-mode run
        {"url": "/tasks/v1/lists/@default/tasks", "query": {"showHidden": True}},
        {"connection": "11111111-2222-4333-8444-555555555555"},
        {"url": "/tasks/v1/lists/@default/tasks?showHidden=true", "query": {}},
        {"url": "/lists/@default/tasks"},  # base URL already ends in /tasks/v1
        {"url": "=js:`/lists/${$vars.start.output.taskListId}/tasks`"},
    ],
)
def test_query_params_connection_mode_relative_url_passes(overrides: dict) -> None:
    checker._check_query_params(_flow(_connection_node(**overrides)))


@pytest.mark.parametrize(
    "overrides",
    [
        {"authentication": "manual"},
        {"targetConnector": "uipath-google-gmail"},
        {"method": "POST"},
        {"query": {"showHidden": "false"}},
        {"url": "/tasks/v1/lists/@default/tasks?showHidden=false", "query": {}},
        {"url": "https://tasks.example.com/tasks/v1/lists/@default/tasks"},  # absolute foreign host
        {"url": "/tasks/v1/lists/@default"},  # tasklists.get, not tasks.list
        {"url": "/lists/@default/tasks/abc"},  # tasks.get, not tasks.list
        {"url": "/lists/@default/tasks-x"},  # look-alike suffix
        {"url": "/lists/@default/tasks.json"},
        {"url": "/users/@me/lists"},  # tasklists.list
        {"url": "/v1/lists/@default/tasks"},  # partial prefix
        {"url": "/v1/other", "extra": {"url": "/tasks/v1/lists/@default/tasks"}},  # nested decoy url
    ],
)
def test_query_params_connection_mode_near_miss_fails(overrides: dict) -> None:
    with pytest.raises(SystemExit, match="any one HTTP node"):
        checker._check_query_params(_flow(_connection_node(**overrides)))


def test_query_params_connection_mode_show_hidden_false_fails_beside_other_true() -> None:
    node = _connection_node(query={"showHidden": "false"})
    node["detail"]["errorState"] = {"retry": True}
    with pytest.raises(SystemExit, match="any one HTTP node"):
        checker._check_query_params(_flow(node))


def test_query_params_mixed_mode_manual_google_node_passes() -> None:
    helper = _connection_node(url="/tasks/v1/users/@me/lists", query={})
    manual = {
        "detail": {
            "bodyParameters": {
                "authentication": "manual",
                "method": "GET",
                "url": "https://tasks.googleapis.com/tasks/v1/lists/@default/tasks",
                "query": {"showHidden": "true"},
            }
        }
    }
    checker._check_query_params(_flow(helper, manual))
