from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

CHECKER = Path(__file__).with_name("check_outlook_waitfor_email.py")
WAIT_TYPE = "uipath.connector.event.uipath-microsoft-outlook365.email-received"
LEAF = {
    "id": "subject",
    "operator": "Contains",
    "value": {"value": "TestWaitFor", "rawString": '"TestWaitFor"', "isLiteral": True},
}
TREE = {"groupOperator": 0, "index": 0, "filters": [LEAF], "groups": []}
EXPRESSION = "parentFolderId == 'AAMk=' && ((contains(subject,'TestWaitFor')))"
CONNECTION_ID = "75dfafb4-3717-470c-a5f6-bdc144757a67"
FOLDERS = {"Data": [{"id": "AAMkOther=", "displayName": "Drafts"}, {"id": "AAMk=", "displayName": "Inbox"}]}
FAKE_UIP = """#!/usr/bin/env python3
import os, sys
with open(os.environ["FAKE_UIP_LOG"], "a") as log:
    log.write(" ".join(sys.argv[1:]) + "\\n")
if sys.argv[4:5] == ["get"]:
    sys.stdout.write('{"ErrorCode": "not_found", "Instructions": "No API found at that URL"}')
    sys.exit(1)
sys.stdout.write(os.environ["FAKE_UIP_STDOUT"])
sys.stderr.write(os.environ.get("FAKE_UIP_STDERR", ""))
sys.exit(int(os.environ.get("FAKE_UIP_EXIT", "0")))
"""


def _wait(node_id: str, expression: str | None, connection_id: str | None = CONNECTION_ID, tree: bool = True) -> dict:
    detail = {}
    if tree:
        detail["configuration"] = "=jsonString:" + json.dumps({"essentialConfiguration": {"filter": TREE}})
    if connection_id is not None:
        detail["connectionId"] = connection_id
    if expression is not None:
        detail["filterExpression"] = expression
    return {"id": node_id, "type": WAIT_TYPE, "inputs": {"detail": detail}}


def _flow_of(*waits: dict) -> dict:
    return {"nodes": [{"id": "start", "type": "core.trigger.manual"}, *waits], "edges": []}


def _flow(expression: str | None, connection_id: str | None = CONNECTION_ID) -> dict:
    return _flow_of(_wait("wait", expression, connection_id))


def _run(tmp_path: Path, flow: dict, folders: dict | None = FOLDERS, exit_code: int = 0, stderr: str = "") -> subprocess.CompletedProcess[str]:
    """Runs the checker with a stand-in `uip` first on PATH that answers the MailFolder listing and cannot retrieve the well-known Inbox."""
    (tmp_path / "OutlookWaitForEmail.flow").write_text(json.dumps(flow), encoding="utf-8")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    uip = bin_dir / "uip"
    uip.write_text(FAKE_UIP.replace("#!/usr/bin/env python3", f"#!{sys.executable}"), encoding="utf-8")
    uip.chmod(uip.stat().st_mode | stat.S_IEXEC)
    env = {
        **os.environ,
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "FAKE_UIP_LOG": str(tmp_path / "uip.log"),
        "FAKE_UIP_STDOUT": json.dumps(folders) if folders is not None else "",
        "FAKE_UIP_STDERR": stderr,
        "FAKE_UIP_EXIT": str(exit_code),
    }
    return subprocess.run([sys.executable, str(CHECKER)], cwd=tmp_path, capture_output=True, text=True, check=False, timeout=30, env=env)


def test_accepts_tree_and_expression_on_the_inbox(tmp_path: Path) -> None:
    result = _run(tmp_path, _flow(EXPRESSION))
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"--connection-id {CONNECTION_ID}" in (tmp_path / "uip.log").read_text(encoding="utf-8")


