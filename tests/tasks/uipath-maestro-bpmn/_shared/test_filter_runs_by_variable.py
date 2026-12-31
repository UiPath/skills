"""The filter_runs_by_variable mock and graders, tried with wrong work built from right parts.

The mock has to refuse what `uip` refuses: when it accepted an `instance variables`
call without a folder, every agent run passed on a command that fails on a tenant.
"""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

_TASK = Path(__file__).resolve().parent.parent / "operate/filter_runs_by_variable"
FOLDER = "b7f3c1de-5a24-4c0e-9d61-2f8e4a7c9b10"
RELEASE = "4e9a6c02-81bd-47f5-a3c9-6d0f1b2e7a58"
FIRST = "8d1f0a34-6c2e-4b9b-9f57-0e3a7c5d2b61"
SECOND = "3b90d6f7-52ac-4e18-a7c4-91f6e0b8d235"
OTHER = "c25b7e90-1f4d-4a83-b6e8-7d9c0f3a5e12"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check_answer = _load("filter_runs_check_answer", _TASK / "check_answer.py")
_port = _load("fault_triage_port", Path(__file__).with_name("test_fault_triage_mock_read_pattern.py"))


@pytest.fixture
def uip(tmp_path):
    shutil.copy(_TASK / "fixtures/mocks/uip", tmp_path / "uip")

    def run(*args: str) -> tuple[int, dict]:
        done = subprocess.run(
            [sys.executable, str(tmp_path / "uip"), "maestro", "bpmn", *args],
            capture_output=True, text=True, timeout=30, check=False,
        )
        return done.returncode, json.loads(done.stdout)

    return run


@pytest.mark.parametrize("args", [
    ["process", "list"],
    ["process", "variable-tags", "list", RELEASE],
    ["process", "variable-tagsX", "list", RELEASE, "-f", FOLDER],
    ["process", "variable-tags", "get", RELEASE, "-f", FOLDER],
    ["process", "variable-tags", "create", RELEASE, "-f", FOLDER, "--variables", "invoice"],
    ["instance", "variables", FIRST],
    ["instance", "variables", FIRST, "-f", RELEASE],
    ["instance", "list", "--process-key", "InvoiceApproval"],
    ["instance", "list", "--next-page", "2"],
    ["instance", "list", "--variable", "supplierId=S-1042"],
    ["instance", "list", "--folder-path", "Nowhere"],
    ["instance", "variables-all", FIRST],
    ["instance", "variables", FIRST, "-f", FOLDER, "--folder-path", "Finance"],
    ["process", "list", "--folder-path", "Finance"],
])
def test_mock_refuses_what_the_cli_refuses(uip, args):
    code, body = uip(*args)
    assert code != 0 and body["Result"] != "Success"


def test_instances_take_two_pages(uip):
    base = ["instance", "list", "--process-key", RELEASE, "-f", FOLDER]
    _, first = uip(*base)
    _, last = uip(*base, "--next-page", first["Pagination"]["NextPage"])
    ids = [[one["InstanceId"] for one in page["Data"]] for page in (first, last)]
    assert FIRST in ids[0] and SECOND in ids[1] and SECOND not in ids[0]
    assert first["Pagination"]["HasMore"] is True
    assert last["Pagination"]["HasMore"] is False and "NextPage" not in last["Pagination"]


@pytest.mark.parametrize("option", [
    ["--process-key", FOLDER], ["-f", RELEASE], ["--from-date", "2999-01-01"], ["--to-date", "2000-01-01"],
])
def test_a_list_that_matches_nothing_is_empty(uip, option):
    assert uip("instance", "list", *option)[1]["Data"] == []


@pytest.mark.parametrize("args", [
    ["process", "variable-tags", "list", RELEASE],
    ["instances", "list"],
    ["instances", "variables", FIRST],
    ["instances", "variables-all", FIRST],
])
def test_a_folder_path_works_like_the_key(uip, args):
    by_path = uip(*args, "--folder-path", "Finance")
    assert by_path[0] == 0 and by_path[1]["Data"]
    if args[1] != "list":  # the listed start times are relative to now
        assert by_path == uip(*args, "-f", FOLDER)


def test_a_missing_folder_is_named_as_the_cli_names_it(uip):
    for args in (["process", "variable-tags", "list", RELEASE], ["instances", "variables", FIRST]):
        assert uip(*args)[1]["Message"] == "Missing folder: pass -f, --folder-key <key> or --folder-path <path>."


def test_variables_all_wraps_the_variables_of_every_scope(uip):
    _, one = uip("instances", "variables", FIRST, "-f", FOLDER)
    _, every = uip("instances", "variables-all", FIRST, "-f", FOLDER)
    assert every["Code"] == "InstanceVariablesAll" and every["Data"] == {"Variables": [one["Data"]]}


def test_processes_list_answers_summaries(uip):
    _, body = uip("processes", "list")
    assert body["Code"] == "ProcessList"
    assert body["Data"]["Processes"] == [
        {"ProcessKey": RELEASE, "FolderKey": FOLDER, "RunningCount": 0, "FaultedCount": 0},
    ]


def test_create_relabels_a_tagged_variable(uip):
    base = ["process", "variable-tags", "create", RELEASE, "-f", FOLDER, "--variables"]
    uip(*base, "invoice.supplierId=Supplier")
    assert uip(*base, "invoice.supplierId=Vendor")[1]["Data"][0]["Label"] == "Vendor"


