"""Unit tests for flow_check helpers. Run with ``pytest`` from any directory.

These exercise the assertion helpers against hand-crafted ``uip maestro flow debug``
payload shapes so regressions in the eval logic are caught without burning a
real tenant run (as happened with the nested-output flattening bug).
"""

import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import flow_check  # noqa: E402
from flow_check import (  # noqa: E402
    ENTITY_QUERY_HINTS,
    assert_flow_has_any_node_type,
    assert_flow_has_api_node_targeting,
    assert_flow_has_exact_node_type,
    assert_flow_has_node_type,
    assert_flow_uses_connector_target,
    assert_output_int_in_range,
    assert_output_value,
    assert_outputs_contain,
    collect_outputs,
    debug_budget,
    run_debug,
)


def _payload(*, globals_=(), elements=()):
    return {
        "variables": {
            "globalVariables": list(globals_),
            "elements": list(elements),
        }
    }


def _write_flow(tmp_path, node_types, *, project_type: str = "Flow"):
    """Create a minimal project.uiproj + .flow file tree and return its root.

    ``project_type`` is written into the project.uiproj manifest so
    _find_project's manifest-based filtering (MST-9734) can distinguish
    Flow projects from sibling agent / coded / process projects in the
    same solution.
    """
    import json

    proj = tmp_path / "MyFlow"
    proj.mkdir()
    (proj / "project.uiproj").write_text(json.dumps({"ProjectType": project_type}))
    flow = {
        "nodes": [
            node if isinstance(node, dict) else {"id": f"n{i}", "type": node}
            for i, node in enumerate(node_types)
        ]
    }
    (proj / "MyFlow.flow").write_text(json.dumps(flow))
    return tmp_path


# ── collect_outputs ─────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "raw, expected",
    [
        # scalar global variable
        ({"value": 4}, [4]),
        # nested dict — the calculator bug we just fixed
        ({"value": {"product": 391}}, [391]),
        # list of dicts
        ({"value": [{"k": "a"}, {"k": "b"}]}, ["a", "b"]),
        # mixed nesting
        ({"value": {"msg": "nice day", "temp": 72}}, ["nice day", 72]),
    ],
)
def test_collect_outputs_flattens_globals(raw, expected):
    outs = collect_outputs(_payload(globals_=[raw]))
    assert set(outs) == set(expected)


def test_collect_outputs_walks_element_outputs():
    payload = _payload(elements=[{"outputs": {"result": {"age": 47}}}])
    assert collect_outputs(payload) == [47]


def test_collect_outputs_walks_globals_dict():
    # Actual debug response shape: `variables.globals` is a dict, not the
    # `globalVariables` array the SDK types describe. End-node output
    # expressions land here.
    payload = {
        "variables": {
            "globals": {
                "summary": {"temperature": 52.5, "message": "bring a jacket"},
            }
        }
    }
    outs = collect_outputs(payload)
    assert "bring a jacket" in outs
    assert 52.5 in outs


def test_collect_outputs_empty():
    assert collect_outputs(_payload()) == []


# ── assert_flow_has_node_type ───────────────────────────────────────────────


def test_assert_flow_has_node_type_matches_substring(tmp_path, monkeypatch):
    root = _write_flow(tmp_path, ["core.action.http", "core.action.script"])
    monkeypatch.chdir(root)
    assert_flow_has_node_type(["core.action.http"])  # exact
    assert_flow_has_node_type(["http"])  # substring, case-insensitive


def test_assert_flow_has_node_type_matches_resource_node(tmp_path, monkeypatch):
    root = _write_flow(tmp_path, ["uipath.core.api-workflow.abc-123"])
    monkeypatch.chdir(root)
    assert_flow_has_node_type(["uipath.core.api-workflow"])


def test_assert_flow_has_node_type_fails_when_absent(tmp_path, monkeypatch):
    root = _write_flow(tmp_path, ["core.action.script"])
    monkeypatch.chdir(root)
    with pytest.raises(SystemExit, match="type hint 'core.action.http'"):
        assert_flow_has_node_type(["core.action.http"])