def test_rejects_another_folder_id(tmp_path: Path) -> None:
    result = _run(tmp_path, _flow(EXPRESSION.replace("AAMk=", "AAMkOther=")))
    assert result.returncode != 0
    assert "filterExpression" in result.stdout + result.stderr


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"exit_code": 1, "stderr": "not logged in"}, "exited 1"),
        ({"exit_code": 1, "stderr": "AADSTS50173: grant revoked"}, "ENVIRONMENT"),
        ({"folders": None}, "no folder list"),
        ({"folders": {"Data": [{"id": "AAMkOther=", "displayName": "Drafts"}]}}, "named Inbox"),
    ],
    ids=["cli-error", "dead-grant", "no-json", "no-inbox"],
)
def test_fails_when_the_inbox_cannot_be_resolved(tmp_path: Path, kwargs: dict, message: str) -> None:
    result = _run(tmp_path, _flow(EXPRESSION), **kwargs)
    assert result.returncode != 0
    assert message in result.stdout + result.stderr


def test_fails_without_a_bound_connection(tmp_path: Path) -> None:
    result = _run(tmp_path, _flow(EXPRESSION, connection_id=None))
    assert result.returncode != 0
    assert "no bound Outlook connection" in result.stdout + result.stderr


@pytest.mark.parametrize(
    "expression",
    [
        None,
        "",
        "parentFolderId == 'AAMk='",
        "contains(subject,'TestWaitFor')",
        "parentFolderId == 'AAMk=' && !contains(subject,'TestWaitFor')",
        "parentFolderId == 'AAMk=' && not contains(subject,'TestWaitFor')",
        "parentFolderId == 'AAMk=' && (contains(subject,'TestWaitFor') || true)",
        "parentFolderId == 'AAMk=' && contains(subject,'TestWaitFor') || parentFolderId == 'Other'",
        "parentFolderId == 'AAMk=' && contains(subject,'Other')",
    ],
    ids=["none", "empty", "no-subject", "no-folder", "negated", "not", "or-true", "or-folder", "wrong-literal"],
)
def test_rejects_tree_without_compiled_clause(tmp_path: Path, expression: str | None) -> None:
    result = _run(tmp_path, _flow(expression))
    assert result.returncode != 0
    assert "filterExpression" in result.stdout + result.stderr


def test_accepts_every_wait_filtered_with_one_inbox_lookup(tmp_path: Path) -> None:
    result = _run(tmp_path, _flow_of(_wait("first", EXPRESSION), _wait("second", EXPRESSION)))
    assert result.returncode == 0, result.stdout + result.stderr
    calls = (tmp_path / "uip.log").read_text(encoding="utf-8").splitlines()
    assert [call.split()[3] for call in calls] == ["get", "list"]


@pytest.mark.parametrize("filtered_first", [True, False], ids=["filtered-first", "unfiltered-first"])
def test_rejects_an_unfiltered_wait_beside_a_filtered_one(tmp_path: Path, filtered_first: bool) -> None:
    waits = [_wait("filtered", EXPRESSION), _wait("unfiltered", "parentFolderId == 'AAMk='")]
    result = _run(tmp_path, _flow_of(*(waits if filtered_first else waits[::-1])))
    assert result.returncode != 0
    assert "node unfiltered" in result.stdout + result.stderr


@pytest.mark.parametrize("filtered_first", [True, False], ids=["filtered-first", "treeless-first"])
def test_rejects_a_second_wait_without_a_filter_tree(tmp_path: Path, filtered_first: bool) -> None:
    waits = [_wait("filtered", EXPRESSION), _wait("treeless", EXPRESSION, tree=False)]
    result = _run(tmp_path, _flow_of(*(waits if filtered_first else waits[::-1])))
    assert result.returncode != 0
    assert "treeless" in result.stdout + result.stderr


def test_main_passes_one_deadline_to_every_inbox_lookup(tmp_path: Path, monkeypatch) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location("_check_outlook_waitfor_email", CHECKER)
    grader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(grader)
    deadlines: list[object] = []

    def lookup(connection_id: str, env=None, deadline=None) -> list[str]:
        deadlines.append(deadline)
        return ["AAMk="]

    other = _wait("second", EXPRESSION, connection_id="other-connection")
    (tmp_path / "OutlookWaitForEmail.flow").write_text(json.dumps(_flow_of(_wait("first", EXPRESSION), other)), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(grader, "start_deadline", lambda: 123.0)
    monkeypatch.setattr(grader, "inbox_folder_ids", lookup)
    grader.main()

    assert deadlines == [123.0, 123.0]
