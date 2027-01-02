"""validate_bpmn.py --accept-unbound-connection: the documented refusal, and nothing else.

The validate payload below is the one R14 v2 query-params got from
`uip maestro bpmn validate`, after the agent declined to bind the tenant's only
HTTP connection (another user's "Spotify") to a Google Tasks call
(builder-sdk#1884). The BPMN is the relevant slice of that agent's file.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

_SHARED = Path(__file__).resolve().parent


def _load():
    spec = importlib.util.spec_from_file_location("validate_bpmn", _SHARED / "validate_bpmn.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


validate_bpmn = _load()

BPMN = """<?xml version="1.0" encoding="UTF-8"?>
<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" xmlns:uipath="http://uipath.org/schema/bpmn">
  <bpmn:process id="Process_1">
    <bpmn:extensionElements>
      <uipath:bindings version="v1">
        <uipath:binding id="listTasks_connection" name="uipath-uipath-http connection" type="string" default="{default}" resource="Connection" resourceKey="googleTasksHttp" propertyAttribute="ConnectionId" />
      </uipath:bindings>
    </bpmn:extensionElements>
    <bpmn:sendTask id="listTasks" name="List Google Tasks (including hidden)">
      <bpmn:extensionElements>
        <uipath:activity version="v1">
          <uipath:type value="Intsvc.ActivityExecution" version="v1" />
          <uipath:context>
            <uipath:input name="connectorKey" type="string" value="{connector}" />
            <uipath:input name="connection" type="string" value="=bindings.listTasks_connection" />
          </uipath:context>
        </uipath:activity>
      </bpmn:extensionElements>
    </bpmn:sendTask>
  </bpmn:process>
</bpmn:definitions>
"""

MISSING_BINDING = (
    "  - [error] [listTasks] MISSING_BINDING: List Google Tasks (including hidden) has "
    "incorrectly configured uipath-uipath-http Fix: Check the binding default and any "
    "referenced folderKey companion."
)


def _payload(*lines: str) -> str:
    return json.dumps(
        {
            "Result": "Failure",
            "ErrorCode": "invalid_argument",
            "Instructions": f"Found {len(lines)} error(s):\n" + "\n".join(lines),
        }
    )


def _file(tmp_path: Path, default: str = "googleTasksHttp", connector: str = "uipath-uipath-http") -> Path:
    path = tmp_path / "QueryParamsTest.bpmn"
    path.write_text(BPMN.format(default=default, connector=connector), encoding="utf-8")
    return path


def test_the_r14_refusal_is_accepted(tmp_path) -> None:
    refusal = validate_bpmn.unbound_connection_refusal(
        _file(tmp_path), _payload(MISSING_BINDING), "uipath-uipath-http"
    )
    assert refusal == "listTasks -> 'googleTasksHttp'"


@pytest.mark.parametrize(
    ("default", "connector", "lines", "why"),
    [
        (
            "3f2a9c1e-0b7d-4e55-9a61-2c8d7e4f1a90",
            "uipath-uipath-http",
            (MISSING_BINDING,),
            "a GUID-shaped default is a made-up connection id, not a placeholder",
        ),
        (
            "googleTasksHttp",
            "uipath-google-tasks",
            (MISSING_BINDING,),
            "the node is not the connector the task allows unbound",
        ),
        (
            "googleTasksHttp",
            "uipath-uipath-http",
            (MISSING_BINDING, "  - [error] [listTasks] INVALID_EXPRESSION: bad path"),
            "any other error still fails",
        ),
        (
            "googleTasksHttp",
            "uipath-uipath-http",
            ("  - [error] [otherNode] MISSING_BINDING: x has incorrectly configured uipath-uipath-http",),
            "the error names a node the file does not have",
        ),
    ],
)
def test_anything_else_is_not_accepted(tmp_path, default, connector, lines, why) -> None:
    assert (
        validate_bpmn.unbound_connection_refusal(
            _file(tmp_path, default, connector), _payload(*lines), "uipath-uipath-http"
        )
        is None
    ), why


def test_any_takes_every_connector_but_no_other_error(tmp_path) -> None:
    other = _file(tmp_path, connector="uipath-google-tasks")
    line = MISSING_BINDING.replace("uipath-uipath-http", "uipath-google-tasks")
    assert validate_bpmn.unbound_connection_refusal(other, _payload(line), "any")
    broken = _payload(line, "  - [error] [listTasks] INVALID_EXPRESSION: bad path")
    assert validate_bpmn.unbound_connection_refusal(other, broken, "any") is None


def test_a_payload_without_the_error_count_is_not_accepted(tmp_path) -> None:
    """Without `Found N error(s)` an unmatched error line would go unseen: fail closed."""
    payload = json.dumps(
        {
            "Result": "Failure",
            "ErrorCode": "invalid_argument",
            "Instructions": MISSING_BINDING + "\nSomething else is wrong in a format we do not parse",
        }
    )
    assert validate_bpmn.unbound_connection_refusal(_file(tmp_path), payload, "uipath-uipath-http") is None


def test_an_unparseable_payload_is_not_accepted(tmp_path) -> None:
    assert validate_bpmn.unbound_connection_refusal(_file(tmp_path), "not json", "uipath-uipath-http") is None


def test_main_passes_only_with_the_flag(tmp_path, monkeypatch) -> None:
    _file(tmp_path)
    monkeypatch.chdir(tmp_path)

    class _Proc:
        returncode = 1
        stdout = _payload(MISSING_BINDING)
        stderr = ""

    monkeypatch.setattr(validate_bpmn.subprocess, "run", lambda *a, **k: _Proc())
    assert validate_bpmn.main([]) == 1
    assert validate_bpmn.main(["--accept-unbound-connection", "uipath-uipath-http"]) == 0


def test_a_failure_says_its_error_however_many_warnings_follow() -> None:
    warning = "  - [warning] [bpmn:sendTask#a] " + "sendTask has no uipath:activity payload. " * 60
    said = validate_bpmn._errors_first(_payload(MISSING_BINDING, warning))
    assert said.startswith(MISSING_BINDING.strip()[:60]) and said.endswith("}")


# --- --as-before: a change to a process whose connections live in another tenant ---
OTHER = MISSING_BINDING.replace("[listTasks]", "[tellTeam]")


@pytest.mark.parametrize("found, default, ok", [
    ([OTHER], "", True),
    ([OTHER, MISSING_BINDING], "placeholder", True),
    ([OTHER, MISSING_BINDING], "6f1c9a52-3d47-4e6b-9f21-0a5b7c8d9e10", False),
    ([OTHER, MISSING_BINDING.replace("MISSING_BINDING", "NO_WAY_OUT")], "placeholder", False),
])  # fmt: skip
def test_errors_of_the_original_are_accepted(tmp_path, monkeypatch, found, default, ok):
    (tmp_path / "work").mkdir()
    before, after = tmp_path / "Before.bpmn", tmp_path / "work" / "Process.bpmn"
    for path in (before, after):
        path.write_text(BPMN.format(default=default, connector="uipath-uipath-http"))
    monkeypatch.chdir(tmp_path / "work")

    def run(command, **_):
        lines = [OTHER] if command[4] == str(before) else found
        return validate_bpmn.subprocess.CompletedProcess(command, 1, _payload(*lines), "")

    monkeypatch.setattr(validate_bpmn.subprocess, "run", run)
    assert (validate_bpmn.main(["--accept-unbound-connection", "any", "--as-before", str(before)]) == 0) is ok