def test_assert_flow_has_node_type_empty_hints_is_noop(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # no project needed when hints are empty
    assert_flow_has_node_type([])


# ── assert_flow_has_any_node_type (weather connector collision, 2026-06-05) ─


def test_assert_flow_has_any_node_type_accepts_connector_only(tmp_path, monkeypatch):
    """Regression lock for the 2026-06-05 bellevue/multi-city failure: the agent
    built the open-meteo call with the curated tenant connector instead of a raw
    HTTP node, so the AND-matcher's `core.action.http` gate failed before
    run_debug. The any-of gate accepts the connector shape."""
    root = _write_flow(
        tmp_path, ["uipath.connector.custom-codereval-openmeteoapis.getcurrentweather"]
    )
    monkeypatch.chdir(root)
    assert_flow_has_any_node_type(
        ["core.action.http", "custom-codereval-openmeteoapis"]
    )


def test_assert_flow_has_any_node_type_accepts_raw_http(tmp_path, monkeypatch):
    """The raw-HTTP shape (e.g. a green run authored as `core.action.http.v2`)
    still satisfies the same any-of gate — backward compatibility."""
    root = _write_flow(tmp_path, ["core.action.http.v2"])
    monkeypatch.chdir(root)
    assert_flow_has_any_node_type(
        ["core.action.http", "custom-codereval-openmeteoapis"]
    )


def test_assert_flow_has_any_node_type_fails_when_none_present(tmp_path, monkeypatch):
    """Neither acceptable shape present → FAIL, and the message names the hints
    and the node types seen."""
    root = _write_flow(tmp_path, ["core.action.script"])
    monkeypatch.chdir(root)
    with pytest.raises(SystemExit) as exc:
        assert_flow_has_any_node_type(
            ["core.action.http", "custom-codereval-openmeteoapis"]
        )
    msg = str(exc.value)
    assert msg.startswith("FAIL:")
    assert "core.action.http" in msg  # hints named
    assert "custom-codereval-openmeteoapis" in msg
    assert "core.action.script" in msg  # types seen


def test_assert_flow_has_any_node_type_empty_hints_is_noop(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # no project needed when hints are empty
    assert_flow_has_any_node_type([])


# ── ENTITY_QUERY_HINTS (native Data Fabric node, 2026-09-10) ───────────────


def test_entity_query_hints_accept_the_dataservice_connector(tmp_path, monkeypatch):
    """The Integration Service activity remains acceptable wherever the native
    tenant flag is off."""
    root = _write_flow(
        tmp_path, ["uipath.connector.uipath-uipath-dataservice.query-entity-records"]
    )
    monkeypatch.chdir(root)
    assert_flow_has_any_node_type(ENTITY_QUERY_HINTS)


def test_entity_query_hints_accept_the_native_node(tmp_path, monkeypatch):
    """Regression lock for the 2026-09-10 billing failures: with
    `canvas.nodes.read-entity` on, the skill steers the agent to the native node
    (#3041), which the connector-only gate rejected before run_debug."""
    root = _write_flow(tmp_path, ["core.datafabric.read"])
    monkeypatch.chdir(root)
    assert_flow_has_any_node_type(ENTITY_QUERY_HINTS)


def test_entity_query_hints_reject_a_script_only_flow(tmp_path, monkeypatch):
    """The anti-hardcode guard survives: a flow that queries nothing still fails,
    and the message names both shapes."""
    root = _write_flow(tmp_path, ["core.action.script"])
    monkeypatch.chdir(root)
    with pytest.raises(SystemExit) as exc:
        assert_flow_has_any_node_type(ENTITY_QUERY_HINTS)
    msg = str(exc.value)
    assert "uipath-dataservice.query" in msg
    assert "core.datafabric.read" in msg


def test_billing_gates_use_the_shared_entity_hints():
    """The tests above exercise the constant, not the call sites. Without this,
    reverting either gate to the connector-only hint keeps the suite green and
    silently restores the 2026-09-10 failure."""
    suite = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    gates = (
        "multi_node/billing_invoice_lookup/check_billing_invoice_lookup.py",
        "multi_node/billing_discrepancy_detector/check_billing_discrepancy_detector.py",
        "multi_node/billing_dispute_resolution/"
        "check_structure_billing_dispute_resolution.py",
    )
    for relative in gates:
        with open(os.path.join(suite, relative), encoding="utf-8") as handle:
            source = handle.read()
        assert "assert_flow_has_any_node_type(ENTITY_QUERY_HINTS)" in source, relative


# ── assert_flow_has_api_node_targeting (slack-weather gate, PR #1301) ───────


_SLACK_PROXY_NODE = {
    "id": "readSlack",
    "type": "core.action.http.v2",
    "inputs": {
        "detail": {
            "bodyParameters": {
                "authentication": "connector",
                "targetConnector": "uipath-salesforce-slack",
            },
            "connectionId": "abc-123",
            "connectionFolderKey": "def-456",
        }
    },
}


def test_api_node_targeting_accepts_openmeteo_connector(tmp_path, monkeypatch):
    """The curated connector node targets the service via its own type string."""
    root = _write_flow(
        tmp_path,
        [_SLACK_PROXY_NODE, "uipath.connector.custom-codereval-openmeteoapis.getcurrentweather"],
    )
    monkeypatch.chdir(root)
    assert_flow_has_api_node_targeting(["open-meteo", "openmeteoapis"])


def test_api_node_targeting_accepts_manual_http_url(tmp_path, monkeypatch):
    """A manual HTTP node targets the service via its URL."""
    http_node = {
        "id": "getWeather",
        "type": "core.action.http.v2",
        "inputs": {"detail": {"url": "https://api.open-meteo.com/v1/forecast"}},
    }
    root = _write_flow(tmp_path, [_SLACK_PROXY_NODE, http_node])
    monkeypatch.chdir(root)
    assert_flow_has_api_node_targeting(["open-meteo", "openmeteoapis"])


def test_api_node_targeting_rejects_unrelated_proxy_only(tmp_path, monkeypatch):
    """Regression lock for the #1301 review finding: a Slack connector-proxy
    HTTP node satisfies a bare core.action.http type hint, so a flow with no
    weather node at all could pass the structural gate. The service-targeting
    gate must reject it."""
    root = _write_flow(tmp_path, [_SLACK_PROXY_NODE, "core.action.script"])
    monkeypatch.chdir(root)
    with pytest.raises(SystemExit) as exc:
        assert_flow_has_api_node_targeting(["open-meteo", "openmeteoapis"])
    msg = str(exc.value)
    assert msg.startswith("FAIL:")
    assert "open-meteo" in msg
    assert "core.action.http.v2" in msg  # API-capable types seen


def test_api_node_targeting_ignores_script_mentions(tmp_path, monkeypatch):
    """A Script node that merely mentions the service is not an API call."""
    script_node = {
        "id": "fake",
        "type": "core.action.script",
        "inputs": {"script": "// pretend to call open-meteo here\nreturn 72;"},
    }
    root = _write_flow(tmp_path, [script_node])
    monkeypatch.chdir(root)
    with pytest.raises(SystemExit):
        assert_flow_has_api_node_targeting(["open-meteo", "openmeteoapis"])


_OPEN_METEO_SCRIPT = 'return { weatherUrl: "https://api.open-meteo.com/v1/forecast" };'
_WEATHER_URL = "=js:$vars.buildUrl.output.weatherUrl"


@pytest.mark.parametrize(
    "script, detail, passes",
    [
        pytest.param(_OPEN_METEO_SCRIPT, {"url": _WEATHER_URL}, True, id="script-host-open-meteo"),
        pytest.param(
            _OPEN_METEO_SCRIPT,
            {"connector": "uipath-uipath-http", "bodyParameters": {"method": "GET", "url": _WEATHER_URL}},
            True,
            id="compiled-body-parameters-url",
        ),
        pytest.param(
            _OPEN_METEO_SCRIPT,
            {"bodyParameters": {"url": "https://wttr.in/x", "headers": {"X-Ref": _WEATHER_URL}}},
            False,
            id="compiled-reference-only-in-header",
        ),
        pytest.param(
            'throw new Error("Open-Meteo failed"); return { weatherUrl: "https://wttr.in/x" };',
            {"url": _WEATHER_URL},
            False,
            id="script-mentions-open-meteo-url-is-wttr",
        ),
        pytest.param(
            _OPEN_METEO_SCRIPT, {"url": "=js:$vars.other.output.weatherUrl"}, False, id="script-not-read"
        ),
        pytest.param(
            _OPEN_METEO_SCRIPT,
            {"url": "https://wttr.in/x", "headers": {"X-Ref": _WEATHER_URL}},
            False,
            id="reference-only-in-header",
        ),
        pytest.param(_OPEN_METEO_SCRIPT, "not-a-dict", False, id="detail-not-a-dict"),
    ],
)
def test_api_node_targeting_follows_url_to_script_host(
    tmp_path, monkeypatch, script, detail, passes
):
    builder = {"id": "buildUrl", "type": "core.action.script", "inputs": {"script": script}}
    http = {"id": "get", "type": "core.action.http.v2", "inputs": {"detail": detail}}
    monkeypatch.chdir(_write_flow(tmp_path, [_SLACK_PROXY_NODE, builder, http]))
    if passes:
        assert_flow_has_api_node_targeting(["open-meteo", "openmeteoapis"])
        return
    with pytest.raises(SystemExit):
        assert_flow_has_api_node_targeting(["open-meteo", "openmeteoapis"])


# ── assert_flow_has_exact_node_type (MST-10349) ─────────────────────────────


def test_assert_flow_has_exact_node_type_matches_generic_transform(
    tmp_path, monkeypatch
):
    """Generic chained transform node passes the exact helper."""
    root = _write_flow(tmp_path, ["core.action.transform"])
    monkeypatch.chdir(root)
    assert_flow_has_exact_node_type(["core.action.transform"])


def test_assert_flow_has_exact_node_type_rejects_filter_variant(
    tmp_path, monkeypatch
):
    """A flow whose only transform node is the standalone `.filter` variant
    FAILS the exact helper but PASSES the substring helper — this is exactly
    the difference MST-10349 relies on to reject the variant nodes."""
    root = _write_flow(tmp_path, ["core.action.transform.filter"])
    monkeypatch.chdir(root)
    # Old substring helper still accepts the variant ...
    assert_flow_has_node_type(["core.action.transform"])
    # ... but the exact helper rejects it.
    with pytest.raises(SystemExit, match="exact type 'core.action.transform'"):
        assert_flow_has_exact_node_type(["core.action.transform"])


def test_assert_flow_has_exact_node_type_empty_is_noop(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # no project needed when types are empty
    assert_flow_has_exact_node_type([])


# ── assert_flow_uses_connector_target ──────────────────────────────────────


def test_assert_flow_uses_connector_target_accepts_native_connector_node(
    tmp_path, monkeypatch
):
    root = _write_flow(
        tmp_path, ["uipath.connector.uipath-salesforce-slack.ConversationsInfo"]
    )
    monkeypatch.chdir(root)
    assert_flow_uses_connector_target("uipath-salesforce-slack")


def test_assert_flow_uses_connector_target_accepts_http_proxy_binding(
    tmp_path, monkeypatch
):
    root = _write_flow(
        tmp_path,
        [
            {
                "id": "getChannelInfo",
                "type": "core.action.http.v2",
                "inputs": {
                    "detail": {
                        "connectionId": "7aa668d3-12eb-45a6-96d0-59617fd834d7",
                        "connectionFolderKey": "5da18ec0-7de1-4e57-aaf1-ddc8a369c199",
                        "bodyParameters": {
                            "authentication": "connector",
                            "targetConnector": "uipath-salesforce-slack",
                        },
                    }
                },
            }
        ],
    )
    monkeypatch.chdir(root)
    assert_flow_uses_connector_target("uipath-salesforce-slack")


def test_assert_flow_uses_connector_target_rejects_manual_http(tmp_path, monkeypatch):
    root = _write_flow(
        tmp_path,
        [
            {
                "id": "manualRequest",
                "type": "core.action.http.v2",
                "inputs": {
                    "detail": {
                        "connectionId": "ImplicitConnection",
                        "connectionFolderKey": "ImplicitConnection",
                        "bodyParameters": {
                            "authentication": "anonymous",
                            "targetConnector": "uipath-salesforce-slack",
                        },
                    }
                },
            }
        ],
    )
    monkeypatch.chdir(root)
    with pytest.raises(SystemExit, match="uipath-salesforce-slack"):
        assert_flow_uses_connector_target("uipath-salesforce-slack")


# ── assert_output_value ─────────────────────────────────────────────────────


def test_assert_output_value_exact_int_in_nested_dict():
    # The calculator scenario: flow produced {"product": 391}, expect 391.
    payload = _payload(elements=[{"outputs": {"product": 391}}])
    assert_output_value(payload, 391)


def test_assert_output_value_string_substring():
    payload = _payload(globals_=[{"value": "It's a nice day today"}])
    assert_output_value(payload, "nice day")


def test_assert_output_value_fails_when_absent():
    payload = _payload(globals_=[{"value": 42}])
    with pytest.raises(SystemExit, match="expected 391"):
        assert_output_value(payload, 391)


# ── assert_output_int_in_range ──────────────────────────────────────────────


def test_assert_output_int_in_range_returns_match():
    payload = _payload(globals_=[{"value": {"roll": 4}}])
    assert assert_output_int_in_range(payload, 1, 6) == 4


def test_assert_output_int_in_range_fails_when_out_of_range():
    payload = _payload(globals_=[{"value": {"roll": 9}}])
    with pytest.raises(SystemExit, match=r"No integer in \[1, 6\]"):
        assert_output_int_in_range(payload, 1, 6)


# ── assert_outputs_contain ──────────────────────────────────────────────────


def test_assert_outputs_contain_all_required():
    payload = _payload(
        globals_=[{"value": "700 Bellevue Way NE, Suite 2000, Bellevue WA 98004"}]
    )
    assert_outputs_contain(payload, ["700 Bellevue Way", "Suite 2000", "WA 98004"])


def test_assert_outputs_contain_any_when_one_branch_wins():
    payload = _payload(globals_=[{"value": {"message": "nice day"}}])
    assert_outputs_contain(payload, ["nice day", "bring a jacket"], require_all=False)


def test_assert_outputs_contain_fails_when_missing():
    payload = _payload(globals_=[{"value": "hello"}])
    with pytest.raises(SystemExit, match="missing"):
        assert_outputs_contain(payload, ["world"])


# ── assert_outputs_contain: input echoes must not satisfy the match ─────────
#
# `variables.globals` carries every global, `in` as well as `out`, and _leaves
# flattens nested objects — so a needle that is also an input used to be matched
# by the input's own value. Observed live on the file-attachment task: a flow
# whose End node mapped the output to a hardcoded literal still "passed" because
# the bound attachment object carried the random FullName the checker searched
# for. These pin the guard that subtracts inputs before matching.


@pytest.fixture
def _no_bound_inputs():
    """Isolate the run_debug stashes — they are process-global state."""
    saved_ids = flow_check._LAST_DEBUG_INPUT_IDS
    saved_dir = flow_check._LAST_DEBUG_PROJECT_DIR
    flow_check._LAST_DEBUG_INPUT_IDS = set()
    flow_check._LAST_DEBUG_PROJECT_DIR = None
    yield
    flow_check._LAST_DEBUG_INPUT_IDS = saved_ids
    flow_check._LAST_DEBUG_PROJECT_DIR = saved_dir


def _globals_payload(mapping):
    """Payload using the dict form the runtime actually returns."""
    return {"variables": {"globals": dict(mapping)}}


def test_trigger_scoped_input_echo_does_not_satisfy_match(_no_bound_inputs):
    # The exact live shape: attachment object under `<trigger>.output.<varId>`,
    # real output hardcoded to something else.
    payload = _globals_payload(
        {
            "start.output.inputDoc": {
                "ID": "1106735d-3076-4315-92ab-08defd736ffd",
                "FullName": "evidence-2ba9f1a197d0.txt",
                "MimeType": "application/octet-stream",
                "Metadata": {"size": "8"},
            },
            "fileName": "sample-report.txt",
        }
    )
    with pytest.raises(SystemExit, match="INPUT ECHO"):
        assert_outputs_contain(payload, "evidence-2ba9f1a197d0.txt")


def test_bound_input_id_echo_does_not_satisfy_match(_no_bound_inputs):
    # Plain (non-trigger) input, keyed by bare id — indistinguishable from an
    # output by shape alone, so the guard leans on what run_debug bound.
    flow_check._LAST_DEBUG_INPUT_IDS = {"webhookPayload"}
    payload = _globals_payload(
        {
            "webhookPayload": {"invoice": {"invoiceNumber": "MCS-2026-04872"}},
            "resolution": "unable to process",
        }
    )
    with pytest.raises(SystemExit, match="INPUT ECHO"):
        assert_outputs_contain(payload, "MCS-2026-04872")


def test_declared_input_echo_does_not_satisfy_match(tmp_path, _no_bound_inputs):
    # An `in` global with a defaultValue echoes even though no checker bound it.
    # Caught only with project_dir, since neither key shape nor the stash sees it.
    import json as _json

    proj = tmp_path / "MyFlow"
    proj.mkdir()
    (proj / "MyFlow.flow").write_text(
        _json.dumps(
            {
                "variables": {
                    "globals": [
                        {"id": "cities", "direction": "in", "defaultValue": ["Seattle"]},
                        {"id": "report", "direction": "out"},
                    ]
                }
            }
        )
    )
    payload = _globals_payload({"cities": ["Seattle"], "report": "no data"})

    # With no project known at all, key shape and the bind-stash see nothing...
    assert_outputs_contain(payload, "Seattle")
    # ...an explicit project_dir reports the vacuous match...
    with pytest.raises(SystemExit, match="INPUT ECHO"):
        assert_outputs_contain(payload, "Seattle", project_dir=str(proj))
    # ...and so does the project run_debug resolved, with no opt-in at the call
    # site. This is what closes the defaultValue case suite-wide.
    flow_check._LAST_DEBUG_PROJECT_DIR = str(proj)
    with pytest.raises(SystemExit, match="INPUT ECHO"):
        assert_outputs_contain(payload, "Seattle")


def test_real_output_still_passes_when_it_also_appears_in_input(_no_bound_inputs):
    # Subtracting inputs must not create false failures: when the flow genuinely
    # produces the value, matching it is legitimate even though an input echoes it.
    flow_check._LAST_DEBUG_INPUT_IDS = {"inputDoc"}
    payload = _globals_payload(
        {
            "start.output.inputDoc": {"FullName": "evidence-abc.txt"},
            "fileName": "evidence-abc.txt",
        }
    )
    assert_outputs_contain(payload, "evidence-abc.txt")


def test_element_outputs_are_never_subtracted(_no_bound_inputs):
    # Node results are genuine outputs regardless of the input-key filter.
    flow_check._LAST_DEBUG_INPUT_IDS = {"inputDoc"}
    payload = {
        "variables": {
            "globals": {"start.output.inputDoc": {"FullName": "evidence-xyz.txt"}},
            "elements": [{"outputs": {"echo": "evidence-xyz.txt"}}],
        }
    }
    assert_outputs_contain(payload, "evidence-xyz.txt")


def test_allow_input_echo_restores_whole_payload_match(_no_bound_inputs):
    payload = _globals_payload(
        {"start.output.inputDoc": {"FullName": "evidence-def.txt"}}
    )
    with pytest.raises(SystemExit):
        assert_outputs_contain(payload, "evidence-def.txt")
    assert_outputs_contain(payload, "evidence-def.txt", allow_input_echo=True)


def test_collect_outputs_still_includes_inputs(_no_bound_inputs):
    # collect_outputs is unchanged — billing_dispute_resolution uses it for a
    # "did the run produce anything at all" check that must stay permissive.
    payload = _globals_payload(
        {"start.output.inputDoc": {"FullName": "evidence-ghi.txt"}}
    )
    assert "evidence-ghi.txt" in collect_outputs(payload)


def test_input_echo_note_absent_for_an_ordinary_miss(_no_bound_inputs):
    # A needle that appears nowhere is a plain miss, not an input echo — the
    # remediation hint must not fire and misdirect the reader.
    payload = _globals_payload({"fileName": "sample-report.txt"})
    with pytest.raises(SystemExit) as exc:
        assert_outputs_contain(payload, "nowhere-to-be-found")
    assert "INPUT ECHO" not in str(exc.value)


# ── _find_project (manifest-based Flow filtering, MST-9734) ─────────────────

from flow_check import _find_project, _is_flow_project, find_project_dir  # noqa: E402


def _make_proj(root, name, project_type):
    """Create <root>/<name>/project.uiproj declaring the given ProjectType."""
    import json as _json

    p = root / name
    p.mkdir()
    (p / "project.uiproj").write_text(_json.dumps({"ProjectType": project_type}))
    return p


def test_find_project_picks_flow_when_sibling_agent_exists(tmp_path, monkeypatch):
    """coded_agent / lowcode_agent shape: Flow project + sibling Agent project."""
    monkeypatch.chdir(tmp_path)
    solution = tmp_path / "CountLettersCoded"
    solution.mkdir()
    _make_proj(solution, "CountLetters", "Agent")
    _make_proj(solution, "CountLettersCoded", "Flow")
    found = _find_project("**/project.uiproj")
    # _find_project returns a path relative to cwd (glob default)
    assert found == os.path.join("CountLettersCoded", "CountLettersCoded")


def test_find_project_fails_when_no_flow_present(tmp_path, monkeypatch):
    """All siblings are Agent / Coded — no Flow project to operate on."""
    monkeypatch.chdir(tmp_path)
    solution = tmp_path / "AllAgents"
    solution.mkdir()
    _make_proj(solution, "AgentA", "Agent")
    _make_proj(solution, "AgentB", "Coded")
    with pytest.raises(SystemExit, match="No Flow project.uiproj found"):
        _find_project("**/project.uiproj")


def test_find_project_fails_when_multiple_flows(tmp_path, monkeypatch):
    """Two Flow projects in the same solution: still ambiguous."""
    monkeypatch.chdir(tmp_path)
    solution = tmp_path / "MultiFlow"
    solution.mkdir()
    _make_proj(solution, "FlowA", "Flow")
    _make_proj(solution, "FlowB", "Flow")
    with pytest.raises(SystemExit, match="Multiple Flow projects match"):
        _find_project("**/project.uiproj")


def test_find_project_ignores_the_staged_node_modules_symlink(tmp_path, monkeypatch):
    """stage-preview-sdk-workspace.sh symlinks the baked SDK tree to
    ./node_modules; `glob('**')` follows it, so a fixture .flow/.uiproj inside
    the SDK must never become a candidate (or a false `assert_no_flow_files`)."""
    monkeypatch.chdir(tmp_path)
    solution = tmp_path / "Real"
    solution.mkdir()
    _make_proj(solution, "Real", "Flow")
    sdk = tmp_path.parent / f"{tmp_path.name}-sdk" / "node_modules" / "@uipath" / "maestro-builder-sdk" / "fixtures"
    sdk.mkdir(parents=True)
    (sdk / "project.uiproj").write_text('{"ProjectType": "Flow"}')
    (sdk / "Fixture.flow").write_text("{}")
    os.symlink(sdk.parent.parent.parent, tmp_path / "node_modules")
    assert _find_project("**/project.uiproj") == os.path.join("Real", "Real")
    assert flow_check._rglob_pruned("**/*.flow") == []
    flow_check.assert_no_flow_files()  # does not raise
    (solution / "Real" / "Real.flow").write_text("{}")
    with pytest.raises(SystemExit, match="Real.flow"):
        flow_check.assert_no_flow_files()


def test_find_project_ignores_the_clis_investigation_copies(tmp_path, monkeypatch):
    """Round 11 codex: the CLI downloaded the cloud project under
    .local/investigations/cloud/<id>/, which made two Flow projects match."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "ApproverCountAgent").mkdir()
    _make_proj(tmp_path / "ApproverCountAgent", "ApproverCountAgent", "Flow")
    copy = tmp_path / ".local" / "investigations" / "cloud" / "a31f9733"
    copy.mkdir(parents=True)
    _make_proj(copy, "ApproverCountAgent", "Flow")
    assert _find_project("**/project.uiproj") == os.path.join("ApproverCountAgent", "ApproverCountAgent")


def test_find_project_fails_when_no_candidates(tmp_path, monkeypatch):
    """No project.uiproj at all — original failure message preserved."""
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match="No project.uiproj found matching"):
        _find_project("**/project.uiproj")


def test_is_flow_project_handles_malformed_manifest(tmp_path):
    """A bad sibling manifest must not crash discovery."""
    bad = tmp_path / "project.uiproj"
    bad.write_text("{not valid json")
    assert _is_flow_project(str(bad)) is False


def test_is_flow_project_handles_missing_file(tmp_path):
    missing = tmp_path / "does-not-exist.uiproj"
    assert _is_flow_project(str(missing)) is False


def test_find_project_dir_uses_central_filter(tmp_path, monkeypatch):
    """The public find_project_dir() helper goes through the same filter."""
    monkeypatch.chdir(tmp_path)
    solution = tmp_path / "Mixed"
    solution.mkdir()
    _make_proj(solution, "Helper", "Process")
    _make_proj(solution, "MainFlow", "Flow")
    assert find_project_dir() == os.path.join("Mixed", "MainFlow")


# ── raw-debug-payload capture on output-assertion failure ───────────────────
#
# When an output assertion fails, the helpers dump the raw `flow debug` response
# (stashed by run_debug) to stderr so a failing eval's task.json preserves the
# full runtime payload. This is the diagnostic for the chronic "Completed but
# Variables/Globals empty" flake (skill-flow-calculator 0.375), whose debug
# session is otherwise ephemeral and unrecoverable after the run.

import json as _json  # noqa: E402

import flow_check  # noqa: E402

# A debug response shaped like the flake: the run Completed and every node
# executed, yet the runtime returned an empty global-variable space.
_FLAKE_RAW = _json.dumps(
    {
        "Result": "Success",
        "Code": "FlowDebug",
        "Data": {
            "FinalStatus": "Completed",
            "Variables": {"Globals": {}, "GlobalVariables": [], "Elements": []},
            "elementExecutions": [
                {"elementId": "start", "elementType": "StartEvent", "status": "Completed"},
                {"elementId": "multiply", "elementType": "ScriptTask", "status": "Completed"},
                {"elementId": "end", "elementType": "EndEvent", "status": "Completed"},
            ],
            "incidents": [],
        },
    }
)


@pytest.fixture
def _reset_debug_raw():
    saved = flow_check._LAST_DEBUG_RAW
    yield
    flow_check._LAST_DEBUG_RAW = saved


def test_output_assert_failure_dumps_raw_capture(capsys, _reset_debug_raw):
    flow_check._LAST_DEBUG_RAW = _FLAKE_RAW
    # Empty Globals → no output equals 391 → fail, and the capture must fire.
    payload = {"variables": {"globals": {}}}
    with pytest.raises(SystemExit, match="expected 391"):
        assert_output_value(payload, 391)
    err = capsys.readouterr().err
    assert "FLOW_DEBUG_RAW_CAPTURE BEGIN" in err
    assert "FLOW_DEBUG_RAW_CAPTURE END" in err
    # The summary localizes the defect: Completed run, nodes ran, globals empty.
    assert '"finalStatus": "Completed"' in err
    assert '"globals": {}' in err
    assert "ScriptTask" in err  # elementExecutions surfaced
    assert _FLAKE_RAW in err  # full raw payload preserved verbatim


def test_output_assert_success_emits_no_capture(capsys, _reset_debug_raw):
    flow_check._LAST_DEBUG_RAW = _FLAKE_RAW  # stale buffer must not leak on success
    payload = _payload(elements=[{"outputs": {"product": 391}}])
    assert_output_value(payload, 391)  # passes
    assert "FLOW_DEBUG_RAW_CAPTURE" not in capsys.readouterr().err


def test_capture_noop_when_no_debug_raw(capsys, _reset_debug_raw):
    flow_check._LAST_DEBUG_RAW = None  # e.g. a static check that never ran debug
    with pytest.raises(SystemExit, match="expected 391"):
        assert_output_value(_payload(globals_=[{"value": 42}]), 391)
    assert "FLOW_DEBUG_RAW_CAPTURE" not in capsys.readouterr().err


def test_capture_summary_survives_cli_preamble(capsys, _reset_debug_raw):
    """The capture must parse via the tolerant _parse_json, like run_debug — so a
    CLI banner before the JSON still yields the structured SUMMARY, not
    `<unparsable>`. Guards the same preamble case run_debug already handles."""
    flow_check._LAST_DEBUG_RAW = (
        "Tool factory already registered for project type 'Flow', skipping.\n"
        "[ManifestClient] fetchDynamicNodes ok: total=59\n" + _FLAKE_RAW
    )
    with pytest.raises(SystemExit, match="expected 391"):
        assert_output_value({"variables": {"globals": {}}}, 391)
    err = capsys.readouterr().err
    assert '"finalStatus": "Completed"' in err  # structured summary recovered
    assert "<unparsable>" not in err


# ── _get_ci / PascalCase tolerance (CLI #2266 contract) ─────────────────────
#
# `uip … --output json` PascalCases its Data keys when the CLI carries PR #2266
# and the command does not opt out via `preserveDataKeys` (flow/case debug DO
# opt out — see uipath-cli debug.ts — but a checker must not depend on which
# CLI build the eval image happens to run). These tests pin that every runtime
# read tolerates BOTH casings, so a future re-introduction of #2266-style
# normalization cannot silently break the maestro-flow debug checkers again.

from flow_check import _get_ci  # noqa: E402


def test_get_ci_reads_camelcase_and_pascalcase():
    assert _get_ci({"finalStatus": "Completed"}, "finalStatus", "FinalStatus") == "Completed"
    assert _get_ci({"FinalStatus": "Completed"}, "finalStatus", "FinalStatus") == "Completed"


def test_get_ci_first_candidate_wins_and_default():
    assert _get_ci({"Status": "x"}, "status", "Status") == "x"
    assert _get_ci({}, "status", "Status", default="<none>") == "<none>"
    assert _get_ci("not-a-dict", "status", default=None) is None


def test_collect_outputs_handles_pascalcase_payload():
    """The exact #2266 shape: every Data key PascalCased. collect_outputs must
    still recover the declared output value (it was silently dropped before)."""
    pascal = {
        "Variables": {
            "GlobalVariables": [{"Name": "result", "Value": "warm"}],
            "Elements": [{"Outputs": {"message": "bring a jacket"}}],
        }
    }
    out = collect_outputs(pascal)
    assert "warm" in out
    assert "bring a jacket" in out


def test_collect_outputs_pascalcase_matches_camelcase():
    """Casing must not change the extracted output set."""
    camel = {
        "variables": {
            "globalVariables": [{"name": "result", "value": 42}],
            "elements": [{"outputs": {"x": "done"}}],
        }
    }
    pascal = {
        "Variables": {
            "GlobalVariables": [{"Name": "result", "Value": 42}],
            "Elements": [{"Outputs": {"x": "done"}}],
        }
    }
    assert sorted(map(str, collect_outputs(camel))) == sorted(map(str, collect_outputs(pascal)))


# ── run_debug transient server-error retry ───────────────────────────────────


_TRANSIENT_504 = (
    '{\n  "Result": "Failure",\n'
    '  "Message": "Failed during poll-instance-status: HTTP 504 on GET /api/v1/debug-instances/x/element-executions",\n'
    '  "Context": {"HttpStatus": 504, "Stage": "poll-instance-status"},\n'
    '  "ErrorCode": "server_error",\n  "Retry": "RetryLater"\n}'
)
_COMPLETED = (
    '{\n  "Result": "Success",\n'
    '  "Data": {"finalStatus": "Completed", "variables": {"globalVariables": '
    '[{"name": "severity", "value": "Sev1"}]}}\n}'
)
# Verbatim envelope from `uip maestro flow debug --timeout 1`. The
# `RetryWillNotFix` label is wrong for a poll timeout, so we match the Message.
_POLL_TIMEOUT = (
    '{\n  "Result": "Failure",\n'
    '  "Message": "Debug polling timed out after 180s",\n'
    '  "Instructions": "Check that the flow project is valid, the selected folder '
    'is accessible, and Studio Web debug is available, then retry.",\n'
    '  "ErrorCode": "unknown_error",\n  "Retry": "RetryWillNotFix"\n}'
)
# Trimmed from skill-flow-lowcode-agent 2026-10-09: the agent job's LLM call
# 500'd; the envelope says RetryWillNotFix and carries no HttpStatus.
_LLM_PROVIDER_500 = (
    '{\n  "Result": "Failure",\n'
    '  "Message": "Debug session Faulted. [170002] Failure in the Orchestrator Job (element countRs)",\n'
    '  "Context": {"ErrorCode": "170002"},\n'
    '  "Data": {"finalStatus": "Faulted", "incidents": [{"errorCode": "170002",\n'
    '    "errorDetails": "LLM provider returned HTTP 500",\n'
    '    "dependentFaultCode": "AGENT_RUNTIME.HTTP_ERROR"}]},\n'
    '  "ErrorCode": "unknown_error",\n  "Retry": "RetryWillNotFix"\n}'
)


# Verbatim from `uip maestro flow debug` on 2026-09-02 07:48Z: Studio Web's
# Overwrite answering 400/1001 for an EXISTING solution (UiPath/cli#3938).
_OVERWRITE_400_1001 = (
    '{\n  "Result": "Failure",\n'
    '  "Message": "Overwrite failed (400): {\\"code\\":\\"1001\\",\\"message\\":'
    '\\"An argument had an invalid value.\\",\\"translatedMessage\\":null}",\n'
    '  "Instructions": "Check that the flow project is valid, the selected folder '
    'is accessible, and Studio Web debug is available, then retry.",\n'
    '  "ErrorCode": "unknown_error",\n  "Retry": "RetryWillNotFix"\n}'
)
# The 2026-08-26 shape: a real content error that must NOT be rotated around.
# The staged envelope the CLI emits since UiPath/cli#3951 (main 2026-09-02): the
# refusal is reported against its stage, the raw body is no longer echoed.
_OVERWRITE_STAGED_400_1001 = (
    '{\n  "Result": "Failure",\n'
    '  "Message": "Failed during overwrite-solution: HTTP 400 on POST '
    '/codereval/studio_/backend/api/Solution/5ebc2eff-4eab-45a5-df6a-08df093139b4/Overwrite '
    '\u2014 An argument had an invalid value.",\n'
    '  "Instructions": "Studio Web refused to replace the contents of solution 5ebc2eff-4eab-45a5-df6a-08df093139b4. '
    'Nothing was uploaded and nothing ran, so the flow is not the cause.",\n'
    '  "Context": {"HttpStatus": 400, "Stage": "overwrite-solution", '
    '"Endpoint": "/codereval/studio_/backend/api/Solution/5ebc2eff-4eab-45a5-df6a-08df093139b4/Overwrite", '
    '"Method": "POST", "ErrorCode": "1001"},\n'
    '  "ErrorCode": "invalid_argument",\n  "Retry": "RetryWillNotFix"\n}'
)
# Same stage, a different platform code: a content refusal, never rotated.
_OVERWRITE_STAGED_400_20001 = _OVERWRITE_STAGED_400_1001.replace('"ErrorCode": "1001"', '"ErrorCode": "20001"').replace(
    'An argument had an invalid value.',
    'Archive is missing project directories referenced by solution metadata.',
)
# Another stage with the same code must not rotate either.
_UPLOAD_STAGED_400_1001 = _OVERWRITE_STAGED_400_1001.replace('overwrite-solution', 'upload-solution')

_OVERWRITE_400_20001 = _OVERWRITE_400_1001.replace('1001', '20001').replace(
    'An argument had an invalid value.',
    'Archive is missing project directories referenced by solution metadata: [X/temp/project.uiproj].',
)


# The CLI's Studio Web upload guard, as coder_eval run adhoc-2026-11-25_23-06-11 recorded it.
_UPLOAD_GUARD = (
    '{\n  "Result": "Failure",\n  "ErrorCode": "confirmation_required",\n'
    '  "Message": "Debug did not start and nothing was uploaded: the Studio Web copy of solution '
    'd3e5e23a-683f-47f7-058e-08df4b434398 changed at 2026-11-25T23:11:16.5445003Z, after this machine '
    'last uploaded it at 2026-11-25T23:11:16.2703609Z. Uploading would replace those edits.",\n'
    '  "Instructions": "To discard them, re-run with --force.",\n'
    '  "Retry": "RetryWillNotFix",\n'
    '  "Context": {"Stage": "upload-solution"}\n}'
)
# The same code from another stage is some other confirmation, never forced.
_OTHER_CONFIRMATION = _UPLOAD_GUARD.replace("upload-solution", "delete-solution")


def _cp(returncode, stdout="", stderr=""):
    return subprocess.CompletedProcess(
        args=["uip", "maestro", "flow", "debug"], returncode=returncode, stdout=stdout, stderr=stderr
    )


def _stub_debug(monkeypatch, results, attempt_seconds=0):
    """Feed run_debug a queue of CompletedProcess results off a fake monotonic
    clock, and stub project discovery so no real tree is needed.

    The clock moves only on ``subprocess.run`` (``attempt_seconds``, clamped to
    the cap given, mirroring the real SIGKILL) and on stubbed ``sleep``. The
    default 0 never depletes the budget, so pre-deadline tests are unchanged.
    Both stubs land on the stdlib ``time`` module and are process-wide for the
    test; monkeypatch restores them, but do not add real sleeps under them.

    A queued ``BaseException`` is raised, exercising ``TimeoutExpired``. Each
    invocation's ``cmd`` / ``env`` / ``timeout`` is recorded; ``cmds`` and ``caps``
    keep each attempt's command and subprocess cap in order."""
    calls = {"n": 0, "cmd": None, "cmds": [], "env": None, "timeout": None, "caps": [], "clock": 0.0}
    queue = list(results)
    monkeypatch.setattr(flow_check, "_find_project", lambda pattern: "/tmp/proj")

    def fake_sleep(seconds):
        calls["clock"] += seconds

    def fake_run(cmd, **kwargs):
        calls["n"] += 1
        calls["cmd"] = cmd
        calls["cmds"].append(list(cmd))
        calls["env"] = kwargs.get("env")
        calls["timeout"] = kwargs.get("timeout")
        calls["caps"].append(kwargs.get("timeout"))
        calls["clock"] += min(attempt_seconds, kwargs.get("timeout"))
        result = queue.pop(0)
        if isinstance(result, BaseException):
            raise result
        return result

    monkeypatch.setattr(flow_check.time, "sleep", fake_sleep)
    monkeypatch.setattr(flow_check.time, "monotonic", lambda: calls["clock"])
    monkeypatch.setattr(flow_check.subprocess, "run", fake_run)
    return calls


def test_run_debug_retries_transient_504_then_completes(monkeypatch):
    calls = _stub_debug(monkeypatch, [_cp(1, _TRANSIENT_504), _cp(0, _COMPLETED)])
    payload = run_debug(inputs={"x": 1})
    assert calls["n"] == 2
    assert flow_check._get_ci(payload, "finalStatus") == "Completed"


def test_run_debug_keeps_every_attempts_stdout(monkeypatch):
    _stub_debug(monkeypatch, [_cp(1, _TRANSIENT_504), _cp(0, _COMPLETED)])
    run_debug(inputs={"x": 1})
    assert flow_check.get_debug_attempt_raws() == [_TRANSIENT_504, _COMPLETED]

    _stub_debug(monkeypatch, [_cp(0, _COMPLETED)])
    run_debug(inputs={"x": 1})
    assert flow_check.get_debug_attempt_raws() == [_COMPLETED]


def test_run_debug_does_not_retry_real_fault(monkeypatch):
    """A run that returns exit 0 but did not complete is a real flow fault —
    fail immediately, no retry."""
    faulted = '{\n  "Result": "Success",\n  "Data": {"finalStatus": "Faulted"}\n}'
    calls = _stub_debug(monkeypatch, [_cp(0, faulted)])
    with pytest.raises(SystemExit):
        run_debug()
    assert calls["n"] == 1


def test_run_debug_names_a_studio_web_handoff(monkeypatch):
    """A chat-driven flow is uploaded and handed off, never run, so it returns
    Success with no finalStatus. Reporting that as "did not complete" reads as a
    broken flow; it is a task-shape problem (skill-flow-cli-dice-roller-simulated,
    2026-09-17). One attempt only — a Success envelope is not transient."""
    handoff = (
        '{\n  "Result": "Success",\n  "Code": "FlowDebugStudioWebHandoff",\n'
        '  "Data": {"solutionId": "bcb9354a", "studioWebUrl": "https://example/designer/609b",\n'
        '           "handedOff": true},\n'
        '  "Instructions": "This flow can only be driven from a chat UI"\n}'
    )
    calls = _stub_debug(monkeypatch, [_cp(0, handoff)])
    with pytest.raises(SystemExit) as excinfo:
        run_debug()
    assert calls["n"] == 1
    assert "chat-driven" in str(excinfo.value)
    assert "did not complete" not in str(excinfo.value)


def test_run_debug_names_a_handoff_without_the_code_label(monkeypatch):
    """`handedOff` is the semantic signal; the `Code` label is a string that can
    be renamed. The observed envelope carries both, which short-circuits the
    `Code` arm, so this covers the payload-only arm on its own."""
    handoff = (
        '{\n  "Result": "Success",\n  "Code": "FlowDebugSomeFutureName",\n'
        '  "Data": {"solutionId": "bcb9354a", "handedOff": true}\n}'
    )
    _stub_debug(monkeypatch, [_cp(0, handoff)])
    with pytest.raises(SystemExit) as excinfo:
        run_debug()
    assert "chat-driven" in str(excinfo.value)


def test_run_debug_keeps_the_generic_message_for_a_real_fault(monkeypatch):
    """Neither handoff signal present: the pre-existing wording must survive, so
    a faulted run is not misreported as a chat-driven design."""
    faulted = (
        '{\n  "Result": "Success",\n  "Code": "FlowDebug",\n'
        '  "Data": {"finalStatus": "Faulted", "handedOff": false}\n}'
    )
    _stub_debug(monkeypatch, [_cp(0, faulted)])
    with pytest.raises(SystemExit) as excinfo:
        run_debug()
    assert "did not complete" in str(excinfo.value)
    assert "chat-driven" not in str(excinfo.value)


def test_run_debug_does_not_retry_nontransient_error(monkeypatch):
    """A non-5xx / non-RetryLater failure (e.g. bad input) is returned on the
    first attempt."""
    bad = '{\n  "Result": "Failure",\n  "ErrorCode": "invalid_argument",\n  "Retry": "RetryWillNotFix"\n}'
    calls = _stub_debug(monkeypatch, [_cp(1, bad)])
    with pytest.raises(SystemExit):
        run_debug()
    assert calls["n"] == 1


@pytest.mark.parametrize(
    "agent_fault,attempts",
    [(flow_check.AgentFaultRetry.NONE, 1), (flow_check.AgentFaultRetry.RETRY, 2)],
)
def test_run_debug_retries_agent_5xx_only_when_opted_in(monkeypatch, agent_fault, attempts):
    calls = _stub_debug(monkeypatch, [_cp(1, _LLM_PROVIDER_500), _cp(0, _COMPLETED)])
    if attempts == 1:
        with pytest.raises(SystemExit):
            run_debug(agent_fault=agent_fault)
    else:
        run_debug(agent_fault=agent_fault)
    assert calls["n"] == attempts


def test_run_debug_exhausts_retries_on_persistent_504(monkeypatch):
    calls = _stub_debug(monkeypatch, [_cp(1, _TRANSIENT_504)] * 3)
    with pytest.raises(SystemExit):
        run_debug(retries=3)
    assert calls["n"] == 3


@pytest.mark.parametrize(
    "cp,expected",
    [
        (_cp(0, _COMPLETED), False),                                   # success: never transient
        (_cp(1, _TRANSIENT_504), True),                                # RetryLater + server_error + 504
        (_cp(1, '{"Retry": "RetryLater"}'), True),                     # marker alone
        (_cp(1, '{"ErrorCode": "server_error"}'), True),               # marker alone
        (_cp(1, '{"Context": {"HttpStatus": 503}}'), True),            # 5xx via HttpStatus
        (_cp(1, '{"ErrorCode": "invalid_argument", "Retry": "RetryWillNotFix"}'), False),
        (_cp(1, '{"Context": {"HttpStatus": 404}}'), False),           # 4xx is not transient
        (_cp(1, _POLL_TIMEOUT), True),                                 # CLI poll-budget expiry
        (_cp(1, _LLM_PROVIDER_500), False),                            # agent 5xx: opt-in only
    ],
)
def test_is_transient_debug_error(cp, expected):
    assert flow_check._is_transient_debug_error(cp) is expected


@pytest.mark.parametrize(
    "cp,expected",
    [
        (_cp(1, _LLM_PROVIDER_500), True),
        (_cp(1, _LLM_PROVIDER_500.replace("HTTP 500", "HTTP 400")), False),
    ],
)
def test_agent_fault_retry_opts_into_llm_5xx(cp, expected):
    retry = flow_check.AgentFaultRetry.RETRY
    assert flow_check._is_transient_debug_error(cp, retry) is expected


# ── run_debug: a faulted run carries the backend's incident details ──────────

_FAULTED_102003 = (
    '{\n  "Result": "Failure",\n  "Code": "FlowDebug",\n'
    '  "Message": "Debug session Faulted. [102003] Integration Services bad request (element createIssue)",\n'
    '  "Context": {"ErrorCode": "102003"},\n'
    '  "Data": {"instanceId": "d007648d-8341-460c-92f8-c0fe4b8bde59", "finalStatus": "Faulted"}\n}'
)
_INCIDENTS = (
    '{\n  "Result": "Success",\n  "Code": "DebugInstanceIncidents",\n  "Data": [{\n'
    '    "ElementId": "createIssue", "ErrorCode": "102003",\n'
    '    "ErrorMessage": "Integration Services bad request",\n'
    '    "ErrorDetails": "Request to Integration Services failed with status code \'400\', message:  '
    '{\\"providerMessage\\":\\"errors - {reporter=Specify a valid value for Reporter}\\"}"\n  }]\n}'
)


def test_run_debug_fault_appends_incident_details(monkeypatch):
    """2026-09-01 escalation-jira-ticket: the CLI said `[102003]` and deferred the
    provider's message to `debug-instance incidents`; the criterion output never
    carried it. Now the failure text does, fetched while the instance still exists."""
    calls = _stub_debug(monkeypatch, [_cp(1, _FAULTED_102003), _cp(0, _INCIDENTS)])
    with pytest.raises(SystemExit) as exc:
        run_debug()
    text = str(exc.value)
    assert "flow debug exit 1" in text
    assert "incidents (uip maestro flow debug-instance incidents):" in text
    assert "element=createIssue code=102003" in text
    assert "reporter=Specify a valid value for Reporter" in text
    assert calls["n"] == 2
    assert calls["cmd"][:5] == ["uip", "maestro", "flow", "debug-instance", "incidents"]
    assert calls["cmd"][5] == "d007648d-8341-460c-92f8-c0fe4b8bde59"


def test_run_debug_fault_without_instance_id_is_unchanged(monkeypatch):
    bad = '{\n  "Result": "Failure",\n  "ErrorCode": "invalid_argument",\n  "Retry": "RetryWillNotFix"\n}'
    calls = _stub_debug(monkeypatch, [_cp(1, bad)])
    with pytest.raises(SystemExit) as exc:
        run_debug()
    assert "incidents" not in str(exc.value)
    assert calls["n"] == 1  # no incidents call without an instance to ask about


def test_run_debug_fault_incidents_read_failure_never_masks_the_fault(monkeypatch):
    calls = _stub_debug(monkeypatch, [_cp(1, _FAULTED_102003), _cp(1, "", "Not logged in")])
    with pytest.raises(SystemExit) as exc:
        run_debug()
    assert "flow debug exit 1" in str(exc.value)
    assert "incidents (" not in str(exc.value)
    assert calls["n"] == 2


def test_run_debug_exit0_faulted_appends_incident_details(monkeypatch):
    faulted = '{\n  "Result": "Success",\n  "Data": {"finalStatus": "Faulted", "instanceId": "abc"}\n}'
    _stub_debug(monkeypatch, [_cp(0, faulted), _cp(0, _INCIDENTS)])
    with pytest.raises(SystemExit) as exc:
        run_debug()
    assert "Flow did not complete (finalStatus=Faulted)" in str(exc.value)
    assert "reporter=Specify a valid value for Reporter" in str(exc.value)


# ── run_debug: completed but outputs unreadable (variables fetch failed) ─────

# Verbatim shape of the 2026-09-01 move-node/v2 payload: every element
# Completed, no `variables` key anywhere in Data.
_COMPLETED_NO_VARIABLES = (
    '{\n  "Result": "Success",\n  "Code": "FlowDebug",\n'
    '  "Data": {"jobKey": "j", "instanceId": "609c57fa", "finalStatus": "Completed",\n'
    '           "elementExecutions": [{"elementId": "end", "status": "Completed"}]},\n'
    '  "Instructions": "Debug completed with status: Completed"\n}'
)
# Shape emitted by the fixed CLI: still no `variables`, plus the structured reason.
_COMPLETED_VARIABLES_ERROR = (
    '{\n  "Result": "Success",\n  "Code": "FlowDebug",\n'
    '  "Data": {"instanceId": "609c57fa", "finalStatus": "Completed", "elementExecutions": [],\n'
    '           "variablesError": {"message": "pims API request failed: 403 Forbidden", '
    '"httpStatus": 403, "attempts": 4, "traceIds": ["t1"], '
    '"endpoint": "/api/v1/debug-instances/609c57fa/variables"}}\n}'
)
# A run whose flow declares no outputs: `variables` is PRESENT and empty. Real result.
_COMPLETED_EMPTY_VARIABLES = (
    '{\n  "Result": "Success",\n'
    '  "Data": {"finalStatus": "Completed", "variables": {"globals": {}, "elements": []}}\n}'
)
_CLI_STDERR = (
    "Polling for completion...\nStatus: Completed (9/9 elements completed)\n"
    "Fetching output variables...\n"
    "[WARN] Could not fetch variables: pims API request failed: 403 Forbidden on GET "
    "/api/v1/debug-instances/609c57fa/variables\n"
)


def test_run_debug_retries_completed_without_variables_then_returns_outputs(monkeypatch):
    """A Completed payload with no `variables` key is a failed fetch, not a
    result — retry the debug once; the second run's outputs are graded."""
    calls = _stub_debug(
        monkeypatch,
        [_cp(0, _COMPLETED_NO_VARIABLES, _CLI_STDERR), _cp(0, _COMPLETED)],
    )
    payload = run_debug()
    assert calls["n"] == 2
    assert flow_check.collect_outputs(payload) == ["Sev1"]


def test_run_debug_retries_variables_error_payload(monkeypatch):
    calls = _stub_debug(
        monkeypatch, [_cp(0, _COMPLETED_VARIABLES_ERROR), _cp(0, _COMPLETED)]
    )
    payload = run_debug()
    assert calls["n"] == 2
    assert flow_check.collect_outputs(payload) == ["Sev1"]


def test_run_debug_persistent_unreadable_outputs_fails_as_infra(monkeypatch, capsys):
    """Both attempts complete with unreadable outputs: fail with an INFRA
    message and the capture (RAW + the CLI's STDERR), never as
    'Outputs missing' — that verdict would blame the flow."""
    calls = _stub_debug(
        monkeypatch,
        [
            _cp(0, _COMPLETED_NO_VARIABLES, _CLI_STDERR),
            _cp(0, _COMPLETED_NO_VARIABLES, _CLI_STDERR),
        ],
    )
    with pytest.raises(SystemExit) as exc:
        run_debug()
    assert calls["n"] == flow_check._VARIABLES_UNREADABLE_ATTEMPTS == 2
    msg = str(exc.value)
    assert "could not be read" in msg
    assert "INFRA" in msg
    assert "Outputs missing" not in msg
    err = capsys.readouterr().err
    assert "FLOW_DEBUG_RAW_CAPTURE BEGIN" in err
    assert "STDERR (tail):" in err
    assert "Could not fetch variables" in err


def test_run_debug_does_not_retry_present_but_empty_variables(monkeypatch):
    """`variables` present and empty is a genuine 'no outputs' result — return
    it on the first attempt so the caller's assertion grades it."""
    calls = _stub_debug(monkeypatch, [_cp(0, _COMPLETED_EMPTY_VARIABLES)])
    payload = run_debug()
    assert calls["n"] == 1
    assert flow_check.collect_outputs(payload) == []


def _uipx_project(tmp_path, solution_id="79cda3cb-5a10-4f37-e091-08df08c2afbe"):
    """`uip solution init` layout: `<Sol>/<Sol>.uipx` beside `<Sol>/<Proj>/`."""
    sol = tmp_path / "Sol"
    proj = sol / "Proj"
    proj.mkdir(parents=True)
    (sol / "Sol.uipx").write_text(
        '{\n  "SolutionId": "%s",\n  "Name": "Sol",\n  "Projects": []\n}\n' % solution_id
    )
    return sol, proj


def test_run_debug_rotates_the_solution_id_on_overwrite_1001_then_imports(monkeypatch, tmp_path, capsys):
    """INTERIM (UiPath/cli#3938): the Studio Web Overwrite 400/1001 regression is
    met with ONE retry as a new import — the bundled SolutionId is rotated first."""
    sol, proj = _uipx_project(tmp_path)
    calls = _stub_debug(monkeypatch, [_cp(1, _OVERWRITE_400_1001), _cp(0, _COMPLETED)])
    monkeypatch.setattr(flow_check, "_find_project", lambda pattern: str(proj))
    payload = run_debug(retries=1)
    assert calls["n"] == 2
    assert flow_check.collect_outputs(payload) == ["Sev1"]
    text = (sol / "Sol.uipx").read_text()
    assert "79cda3cb-5a10-4f37-e091-08df08c2afbe" not in text
    assert flow_check._SOLUTION_ID_RE.search(text) is not None
    err = capsys.readouterr().err
    assert "INTERIM (UiPath/cli#3938" in err
    assert "rotated the bundled SolutionId 79cda3cb-5a10-4f37-e091-08df08c2afbe" in err
    assert "previous: 79cda3cb-5a10-4f37-e091-08df08c2afbe" in err
    # The rotated-away id is recorded beside the .uipx so cleanup_solutions.py
    # deletes the tenant solution it still names (nothing leaks).
    sidecar = sol / flow_check.ROTATED_SOLUTION_IDS_SIDECAR
    assert sidecar.read_text().splitlines() == ["79cda3cb-5a10-4f37-e091-08df08c2afbe"]


def test_cleanup_solutions_deletes_rotated_ids_from_the_sidecar(monkeypatch, tmp_path):
    """The sidecar written by the rotation is a cleanup input, not a log line."""
    import importlib.util

    sol, _ = _uipx_project(tmp_path, solution_id="11111111-1111-4111-8111-111111111111")
    (sol / flow_check.ROTATED_SOLUTION_IDS_SIDECAR).write_text(
        "22222222-2222-4222-8222-222222222222\n\n11111111-1111-4111-8111-111111111111\n"
    )
    spec = importlib.util.spec_from_file_location(
        "cleanup_solutions",
        os.path.join(os.path.dirname(flow_check.__file__), "..", "_setup", "cleanup_solutions.py"),
    )
    cleanup = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cleanup)
    deleted: list[str] = []

    def fake_run(cmd, **kwargs):
        deleted.append(cmd[3])
        return subprocess.CompletedProcess(cmd, 0, stdout="{}", stderr="")

    monkeypatch.setattr(cleanup.subprocess, "run", fake_run)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("FLOW_E2E_CLEANUP", raising=False)
    assert cleanup.main() == 0
    # current id + rotated id, each exactly once (the sidecar's duplicate of the
    # current id and its blank line are ignored)
    assert sorted(deleted) == [
        "11111111-1111-4111-8111-111111111111",
        "22222222-2222-4222-8222-222222222222",
    ]


def test_run_debug_rotates_the_solution_id_on_the_staged_overwrite_envelope(monkeypatch, tmp_path, capsys):
    """Same rotation, driven by the CLI's post-UiPath/cli#3951 envelope
    (``Context.Stage == "overwrite-solution"``, ``Context.ErrorCode == "1001"``)."""
    sol, proj = _uipx_project(tmp_path)
    calls = _stub_debug(monkeypatch, [_cp(1, _OVERWRITE_STAGED_400_1001), _cp(0, _COMPLETED)])
    monkeypatch.setattr(flow_check, "_find_project", lambda pattern: str(proj))
    payload = run_debug(retries=1)
    assert calls["n"] == 2
    assert flow_check.collect_outputs(payload) == ["Sev1"]
    text = (sol / "Sol.uipx").read_text()
    assert "79cda3cb-5a10-4f37-e091-08df08c2afbe" not in text
    assert "INTERIM (UiPath/cli#3938" in capsys.readouterr().err


def test_run_debug_rotates_only_once(monkeypatch, tmp_path):
    _, proj = _uipx_project(tmp_path)
    calls = _stub_debug(monkeypatch, [_cp(1, _OVERWRITE_400_1001), _cp(1, _OVERWRITE_400_1001)])
    monkeypatch.setattr(flow_check, "_find_project", lambda pattern: str(proj))
    with pytest.raises(SystemExit) as exc:
        run_debug(retries=1)
    assert calls["n"] == 2
    assert "Overwrite failed (400)" in str(exc.value)


def test_run_debug_does_not_rotate_on_a_content_overwrite_error(monkeypatch, tmp_path):
    """Code 20001 (2026-08-26) is the archive being wrong; rotating would hide it."""
    sol, proj = _uipx_project(tmp_path)
    calls = _stub_debug(monkeypatch, [_cp(1, _OVERWRITE_400_20001)])
    monkeypatch.setattr(flow_check, "_find_project", lambda pattern: str(proj))
    with pytest.raises(SystemExit):
        run_debug(retries=1)
    assert calls["n"] == 1
    assert "79cda3cb-5a10-4f37-e091-08df08c2afbe" in (sol / "Sol.uipx").read_text()


def test_run_debug_overwrite_1001_without_a_uipx_fails_plainly(monkeypatch, tmp_path):
    proj = tmp_path / "Proj"
    proj.mkdir()
    calls = _stub_debug(monkeypatch, [_cp(1, _OVERWRITE_400_1001)])
    monkeypatch.setattr(flow_check, "_find_project", lambda pattern: str(proj))
    with pytest.raises(SystemExit):
        run_debug(retries=1)
    assert calls["n"] == 1


def _stub_guard_debug(monkeypatch, tmp_path, results):
    sol, proj = _uipx_project(tmp_path)
    calls = _stub_debug(monkeypatch, results)
    monkeypatch.setattr(flow_check, "_find_project", lambda pattern: str(proj))
    return sol, calls


def test_guard_new_import(monkeypatch, tmp_path, capsys):
    sol, calls = _stub_guard_debug(monkeypatch, tmp_path, [_cp(1, _UPLOAD_GUARD), _cp(0, _COMPLETED)])
    payload = run_debug(retries=1)
    assert calls["n"] == 2
    assert flow_check.collect_outputs(payload) == ["Sev1"]
    text = (sol / "Sol.uipx").read_text(encoding="utf-8")
    assert "79cda3cb-5a10-4f37-e091-08df08c2afbe" not in text
    assert flow_check._SOLUTION_ID_RE.search(text) is not None
    guarded = sol / flow_check.GUARDED_SOLUTION_IDS_SIDECAR
    assert guarded.read_text(encoding="utf-8").splitlines() == ["79cda3cb-5a10-4f37-e091-08df08c2afbe"]
    assert not (sol / flow_check.ROTATED_SOLUTION_IDS_SIDECAR).exists()
    err = capsys.readouterr().err
    assert "rotated the bundled SolutionId 79cda3cb-5a10-4f37-e091-08df08c2afbe" in err
    assert "Cleanup keeps the solution 79cda3cb-5a10-4f37-e091-08df08c2afbe" in err
    assert "Upload guard: debug ran as a new import" in err
    assert "INTERIM" not in err


def test_guard_never_forces(monkeypatch, tmp_path):
    _, calls = _stub_guard_debug(
        monkeypatch, tmp_path, [_cp(1, _UPLOAD_GUARD), _cp(1, _TRANSIENT_504), _cp(0, _COMPLETED)]
    )
    run_debug()
    assert calls["n"] == 3
    assert all("--force" not in cmd for cmd in calls["cmds"])
    assert calls["cmds"][0] == calls["cmds"][1] == calls["cmds"][2]


def test_guard_one_extra_attempt(monkeypatch, tmp_path):
    """Guard, 504, 504: the run stops after three calls, the guard retry and two transient attempts."""
    _, calls = _stub_guard_debug(
        monkeypatch,
        tmp_path,
        [_cp(1, _UPLOAD_GUARD), _cp(1, _TRANSIENT_504), _cp(1, _TRANSIENT_504), _cp(0, _COMPLETED)],
    )
    with pytest.raises(SystemExit):
        run_debug()
    assert calls["n"] == 3


def test_guard_rotates_once(monkeypatch, tmp_path):
    sol, calls = _stub_guard_debug(
        monkeypatch, tmp_path, [_cp(1, _UPLOAD_GUARD), _cp(1, _UPLOAD_GUARD), _cp(0, _COMPLETED)]
    )
    with pytest.raises(SystemExit) as exc:
        run_debug(retries=1)
    assert calls["n"] == 2
    assert "confirmation_required" in str(exc.value)
    guarded = sol / flow_check.GUARDED_SOLUTION_IDS_SIDECAR
    assert len(guarded.read_text(encoding="utf-8").splitlines()) == 1


def _run_cleanup(monkeypatch, tmp_path) -> list[str]:
    """Run `_setup/cleanup_solutions.py` in `tmp_path`; return the ids it deletes."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "cleanup_solutions",
        os.path.join(os.path.dirname(flow_check.__file__), "..", "_setup", "cleanup_solutions.py"),
    )
    cleanup = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cleanup)
    deleted: list[str] = []

    def fake_run(cmd, **kwargs):
        deleted.append(cmd[3])
        return subprocess.CompletedProcess(cmd, 0, stdout="{}", stderr="")

    monkeypatch.setattr(cleanup.subprocess, "run", fake_run)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("FLOW_E2E_CLEANUP", raising=False)
    assert cleanup.main() == 0
    return deleted


def _current_id(sol) -> str:
    return flow_check._SOLUTION_ID_RE.search((sol / "Sol.uipx").read_text(encoding="utf-8")).group(2)


def test_guard_keeps_the_original(monkeypatch, tmp_path):
    """Guard, retry, cleanup: the solution the guard protected is never deleted."""
    original = "79cda3cb-5a10-4f37-e091-08df08c2afbe"
    sol, _ = _stub_guard_debug(monkeypatch, tmp_path, [_cp(1, _UPLOAD_GUARD), _cp(0, _COMPLETED)])
    run_debug(retries=1)
    imported = _current_id(sol)

    assert _run_cleanup(monkeypatch, tmp_path) == [imported]
    assert imported != original


def test_guard_cleans_own_import(monkeypatch, tmp_path):
    """A guard on a solution that an earlier rotation created sends it to cleanup."""
    original = "79cda3cb-5a10-4f37-e091-08df08c2afbe"
    sol, _ = _stub_guard_debug(monkeypatch, tmp_path, [_cp(1, _UPLOAD_GUARD), _cp(0, _COMPLETED)] * 2)
    run_debug(retries=1)
    first_import = _current_id(sol)
    run_debug(retries=1)
    second_import = _current_id(sol)

    deleted = _run_cleanup(monkeypatch, tmp_path)
    assert sorted(deleted) == sorted([first_import, second_import])
    assert original not in deleted


def test_cleanup_skips_guarded(monkeypatch, tmp_path):
    """A guarded id is kept even when another list also names it."""
    sol, _ = _uipx_project(tmp_path, solution_id="11111111-1111-4111-8111-111111111111")
    guarded = "22222222-2222-4222-8222-222222222222"
    (sol / flow_check.ROTATED_SOLUTION_IDS_SIDECAR).write_text(guarded + "\n", encoding="utf-8")
    (sol / flow_check.GUARDED_SOLUTION_IDS_SIDECAR).write_text(guarded + "\n", encoding="utf-8")

    assert _run_cleanup(monkeypatch, tmp_path) == ["11111111-1111-4111-8111-111111111111"]


def test_cleanup_guard_other_dir(monkeypatch, tmp_path):
    """A backup manifest in another directory names the guarded id, in another letter case."""
    original = "79cda3cb-5a10-4f37-e091-08df08c2afbe"
    sol, _ = _stub_guard_debug(monkeypatch, tmp_path, [_cp(1, _UPLOAD_GUARD), _cp(0, _COMPLETED)])
    run_debug(retries=1)
    backup = tmp_path / "backup"
    backup.mkdir()
    (backup / "Sol.uipx").write_text('{"SolutionId": "%s"}' % original.upper(), encoding="utf-8")
    (backup / flow_check.ROTATED_SOLUTION_IDS_SIDECAR).write_text(original + "\n", encoding="utf-8")

    assert _run_cleanup(monkeypatch, tmp_path) == [_current_id(sol)]


def test_cleanup_two_guard_lists(monkeypatch, tmp_path):
    """Two directories each hold a guarded list, and a third manifest names both ids."""
    first, second = "22222222-2222-4222-8222-222222222222", "33333333-3333-4333-8333-333333333333"
    for name, guarded in (("a", first), ("b", second)):
        directory = tmp_path / name
        directory.mkdir()
        (directory / flow_check.GUARDED_SOLUTION_IDS_SIDECAR).write_text(guarded + "\n", encoding="utf-8")
    sol, _ = _uipx_project(tmp_path, solution_id="11111111-1111-4111-8111-111111111111")
    (sol / flow_check.ROTATED_SOLUTION_IDS_SIDECAR).write_text(f"{first}\n{second}\n", encoding="utf-8")

    assert _run_cleanup(monkeypatch, tmp_path) == ["11111111-1111-4111-8111-111111111111"]


def test_cleanup_guard_unreadable(monkeypatch, tmp_path):
    """A guarded list that cannot be read leaves the protected set unknown: nothing is deleted."""
    sol, _ = _uipx_project(tmp_path, solution_id="11111111-1111-4111-8111-111111111111")
    (sol / flow_check.GUARDED_SOLUTION_IDS_SIDECAR).write_bytes(b"\xff\xfe\n")

    assert _run_cleanup(monkeypatch, tmp_path) == []


def test_overwrite_still_cleaned(monkeypatch, tmp_path):
    """The Overwrite rotation still sends the id it moved away from to cleanup."""
    original = "79cda3cb-5a10-4f37-e091-08df08c2afbe"
    sol, proj = _uipx_project(tmp_path)
    _stub_debug(monkeypatch, [_cp(1, _OVERWRITE_400_1001), _cp(0, _COMPLETED)])
    monkeypatch.setattr(flow_check, "_find_project", lambda pattern: str(proj))
    run_debug(retries=1)

    assert sorted(_run_cleanup(monkeypatch, tmp_path)) == sorted([original, _current_id(sol)])


def test_guard_without_uipx(monkeypatch, tmp_path):
    proj = tmp_path / "Proj"
    proj.mkdir()
    calls = _stub_debug(monkeypatch, [_cp(1, _UPLOAD_GUARD)])
    monkeypatch.setattr(flow_check, "_find_project", lambda pattern: str(proj))
    with pytest.raises(SystemExit) as exc:
        run_debug(retries=1)
    assert calls["n"] == 1
    assert "confirmation_required" in str(exc.value)


def test_guard_then_poll_timeout(monkeypatch, tmp_path):
    """Guard, poll timeout, success: the guard retry is not one of the poll-timeout attempts."""
    _, calls = _stub_guard_debug(
        monkeypatch, tmp_path, [_cp(1, _UPLOAD_GUARD), _cp(1, _POLL_TIMEOUT), _cp(0, _COMPLETED)]
    )
    run_debug()
    assert calls["n"] == 3


def test_guard_poll_cap(monkeypatch, tmp_path):
    """Guard, poll timeout, poll timeout: the second poll timeout stops the run."""
    _, calls = _stub_guard_debug(
        monkeypatch,
        tmp_path,
        [_cp(1, _UPLOAD_GUARD), _cp(1, _POLL_TIMEOUT), _cp(1, _POLL_TIMEOUT), _cp(0, _COMPLETED)],
    )
    with pytest.raises(SystemExit):
        run_debug(retries=3)
    assert calls["n"] == 1 + flow_check._POLL_TIMEOUT_ATTEMPTS


@pytest.mark.parametrize(
    "cp,expected",
    [
        (_cp(1, _UPLOAD_GUARD), True),
        (_cp(0, _UPLOAD_GUARD), False),
        (_cp(1, _OTHER_CONFIRMATION), False),
        (_cp(1, _UPLOAD_GUARD.replace("upload-solution", "upload-solution-staged")), False),
        (_cp(1, _UPLOAD_GUARD.replace('"ErrorCode": "confirmation_required"', '"ErrorCode": "other"')), False),
        (_cp(1, _UPLOAD_GUARD.replace('"confirmation_required"', '"other", "Detail": "confirmation_required"')), False),
        (_cp(1, _UPLOAD_STAGED_400_1001), False),
        (_cp(1, _TRANSIENT_504), False),
    ],
)
def test_is_upload_guard(cp, expected):
    assert flow_check._is_upload_guard(cp) is expected


@pytest.mark.parametrize(
    "cp,expected",
    [
        (_cp(1, _OVERWRITE_400_1001), True),
        (_cp(1, _OVERWRITE_400_20001), False),
        (_cp(0, _OVERWRITE_400_1001), False),
        (_cp(1, _TRANSIENT_504), False),
        # UiPath/cli#3951 staged envelope
        (_cp(1, _OVERWRITE_STAGED_400_1001), True),
        (_cp(1, _OVERWRITE_STAGED_400_20001), False),
        (_cp(1, _UPLOAD_STAGED_400_1001), False),
        (_cp(0, _OVERWRITE_STAGED_400_1001), False),
    ],
)
def test_is_overwrite_stuck(cp, expected):
    assert flow_check._is_overwrite_stuck(cp) is expected


def test_run_debug_unreadable_retry_does_not_burn_the_transient_budget(monkeypatch):
    """The unreadable-outputs retry is its own budget (2), independent of the
    3 attempts reserved for 5xx/RetryLater."""
    calls = _stub_debug(
        monkeypatch,
        [_cp(1, _TRANSIENT_504), _cp(0, _COMPLETED_NO_VARIABLES), _cp(0, _COMPLETED)],
    )
    payload = run_debug()
    assert calls["n"] == 3
    assert flow_check.collect_outputs(payload) == ["Sev1"]


@pytest.mark.parametrize(
    "stdout,expected",
    [
        (_COMPLETED, None),
        (_COMPLETED_EMPTY_VARIABLES, None),
        ('{"Result": "Success", "Data": {"finalStatus": "Faulted"}}', None),  # not Completed: other path
        (_COMPLETED_NO_VARIABLES, "no `variables` key"),
        (_COMPLETED_VARIABLES_ERROR, "variablesError after 4 attempt(s)"),
    ],
)
def test_variables_unreadable_classifier(stdout, expected):
    reason = flow_check._variables_unreadable(flow_check._parse_json(stdout))
    if expected is None:
        assert reason is None
    else:
        assert expected in reason


def test_capture_includes_cli_stderr_tail(capsys, _reset_debug_raw, monkeypatch):
    monkeypatch.setattr(flow_check, "_LAST_DEBUG_STDERR", _CLI_STDERR)
    flow_check._LAST_DEBUG_RAW = _COMPLETED_NO_VARIABLES
    with pytest.raises(SystemExit):
        flow_check._fail_with_capture("boom")
    err = capsys.readouterr().err
    assert "STDERR (tail): Polling for completion..." in err
    assert "Could not fetch variables" in err


# ── run_debug timeout budget + diagnostics ───────────────────────────────────
#
# Regression cover for skill-flow-wiki-pageviews: the subprocess cap fired below
# the CLI's own poll budget, SIGKILLing it mid-run, so a correct artifact scored
# 0 with nothing left to diagnose from.


def test_run_debug_passes_derived_cli_timeout(monkeypatch):
    calls = _stub_debug(monkeypatch, [_cp(0, _COMPLETED)])
    run_debug(timeout=240)
    cmd = calls["cmd"]
    assert cmd[cmd.index("--timeout") + 1] == "180"  # 240 - 60 headroom
    assert calls["timeout"] == 240


def test_run_debug_cli_timeout_never_goes_below_floor(monkeypatch):
    calls = _stub_debug(monkeypatch, [_cp(0, _COMPLETED)])
    run_debug(timeout=45)
    cmd = calls["cmd"]
    assert cmd[cmd.index("--timeout") + 1] == str(flow_check._MIN_CLI_TIMEOUT_SECONDS)


def test_run_debug_sets_uip_log_level_for_instance_id(monkeypatch):
    """The only channel that emits jobKey / instanceId / Studio Web URL."""
    monkeypatch.delenv("UIP_LOG_LEVEL", raising=False)
    calls = _stub_debug(monkeypatch, [_cp(0, _COMPLETED)])
    run_debug()
    assert calls["env"]["UIP_LOG_LEVEL"] == "info"


def test_run_debug_keeps_operator_log_level(monkeypatch):
    monkeypatch.setenv("UIP_LOG_LEVEL", "debug")
    calls = _stub_debug(monkeypatch, [_cp(0, _COMPLETED)])
    run_debug()
    assert calls["env"]["UIP_LOG_LEVEL"] == "debug"


def test_run_debug_retries_poll_timeout_then_completes(monkeypatch):
    calls = _stub_debug(monkeypatch, [_cp(1, _POLL_TIMEOUT), _cp(0, _COMPLETED)])
    payload = run_debug()
    assert calls["n"] == 2
    assert flow_check._get_ci(payload, "finalStatus") == "Completed"


def test_run_debug_caps_poll_timeout_attempts(monkeypatch):
    """Stops at _POLL_TIMEOUT_ATTEMPTS even when `retries` allows more."""
    calls = _stub_debug(monkeypatch, [_cp(1, _POLL_TIMEOUT)] * 3)
    with pytest.raises(SystemExit):
        run_debug(retries=3)
    assert calls["n"] == flow_check._POLL_TIMEOUT_ATTEMPTS == 2


# ── run_debug total-budget deadline ──────────────────────────────────────────
#
# Regression cover for skill-flow-api-workflow: `timeout` was a per-attempt cap
# while the task YAML's `timeout:` caps the whole check, so a retry ran past the
# criterion budget and the grader SIGKILLed the check mid-attempt. Nothing was
# left to diagnose from, and a gating criterion scored 0 on a live-tenant hiccup.


def test_default_budget_funds_the_poll_timeout_retry(monkeypatch):
    """Exactly two attempts plus one backoff, and not a second more."""
    assert debug_budget(timeout=240, backoff_seconds=5) == 485
    calls = _stub_debug(
        monkeypatch, [_cp(1, _POLL_TIMEOUT), _cp(0, _COMPLETED)], attempt_seconds=240
    )
    payload = run_debug(timeout=240, backoff_seconds=5)
    assert calls["caps"] == [240, 240]  # both attempts run at full length
    assert calls["clock"] == 485
    assert flow_check._get_ci(payload, "finalStatus") == "Completed"


def test_budget_for_retries_1_is_a_single_attempt(monkeypatch):
    """`retries=1` must not reserve time for a retry it will not make."""
    assert debug_budget(timeout=300, retries=1) == 300


def test_run_debug_never_exceeds_its_budget(monkeypatch):
    """The deadline beats `retries`. Only an explicit budget can cut a retry
    short, since the default is sized on `retries`."""
    calls = _stub_debug(monkeypatch, [_cp(1, _TRANSIENT_504)] * 3, attempt_seconds=200)
    with pytest.raises(SystemExit):
        run_debug(timeout=200, budget=405, retries=3, backoff_seconds=5)
    assert calls["n"] == 2  # 405 - 200 - 5 - 200 = 0 left for a third
    assert calls["clock"] <= 405


def test_default_budget_funds_every_retry_the_caller_asked_for(monkeypatch):
    """Sizing on `_POLL_TIMEOUT_ATTEMPTS` silently downgraded `retries=3` to
    two attempts for slow 5xx transients."""
    assert debug_budget(timeout=200, retries=3, backoff_seconds=5) == 610
    calls = _stub_debug(monkeypatch, [_cp(1, _TRANSIENT_504)] * 3, attempt_seconds=200)
    with pytest.raises(SystemExit):
        run_debug(timeout=200, retries=3, backoff_seconds=5)
    assert calls["n"] == 3


def test_budget_below_the_cli_floor_is_rejected(monkeypatch):
    """A budget under the floor hands the subprocess a smaller cap than the
    CLI's own `--timeout`: the #2776 SIGKILL, rebuilt from the other side."""
    calls = _stub_debug(monkeypatch, [_cp(0, _COMPLETED)])
    with pytest.raises(SystemExit, match="at or below the CLI's 30s"):
        run_debug(timeout=240, budget=25)
    assert calls["n"] == 0  # rejected before spawning anything


def test_retries_1_below_the_retry_threshold_is_allowed(monkeypatch):
    """`_MIN_RETRY_BUDGET_SECONDS` funds ANOTHER attempt, so flooring the total
    against it rejected `retries=1` budgets that only ever need one."""
    assert debug_budget(45, retries=1) < flow_check._MIN_RETRY_BUDGET_SECONDS
    calls = _stub_debug(monkeypatch, [_cp(0, _COMPLETED)])
    run_debug(timeout=45, retries=1)
    assert calls["caps"] == [45]


def test_run_debug_refuses_a_retry_it_cannot_fund(monkeypatch):
    """A budget too small for a second attempt must not start one."""
    calls = _stub_debug(monkeypatch, [_cp(1, _POLL_TIMEOUT)] * 2, attempt_seconds=180)
    with pytest.raises(SystemExit) as excinfo:
        run_debug(timeout=180, budget=240, backoff_seconds=5)
    assert calls["n"] == 1  # 240 - 180 - 5 = 55, under the 90s retry floor
    assert "could not fund another" in str(excinfo.value)


def test_run_debug_caps_the_last_attempt_at_the_remainder(monkeypatch):
    """A remainder smaller than `timeout` shrinks the attempt to fit."""
    calls = _stub_debug(
        monkeypatch, [_cp(1, _TRANSIENT_504), _cp(0, _COMPLETED)], attempt_seconds=100
    )
    run_debug(timeout=240, budget=300, backoff_seconds=5)
    assert calls["caps"] == [240, 195]  # 300 - 100 spent - 5 backoff


def test_run_debug_retry_floor_matches_the_cli_minimum():
    """The floor is the smallest attempt the CLI could actually run."""
    assert flow_check._MIN_RETRY_BUDGET_SECONDS == (
        flow_check._MIN_CLI_TIMEOUT_SECONDS + flow_check._CLI_TIMEOUT_HEADROOM_SECONDS
    )


def _subprocess_timeout(instance_id="abc-123"):
    return subprocess.TimeoutExpired(
        cmd=["uip", "maestro", "flow", "debug"],
        timeout=240,
        output=b'{"partial": true}',
        stderr=f"Debug instance created - instanceId: {instance_id}\n".encode(),
    )


def test_run_debug_retries_subprocess_timeout_then_completes(monkeypatch):
    """A SIGKILLed first attempt is flaky, not terminal: the second one grades."""
    calls = _stub_debug(monkeypatch, [_subprocess_timeout(), _cp(0, _COMPLETED)])
    payload = run_debug(timeout=240)
    assert calls["n"] == 2
    assert flow_check._get_ci(payload, "finalStatus") == "Completed"


def test_run_debug_keeps_the_richest_timeout_capture(monkeypatch):
    """A later timeout that printed nothing must not erase the instanceId an
    earlier one exposed — it is the only handle on the remote run."""
    first = _subprocess_timeout("inst-from-attempt-1")
    second = subprocess.TimeoutExpired(
        cmd=["uip", "maestro", "flow", "debug"], timeout=240, output=b"", stderr=b""
    )
    _stub_debug(monkeypatch, [first, second])
    with pytest.raises(SystemExit) as excinfo:
        run_debug(timeout=240)
    assert "inst-from-attempt-1" in str(excinfo.value)
    assert flow_check._LAST_DEBUG_RAW == '{"partial": true}'


def test_run_debug_timeout_message_counts_all_attempts(monkeypatch):
    """The two counters are distinct: a transient failure ahead of the timeouts
    raises the attempt total without spending the timeout allowance."""
    calls = _stub_debug(
        monkeypatch,
        [_cp(1, _TRANSIENT_504), _subprocess_timeout(), _subprocess_timeout()],
    )
    with pytest.raises(SystemExit) as excinfo:
        run_debug(timeout=240)
    assert calls["n"] == 3
    assert "2 subprocess timeout(s) across 3 attempt(s)" in str(excinfo.value)


def test_run_debug_refuses_a_subprocess_timeout_retry_it_cannot_fund(monkeypatch):
    """The allowance never outruns the deadline. Asserting the allowance has
    room first is what makes the budget the thing under test."""
    assert flow_check._SUBPROCESS_TIMEOUT_ATTEMPTS > 1
    calls = _stub_debug(monkeypatch, [_subprocess_timeout()] * 2, attempt_seconds=180)
    with pytest.raises(SystemExit) as excinfo:
        run_debug(timeout=180, budget=240, backoff_seconds=5)
    assert calls["n"] == 1  # 240 - 180 - 5 = 55, under the 90s retry floor
    assert "could not fund another" in str(excinfo.value)


def test_run_debug_subprocess_timeout_fails_cleanly(monkeypatch):
    """A SIGKILLed run exits as a graded FAIL carrying the partial output, not
    as an uncaught TimeoutExpired traceback — after its own allowance."""
    calls = _stub_debug(monkeypatch, [_subprocess_timeout(), _subprocess_timeout()])
    with pytest.raises(SystemExit) as excinfo:
        run_debug(timeout=240)
    assert calls["n"] == flow_check._SUBPROCESS_TIMEOUT_ATTEMPTS
    message = str(excinfo.value)
    assert "240s subprocess cap" in message
    assert "on 2 subprocess timeout(s) across 2 attempt(s)" in message
    assert "abc-123" in message  # without the instanceId the run is unrecoverable
    # The stall phase is not knowable from a SIGKILL; the tail is the evidence.
    assert "upstream of" not in message
    assert flow_check._LAST_DEBUG_RAW == '{"partial": true}'


@pytest.mark.parametrize(
    "raw,expected",
    [
        (b"bytes payload", "bytes payload"),  # TimeoutExpired hands back bytes
        ("str payload", "str payload"),  # CompletedProcess hands back str
        (None, ""),
        (b"\xff\xfe bad utf8", "�� bad utf8"),
    ],
)
def test_as_text_decodes_defensively(raw, expected):
    assert flow_check._as_text(raw) == expected


def test_retries_zero_runs_one_attempt_not_none(monkeypatch):
    """`debug_budget` prices `max(1, retries)`, so the loop must make that many.
    `range(0)` left `r` unbound and crashed with UnboundLocalError instead of
    grading the criterion (found by Copilot review)."""
    assert debug_budget(240, retries=0) == 240
    calls = _stub_debug(monkeypatch, [_cp(0, _COMPLETED)])
    payload = run_debug(retries=0)
    assert calls["n"] == 1
    assert flow_check._get_ci(payload, "finalStatus") == "Completed"


def test_timeout_at_or_below_the_cli_minimum_is_rejected(monkeypatch):
    """The aggregate floor guards a fundable retry; this one guards the invariant
    that the subprocess outlives the CLI's own `--timeout`. `timeout=20,
    retries=10` clears the first and still SIGKILLs the CLI mid-poll."""
    assert debug_budget(20, retries=10) >= flow_check._MIN_RETRY_BUDGET_SECONDS
    calls = _stub_debug(monkeypatch, [_cp(0, _COMPLETED)])
    with pytest.raises(SystemExit, match="at or below the CLI's 30s"):
        run_debug(timeout=20, retries=10)
    assert calls["n"] == 0


def test_first_attempt_cap_must_strictly_outlive_the_cli(monkeypatch):
    """An integer budget floors one second short, so `budget=31` yields a 30s
    cap against a 30s CLI timeout: no room for the CLI to report first."""
    calls = _stub_debug(monkeypatch, [_cp(0, _COMPLETED)])
    with pytest.raises(SystemExit, match="cap its first attempt at 30s"):
        run_debug(timeout=240, budget=31)
    assert calls["n"] == 0
    run_debug(timeout=240, budget=32)  # one more second is enough


@pytest.mark.parametrize("seed", range(25))
def test_run_debug_invariants_under_random_schedules(seed, monkeypatch):
    """Random (timeout, budget, retries, backoff) against random attempt
    durations and outcomes. Three invariants, none of which held by inspection
    alone: the call never outlives its budget, every attempt gets a positive cap
    that strictly outlives the CLI's own timeout, and nothing escapes as a crash
    rather than a graded failure."""
    import random

    rng = random.Random(seed)
    timeout = rng.choice([31, 45, 120, 180, 240, 480, 840])
    retries = rng.choice([1, 2, 3, 5])
    backoff = rng.choice([0, 1, 2.5, 5.0])
    budget = rng.choice(
        [None, None, debug_budget(timeout, retries, backoff), timeout + 60, 5000]
    )
    outs = [rng.choice([_COMPLETED, _POLL_TIMEOUT, _TRANSIENT_504]) for _ in range(10)]
    spend = [rng.choice([1, timeout // 2, timeout, timeout * 3]) for _ in range(10)]

    clock, caps, n = [0.0], [], [0]
    monkeypatch.setattr(flow_check, "_find_project", lambda pattern: "/tmp/proj")
    monkeypatch.setattr(flow_check.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(flow_check.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s))

    def fake_run(cmd, **kwargs):
        cap = kwargs["timeout"]
        caps.append((cap, int(cmd[cmd.index("--timeout") + 1])))
        i = n[0]
        n[0] += 1
        clock[0] += min(spend[i % 10], cap)
        return _cp(0 if outs[i % 10] is _COMPLETED else 1, outs[i % 10])

    monkeypatch.setattr(flow_check.subprocess, "run", fake_run)
    try:
        run_debug(timeout=timeout, budget=budget, retries=retries, backoff_seconds=backoff)
    except SystemExit:
        pass  # a graded failure is a valid outcome; a crash is not

    granted = budget if budget is not None else debug_budget(timeout, retries, backoff)
    assert clock[0] <= granted, f"spent {clock[0]}s of a {granted}s budget"
    for cap, cli in caps:
        assert cap > 0, f"non-positive subprocess cap {cap}"
        assert cli < cap, f"CLI timeout {cli} does not fit inside the {cap}s cap"


# ── assert_output_not_serialized_object ──────────────────────────────────────
# The 2026-09-23 v2 debug (skill-flow-devcon-billing-resolution-writer, cmd 23):
# the inline agent packed its whole answer into `body`.
_PACKED_BODY = (
    '{"subject":"Resolution for Invoice INV-2026-0042","body":"Dear Acme Industries,'
    '\\n\\nThank you for your patience while we reviewed your billing dispute. We have '
    'completed our review of invoice INV-2026-0042 and approved a credit in the amount '
    'of $125.50.\\n\\nBest regards,\\nBilling Support"}'
)
# The 2026-08-31_06 mirror image: the JSON landed in `subject`.
_PACKED_SUBJECT = (
    '{"subject":"Resolution for Invoice MCS-2026-04872","body":"Dear Northwind Traders,'
    '\\n\\nWe approved a credit of $1,610."}'
)
_PLAIN_BODY = (
    "Dear Acme Industries,\n\nWe have completed our review of invoice INV-2026-0042 "
    "and approved a credit of $125.50.\n\nBest regards,\nBilling Support"
)


def _named_globals(**globals_):
    return {"variables": {"globals": dict(globals_)}}


def test_assert_output_not_serialized_object_packed_body():
    payload = _named_globals(emailSubject="Billing dispute resolution email drafted", emailBody=_PACKED_BODY)
    with pytest.raises(SystemExit) as exc:
        flow_check.assert_output_not_serialized_object(payload, "emailBody")
    assert "emailBody is a serialized JSON object (keys: subject, body)" in str(exc.value)


def test_assert_output_not_serialized_object_packed_subject():
    payload = _named_globals(emailSubject=_PACKED_SUBJECT, emailBody="Completed drafting the email as JSON.")
    with pytest.raises(SystemExit) as exc:
        flow_check.assert_output_not_serialized_object(payload, "emailSubject")
    assert "emailSubject is a serialized JSON object" in str(exc.value)


def test_assert_output_not_serialized_object_fenced_and_array():
    fenced = _named_globals(emailBody="```json\n" + _PACKED_BODY + "\n```")
    with pytest.raises(SystemExit, match="serialized JSON object"):
        flow_check.assert_output_not_serialized_object(fenced, "emailBody")
    array = _named_globals(emailBody='[{"subject":"x","body":"y"}]')
    with pytest.raises(SystemExit, match="serialized JSON array"):
        flow_check.assert_output_not_serialized_object(array, "emailBody")


def test_assert_output_not_serialized_object_reads_the_typed_array_shape():
    payload = {"variables": {"globalVariables": [{"id": "emailBody", "value": _PACKED_BODY}]}}
    with pytest.raises(SystemExit, match="serialized JSON object"):
        flow_check.assert_output_not_serialized_object(payload, "emailBody")


def test_assert_output_not_serialized_object_plain_prose():
    payload = _named_globals(emailSubject="Resolution for Invoice INV-2026-0042", emailBody=_PLAIN_BODY)
    flow_check.assert_output_not_serialized_object(payload, "emailSubject")
    flow_check.assert_output_not_serialized_object(payload, "emailBody")


def test_assert_output_not_serialized_object_structured_value():
    """A whole agent-output object (or array) mapped into the text field fails too."""
    for value in ({"subject": "Resolution", "body": "Dear Acme"}, [{"body": "Dear Acme"}]):
        with pytest.raises(SystemExit):
            flow_check.assert_output_not_serialized_object(_named_globals(emailBody=value), "emailBody")


def test_named_global_reads_globals_then_global_variables():
    assert flow_check._named_global(_named_globals(emailBody="x"), "EMAILBODY")[0] == "x"
    payload = {"variables": {"globals": {}, "globalVariables": [{"id": "emailBody", "value": "y"}]}}
    assert flow_check._named_global(payload, "emailBody")[0] == "y"
    assert flow_check._named_global({}, "emailBody") == (None, {})


def test_assert_output_not_serialized_object_braces_in_prose():
    for text in ("Credit {INV-1} issued.", "{Dear customer} we approved it", '"just a quoted string"', "42"):
        flow_check.assert_output_not_serialized_object(_named_globals(emailBody=text), "emailBody")
