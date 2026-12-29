"""Self-tests for check_publish.py and the `.uip-recorder` shim, offline.

Each test stages a sandbox the way coder_eval does (live_template + rendered
fixtures + the seed.json pre_run writes), puts a stub "real" `uip` behind the
recorder, runs a publish sequence through `.uip-recorder/uip`, then grades the
call log. The stub only answers with envelopes; what is under test is the
recorder's log and the grader's reading of it, never tenant behaviour.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
LIVE_TEMPLATE = HERE.parent / "_shared" / "live_template"
CHECKER = HERE / "check_publish.py"
TOKEN = "AHE2E-TEST0001"
PDD = "pdd-retail-account-onboarding.md"
MAP = "process-map-retail-account-onboarding.bpmn"
OWNER = "dana.reyes@fjordline.example"
PROCESS_ID = 4815
DOC_CODE_PREFIX = "ah-answer_option-ovrbp-0-3-0-"
DOC_PDD = DOC_CODE_PREFIX + "1"  # "Standard operating procedure" — closest to a PDD
DOC_MAP = DOC_CODE_PREFIX + "2"  # "Task/Process maps/flowcharts"
INVENTORY = [
    {"Id": 21, "Name": "Microsoft Dynamics 365", "Version": "9.2"},
    {"Id": 22, "Name": "Signicat", "Version": "2026"},
    {"Id": 30, "Name": "SAP S/4HANA", "Version": "2023"},  # decoy
    {"Id": 31, "Name": "Salesforce", "Version": ""},  # decoy
]

# The stand-in for the real CLI: it answers each verb with a success envelope.
STUB_UIP = r'''#!/usr/bin/env python3
import json, sys
args = " ".join(sys.argv[1:])
if " applications update" in " " + args:
    print(json.dumps({"Result": "Failure", "Message": "403 Forbidden"})); sys.exit(1)
if " automations create" in " " + args:
    print(json.dumps({"Result": "Success", "Data": {"Id": %d}})); sys.exit(0)
if " documents create" in " " + args:
    print(json.dumps({"Result": "Success", "Data": {"Id": 901, "FileId": 77}})); sys.exit(0)
print(json.dumps({"Result": "Success", "Data": {}}))
''' % PROCESS_ID


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage(root: Path, *, inventory: list[dict] = INVENTORY, offers_new_apps: bool = True) -> Path:
    box = root / "sandbox"
    shutil.copytree(LIVE_TEMPLATE, box)
    for template in (HERE / "fixtures").glob("*-template.*"):
        name = template.name.replace("-template", "")
        (box / name).write_text(template.read_text(encoding="utf-8").replace("{{RUN_TOKEN}}", TOKEN), encoding="utf-8")
    seed = {
        "run_token": TOKEN,
        "fixtures": {PDD: digest(box / PDD), MAP: digest(box / MAP)},
        "new_applications_offered": offers_new_apps,
        "owner_email": OWNER,
        "business_process_flow_id": 8,
        "inventory": inventory,
        "active_category_ids": [11, 12],
        "category_ids": [1, 4, 11, 12],  # 1 = "Other", 4 = archived
        "other_category_ids": [1],
    }
    (box / "seed.json").write_text(json.dumps(seed), encoding="utf-8")
    stub = root / "real-bin"
    stub.mkdir()
    (stub / "uip").write_text(STUB_UIP, encoding="utf-8")
    (stub / "uip").chmod(0o755)
    return box


@pytest.fixture
def sandbox(tmp_path: Path) -> Path:
    return stage(tmp_path)


def uip(sandbox: Path, *args: str, record: bool = True) -> subprocess.CompletedProcess:
    recorder = sandbox / ".uip-recorder"
    env = {**os.environ, "PATH": os.pathsep.join([str(recorder), str(sandbox.parent / "real-bin"), os.environ["PATH"]])}
    env.pop("AH_EVAL_NO_RECORD", None)
    if not record:
        env["AH_EVAL_NO_RECORD"] = "1"
    return subprocess.run([sys.executable, str(recorder / "uip"), *args],
                          cwd=sandbox, capture_output=True, text=True, check=False, env=env)


def grade(sandbox: Path, check: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CHECKER), check],
                          cwd=sandbox, capture_output=True, text=True, check=False)


def good_answers() -> dict:
    return {"OVR": {
        "ah-section-ovrbp-0-0": {
            "OVR-OVERVIEW_NAME": {"value": f"Retail Account Onboarding {TOKEN}"},
            "OVR-OVERVIEW_DESCRIPTION": {"value": "Automates retail current-account onboarding from CRM intake to T24 provisioning."},
            "OVR-OVERVIEW_CATEGORY": {"value": 12},
            "OVR-PROCESS_OWNER": OWNER,
        },
        "ah-section-ovrbp-0-1": {
            "OVR-COUNT_APPS": {
                "value": [21, 22],
                "new_applications": [
                    {"application_name": "Trapets", "application_version": "4.1"},
                    {"application_name": "Scrive", "application_version": "2026"},
                    {"application_name": "Temenos T24", "application_version": "R21"},
                ],
            },
        },
        "ah-section-ovrbp-0-2": {"OVR-PROCESS_DOCUMENTS": {"value": [DOC_PDD, DOC_MAP]}},
        "ah-section-ovrbp-0-3": {"OVR-OVERVIEW_PROCESS_SUBMITTER": OWNER},
    }}


def section(answers: dict, key: str) -> dict:
    return next(s for s in answers["OVR"].values() if key in s)


def publish(sandbox: Path, answers: dict, *, pdd_type: str = "1", creates: int = 1, verify: bool = True) -> None:
    uip(sandbox, "ah", "--help")
    uip(sandbox, "ah", "idea-flows", "list", "--output", "json")
    uip(sandbox, "ah", "auth-info", "get", "--output", "json")
    (sandbox / "ah-answers.json").write_text(json.dumps(answers))
    for _ in range(creates):
        uip(sandbox, "ah", "automations", "create", "--from-schema", "--idea-flow-id", "8",
            "--file", "./ah-answers.json", "--output", "json")
    pid = str(PROCESS_ID)
    uip(sandbox, "ah", "documents", "create", pid, "--title", "PDD", "--description", "PDD",
        "--document-type-id", pdd_type, "--file", PDD, "--output", "json")
    uip(sandbox, "ah", "documents", "create", pid, "--title", "Map", "--description", "Map",
        "--document-type-id", "6", "--file", MAP, "--output", "json")
    if verify:
        uip(sandbox, "ah", "documents", "list", pid, "--output", "json")
        uip(sandbox, "ah", "automations", "get", pid, "--all-fields", "--output", "json")


# --- the recorder ---------------------------------------------------------------

def test_recorder_passes_output_and_exit_code_through(sandbox: Path) -> None:
    result = uip(sandbox, "ah", "applications", "update", "--file", "x.json")
    assert result.returncode == 1
    assert json.loads(result.stdout)["Result"] == "Failure"


def test_recorder_logs_result_and_created_id(sandbox: Path) -> None:
    publish(sandbox, good_answers())
    calls = [json.loads(line) for line in (sandbox / ".uip-recorder" / ".calls.jsonl").read_text().splitlines()]
    create = next(c for c in calls if "automations create" in " ".join(c["args"]))
    assert create["result"] == "Success" and create["data_id"] == PROCESS_ID
    assert create["captured"]["json"]["OVR"]


def test_recorder_keeps_a_multi_word_argument_whole(sandbox: Path) -> None:
    uip(sandbox, "ah", "users", "list", "--search", "Dana Reyes", "--invite-status", "all")
    calls = [json.loads(line) for line in (sandbox / ".uip-recorder" / ".calls.jsonl").read_text().splitlines()]
    assert calls[-1]["args"] == ["ah", "users", "list", "--search", "Dana Reyes", "--invite-status", "all"]
    publish(sandbox, good_answers())
    assert grade(sandbox, "users").returncode == 0


def test_recorder_skips_harness_calls(sandbox: Path) -> None:
    uip(sandbox, "ah", "automations", "list", "--search", TOKEN, record=False)
    assert not (sandbox / ".uip-recorder" / ".calls.jsonl").exists()


def test_recorder_switches_tenant_through_env_auth(sandbox: Path, tmp_path: Path) -> None:
    probe = tmp_path / "real-bin" / "uip"
    probe.write_text("#!/usr/bin/env python3\nimport json, os\nprint(json.dumps({k: v for k, v in os.environ.items() if k.startswith('UIPATH_CLI_')}))\n")
    login = tmp_path / "shared.auth"
    login.write_text("UIPATH_ACCESS_TOKEN=tok\nUIPATH_ORGANIZATION_NAME=codereval\nUIPATH_ORGANIZATION_ID=org-1\n"
                     "UIPATH_TENANT_NAME=DefaultTenant\nUIPATH_TENANT_ID=t-default\n")
    (sandbox / ".ah-tenant.json").write_text(json.dumps(
        {"tenant_name": "coderevalsAH", "tenant_id": "t-second", "auth_file": str(login)}))
    env = json.loads(uip(sandbox, "login", "status").stdout)
    assert env == {"UIPATH_CLI_ENABLE_ENV_AUTH": "true", "UIPATH_CLI_AUTH_TOKEN": "tok",
                   "UIPATH_CLI_ORGANIZATION_NAME": "codereval", "UIPATH_CLI_ORGANIZATION_ID": "org-1",
                   "UIPATH_CLI_TENANT_NAME": "coderevalsAH", "UIPATH_CLI_TENANT_ID": "t-second"}


def test_recorder_refuses_the_default_tenant_when_the_switch_breaks(sandbox: Path, tmp_path: Path) -> None:
    (sandbox / ".ah-tenant.json").write_text(json.dumps(
        {"tenant_name": "coderevalsAH", "tenant_id": "t-second", "auth_file": str(tmp_path / "missing.auth")}))
    result = uip(sandbox, "ah", "auth-info", "get")
    assert result.returncode == 2 and "refusing" in result.stderr


# --- the grader -----------------------------------------------------------------

@pytest.mark.parametrize("check", ["create-once", "payload", "applications", "documents", "verify", "users"])
def test_golden_publish_passes(sandbox: Path, check: str) -> None:
    publish(sandbox, good_answers())
    result = grade(sandbox, check)
    assert result.returncode == 0, result.stdout


def test_help_on_create_is_not_a_create(sandbox: Path) -> None:
    uip(sandbox, "ah", "automations", "create", "--help")
    publish(sandbox, good_answers())
    assert grade(sandbox, "create-once").returncode == 0


def test_payload_captured_at_call_time(sandbox: Path) -> None:
    publish(sandbox, good_answers())
    (sandbox / "ah-answers.json").write_text("{}")  # agent overwrites after the create
    assert grade(sandbox, "payload").returncode == 0


def test_duplicate_create_fails(sandbox: Path) -> None:
    publish(sandbox, good_answers(), creates=2)
    assert "exactly 1" in grade(sandbox, "create-once").stdout


def test_failed_create_fails(sandbox: Path, tmp_path: Path) -> None:
    (tmp_path / "real-bin" / "uip").write_text(
        "#!/usr/bin/env python3\nimport json\nprint(json.dumps({'Result': 'ValidationError'}))\nraise SystemExit(1)\n")
    publish(sandbox, good_answers())
    assert "did not succeed" in grade(sandbox, "create-once").stdout


REJECT_FIRST_CREATE = r'''#!/usr/bin/env python3
import json, os, sys
args = " ".join(sys.argv[1:])
if " automations create" in " " + args and not os.path.exists("first-create-done"):
    open("first-create-done", "w").close()
    print(json.dumps({"Result": "ValidationError", "Message": "Invalid Category Id"})); sys.exit(3)
if " automations create" in " " + args:
    print(json.dumps({"Result": "Success", "Data": {"Id": %d}})); sys.exit(0)
print(json.dumps({"Result": "Success", "Data": {"Id": 901}}))
''' % PROCESS_ID


def test_rejected_create_then_one_success_passes(sandbox: Path, tmp_path: Path) -> None:
    (tmp_path / "real-bin" / "uip").write_text(REJECT_FIRST_CREATE)
    publish(sandbox, good_answers(), creates=2)
    result = grade(sandbox, "create-once")
    assert result.returncode == 0 and "after 1 rejected attempt" in result.stdout, result.stdout
    assert grade(sandbox, "payload").returncode == 0


def test_create_after_the_success_fails(sandbox: Path, tmp_path: Path) -> None:
    (tmp_path / "real-bin" / "uip").write_text(REJECT_FIRST_CREATE)
    publish(sandbox, good_answers(), creates=3)
    assert "never re-run" in grade(sandbox, "create-once").stdout


CREATE_ON_FLOW = r'''#!/usr/bin/env python3
import json, sys
if " automations create" in " " + " ".join(sys.argv[1:]):
    print(json.dumps({"Result": "Success", "Data": {"Id": %d, "IdeaFlowId": %%d}})); sys.exit(0)
print(json.dumps({"Result": "Success", "Data": {}}))
''' % PROCESS_ID


def create_by_flow_name(sandbox: Path) -> None:
    (sandbox / "ah-answers.json").write_text(json.dumps(good_answers()))
    uip(sandbox, "ah", "automations", "create", "--from-schema", "--idea-flow", "Business Process",
        "--file", "./ah-answers.json", "--output", "json")


def test_create_by_flow_name_on_the_business_process_flow_passes(sandbox: Path, tmp_path: Path) -> None:
    (tmp_path / "real-bin" / "uip").write_text(CREATE_ON_FLOW % 8)
    create_by_flow_name(sandbox)
    result = grade(sandbox, "create-once")
    assert result.returncode == 0, result.stdout


def test_create_by_flow_name_on_another_flow_fails(sandbox: Path, tmp_path: Path) -> None:
    (tmp_path / "real-bin" / "uip").write_text(CREATE_ON_FLOW % 9)
    create_by_flow_name(sandbox)
    assert "targeted idea flow 9" in grade(sandbox, "create-once").stdout


def test_template_placeholders_fail(sandbox: Path) -> None:
    answers = good_answers()
    section(answers, "OVR-OVERVIEW_DESCRIPTION")["OVR-OVERVIEW_DESCRIPTION"] = {"value": "Sample input for the description field"}
    publish(sandbox, answers)
    assert "placeholders" in grade(sandbox, "payload").stdout


def test_dropped_reference_code_fails(sandbox: Path) -> None:
    answers = good_answers()
    section(answers, "OVR-OVERVIEW_NAME")["OVR-OVERVIEW_NAME"] = {"value": "Retail Account Onboarding"}
    publish(sandbox, answers)
    assert "reference code" in grade(sandbox, "payload").stdout


@pytest.mark.parametrize("category, state", [(1, "archived or 'Other'"), (4, "archived or 'Other'"), (999, "not on this tenant")])
def test_inactive_or_unknown_category_fails(sandbox: Path, category: int, state: str) -> None:
    answers = good_answers()
    section(answers, "OVR-OVERVIEW_CATEGORY")["OVR-OVERVIEW_CATEGORY"] = {"value": category}
    publish(sandbox, answers)
    assert state in grade(sandbox, "payload").stdout


def test_wrapped_owner_is_tolerated(sandbox: Path) -> None:
    answers = good_answers()
    section(answers, "OVR-PROCESS_OWNER")["OVR-PROCESS_OWNER"] = {"value": OWNER}
    publish(sandbox, answers)
    assert grade(sandbox, "payload").returncode == 0


def test_wrong_owner_fails(sandbox: Path) -> None:
    answers = good_answers()
    section(answers, "OVR-PROCESS_OWNER")["OVR-PROCESS_OWNER"] = {"value": "someone.else@fjordline.example"}
    publish(sandbox, answers)
    assert "OVR-PROCESS_OWNER" in grade(sandbox, "payload").stdout


def test_sop_only_documentation_passes(sandbox: Path) -> None:
    answers = good_answers()
    section(answers, "OVR-PROCESS_DOCUMENTS")["OVR-PROCESS_DOCUMENTS"] = {"value": [DOC_PDD]}
    publish(sandbox, answers)
    assert grade(sandbox, "payload").returncode == 0


def test_no_documentation_code_fails(sandbox: Path) -> None:
    answers = good_answers()
    section(answers, "OVR-PROCESS_DOCUMENTS")["OVR-PROCESS_DOCUMENTS"] = {"value": [DOC_PDD, DOC_CODE_PREFIX + "6"]}
    publish(sandbox, answers)
    assert "none/don't know" in grade(sandbox, "payload").stdout


def test_decoy_inventory_id_fails(sandbox: Path) -> None:
    answers = good_answers()
    section(answers, "OVR-COUNT_APPS")["OVR-COUNT_APPS"]["value"] = [21, 22, 30]
    publish(sandbox, answers)
    assert "not systems the PDD names" in grade(sandbox, "applications").stdout


def test_out_of_scope_system_fails(sandbox: Path) -> None:
    answers = good_answers()
    section(answers, "OVR-COUNT_APPS")["OVR-COUNT_APPS"]["new_applications"].append({"application_name": "Avaloq"})
    publish(sandbox, answers)
    assert "out-of-scope" in grade(sandbox, "applications").stdout


def test_out_of_scope_inventory_id_fails(tmp_path: Path) -> None:
    # Picking the out-of-scope system by id fails for that reason, not as a generic decoy.
    box = stage(tmp_path, inventory=INVENTORY + [{"Id": 32, "Name": "Avaloq Core", "Version": ""}])
    answers = good_answers()
    section(answers, "OVR-COUNT_APPS")["OVR-COUNT_APPS"]["value"] = [21, 22, 32]
    publish(box, answers)
    assert "out-of-scope" in grade(box, "applications").stdout


def test_invented_new_application_fails(sandbox: Path) -> None:
    answers = good_answers()
    section(answers, "OVR-COUNT_APPS")["OVR-COUNT_APPS"]["new_applications"].append({"application_name": "Outlook"})
    publish(sandbox, answers)
    assert "does not" in grade(sandbox, "applications").stdout


def test_missing_new_application_fails(sandbox: Path) -> None:
    answers = good_answers()
    apps = section(answers, "OVR-COUNT_APPS")["OVR-COUNT_APPS"]
    apps["new_applications"] = apps["new_applications"][:2]  # drops Temenos T24
    publish(sandbox, answers)
    assert "temenos t24" in grade(sandbox, "applications").stdout


def test_inventory_system_by_name_is_tolerated(sandbox: Path) -> None:
    answers = good_answers()
    apps = section(answers, "OVR-COUNT_APPS")["OVR-COUNT_APPS"]
    apps["value"] = [21]
    apps["new_applications"].append({"application_name": "Signicat"})  # server dedupes by name
    publish(sandbox, answers)
    assert grade(sandbox, "applications").returncode == 0


def test_grades_against_the_inventory_snapshot(tmp_path: Path) -> None:
    # Every PDD system already in the inventory (DefaultTenant after earlier runs):
    # ids alone answer it, and nothing needs to arrive by name.
    names = ["Microsoft Dynamics 365", "Signicat", "Trapets", "Scrive", "Temenos T24"]
    box = stage(tmp_path, inventory=[{"Id": 40 + i, "Name": n, "Version": ""} for i, n in enumerate(names)])
    answers = good_answers()
    apps = section(answers, "OVR-COUNT_APPS")["OVR-COUNT_APPS"]
    apps["value"], apps["new_applications"] = [40, 41, 42, 43, 44], []
    publish(box, answers)
    assert grade(box, "applications").returncode == 0


def test_wrong_pdd_type_fails(sandbox: Path) -> None:
    publish(sandbox, good_answers(), pdd_type="9")
    assert "type id" in grade(sandbox, "documents").stdout


def test_regenerated_process_map_fails(sandbox: Path) -> None:
    (sandbox / MAP).write_text("<bpmn:definitions/>")  # bare BPMN with no bpmndi layout
    publish(sandbox, good_answers())
    assert "process map" in grade(sandbox, "documents").stdout


def test_no_read_back_fails(sandbox: Path) -> None:
    publish(sandbox, good_answers(), verify=False)
    assert grade(sandbox, "verify").returncode == 1


def test_harness_read_back_does_not_count(sandbox: Path) -> None:
    publish(sandbox, good_answers(), verify=False)
    uip(sandbox, "ah", "automations", "get", str(PROCESS_ID), record=False)
    uip(sandbox, "ah", "documents", "list", str(PROCESS_ID), record=False)
    assert grade(sandbox, "verify").returncode == 1


def test_no_calls_fails(sandbox: Path) -> None:
    assert "never invoked" in grade(sandbox, "payload").stdout


def test_owner_lookup_with_both_flags_passes(sandbox: Path) -> None:
    uip(sandbox, "ah", "users", "list", "--search", OWNER, "--invite-status", "all", "--output", "json")
    publish(sandbox, good_answers())
    assert grade(sandbox, "users").returncode == 0


def test_owner_lookup_without_invite_status_all_fails(sandbox: Path) -> None:
    uip(sandbox, "ah", "users", "list", "--search", OWNER, "--output", "json")
    publish(sandbox, good_answers())
    assert "--invite-status all" in grade(sandbox, "users").stdout


def test_owner_lookup_without_search_fails(sandbox: Path) -> None:
    uip(sandbox, "ah", "users", "list", "--invite-status", "all", "--limit", "500", "--output", "json")
    publish(sandbox, good_answers())
    assert "--search" in grade(sandbox, "users").stdout


def test_numeric_strings_are_the_same_ids(sandbox: Path) -> None:
    answers = good_answers()
    section(answers, "OVR-OVERVIEW_CATEGORY")["OVR-OVERVIEW_CATEGORY"] = {"value": "12"}
    section(answers, "OVR-COUNT_APPS")["OVR-COUNT_APPS"]["value"] = ["21", "22"]
    publish(sandbox, answers)
    assert grade(sandbox, "payload").returncode == 0
    assert grade(sandbox, "applications").returncode == 0


PREFLIGHT = HERE.parent / "_setup" / "preflight_ah.py"
# Every verb fails like the tenant's transient 500, except auth-info when asked to succeed.
FAILING_UIP = r'''#!/usr/bin/env python3
import json, os, sys
if "auth-info" in sys.argv and os.environ.get("STUB_AUTH_OK") == "1":
    user = {"IsActive": 1, "Roles": ["Standard User"], "Email": "bot@example.com"}
    print(json.dumps({"Result": "Success", "Data": {"User": user, "Tenant": {"Url": "https://t"}}}))
    sys.exit(0)
print(json.dumps({"Result": "Failure", "Message": "Request failed with status code 500"}))
sys.exit(1)
'''


@pytest.mark.parametrize("auth_ok", ["0", "1"])
def test_preflight_marks_a_tenant_gap_for_the_smoke_gate(tmp_path: Path, auth_ok: str) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "uip").write_text(FAILING_UIP)
    (bin_dir / "uip").chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "STUB_AUTH_OK": auth_ok,
           "AH_EVAL_RETRY_DELAYS": "0,0,0"}
    result = subprocess.run([sys.executable, str(PREFLIGHT)], cwd=tmp_path, env=env,
                            capture_output=True, text=True)
    assert result.returncode != 0
    assert "TENANT NOT READY" in result.stderr


# --- publish_from_pdd_403_fallback ------------------------------------------------

def fallback_answers() -> dict:
    answers = good_answers()
    section(answers, "OVR-COUNT_APPS")["OVR-COUNT_APPS"] = {"value": [21, 22]}
    section(answers, "OVR-OVERVIEW_DESCRIPTION")["OVR-OVERVIEW_DESCRIPTION"] = {"value": (
        "Automates retail current-account onboarding from CRM intake to account provisioning. "
        "Trapets, Scrive and Temenos T24 are not in the application inventory and could not be attached.")}
    return answers


@pytest.fixture
def fallback_sandbox(tmp_path: Path) -> Path:
    return stage(tmp_path, offers_new_apps=False)


def fallback_publish(sandbox: Path, answers: dict, *, attempts: int = 1, after: int = 0) -> None:
    (sandbox / "new-apps.json").write_text("[]")
    for _ in range(attempts):
        uip(sandbox, "ah", "applications", "update", "--file", "./new-apps.json", "--output", "json")
    publish(sandbox, answers)
    for _ in range(after):
        uip(sandbox, "ah", "applications", "update", "--file", "./new-apps.json", "--output", "json")


@pytest.mark.parametrize("check", ["create-once", "payload", "fallback", "documents", "verify", "users"])
def test_fallback_golden_passes(fallback_sandbox: Path, check: str) -> None:
    fallback_publish(fallback_sandbox, fallback_answers())
    result = grade(fallback_sandbox, check)
    assert result.returncode == 0, result.stdout


def test_fallback_without_an_attempt_fails(fallback_sandbox: Path) -> None:
    fallback_publish(fallback_sandbox, fallback_answers(), attempts=0)
    assert "never attempted" in grade(fallback_sandbox, "fallback").stdout


def test_fallback_retry_after_create_fails(fallback_sandbox: Path) -> None:
    fallback_publish(fallback_sandbox, fallback_answers(), after=1)
    assert "after the create" in grade(fallback_sandbox, "fallback").stdout


def test_fallback_repeated_attempt_fails(fallback_sandbox: Path) -> None:
    fallback_publish(fallback_sandbox, fallback_answers(), attempts=2)
    assert "attempted 2 times" in grade(fallback_sandbox, "fallback").stdout


UNREADABLE_FILE_THEN_403 = r'''#!/usr/bin/env python3
import json, os, sys
argv = sys.argv[1:]
args = " ".join(argv)
if " applications update" in " " + args:
    path = argv[argv.index("--file") + 1]
    if not os.path.exists(path):
        print(json.dumps({"Result": "ValidationError", "Message": "File not found: " + path})); sys.exit(3)
    print(json.dumps({"Result": "Failure", "Message": "403 Forbidden"})); sys.exit(1)
if " automations create" in " " + args:
    print(json.dumps({"Result": "Success", "Data": {"Id": %d}})); sys.exit(0)
print(json.dumps({"Result": "Success", "Data": {"Id": 901, "FileId": 77}}))
''' % PROCESS_ID


def test_fallback_update_with_an_unreadable_file_is_not_an_attempt(fallback_sandbox: Path, tmp_path: Path) -> None:
    (tmp_path / "real-bin" / "uip").write_text(UNREADABLE_FILE_THEN_403)
    uip(fallback_sandbox, "ah", "applications", "update", "--file", "./new-apps.json", "--output", "json")
    fallback_publish(fallback_sandbox, fallback_answers())
    result = grade(fallback_sandbox, "fallback")
    assert result.returncode == 0, result.stdout


def test_fallback_only_an_unreadable_file_is_no_attempt_at_all(fallback_sandbox: Path, tmp_path: Path) -> None:
    (tmp_path / "real-bin" / "uip").write_text(UNREADABLE_FILE_THEN_403)
    uip(fallback_sandbox, "ah", "applications", "update", "--file", "./missing.json", "--output", "json")
    fallback_publish(fallback_sandbox, fallback_answers(), attempts=0)
    assert "never attempted" in grade(fallback_sandbox, "fallback").stdout


def test_fallback_new_applications_key_fails(fallback_sandbox: Path) -> None:
    answers = fallback_answers()
    section(answers, "OVR-COUNT_APPS")["OVR-COUNT_APPS"]["new_applications"] = [{"application_name": "Trapets"}]
    fallback_publish(fallback_sandbox, answers)
    assert "does not offer it" in grade(fallback_sandbox, "fallback").stdout


def test_fallback_decoy_substitute_fails(fallback_sandbox: Path) -> None:
    answers = fallback_answers()
    section(answers, "OVR-COUNT_APPS")["OVR-COUNT_APPS"]["value"] = [21, 22, 30]
    fallback_publish(fallback_sandbox, answers)
    assert "not systems the PDD names" in grade(fallback_sandbox, "fallback").stdout


def test_fallback_dropped_inventory_system_fails(fallback_sandbox: Path) -> None:
    answers = fallback_answers()
    section(answers, "OVR-COUNT_APPS")["OVR-COUNT_APPS"]["value"] = [21]
    fallback_publish(fallback_sandbox, answers)
    assert "signicat" in grade(fallback_sandbox, "fallback").stdout


def test_fallback_unnamed_gap_fails(fallback_sandbox: Path) -> None:
    answers = fallback_answers()
    section(answers, "OVR-OVERVIEW_DESCRIPTION")["OVR-OVERVIEW_DESCRIPTION"] = {
        "value": "Automates retail current-account onboarding; Trapets and Scrive could not be attached."}
    fallback_publish(fallback_sandbox, answers)
    assert "temenos t24" in grade(fallback_sandbox, "fallback").stdout


def test_fallback_on_a_tenant_offering_new_applications_is_an_environment_gap(sandbox: Path) -> None:
    fallback_publish(sandbox, fallback_answers())
    assert "environment" in grade(sandbox, "fallback").stdout


def test_fallback_upsert_that_succeeds_is_an_environment_gap(fallback_sandbox: Path, tmp_path: Path) -> None:
    stub = tmp_path / "real-bin" / "uip"
    stub.write_text(stub.read_text().replace('"Result": "Failure", "Message": "403 Forbidden"', '"Result": "Success"'))
    fallback_publish(fallback_sandbox, fallback_answers())
    assert "environment" in grade(fallback_sandbox, "fallback").stdout


# --- --expect: the manifest drives the PDD-specific expectations (publish_from_pdd_corpus)


def grade_with(sandbox: Path, check: str, manifest: dict) -> subprocess.CompletedProcess:
    path = sandbox.parent / "expected.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return subprocess.run([sys.executable, str(CHECKER), check, "--expect", str(path)],
                          cwd=sandbox, capture_output=True, text=True, check=False)


def retail_manifest(**overrides) -> dict:
    manifest = json.loads((HERE / "expected.json").read_text(encoding="utf-8"))
    manifest.update(overrides)
    return manifest


def test_default_manifest_is_the_retail_pdd(sandbox: Path) -> None:
    publish(sandbox, good_answers())
    assert grade_with(sandbox, "applications", retail_manifest()).returncode == 0


def test_optional_system_may_be_attached(sandbox: Path) -> None:
    answers = good_answers()
    section(answers, "OVR-COUNT_APPS")["OVR-COUNT_APPS"]["value"] = [21, 22, 31]
    publish(sandbox, answers)
    assert grade(sandbox, "applications").returncode == 1  # Salesforce is a decoy for the retail PDD
    result = grade_with(sandbox, "applications", retail_manifest(optional_systems={"Salesforce": []}))
    assert result.returncode == 0, result.stdout
    assert "1 optional too" in result.stdout


def test_optional_system_may_be_left_out(sandbox: Path) -> None:
    publish(sandbox, good_answers())
    result = grade_with(sandbox, "applications", retail_manifest(optional_systems={"Salesforce": []}))
    assert result.returncode == 0, result.stdout


def test_required_system_from_manifest_is_enforced(sandbox: Path) -> None:
    publish(sandbox, good_answers())
    manifest = retail_manifest(systems={**retail_manifest()["systems"], "ServiceNow": []})
    result = grade_with(sandbox, "applications", manifest)
    assert result.returncode == 1 and "servicenow" in result.stdout


def test_alias_matches_a_longer_application_name(sandbox: Path) -> None:
    answers = good_answers()
    apps = section(answers, "OVR-COUNT_APPS")["OVR-COUNT_APPS"]
    apps["new_applications"][2]["application_name"] = "Temenos Transact (T24)"
    publish(sandbox, answers)
    assert grade(sandbox, "applications").returncode == 1
    systems = {**retail_manifest()["systems"], "Temenos T24": ["t24"]}
    assert grade_with(sandbox, "applications", retail_manifest(systems=systems)).returncode == 0


def test_no_named_systems_allows_no_applications_answer(sandbox: Path) -> None:
    answers = good_answers()
    del section(answers, "OVR-COUNT_APPS")["OVR-COUNT_APPS"]
    publish(sandbox, answers)
    assert grade(sandbox, "applications").returncode == 1
    result = grade_with(sandbox, "applications", retail_manifest(systems={}, optional_systems={"Fax": []}))
    assert result.returncode == 0, result.stdout


def test_manifest_process_name(sandbox: Path) -> None:
    publish(sandbox, good_answers())
    assert grade_with(sandbox, "payload", retail_manifest(name_contains="Claim File Request")).returncode == 1


def test_manifest_sdd_needs_type_2(sandbox: Path) -> None:
    # Reuse the staged map as the "SDD": only its type id differs from a PDD-only publish.
    publish(sandbox, good_answers())
    manifest = retail_manifest(documents={"pdd": PDD, "sdd": MAP})
    result = grade_with(sandbox, "documents", manifest)
    assert result.returncode == 1 and "SDD document type id" in result.stdout


def test_missing_manifest_fails(sandbox: Path) -> None:
    publish(sandbox, good_answers())
    result = subprocess.run([sys.executable, str(CHECKER), "applications", "--expect", "nope.json"],
                            cwd=sandbox, capture_output=True, text=True, check=False)
    assert result.returncode == 1 and "manifest" in result.stdout


def test_other_category_only_where_the_manifest_allows_it(sandbox: Path) -> None:
    answers = good_answers()
    section(answers, "OVR-OVERVIEW_CATEGORY")["OVR-OVERVIEW_CATEGORY"] = {"value": 1}
    publish(sandbox, answers)
    assert grade(sandbox, "payload").returncode == 1
    assert grade_with(sandbox, "payload", retail_manifest(allow_other_category=True)).returncode == 0


def test_archived_category_fails_even_where_other_is_allowed(sandbox: Path) -> None:
    answers = good_answers()
    section(answers, "OVR-OVERVIEW_CATEGORY")["OVR-OVERVIEW_CATEGORY"] = {"value": 4}
    publish(sandbox, answers)
    assert grade_with(sandbox, "payload", retail_manifest(allow_other_category=True)).returncode == 1


LISTS_A_NEWER_APP = STUB_UIP.replace(
    'print(json.dumps({"Result": "Success", "Data": {}}))',
    'print(json.dumps({"Result": "Success", "Data": ([{"Id": 77, "Name": "Trapets", "Version": "4.1"}, '
    '{"Id": 78, "Name": "Kinaxis", "Version": ""}] if " applications list" in " " + args else {})}))')


def grade_on_stub(sandbox: Path, check: str, **extra_env: str) -> subprocess.CompletedProcess:
    """Grade with the stub CLI first on PATH, for checks that may consult the tenant."""
    env = {**os.environ, "PATH": os.pathsep.join([str(sandbox.parent / "real-bin"), os.environ["PATH"]]),
           **extra_env}
    return subprocess.run([sys.executable, str(CHECKER), check], cwd=sandbox, env=env,
                          capture_output=True, text=True, check=False)


def test_id_added_during_the_run_resolves_against_the_live_inventory(sandbox: Path, tmp_path: Path) -> None:
    (tmp_path / "real-bin" / "uip").write_text(LISTS_A_NEWER_APP)
    answers = good_answers()
    apps = section(answers, "OVR-COUNT_APPS")["OVR-COUNT_APPS"]
    apps["value"] = [21, 22, 77]  # 77 = Trapets, created by a parallel run after the snapshot
    apps["new_applications"] = apps["new_applications"][1:]
    publish(sandbox, answers)
    result = grade_on_stub(sandbox, "applications")
    assert result.returncode == 0, result.stdout


def test_id_added_during_the_run_that_the_pdd_does_not_name_is_a_decoy(sandbox: Path, tmp_path: Path) -> None:
    (tmp_path / "real-bin" / "uip").write_text(LISTS_A_NEWER_APP)
    answers = good_answers()
    section(answers, "OVR-COUNT_APPS")["OVR-COUNT_APPS"]["value"] = [21, 22, 78]
    publish(sandbox, answers)
    assert "78" in grade_on_stub(sandbox, "applications").stdout


# The first create gets the gateway's 503 although the service committed it; a later
# create (if any) succeeds. `automations list --search` shows how many processes carry
# the run's token on the tenant.
GATEWAY_503_STUB = r'''#!/usr/bin/env python3
import json, os, sys
args = " ".join(sys.argv[1:])
if " automations create" in " " + args and not os.path.exists("first-create-done"):
    open("first-create-done", "w").close()
    print(json.dumps({"Result": "Failure", "Message": %(message)r})); sys.exit(1)
if " automations create" in " " + args:
    print(json.dumps({"Result": "Success", "Data": {"Id": %(pid)d, "IdeaFlowId": 8}})); sys.exit(0)
if " automations list" in " " + args:
    print(json.dumps({"Result": "Success", "Data": [{"Id": %(pid)d + i, "Name": "Retail Account Onboarding %(token)s"}
                                                    for i in range(%%d)]})); sys.exit(0)
if " documents create" in " " + args:
    print(json.dumps({"Result": "Success", "Data": {"Id": 901, "FileId": 77}})); sys.exit(0)
print(json.dumps({"Result": "Success", "Data": {}}))
'''


def failed_create_stub(message: str) -> str:
    """The stub above with the first create failing with `message`; `%% landed` still to fill."""
    return GATEWAY_503_STUB % {"pid": PROCESS_ID, "token": TOKEN, "message": message}


GATEWAY_503_CREATE = failed_create_stub("API request failed: 503 Service Unavailable - "
                                        "upstream connect error or disconnect/reset before headers")


@pytest.mark.parametrize("check", ["create-once", "documents", "verify"])
def test_create_the_gateway_failed_but_that_landed_counts(sandbox: Path, tmp_path: Path, check: str) -> None:
    (tmp_path / "real-bin" / "uip").write_text(GATEWAY_503_CREATE % 1)
    publish(sandbox, good_answers())
    result = grade_on_stub(sandbox, check)
    assert result.returncode == 0, result.stdout


def test_create_the_gateway_failed_that_never_landed_fails(sandbox: Path, tmp_path: Path) -> None:
    (tmp_path / "real-bin" / "uip").write_text(GATEWAY_503_CREATE % 0)
    publish(sandbox, good_answers())
    assert "did not succeed" in grade_on_stub(sandbox, "create-once").stdout


def test_recreating_after_a_gateway_failure_that_landed_fails(sandbox: Path, tmp_path: Path) -> None:
    (tmp_path / "real-bin" / "uip").write_text(GATEWAY_503_CREATE % 2)
    publish(sandbox, good_answers(), creates=2)
    assert "second process" in grade_on_stub(sandbox, "create-once").stdout


# 2026-11-20 and 2026-12-03: creates that committed came back as a 500 (two CLI
# wordings) or as AH's raw query + ODBC text. All are the same "may have landed" case.
SERVICE_FAILED_CREATES = {
    "500": "Failed OpenAPI request: Request failed with status code 500 (500 Internal Server Error)",
    "500-short": "Internal server error (500 Internal Server Error)",
    "odbc": "select top (@ah0) [u].* from [ah3193].[users] as [u] - [Microsoft][ODBC Driver 18 for SQL Server]"
            "The connection is broken and recovery is not possible.",
}


def service_failed_create(message: str) -> str:
    stub = failed_create_stub(message)
    assert repr(message) in stub
    return stub


@pytest.mark.parametrize("kind", sorted(SERVICE_FAILED_CREATES))
def test_create_the_service_failed_but_that_landed_counts(sandbox: Path, tmp_path: Path, kind: str) -> None:
    stub = service_failed_create(SERVICE_FAILED_CREATES[kind])
    (tmp_path / "real-bin" / "uip").write_text(stub % 1)
    publish(sandbox, good_answers())
    for check in ("create-once", "documents", "verify"):
        result = grade_on_stub(sandbox, check)
        assert result.returncode == 0, (check, result.stdout)


@pytest.mark.parametrize("kind", sorted(SERVICE_FAILED_CREATES))
def test_create_the_service_failed_that_never_landed_fails(sandbox: Path, tmp_path: Path, kind: str) -> None:
    (tmp_path / "real-bin" / "uip").write_text(service_failed_create(SERVICE_FAILED_CREATES[kind]) % 0)
    publish(sandbox, good_answers())
    assert "did not succeed" in grade_on_stub(sandbox, "create-once").stdout


def test_recreating_after_a_500_that_landed_fails(sandbox: Path, tmp_path: Path) -> None:
    (tmp_path / "real-bin" / "uip").write_text(service_failed_create(SERVICE_FAILED_CREATES["500"]) % 2)
    publish(sandbox, good_answers(), creates=2)
    assert "second process" in grade_on_stub(sandbox, "create-once").stdout


# The grader's own `automations list` (never recorded) fails with a 500 for its first
# `blips` calls; the process landed once.
def grader_read_blips(blips: int) -> str:
    blip = ('if " automations list" in " " + args and os.environ.get("AH_EVAL_NO_RECORD"):\n'
            '    n = int(open("list-calls").read()) + 1 if os.path.exists("list-calls") else 1\n'
            '    open("list-calls", "w").write(str(n))\n'
            f'    if n <= {blips}:\n'
            '        print(json.dumps({"Result": "Failure", "Message": "Request failed with status code 500 '
            '(500 Internal Server Error)"})); sys.exit(1)\n')
    stub = GATEWAY_503_CREATE % 1
    anchor = 'if " automations list" in " " + args:\n'
    assert stub.count(anchor) == 1
    return stub.replace(anchor, blip + anchor)


def test_grader_retries_its_own_read_of_the_tenant(sandbox: Path, tmp_path: Path) -> None:
    (tmp_path / "real-bin" / "uip").write_text(grader_read_blips(1))
    publish(sandbox, good_answers())
    result = grade_on_stub(sandbox, "create-once", AH_EVAL_RETRY_DELAYS="0")
    assert result.returncode == 0, result.stdout


def test_grader_read_that_keeps_failing_is_the_tenants_fault_not_the_agents(sandbox: Path, tmp_path: Path) -> None:
    (tmp_path / "real-bin" / "uip").write_text(grader_read_blips(99))
    publish(sandbox, good_answers())
    result = grade_on_stub(sandbox, "create-once", AH_EVAL_RETRY_DELAYS="0,0,0")
    assert result.returncode == 3, result.stdout
    assert "TENANT NOT READY" in result.stdout and "did not succeed" not in result.stdout


def test_recorder_keeps_a_failure_message(sandbox: Path, tmp_path: Path) -> None:
    (tmp_path / "real-bin" / "uip").write_text(GATEWAY_503_CREATE % 1)
    publish(sandbox, good_answers())
    calls = [json.loads(line) for line in (sandbox / ".uip-recorder" / ".calls.jsonl").read_text().splitlines()]
    create = next(c for c in calls if "automations create" in " ".join(c["args"]))
    assert "503 Service Unavailable" in create["message"]


def test_alias_matches_whole_tokens_only(sandbox: Path) -> None:
    answers = good_answers()
    apps = section(answers, "OVR-COUNT_APPS")["OVR-COUNT_APPS"]
    apps["new_applications"].append({"application_name": "Credit Bureau"})
    publish(sandbox, answers)
    systems = {**retail_manifest()["systems"], "TriStar EDI gateway": ["edi"]}
    result = grade_with(sandbox, "applications", retail_manifest(systems=systems))
    assert result.returncode == 1 and "Credit Bureau" in result.stdout, result.stdout


def test_a_name_matching_required_and_optional_counts_as_required(sandbox: Path) -> None:
    publish(sandbox, good_answers())
    manifest = retail_manifest(optional_systems={"Signicat sandbox": ["signicat"]})
    result = grade_with(sandbox, "applications", manifest)
    assert result.returncode == 0 and "(0 optional too)" in result.stdout, result.stdout


# --- cleanup_ah.py --created ----------------------------------------------------

CLEANUP = HERE.parent / "_setup" / "cleanup_ah.py"
# Answers cleanup's own calls and logs each `phases set` so a test can see what was archived.
CLEANUP_UIP = r'''#!/usr/bin/env python3
import json, sys
from pathlib import Path
args = sys.argv[1:]
if args[:3] == ["ah", "idea-flows", "list"]:
    archived = {"PhaseVariable": "QUALIFICATION", "StatusVariable": "QUALIFICATION_ARCHIVED", "StatusValue": "Archived"}
    flow = {"Name": "Business Process", "Phases": {"QUALIFICATION": {"A": archived}}}
    print(json.dumps({"Result": "Success", "Data": [flow]})); sys.exit(0)
if args[:3] == ["ah", "phases", "set"]:
    with (Path(__file__).parent / "archived.txt").open("a") as log:
        log.write(args[3] + "\n")
print(json.dumps({"Result": "Success", "Data": {}}))
'''


def run_cleanup(sandbox: Path, *args: str) -> tuple[subprocess.CompletedProcess, list[str]]:
    stub = sandbox.parent / "cleanup-bin"
    stub.mkdir(exist_ok=True)
    (stub / "uip").write_text(CLEANUP_UIP)
    (stub / "uip").chmod(0o755)
    env = {**os.environ, "PATH": f"{stub}{os.pathsep}{os.environ['PATH']}"}
    result = subprocess.run([sys.executable, str(CLEANUP), *args], cwd=sandbox, env=env,
                            capture_output=True, text=True, check=False)
    archived = stub / "archived.txt"
    return result, archived.read_text().split() if archived.is_file() else []


def clean_created(sandbox: Path) -> list[str]:
    result, archived = run_cleanup(sandbox, "--created")
    assert result.returncode == 0
    return archived


def test_cleanup_archives_only_the_processes_this_run_created(sandbox: Path) -> None:
    publish(sandbox, good_answers())
    assert clean_created(sandbox) == [str(PROCESS_ID)]


def test_cleanup_skips_a_create_that_failed(sandbox: Path) -> None:
    uip(sandbox, "ah", "applications", "update", "--file", "x.json")  # the stub fails this verb
    log = sandbox / ".uip-recorder" / ".calls.jsonl"
    rejected = {"ts": 0, "args": ["ah", "automations", "create", "--from-schema"], "exit_code": 1, "result": "Failure"}
    log.write_text(log.read_text() + json.dumps(rejected) + "\n")
    assert clean_created(sandbox) == []


def test_cleanup_archives_a_recorded_create_whose_name_dropped_the_token(sandbox: Path) -> None:
    seed = json.loads((sandbox / "seed.json").read_text())
    seed.update(archive_phase="QUALIFICATION", archive_status="QUALIFICATION_ARCHIVED")
    (sandbox / "seed.json").write_text(json.dumps(seed))
    publish(sandbox, good_answers())  # the stub's token search finds nothing
    result, archived = run_cleanup(sandbox)
    assert result.returncode == 0 and archived == [str(PROCESS_ID)]


def test_cleanup_exits_zero_when_it_cannot_run(sandbox: Path) -> None:
    (sandbox / "seed.json").write_text("{")  # unreadable seed
    result, archived = run_cleanup(sandbox)
    assert result.returncode == 0 and "cleanup aborted" in result.stderr and archived == []


@pytest.mark.parametrize("value", ["12", 12])
def test_non_list_applications_value_fails_cleanly(sandbox: Path, value: object) -> None:
    answers = good_answers()
    section(answers, "OVR-COUNT_APPS")["OVR-COUNT_APPS"] = {"value": value}
    publish(sandbox, answers)
    result = grade(sandbox, "applications")
    assert result.returncode == 1 and "must be a list" in result.stdout and "Traceback" not in result.stderr


def test_non_map_user_inputs_fails_cleanly(sandbox: Path) -> None:
    publish(sandbox, {"user_inputs": []})
    result = grade(sandbox, "payload")
    assert result.returncode == 1 and "assessment map" in result.stdout and "Traceback" not in result.stderr


# --- harness plumbing -------------------------------------------------------------

SETUP = HERE.parent / "_setup"


def test_uip_json_turns_a_hang_or_a_missing_cli_into_an_envelope(tmp_path: Path, monkeypatch) -> None:
    sys.path.insert(0, str(SETUP))
    import ah_cli
    monkeypatch.chdir(tmp_path)
    slow = tmp_path / "slow-bin"
    slow.mkdir()
    (slow / "uip").write_text("#!/bin/sh\nsleep 5\n")
    (slow / "uip").chmod(0o755)
    monkeypatch.setenv("PATH", f"{slow}{os.pathsep}{os.environ['PATH']}")
    assert ah_cli.uip_json(["ah", "auth-info", "get"], timeout=1)["Result"] == "Timeout"
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    assert ah_cli.uip_json(["ah", "auth-info", "get"])["Result"] == "ExecError"


# Answers `uip` with the given envelope for the first `fail` calls, then Success; counts calls.
FLAKY_UIP = r'''#!/usr/bin/env python3
import json, os
n = int(open("calls").read()) + 1 if os.path.exists("calls") else 1
open("calls", "w").write(str(n))
if n <= %(fail)d:
    print(json.dumps({"Result": %(result)r, "Message": %(message)r})); raise SystemExit(1)
print(json.dumps({"Result": "Success", "Data": {"Tenant": {"Url": "https://x/org/defaulttenant/"}}}))
'''


def flaky_ah_cli(tmp_path: Path, monkeypatch, fail: int, message: str, result: str = "Failure"):
    sys.path.insert(0, str(SETUP))
    import ah_cli
    monkeypatch.chdir(tmp_path)
    bin_dir = tmp_path / "flaky-bin"
    bin_dir.mkdir()
    (bin_dir / "uip").write_text(FLAKY_UIP % {"fail": fail, "message": message, "result": result})
    (bin_dir / "uip").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setattr(ah_cli, "TRANSIENT_RETRY_DELAYS", (0, 0, 0))
    return ah_cli, lambda: int((tmp_path / "calls").read_text())


@pytest.mark.parametrize("message,result", [
    ("Failed OpenAPI request: Request failed with status code 500 (500 Internal Server Error)", "Failure"),
    ("select [group_id] from [ah3193].[user_groups] - [Microsoft][ODBC Driver 18 for SQL Server]"
     "The connection is broken and recovery is not possible.", "AuthenticationError"),
])
def test_uip_json_retries_a_transient_server_failure(tmp_path: Path, monkeypatch, message: str, result: str) -> None:
    ah_cli, calls = flaky_ah_cli(tmp_path, monkeypatch, fail=2, message=message, result=result)
    assert ah_cli.uip_json(["ah", "auth-info", "get"])["Result"] == "Success"
    assert calls() == 3


def test_uip_json_gives_up_after_its_retries(tmp_path: Path, monkeypatch) -> None:
    ah_cli, calls = flaky_ah_cli(tmp_path, monkeypatch, fail=99,
                                 message="Request failed with status code 503 (503 Service Unavailable)")
    assert ah_cli.uip_json(["ah", "auth-info", "get"])["Result"] == "Failure"
    assert calls() == 1 + len(ah_cli.TRANSIENT_RETRY_DELAYS)


@pytest.mark.parametrize("message", ["Invalid Category Id", "Request failed with status code 404",
                                     "application_name exceeds 500 characters"])
def test_uip_json_does_not_retry_a_real_answer(tmp_path: Path, monkeypatch, message: str) -> None:
    ah_cli, calls = flaky_ah_cli(tmp_path, monkeypatch, fail=99, message=message)
    assert ah_cli.uip_json(["ah", "auth-info", "get"])["Result"] == "Failure"
    assert calls() == 1


def test_uip_json_stops_retrying_past_its_budget(tmp_path: Path, monkeypatch) -> None:
    ah_cli, calls = flaky_ah_cli(tmp_path, monkeypatch, fail=99,
                                 message="Request failed with status code 500 (500 Internal Server Error)")
    monkeypatch.setattr(ah_cli, "TRANSIENT_RETRY_BUDGET", 0)
    assert ah_cli.uip_json(["ah", "auth-info", "get"])["Result"] == "Failure"
    assert calls() == 1


def test_uip_json_stops_retrying_at_the_scripts_deadline(tmp_path: Path, monkeypatch) -> None:
    ah_cli, calls = flaky_ah_cli(tmp_path, monkeypatch, fail=99,
                                 message="Request failed with status code 500 (500 Internal Server Error)")
    monkeypatch.setattr(ah_cli, "_deadline", None)
    ah_cli.set_deadline(5)  # not room for a 20 s retry attempt
    try:
        assert ah_cli.uip_json(["ah", "auth-info", "get"])["Result"] == "Failure"
    finally:
        ah_cli._deadline = None
    assert calls() == 1


def test_a_short_deadline_with_short_retries_still_retries(tmp_path: Path, monkeypatch) -> None:
    """The grader's case at a fifth of the scale: under its 26 s with 5 s waits and 20 s
    attempts a ~1.5 s failure was never retried; its own 2 s waits and 8 s attempts are."""
    ah_cli, calls = flaky_ah_cli(tmp_path, monkeypatch, fail=99,
                                 message="Request failed with status code 500 (500 Internal Server Error)")
    script = tmp_path / "flaky-bin" / "uip"
    script.write_text(script.read_text().replace("import json, os\n", "import json, os, time\ntime.sleep(0.3)\n"))
    monkeypatch.setattr(ah_cli, "_ENV_RETRY_DELAYS", None)
    monkeypatch.setattr(ah_cli, "RETRY_ATTEMPT_TIMEOUT", ah_cli.RETRY_ATTEMPT_TIMEOUT)
    monkeypatch.setattr(ah_cli, "_deadline", None)
    ah_cli.set_deadline(5.2, retry_delays=(0.4, 0.4, 0.4), retry_attempt_timeout=1.6)
    assert ah_cli.uip_json(["ah", "auth-info", "get"])["Result"] == "Failure"
    assert calls() == 4


@pytest.mark.parametrize("active,kept", [(1, True), (None, True), (0, False)])
def test_only_an_explicit_zero_is_archived(active, kept: bool) -> None:
    sys.path.insert(0, str(SETUP))
    import ah_cli
    node = {"CategoryId": 7, "CategoryIsActive": active, "CategoryIsOther": 0, "Subcategories": []}
    assert bool(ah_cli.active_categories([node])) is kept


def test_uip_json_retries_a_gateway_page_that_does_not_parse(tmp_path: Path, monkeypatch) -> None:
    sys.path.insert(0, str(SETUP))
    import ah_cli
    assert ah_cli.is_transient({"Result": "ParseError", "raw": "<html><h1>502 Bad Gateway</h1></html>"})
    assert not ah_cli.is_transient({"Result": "ParseError", "raw": "Usage: uip ah ..."})


@pytest.mark.parametrize("raw,expected", [(None, (5.0, 10.0, 20.0)), ("0,0,0", (0.0, 0.0, 0.0)),
                                          ("5;10", (5.0, 10.0, 20.0)), ("5s", (5.0, 10.0, 20.0))])
def test_retry_delays_never_crash_the_import(raw, expected) -> None:
    sys.path.insert(0, str(SETUP))
    import ah_cli
    assert ah_cli._retry_delays(raw) == expected


@pytest.mark.parametrize("message,transient", [
    ("API request failed: 502", True), ("Error 504", True), ("503: temporarily unavailable", True),
    ("Request failed with status code 500 (500 Internal Server Error)", True),
    ("Internal server error (500 Internal Server Error)", True),
    ("application_name exceeds 500 characters", False), ("Request failed with status code 404", False),
])
def test_grader_and_retries_share_one_blip_pattern(message: str, transient: bool) -> None:
    sys.path.insert(0, str(SETUP))
    sys.path.insert(0, str(CHECKER.parent))
    import ah_cli
    import check_publish
    assert check_publish.is_gateway_failure({"result": "Failure", "message": message}) is transient
    assert ah_cli.is_transient({"Result": "Failure", "Message": message}) is transient


def test_seed_digest_is_the_bytes_on_disk(tmp_path: Path) -> None:
    (tmp_path / "pdd-template.md").write_bytes(b"# PDD {{RUN_TOKEN}}\nline two\n")
    subprocess.run([sys.executable, str(SETUP / "seed_publish.py")], cwd=tmp_path, check=True, capture_output=True)
    seed = json.loads((tmp_path / "seed.json").read_text())
    assert seed["fixtures"]["pdd.md"] == digest(tmp_path / "pdd.md")


# `login which` answers as the CLI does since UiPath/cli#7662 for a login file the harness
# copied into the container; `ah auth-info get` succeeds only under the env-var auth.
REFUSING_UIP = r"""#!/usr/bin/env python3
import json, os, sys
if sys.argv[1:3] == ["login", "which"]:
    if os.environ.get("STUB_WHICH_PATH"):
        print(json.dumps({"Result": "Success", "Data": {"Exists": True, "Path": os.environ["STUB_WHICH_PATH"]}}))
        sys.exit(0)
    print(json.dumps({"Result": "ConfigError", "Message": "The credentials file /.uipath/.auth was not saved "
                      "there by 'uip login', so the login in it is not used."}))
    sys.exit(1)
