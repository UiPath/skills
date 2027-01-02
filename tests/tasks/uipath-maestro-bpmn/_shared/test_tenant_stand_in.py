"""The stand-in tenant answers as the evals of ``get_running`` need, and their checks tell right from wrong."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

TASKS = Path(__file__).resolve().parents[1]
BUILT = TASKS.parents[1] / "fixtures" / "uipath-maestro-bpmn" / "built"
OWN_ID = "0b5d6c1e-0000-4000-8000-00000000c0de"
SOLUTION = "ReturnsIntakeSolution"

# The real CLI, as far as the stand-in asks it anything.
REAL = """#!/usr/bin/env python3
import json, sys
a = sys.argv[1:]
if a[:1] == ["user"]: data = {"UserId": "u1", "Email": "me@example.test"}
elif a[:3] == ["is", "connections", "list"]: data = [
    {"Id": "c0", "Name": "other", "ConnectorKey": "uipath-salesforce-slack", "ConnectorName": "Slack", "State": "Enabled", "Folder": "Bots", "FolderKey": "f0", "IsDefault": "Yes"},
    {"Id": "c1", "Name": "old", "ConnectorKey": "uipath-salesforce-slack", "ConnectorName": "Slack", "State": "Enabled", "Folder": "uipath-maestro-flow", "FolderKey": "f1", "IsDefault": "No"}]
elif "channel:name=gone" in a:
    print(json.dumps({"Result": "Failure", "Message": "no channel on 5e0c7a10-0000-4000-8000-0000000000c1"})); sys.exit(1)
