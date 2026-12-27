"""Unit tests for the offline helpers in bpmn_live."""

from __future__ import annotations

import ast
import glob
import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpmn_live  # noqa: E402
import pytest  # noqa: E402

PROCESS = f"""
<bpmn:process xmlns:bpmn="{bpmn_live.BPMN_NS}" xmlns:uipath="{bpmn_live.UIPATH_NS}" id="Process_1">
  <bpmn:extensionElements>
    <uipath:variables version="v1">
      <uipath:input id="input_Var_Invoice" name="invoiceNumber" type="string" elementId="Start_1" />
      <uipath:inputOutput id="Var_Invoice" name="invoiceNumber" type="string" elementId="Process_1" />
      <uipath:output id="output_Var_Total" name="total" type="number" elementId="End_1" />
    </uipath:variables>
  </bpmn:extensionElements>
  <bpmn:startEvent id="Start_1">
    <bpmn:extensionElements>
      <uipath:mapping version="v1">
        <uipath:output name="invoiceNumber" var="Var_Invoice" source="=vars.input_Var_Invoice" />
      </uipath:mapping>
    </bpmn:extensionElements>
  </bpmn:startEvent>
  <bpmn:sendTask id="Task_1">
    <bpmn:extensionElements>
      <uipath:activity version="v1">
        <uipath:input name="body" type="json" target="body"><![CDATA[{{}}]]></uipath:input>
      </uipath:activity>
    </bpmn:extensionElements>
  </bpmn:sendTask>
</bpmn:process>
"""

VARIABLES = {
    "Variables": [
        {
            "ParentElementId": None,
            "Globals": {
                "input_Var_Invoice": "MCS-1",
                "Var_Invoice": "MCS-1",
                "output_Var_Total": 8,
            },
            "Elements": [
                {"ElementId": "Start_1", "Outputs": {"invoiceNumber": "MCS-1"}},
                {"ElementId": "Task_1", "Outputs": {"response": {"rows": [{"id": "r1"}]}}},
            ],
        }
    ]
}


def test_input_echo_ids_covers_the_input_its_copy_and_the_start() -> None:
    ids = bpmn_live.input_echo_ids(ET.fromstring(PROCESS))
    assert {"input_Var_Invoice", "invoiceNumber", "Var_Invoice", "Start_1"} <= ids
    assert "output_Var_Total" not in ids
    assert "Task_1" not in ids


def test_output_leaves_skips_input_echoes() -> None:
    skip = bpmn_live.input_echo_ids(ET.fromstring(PROCESS))
    assert bpmn_live.output_leaves(VARIABLES, skip) == [8, "r1"]
    assert "MCS-1" in bpmn_live.output_leaves(VARIABLES)


def test_input_echo_ids_follows_copies_through_any_element() -> None:
    process = PROCESS.replace(
        "<bpmn:sendTask id=\"Task_1\">",
        "<bpmn:task id=\"Task_Copy\"><bpmn:extensionElements><uipath:mapping version=\"v1\">"
        "<uipath:output name=\"work\" var=\"Var_Work\" source=\"=vars.Var_Invoice\" />"
        "</uipath:mapping></bpmn:extensionElements></bpmn:task>"
        "<bpmn:sendTask id=\"Task_1\">",
    )
    ids = bpmn_live.input_echo_ids(ET.fromstring(process))
    assert {"Var_Work", "work"} <= ids
    assert "Task_Copy" not in ids


def _evidence(incidents) -> bpmn_live.DebugEvidence:
    return bpmn_live.DebugEvidence(VARIABLES, "", incidents, incidents)


def test_require_clean_run_accepts_a_completed_run() -> None:
    assert bpmn_live.require_clean_run({"FinalStatus": "Completed"}, _evidence([])) == "Completed"


@pytest.mark.parametrize(
    "debug_data, incidents, message",
    [
        ({"FinalStatus": "Faulted"}, [], "final status was 'Faulted'"),
        ({"FinalStatus": "Completed"}, [{"Code": 102010}], "unexpected incidents"),
        ({"FinalStatus": "Completed"}, None, "unknown shape"),
    ],
)
def test_require_clean_run_rejects(debug_data, incidents, message) -> None:
    with pytest.raises(bpmn_live.CheckFailure, match=message):
        bpmn_live.require_clean_run(debug_data, _evidence(incidents))