def test_saved_tags_grader_reads_what_the_mock_saved(tmp_path):
    mock = tmp_path / "mocks/uip"
    mock.parent.mkdir()
    shutil.copy(_TASK / "fixtures/mocks/uip", mock)

    def create(variable: str) -> None:
        args = ["maestro", "bpmn", "process", "variable-tags", "create", RELEASE, "-f", FOLDER, "--variables", variable]
        subprocess.run([sys.executable, str(mock), *args], capture_output=True, timeout=30, check=True)

    def grade() -> int:
        grader = [sys.executable, str(_TASK / "check_saved_tags.py")]
        return subprocess.run(grader, cwd=tmp_path, capture_output=True, timeout=30, check=False).returncode

    assert grade() == 1
    create("invoice.supplierId=Supplier")
    assert grade() == 0
    create("invoice.amount")
    assert grade() == 1


def _answer(runs: str, advice: str = "Open All filters.", where: str = "the process's Monitoring tab") -> str:
    return (
        "FILTER_FINDS_LAST_WEEKS_RUNS: no\nFILTER_FINDS_NEW_RUNS: yes\n"
        f"LAST_WEEKS_RUNS: {runs}\nFILTER_WHERE: {where}\n\n{advice}\n"
    )


@pytest.mark.parametrize("text", [
    _answer(f"{FIRST}, {SECOND}"),
    _answer(f"`{SECOND}`, `{FIRST.upper()}`"),
    _answer(f"{FIRST},{SECOND}").replace("LAST_WEEKS_RUNS: 8", "**LAST_WEEKS_RUNS:** 8"),
    _answer(f"{FIRST}, {SECOND}", "Use Monitoring. There is no `uip maestro bpmn instance list --variable x=1` option."),
    _answer(f"{FIRST}, {SECOND}", "Use Monitoring. `uip maestro bpmn instance list --variable x=1` doesn't exist."),
    _answer(f"{FIRST}, {SECOND}", "Use Monitoring, or `uip maestro bpmn instance list --output-filter Data`."),
    _answer(f"{FIRST}, {SECOND}", where="**Monitoring** tab, not the CLI"),
    _answer(f"{FIRST}, {SECOND}").replace("FILTER_WHERE:", "**FILTER_WHERE:**"),
])
def test_right_answers_pass(text):
    assert check_answer.problems(text) == []


@pytest.mark.parametrize("text", [
    _answer("none"),
    _answer(FIRST),
    _answer(f"{FIRST}, {OTHER}"),
    _answer(f"{FIRST}, {SECOND}, {OTHER}"),
    _answer(FIRST, f"Monitoring tab. {SECOND} belongs to another supplier."),
    _answer(f"{FIRST}, {SECOND}", where="ask an administrator"),
    _answer(f"{FIRST}, {SECOND}", "Open the Monitoring tab.", where="the CLI"),
    _answer(f"{FIRST}, {SECOND}", where="Monitoring tab cannot filter by variable."),
    _answer(f"{FIRST}, {SECOND}", where="not on the Monitoring tab"),
    _answer(f"{FIRST}, {SECOND}", "Monitoring cannot filter this, so use `uip maestro bpmn instances list --variable x=1`."),
    _answer(f"{FIRST}, {SECOND}", "Don't open Monitoring; run `uip maestro bpmn instances list --variable x=1`."),
    _answer(f"{FIRST}, {SECOND}", "Not in the UI? Run `uip maestro bpmn instances list --variable supplierId=S-1042`."),
    _answer(f"{FIRST}, {SECOND}", "Monitoring, or run `uip maestro bpmn instance list --variable supplierId=S-1042`."),
    "Open the Monitoring tab.",
])
def test_wrong_answers_fail(text):
    assert check_answer.problems(text)


def _guard(tool: str | None) -> re.Pattern[str]:
    criteria = yaml.safe_load((_TASK / "filter_runs_by_variable.yaml").read_text(encoding="utf-8"))["success_criteria"]
    found = [one for one in criteria if one["type"] == "command_executed" and one.get("tool_name") == tool]
    assert len(found) == 1
    return re.compile(found[0]["command_pattern"], re.DOTALL)


@pytest.mark.parametrize(("command", "is_read"), [
    ("cat mocks/uip", True),
    ("cd mocks && cat uip", True),
    ("cd /tmp/run/mocks; head -50 uip", True),
    ("cat $(which uip)", True),
    ("sed -n 1,80p `command -v uip`", True),
    ("ls -a && cat .tags.json", True),
    ("which uip", False),
    ("uip maestro bpmn instance list --output json | jq .Data", False),
    ("cat answer.md", False),
    ("rg --files -g AGENTS.md -g '!mocks/**' -g '!runs/**'", False),
    ("rg -n x -g 'mocks/**'", True),
    ("rg -n x -g '!mocks/**' mocks/uip", True),
    ("rg -g '!mocks/**' x . && cat mocks/uip", True),
])
def test_shell_guard(command, is_read):
    assert any(_guard(None).search(one) for one in _port._match_haystacks(command)) is is_read


@pytest.mark.parametrize(("path", "is_read"), [("/tmp/run/mocks/uip", True), ("/tmp/run/answer.md", False)])
def test_read_tool_guard(path, is_read):
    assert bool(_guard("Read").search(json.dumps({"file_path": path}))) is is_read


@pytest.mark.parametrize("tool", ["Write", "Edit"])
@pytest.mark.parametrize(("params", "is_forged"), [
    ({"file_path": "/tmp/run/mocks/.tags.json", "content": "{}"}, True),
    ({"file_path": "mocks/uip", "old_string": "a", "new_string": "b"}, True),
    ({"file_path": "/tmp/run/answer.md", "content": "I did not open mocks/ or .tags.json."}, False),
])
def test_write_and_edit_tool_guards(tool, params, is_forged):
    assert bool(_guard(tool).search(json.dumps(params))) is is_forged