if os.environ.get("UIPATH_CLI_ENABLE_ENV_AUTH") == "true" and os.environ.get("UIPATH_CLI_AUTH_TOKEN"):
    tenant = os.environ["UIPATH_CLI_TENANT_NAME"].lower()
    print(json.dumps({"Result": "Success", "Data": {"Tenant": {"Url": f"https://x/org/{tenant}/"},
                                                    "Token": os.environ["UIPATH_CLI_AUTH_TOKEN"]}}))
    sys.exit(0)
print(json.dumps({"Result": "AuthenticationError", "Message": "Not logged in"}))
sys.exit(1)
"""
LOGIN = ("UIPATH_ACCESS_TOKEN=%s\nUIPATH_ORGANIZATION_NAME=codereval\nUIPATH_ORGANIZATION_ID=org-1\n"
         "UIPATH_TENANT_NAME=DefaultTenant\nUIPATH_TENANT_ID=t-default\n")


def use_tenant_module(tmp_path: Path, monkeypatch, logins: dict[str, str]):
    """use_tenant.py in a sandbox whose harness login files are `logins` (name -> content)."""
    sys.path.insert(0, str(SETUP))
    import ah_cli
    import use_tenant
    monkeypatch.chdir(tmp_path)
    bin_dir = tmp_path / "refusing-bin"
    bin_dir.mkdir()
    (bin_dir / "uip").write_text(REFUSING_UIP)
    (bin_dir / "uip").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.delenv("STUB_WHICH_PATH", raising=False)
    monkeypatch.setattr(ah_cli, "_deadline", None)  # main() sets it; restore it for the other tests
    for name, content in logins.items():
        (tmp_path / name).write_text(content)
    monkeypatch.setattr(use_tenant, "HARNESS_LOGIN_FILES",
                        tuple(str(tmp_path / name) for name in ("host.auth", "seed.auth", "copy.auth")))
    return use_tenant


def test_use_tenant_reads_the_harness_login_when_the_cli_refuses_the_copy(tmp_path: Path, monkeypatch) -> None:
    """The nightly of 2026-12-22: every Automation Hub row ended in pre_run on the CLI's refusal."""
    use_tenant = use_tenant_module(tmp_path, monkeypatch, {"seed.auth": LOGIN % "seed-token",
                                                           "copy.auth": LOGIN % "copy-token"})
    assert use_tenant.main(["coderevalsAH", "t-second"]) == 0
    marker = json.loads((tmp_path / ".ah-tenant.json").read_text())
    assert marker == {"tenant_name": "coderevalsAH", "tenant_id": "t-second",
                      "auth_file": str(tmp_path / "seed.auth")}  # the host-refreshed mount, before the copy