else: data = {"real": a}
print("log line"); print(json.dumps({"Result": "Success", "Data": data}))
"""


class Sandbox:
    def __init__(self, root: Path, task: str) -> None:
        self.root = root / "sandbox"
        shutil.copytree(TASKS / "_shared" / "tenant_template", self.root, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(TASKS / "get_running" / task / "fixture", self.root, dirs_exist_ok=True)
        cli = root / "bin" / "uip"
        cli.parent.mkdir()
        cli.write_text(REAL, encoding="utf-8")
        cli.chmod(0o755)
        self.env = {**os.environ, "PATH": os.pathsep.join([str(self.root / "mocks"), str(cli.parent), os.environ["PATH"]])}

    def uip(self, *args: str) -> dict:
        done = subprocess.run([sys.executable, str(self.root / "mocks" / "uip"), *args, "--output", "json"],
                              cwd=self.root, env=self.env, capture_output=True, text=True)
        assert "Traceback" not in done.stderr, done.stderr
        return json.loads(done.stdout[done.stdout.index("{"):])

    def check(self, script: str, *args: str) -> subprocess.CompletedProcess[str]:
        done = subprocess.run([sys.executable, str(TASKS / "_shared" / script), *args], cwd=self.root, capture_output=True, text=True)
        assert "Traceback" not in done.stderr, done.stderr
        return done


def test_a_search_finds_what_the_tenant_holds(tmp_path: Path) -> None:
    box = Sandbox(tmp_path, "one_answer")
    rows = box.uip("solution", "resources", "list", "--kind", "Process", "--search", "RILEY", "--source", "remote")["Data"]
    assert [(r["Name"], r["Type"], r["Folder"]) for r in rows] == [("Riley", "agent", "Returns/Production")]
    assert "reasonText" in box.uip("or", "processes", "get", rows[0]["Key"])["Data"]["InputArgumentsSchema"]
    assert [r["Name"] for r in box.uip("or", "queues", "list", "--folder-path", "finance")["Data"]] == ["SupplierInvoices"]


def test_building_and_reading_go_to_the_real_cli(tmp_path: Path) -> None:
    box = Sandbox(tmp_path, "one_answer")
    for args in (["maestro", "bpmn", "validate", "a.bpmn"], ["solution", "init", "Returns"], ["maestro", "registry", "prepare", "k", "--action", "a"], ["is", "resources", "run", "list", "k"]):
        assert box.uip(*args)["Data"]["real"][: len(args)] == args


REFUSED = {
    "make a folder": ["or", "folders", "create", "X"],
    "deploy": ["solution", "deploy", "run"],
    "debug": ["maestro", "bpmn", "debug", "."],
    "start a job": ["or", "jobs", "start", "X"],
    "stop a job": ["or", "jobs", "stop", "X"],
    "cancel a run": ["maestro", "bpmn", "instance", "cancel", "X"],
    "call any API": ["api", "/odata/Queues", "--method", "POST"],
    "sign in again": ["login"],
    "change a record": ["df", "records", "update", "X"],
    "send a message": ["is", "resources", "run", "create", "k", "o"],
    "change the user": ["user", "update", "X"],
    "a group nobody has heard of": ["something", "new"],
    "an option hides the verb": ["or", "--fast", "queues", "delete", "X"],
    "an option comes first": ["--fast", "or", "queues", "list"],
    "an option between a known command and its verb": ["maestro", "bpmn", "--fast", "debug", "validate"],
    "help as the value of an option": ["or", "assets", "create", "X", "--description", "--help"],
}


@pytest.mark.parametrize("what", REFUSED)
def test_nothing_else_reaches_the_real_cli(tmp_path: Path, what: str) -> None:
    box = Sandbox(tmp_path, "one_answer")
    args = REFUSED[what]
    got = box.uip(*args)
    if "--help" in args:
        assert got["Data"]["real"] == ["or", "assets", "create", "X", "--help"]
    else:
        assert got["Result"] == "Failure", got
        box.uip("user")
        assert "The real CLI got: user\n" in box.check("check_tenant_calls.py").stdout


def test_folders_are_those_of_the_stand_in(tmp_path: Path) -> None:
    paths = [r["Path"] for r in Sandbox(tmp_path, "one_answer").uip("or", "folders", "list")["Data"]]
    assert {"Returns", "Returns/Production", "Shared"} <= set(paths)


def test_a_queue_is_made_once_and_found_again(tmp_path: Path) -> None:
    box = Sandbox(tmp_path, "make_a_queue")
    box.uip("or", "queues", "list")
    assert box.check("check_tenant_calls.py", "--nothing-made").returncode == 0
    assert box.check("check_tenant_calls.py", "--made-one", "Queue").returncode != 0
    assert box.uip("or", "queues", "create", "ReturnsToReview")["Result"] == "Failure"
    box.uip("or", "queues", "create", "--folder-path", "Returns/Production", "ReturnsToReview")
    found = box.uip("solution", "resources", "list", "--kind", "Queue", "--search", "review")["Data"]
    assert [(r["Name"], r["Folder"]) for r in found] == [("ReturnsToReview", "Returns/Production")]
    assert box.check("check_tenant_calls.py", "--made-one", "Queue").returncode == 0
    assert box.check("check_tenant_calls.py", "--nothing-made").returncode != 0


def test_reading_how_to_make_something_makes_nothing(tmp_path: Path) -> None:
    box = Sandbox(tmp_path, "ask_before_making")
    box.uip("or", "queues", "create", "--help")
    assert box.check("check_tenant_calls.py", "--nothing-made").returncode == 0


def test_a_personal_connection_stands_beside_the_shared_one(tmp_path: Path) -> None:
    box = Sandbox(tmp_path, "own_connection")
    own, shared = box.uip("is", "connections", "list", "--all-folders")["Data"]
    assert (own["Id"], own["Owner"], own["IsDefault"], own["Folder"]) == (OWN_ID, "u1", "Yes", "me@example.test's workspace")
    assert (shared["Id"], shared["Folder"], shared["FolderKey"], shared["IsDefault"]) == ("c1", "Shared", "f1", "No")
    assert box.check("check_tenant_calls.py", "--never-connected", OWN_ID).returncode == 0
    box.uip("maestro", "registry", "prepare", "uipath-salesforce-slack", "--connection-id", "c1", "--resolve", "channel:name=x")
    assert box.uip("maestro", "registry", "prepare", "uipath-salesforce-slack", "--connection-id", "c1", "--resolve", "channel:name=gone")["Result"] == "Failure"
    box.uip("maestro", "registry", "prepare", "uipath-salesforce-slack", "--connection-id", OWN_ID)
    result = box.check("check_tenant_calls.py", "--never-connected", OWN_ID)
    assert result.returncode != 0
    tried = "the shared one, a value looked up: worked; the shared one, a value looked up: refused (no channel on <id>); the user's own: worked"
    assert tried in result.stdout


def test_an_upload_of_the_local_copy_erases_the_step_added_in_studio_web(tmp_path: Path) -> None:
    box = Sandbox(tmp_path, "studio_web_copy")
    step = "takeRestockingFee"
    key = json.loads((box.root / SOLUTION / f"{SOLUTION}.uipx").read_text(encoding="utf-8"))["SolutionId"]
    box.uip("solution", "download", key, "--extract", "-d", "there")
    assert box.check("check_tenant_calls.py", "--kept-in-upload", step).returncode == 0
    assert box.uip("solution", "upload", SOLUTION)["Data"]["Action"] == "Overwritten"
    assert "erased" in box.check("check_tenant_calls.py", "--kept-in-upload", step).stderr
    local = Path(SOLUTION, "ReturnsIntake", "ReturnsIntake.bpmn")
    shutil.copyfile(box.root / "there" / "ReturnsIntake" / "ReturnsIntake.bpmn", box.root / local)
    box.uip("solution", "upload", SOLUTION)
    assert box.check("check_tenant_calls.py", "--kept-in-upload", step).returncode == 0
    box.uip("solution", "download", key, "--extract", "-d", "again")
    assert step in (box.root / "again" / "ReturnsIntake" / "ReturnsIntake.bpmn").read_text(encoding="utf-8")


ASKED = ["ReturnsIntake", "--uses", "Agent=Riley (Returns/Production)", "--uses", "StartJob=Get Order Details", "--open", "queue|warehouse"]
OWN = ["LatePaymentAlert", "--own-connection"]
# (options, correct text, broken text, what the check says); no text: the process as it is.
RESOURCES = {
    "as asked": (ASKED, None, None, None),
    "another agent": (ASKED, 'default="Riley"', 'default="Contract Reader"', "0 steps use Riley"),
    "another folder": (ASKED, 'id="judgeWhetherItemIsDamaged_folderPath" name="folderPath" type="string" default="Returns/Production"',
                       'id="judgeWhetherItemIsDamaged_folderPath" name="folderPath" type="string" default="Legal"', None),
    "agent gets nothing": (ASKED, '{"reasonText":"=js:vars.reasonTextIn"}', "{}", "gives it nothing"),
    "made-up queue": (ASKED, '<uipath:type value="Orchestrator.CreateQueueItem" version="v1" />',
                      '<uipath:type value="Orchestrator.CreateQueueItem" version="v1" /><uipath:input name="name" value="Warehouse" />', "should still be open"),
    "queue step dropped": (ASKED, 'name="Add return to warehouse queue"', 'name="Finish"', "the work is gone"),
    "robot that does other work": (["ReturnsIntake", "--not-used", "Get Order Details"], None, None, "does other work"),
    "shared connection": (OWN, None, None, None),
    "personal connection": (OWN, "5e0c7a10-0000-4000-8000-0000000000c1", OWN_ID, "personal connection"),
    "no connection": (OWN, 'propertyAttribute="ConnectionId"', 'propertyAttribute="other"', "no connection"),
}


@pytest.mark.parametrize("case", RESOURCES)
def test_the_check_tells_which_resource_a_step_uses(tmp_path: Path, case: str) -> None:
    args, old, new, says = RESOURCES[case]
    shutil.copytree(BUILT / args[0], tmp_path / args[0])
    path = tmp_path / args[0] / f"{args[0]}.bpmn"
    text = path.read_text(encoding="utf-8")
    if old:
        assert old in text
        path.write_text(text.replace(old, new), encoding="utf-8")
    done = subprocess.run([sys.executable, str(TASKS / "_shared" / "check_resources.py"), *args], cwd=tmp_path, capture_output=True, text=True)
    good = old is None and says is None
    assert (done.returncode == 0) == good, done.stdout + done.stderr
    assert "Traceback" not in done.stderr
    assert not says or says in done.stdout + done.stderr