CONNECTOR_PROCESS = f"""
<bpmn:process xmlns:bpmn="{bpmn_live.BPMN_NS}" xmlns:uipath="{bpmn_live.UIPATH_NS}" id="Process_1">
  <bpmn:sendTask id="Task_Send">
    <bpmn:extensionElements>
      <uipath:activity version="v1">
        <uipath:context>
          <uipath:input name="connectorKey" value="uipath-salesforce-slack" />
          <uipath:input name="path" value="/send_message_to_channel_v2" />
          <uipath:input name="objectName" value="send_message_to_channel_v2" />
        </uipath:context>
      </uipath:activity>
    </bpmn:extensionElements>
  </bpmn:sendTask>
</bpmn:process>
"""


def test_index_runtime_connectors_keys_carry_key_path_and_object() -> None:
    connectors = bpmn_live.index_runtime_connectors(ET.fromstring(CONNECTOR_PROCESS))
    assert connectors == {
        ("uipath-salesforce-slack", "/send_message_to_channel_v2", "send_message_to_channel_v2"): ("Task_Send",)
    }


def _connector_unpacks(tree: ast.AST) -> list[tuple[int, int]]:
    """(line, arity) of every `for (...), ids in <x>.items()` over a name
    bound to index_runtime_connectors(...)."""
    bound = {
        target.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        and isinstance(node.value, ast.Call)
        and getattr(node.value.func, "id", getattr(node.value.func, "attr", None)) == "index_runtime_connectors"
        for target in node.targets
        if isinstance(target, ast.Name)
    }
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.For, ast.comprehension)):
            continue
        source = node.iter
        if not (
            isinstance(source, ast.Call)
            and isinstance(source.func, ast.Attribute)
            and source.func.attr == "items"
            and isinstance(source.func.value, ast.Name)
            and source.func.value.id in bound
        ):
            continue
        target = node.target
        if isinstance(target, ast.Tuple) and isinstance(target.elts[0], ast.Tuple):
            found.append((target.lineno, len(target.elts[0].elts)))
    return found


@pytest.mark.parametrize(
    "script",
    sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "check_*.py"))),
    ids=os.path.basename,
)
def test_graders_unpack_the_full_connector_key(script: str) -> None:
    tree = ast.parse(Path(script).read_text(encoding="utf-8"))
    bad = [line for line, arity in _connector_unpacks(tree) if arity != 3]
    assert not bad, f"{os.path.basename(script)} unpacks index_runtime_connectors keys at lines {bad}"


# Verbatim from skill-bpmn-jira-get-issue 2026-10-09 (debug.log).
_POLL_504 = (
    '{\n  "Result": "Failure",\n'
    '  "Message": "Failed during poll-instance-status: 504 Gateway Timeout on GET '
    '/api/v1/debug-instances/6f191201-0305-4665-974e-41c09fd36288/element-executions",\n'
    '  "Instructions": "Check authentication and parameters",\n'
    '  "ErrorCode": "unknown_error",\n  "Retry": "RetryWillNotFix"\n}'
)
_COMPLETED = '{"Result": "Success", "Data": {"InstanceId": "i-1", "finalStatus": "Completed"}}'
_BAD_INPUT = '{"Result": "Failure", "ErrorCode": "invalid_argument", "Retry": "RetryWillNotFix"}'


def _stub_debug(monkeypatch, outputs: list[tuple[int, str]]) -> dict:
    calls = {"n": 0}

    def fake_run_cli(arguments, *, timeout, log_file=None):
        code, out = outputs[calls["n"]]
        calls["n"] += 1
        return subprocess.CompletedProcess(arguments, code, out, "")

    monkeypatch.setattr(bpmn_live, "run_cli", fake_run_cli)
    monkeypatch.setattr(bpmn_live.time, "sleep", lambda _seconds: None)
    return calls


def test_run_debug_retries_a_poll_5xx_when_asked(monkeypatch, tmp_path) -> None:
    calls = _stub_debug(monkeypatch, [(1, _POLL_504), (0, _COMPLETED)])
    _, instance_id = bpmn_live.run_debug(
        tmp_path, {}, None, retry=bpmn_live.DebugRetry.TRANSIENT
    )
    assert instance_id == "i-1"
    assert calls["n"] == 2