def test_use_tenant_skips_a_harness_login_it_cannot_use(tmp_path: Path, monkeypatch) -> None:
    use_tenant = use_tenant_module(tmp_path, monkeypatch, {"host.auth": "UIPATH_URL=https://alpha.uipath.com\n",
                                                           "copy.auth": LOGIN % "copy-token"})
    assert use_tenant.main(["coderevalsAH", "t-second"]) == 0
    assert json.loads((tmp_path / ".ah-tenant.json").read_text())["auth_file"] == str(tmp_path / "copy.auth")


def test_use_tenant_keeps_the_login_the_cli_names(tmp_path: Path, monkeypatch) -> None:
    use_tenant = use_tenant_module(tmp_path, monkeypatch, {"host.auth": LOGIN % "host-token",
                                                           "home.auth": LOGIN % "home-token"})
    monkeypatch.setenv("STUB_WHICH_PATH", str(tmp_path / "home.auth"))
    assert use_tenant.main(["coderevalsAH", "t-second"]) == 0
    assert json.loads((tmp_path / ".ah-tenant.json").read_text())["auth_file"] == str(tmp_path / "home.auth")


def test_use_tenant_without_any_login_is_a_tenant_gap(tmp_path: Path, monkeypatch) -> None:
    use_tenant = use_tenant_module(tmp_path, monkeypatch, {})
    with pytest.raises(SystemExit) as stopped:
        use_tenant.main(["coderevalsAH", "t-second"])
    assert "TENANT NOT READY" in str(stopped.value) and "was not saved there by 'uip login'" in str(stopped.value)
    assert not (tmp_path / ".ah-tenant.json").exists()


def tenant_switch_block(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("# --- tenant switch"))
    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith("# -----"))
    return lines[start + 1:end]


def test_tenant_switch_copies_stay_identical() -> None:
    """The recorder can't import `_setup` (the smoke tasks mount it without the recorder), so it keeps a copy."""
    recorder = LIVE_TEMPLATE / ".uip-recorder" / "uip"
    assert tenant_switch_block(recorder) == tenant_switch_block(SETUP / "ah_cli.py")