def test_run_debug_is_single_shot_by_default(monkeypatch, tmp_path) -> None:
    calls = _stub_debug(monkeypatch, [(1, _POLL_504), (0, _COMPLETED)])
    with pytest.raises(bpmn_live.CheckFailure, match="504 Gateway Timeout"):
        bpmn_live.run_debug(tmp_path, {}, None)
    assert calls["n"] == 1


def test_run_debug_does_not_retry_a_real_failure(monkeypatch, tmp_path) -> None:
    calls = _stub_debug(monkeypatch, [(1, _BAD_INPUT), (0, _COMPLETED)])
    with pytest.raises(bpmn_live.CheckFailure):
        bpmn_live.run_debug(tmp_path, {}, None, retry=bpmn_live.DebugRetry.TRANSIENT)
    assert calls["n"] == 1


def test_run_debug_stops_retrying_when_the_deadline_cannot_fund_another(
    monkeypatch, tmp_path
) -> None:
    calls = _stub_debug(monkeypatch, [(1, _POLL_504), (0, _COMPLETED)])
    with pytest.raises(bpmn_live.CheckFailure, match="504 Gateway Timeout"):
        bpmn_live.run_debug(tmp_path, {}, None, timeout=30, retry=bpmn_live.DebugRetry.TRANSIENT)
    assert calls["n"] == 1


def test_run_debug_caps_retries_on_a_persistent_poll_5xx(monkeypatch, tmp_path) -> None:
    calls = _stub_debug(monkeypatch, [(1, _POLL_504)] * 5)
    with pytest.raises(bpmn_live.CheckFailure, match="504 Gateway Timeout"):
        bpmn_live.run_debug(tmp_path, {}, None, retry=bpmn_live.DebugRetry.TRANSIENT)
    assert calls["n"] == 2


def test_import_exact_imports_from_the_solution_dir_without_flags(
    monkeypatch, tmp_path
) -> None:
    project = tmp_path / "Proj"
    project.mkdir()
    bpmn = project / "p.bpmn"
    bpmn.write_text("<x/>")
    solution = tmp_path / "Sol"
    calls = []

    def fake_run_cli(arguments, *, timeout, log_file=None, cwd=None):
        calls.append((arguments, cwd))
        if arguments[2] == "init":
            solution.mkdir()
            (solution / "Sol.uipx").write_text("{}")
        if arguments[3:4] == ["import"]:
            (solution / "Proj").mkdir()
            (solution / "Proj" / "p.bpmn").write_text("<x/>")
        return subprocess.CompletedProcess(arguments, 0, '{"Result": "Success", "Data": {}}', "")

    monkeypatch.setattr(bpmn_live, "run_cli", fake_run_cli)
    bpmn_live.import_exact(bpmn, project, solution)

    arguments, cwd = calls[-1]
    assert arguments[-1] == str(project.resolve())
    assert "--solution-file" not in arguments
    assert cwd == solution


def test_import_exact_never_copies_the_run_directory_into_itself(monkeypatch, tmp_path) -> None:
    """The process sits in the workspace itself, which also holds the solution the grader makes."""
    bpmn = tmp_path / "Proj.bpmn"
    bpmn.write_text("<x/>")
    (tmp_path / "project.uiproj").write_text("{}")
    solution = tmp_path / "live" / "Sol"

    def fake_run_cli(arguments, *, timeout, log_file=None, cwd=None):
        if arguments[2] == "init":
            solution.mkdir()
            (solution / "Sol.uipx").write_text("{}")
        else:
            source = Path(arguments[-1])
            assert source not in solution.resolve().parents
            assert sorted(f.name for f in source.iterdir()) == ["Proj.bpmn", "project.uiproj"]
            shutil.copytree(source, solution / source.name)
        return subprocess.CompletedProcess(arguments, 0, '{"Result": "Success", "Data": {}}', "")

    monkeypatch.setattr(bpmn_live, "run_cli", fake_run_cli)
    assert bpmn_live.import_exact(bpmn, tmp_path, solution) == solution / "Proj"


def _rule_process(*, task_name: str = "Rate", script: str, documentation: str = "") -> str:
    return f"""<bpmn:definitions xmlns:bpmn="{bpmn_live.BPMN_NS}" xmlns:uipath="{bpmn_live.UIPATH_NS}">
  <bpmn:process id="Process_1">
    <bpmn:scriptTask id="Task_1" name="{task_name}">
      <bpmn:documentation>{documentation}</bpmn:documentation>
      <bpmn:script><![CDATA[{script}]]></bpmn:script>
    </bpmn:scriptTask>
  </bpmn:process>
</bpmn:definitions>"""


CLASSIFYING_SCRIPT = 'return vars.down ? (vars.workaround ? "Sev2" : "Sev1") : "Sev3";'


def test_assert_rule_encoded_accepts_a_script_that_names_every_severity() -> None:
    bpmn_live.assert_rule_encoded(_rule_process(script=CLASSIFYING_SCRIPT))


def test_assert_rule_encoded_matches_severities_case_insensitively() -> None:
    bpmn_live.assert_rule_encoded(_rule_process(script='return vars.a ? "sev1" : vars.b ? "SEV2" : "sev3";'))


def test_assert_rule_encoded_accepts_severities_in_uipath_values() -> None:
    text = f"""<bpmn:definitions xmlns:bpmn="{bpmn_live.BPMN_NS}" xmlns:uipath="{bpmn_live.UIPATH_NS}">
  <bpmn:process id="Process_1">
    <bpmn:task id="Task_1"><bpmn:extensionElements><uipath:mapping version="v1">
      <uipath:output name="severity" var="v" source='=vars.down ? "Sev2" : "Sev3"' />
      <uipath:input name="level" value="Sev1" />
    </uipath:mapping></bpmn:extensionElements></bpmn:task>
  </bpmn:process>
</bpmn:definitions>"""
    bpmn_live.assert_rule_encoded(text)


def test_assert_rule_encoded_ignores_names_and_documentation() -> None:
    text = _rule_process(
        task_name="Rate Sev1 or Sev2 or Sev3",
        script='return "Sev1";',
        documentation="Sev1, Sev2 and Sev3",
    )
    with pytest.raises(bpmn_live.CheckFailure, match="never names"):
        bpmn_live.assert_rule_encoded(text)


@pytest.mark.parametrize(
    "script",
    [
        '// Sev2 Sev3\nreturn {severity: "Sev1"};',
        '/* Sev2 Sev3 */ return {severity: "Sev1"};',
        'return "Sev1"; // Sev2\n/* Sev3 */',
    ],
)
def test_assert_rule_encoded_ignores_names_in_comments(script: str) -> None:
    with pytest.raises(bpmn_live.CheckFailure, match="never names"):
        bpmn_live.assert_rule_encoded(_rule_process(script=script))


def test_assert_rule_encoded_keeps_comment_markers_inside_strings() -> None:
    script = 'var u = "http://x"; return vars.down ? (vars.workaround ? "Sev2" : "Sev1") : "Sev3"; // done'
    bpmn_live.assert_rule_encoded(_rule_process(script=script))
    bpmn_live.assert_rule_encoded(_rule_process(script='var a = "//"; var b = "/*"; return ["Sev1", "Sev2", "Sev3"];'))


def test_assert_rule_encoded_reports_the_missing_severities() -> None:
    with pytest.raises(bpmn_live.CheckFailure, match=r"\['Sev2', 'Sev3'\]"):
        bpmn_live.assert_rule_encoded(_rule_process(script='return "Sev1";'))


def test_assert_rule_encoded_rejects_malformed_xml() -> None:
    with pytest.raises(bpmn_live.CheckFailure, match="not well-formed"):
        bpmn_live.assert_rule_encoded("<bpmn:definitions")


@pytest.mark.parametrize(
    "value, expected",
    [("Yes", True), (" TRUE ", True), ("no", False), ("False", False), (True, True), (False, False)],
)
def test_norm_value_reads_boolean_words(value, expected) -> None:
    assert bpmn_live.norm_value(value) is expected


@pytest.mark.parametrize("number", [0, 1, 1.0, 0.0])
@pytest.mark.parametrize("boolean", [True, False])
def test_norm_value_keeps_numbers_apart_from_booleans(number, boolean) -> None:
    assert bpmn_live.norm_value(number) != bpmn_live.norm_value(boolean)


def _ok(data) -> str:
    return json.dumps({"Result": "Success", "Data": data})


_FOLDER = _ok({"Key": "fk"})
_ONE_PROCESS = _ok([{"Name": "P", "ProcessKey": "P.pk", "ProcessVersion": "1.0.1", "ReleaseKey": "rk", "FeedId": "feed"}])
_STARTED = _ok({"jobKey": "jk", "state": "Pending"})


def _job(state: str) -> str:
    return _ok({"Key": "jk", "State": state, "CreationTime": "2026-01-01T00:00:00.000Z", "Info": "x"})


def _stub_deployed(monkeypatch, outputs: list[tuple[int, str]]) -> list[list[str]]:
    seen: list[list[str]] = []

    def fake_run_cli(arguments, *, timeout, log_file=None):
        code, out = outputs[len(seen)]
        seen.append(arguments)
        return subprocess.CompletedProcess(arguments, code, out, "")

    monkeypatch.setattr(bpmn_live, "run_cli", fake_run_cli)
    monkeypatch.setattr(bpmn_live.time, "sleep", lambda _seconds: None)
    return seen


def test_run_deployed_starts_the_listed_release_and_waits(monkeypatch, tmp_path) -> None:
    seen = _stub_deployed(
        monkeypatch,
        [(0, _FOLDER), (0, _ONE_PROCESS), (0, _STARTED), (0, _job("Running")), (1, _POLL_504), (0, _job("Successful"))],
    )
    run_data, instance_id, folder_key = bpmn_live.run_deployed("Shared/x", {"a": 1}, tmp_path / "run.log")
    assert (instance_id, folder_key) == ("jk", "fk")
    assert run_data["FinalStatus"] == "Successful"
    assert run_data["CreationTime"] == "2026-01-01T00:00:00.000Z"
    run = seen[2]
    assert run[:6] == ["uip", "maestro", "bpmn", "process", "run", "P.pk:1.0.1"]
    assert run[run.index("--release-key") + 1] == "rk"
    assert run[run.index("--feed-id") + 1] == "feed"
    assert run[run.index("--inputs") + 1] == '{"a":1}'
    assert "jk: Successful" in (tmp_path / "run.log").read_text()


def test_run_deployed_refuses_an_ambiguous_folder(monkeypatch, tmp_path) -> None:
    two = _ok([{"Name": "P"}, {"Name": "Q"}])
    _stub_deployed(monkeypatch, [(0, _FOLDER), (0, two)])
    with pytest.raises(bpmn_live.CheckFailure, match="one Maestro process"):
        bpmn_live.run_deployed("Shared/x", {}, None)


def test_run_deployed_gives_up_after_repeated_poll_failures(monkeypatch, tmp_path) -> None:
    failures = [(1, _POLL_504)] * bpmn_live.DEPLOYED_MAX_FAILED_POLLS
    seen = _stub_deployed(monkeypatch, [(0, _FOLDER), (0, _ONE_PROCESS), (0, _STARTED), *failures])
    with pytest.raises(bpmn_live.CheckFailure, match="504"):
        bpmn_live.run_deployed("Shared/x", {}, None)
    assert len(seen) == 3 + bpmn_live.DEPLOYED_MAX_FAILED_POLLS


def test_instance_commands_address_debug_and_deployed_instances() -> None:
    assert bpmn_live._instance_command("incidents", "i", None)[3] == "debug-instance"
    assert bpmn_live._instance_command("incidents", "i", "fk")[3:] == ["instances", "incidents", "i", "-f", "fk"]


def test_fetch_element_executions_reads_the_deployed_instance(monkeypatch) -> None:
    seen = _stub_deployed(monkeypatch, [(0, _ok({"ElementExecutions": [{"ElementId": "x"}]}))])
    assert bpmn_live.fetch_element_executions("i", "fk") == [{"ElementId": "x"}]
    assert seen[0][3:] == ["instances", "element-executions", "i", "-f", "fk"]
