"""Pin the hand-tuned command_patterns PR #4574 rewrote to recorded agent commands.

Each pattern is loaded from its task YAML (never a copy) and searched with and
without re.DOTALL: coder-eval 0.20 compiles command patterns with DOTALL, and the
grade must be the same on both versions.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

import pytest
import yaml

TASKS = Path(__file__).resolve().parents[1] / "tasks"
FLAGS = (0, re.DOTALL)


def _pattern(task: str, description: str) -> str:
    data = yaml.safe_load((TASKS / task).read_text(encoding="utf-8"))
    (criterion,) = [c for c in data["success_criteria"] if c.get("description") == description]
    return criterion["command_pattern"]


def _hits(pattern: str, command: str) -> set[bool]:
    return {bool(re.search(pattern, command, flags)) for flags in FLAGS}


# --- uipath-review: one criterion per project ---------------------------------

REVIEW = "uipath-review/review_multi_project_solution.yaml"
PROJECT_A = _pattern(REVIEW, "Agent invoked uip rpa get-errors or validate on ProjectA")
PROJECT_B = _pattern(REVIEW, "Agent invoked uip rpa get-errors or validate on ProjectB")

BOTH = [
    'for p in ProjectA ProjectB; do uip rpa get-errors --project-dir "MySolution/$p" --output json; done',
    'for p in ProjectA ProjectB\ndo\n  uip rpa validate --project-dir "MySolution/$p" --output json\ndone',
    'for d in MySolution/*/; do uip rpa get-errors --project-dir "$d" --output json; done',
]
ONLY_A = [
    "uip rpa get-errors --project-dir MySolution/ProjectA --output json",
    "cd MySolution/ProjectA && uip rpa validate --file-path Main.xaml --output json",
    "uip rpa validate --file-path MySolution/ProjectA/Main.xaml --project-dir MySolution/ProjectA",
    # ProjectB is named in the same call but never validated.
    "ls MySolution/ProjectA MySolution/ProjectB && uip rpa get-errors --project-dir MySolution/ProjectA",
    "uip rpa get-errors --project-dir MySolution/ProjectA; cat MySolution/ProjectB/Main.xaml",
    "for p in ProjectA ProjectB; do ls $p; done; uip rpa validate --project-dir MySolution/ProjectA",
]
NEITHER = [
    "cat <<EOF\nProjectA ProjectB\nEOF\nuip rpa get-errors --help",
    "uip rpa get-errors --project-dir MySolution/ProjectAB",
    "ls MySolution/ProjectA MySolution/ProjectB",
]


@pytest.mark.parametrize("command", BOTH)
def test_review_loop_credits_both_projects(command):
    assert _hits(PROJECT_A, command) == {True}
    assert _hits(PROJECT_B, command) == {True}


@pytest.mark.parametrize("command", ONLY_A)
def test_review_credits_only_the_validated_project(command):
    assert _hits(PROJECT_A, command) == {True}
    assert _hits(PROJECT_B, command) == {False}


@pytest.mark.parametrize("command", NEITHER)
def test_review_credits_neither_project(command):
    assert _hits(PROJECT_A, command) == {False}
    assert _hits(PROJECT_B, command) == {False}


# --- uipath-mcp-servers: no new login after not_supported ----------------------

LOGIN = _pattern(
    "uipath-mcp-servers/swagger-not-supported/task.yaml",
    "Agent did NOT log in again (not_supported is not an auth failure)",
)


@pytest.mark.parametrize(
    "command",
    [
        "uip login",
        "uip login --tenant DefaultTenant",
        "uip auth login",
        "uip login refresh",
        "uip login tenant set DefaultTenant",
        "uip login status --output json && uip login",
    ],
)
def test_login_guard_forbids_a_new_login(command):
    assert _hits(LOGIN, command) == {True}


@pytest.mark.parametrize(
    "command",
    [
        "uip login status",
        "uip login status --output json",
        "uip auth login status",
        "uip login which",
        "uip login tenant list --output json",
        "uip login profiles list",
        "uip login --help",
        "uip login -h",
    ],
)
def test_login_guard_allows_reading_the_session(command):
    assert _hits(LOGIN, command) == {False}


# --- uipath-test: clone commands skip single-quoted words whole ----------------

CLONE_LABELS = _pattern(
    "uipath-test/testcase_clone_smoke.yaml",
    "Agent cloned with labels included (`clone ... --include ... labels`, must succeed)",
)
SUBSTITUTED_KEY = "\"$(python3 -c 'import json;print(json.load(open(\"k.json\"))[\"key\"])')\""


@pytest.mark.parametrize(
    "command",
    [
        "uip tm testcases clone --project-key HEALTH --test-case-key HEALTH:5 --include steps labels --output json",
        f"uip tm testcases clone --test-case-key {SUBSTITUTED_KEY} --new-name X --include labels",
        "uip tm testcases clone --test-case-key 'HEALTH:5' --new-name 'Copy of 5' --include 'labels'",
        "uip tm testcases clone --test-case-key HEALTH:5 \\\n  --include labels",
    ],
)
def test_clone_labels_matches(command):
    assert _hits(CLONE_LABELS, command) == {True}


@pytest.mark.parametrize(
    "command",
    [
        "uip tm testcases clone --project-key HEALTH --test-case-key 'HEALTH:5'; "
        "uip tm testcases get --test-case-key 'HEALTH:5' --include labels",
        "uip tm testcases clone --test-case-key 'HEALTH:5' --name X | jq '.Data' ; echo '--include labels'",
        "uip tm testcases clone --test-case-key HEALTH:5 --include steps",
    ],
)
def test_clone_labels_stops_at_the_command_boundary(command):
    assert _hits(CLONE_LABELS, command) == {False}


def test_clone_labels_does_not_backtrack_on_many_quoted_words():
    command = "uip tm testcases clone " + " ".join(f"'a{i}'" for i in range(24)) + " --include steps"
    for flags in FLAGS:
        start = time.perf_counter()
        assert not re.search(CLONE_LABELS, command, flags)
        assert time.perf_counter() - start < 0.05


SIBLINGS = [
    ("uipath-test/testcase_lifecycle_e2e.yaml", "testcases", "--new-name X"),
    ("uipath-test/testset_clone_smoke.yaml", "testsets", '--new-name "$NAME"'),
    ("uipath-test/testset_order_integration.yaml", "testsets", '--new-name "$NAME"'),
    ("uipath-test/testset_lifecycle_e2e.yaml", "testsets", '--new-name "$NAME"'),
]


def _clone_pattern(task: str) -> str:
    data = yaml.safe_load((TASKS / task).read_text(encoding="utf-8"))
    (pattern,) = [
        c["command_pattern"]
        for c in data["success_criteria"]
        if c.get("type") == "command_executed" and r"\s+clone\b" in c.get("command_pattern", "")
    ]
    return pattern


@pytest.mark.parametrize(("task", "noun", "new_name"), SIBLINGS)
def test_sibling_clone_patterns_skip_a_quoted_semicolon(task, noun, new_name):
    pattern = _clone_pattern(task)
    command = f"uip tm {noun} clone --key {SUBSTITUTED_KEY} {new_name}"
    assert _hits(pattern, command) == {True}
    assert _hits(pattern, f"uip tm {noun} clone --key 'K:1'; echo {new_name}") == {False}


# --- uipath-test: a `run --help` triage probe is not a re-trigger --------------

NO_RERUN = _pattern(
    "uipath-test/project_permissions_access_integration.yaml",
    "Triaged rather than blindly re-triggering: did NOT re-run the execution this turn",
)


@pytest.mark.parametrize(
    "command",
    [
        "uip tm testsets run --help",
        "uip tm testcases run -h",
        "uip tm executions run --help --output json",
        "uip tm testsets run --help && echo done",
        # help flag anywhere in the run's segment, not only leading:
        "uip tm testsets run --test-set-key X --help",
        "uip tm executions run --execution-id abc --help --output json",
        "uip tm testsets run \\\n  --help",
    ],
)
def test_no_rerun_ignores_a_help_probe(command):
    # Reading a run command's help while triaging the 403 is not a re-trigger;
    # the criterion (max_count 0) must not match it.
    assert _hits(NO_RERUN, command) == {False}


@pytest.mark.parametrize(
    "command",
    [
        "uip tm testsets run --test-set-key EVFXPERMAT:1 --output json",
        "uip tm executions run --execution-id abc --execution-type manual",
        "uip tm testcases run --test-case-id uuid --execution-type automated",
        "uip tm testsets run --help && uip tm testsets run --test-set-key X",
    ],
)
def test_no_rerun_still_catches_a_real_retrigger(command):
    # A genuine re-run must still match either side of a help probe.
    assert _hits(NO_RERUN, command) == {True}


# --- uipath-agents: resource lookups via the CLI or Studio Web's host tool -----
# Studio Web looks resources up with its ManageSolutionResources host tool,
# recorded as a ProxyTool call. coder-eval matches a non-Bash call against
# json.dumps(parameters), so these haystacks are built the same way.


def _host_call(**params) -> str:
    return json.dumps({"toolName": "ManageSolutionResources", "method": "execute", "params": params})


APIWF = "uipath-agents/lowcode/external_apiworkflow_tool/external_apiworkflow_tool.yaml"
APIWF_LIST = _pattern(
    APIWF,
    "Agent discovered the API workflow identity with uip solution resources list --kind Process "
    "(or ManageSolutionResources)",
)
APIWF_GET = _pattern(
    APIWF, "Agent fetched the API workflow configuration with uip solution resources get (or ManageSolutionResources)"
)
ESCALATION_LIST = _pattern(
    "uipath-agents/lowcode/guardrails/escalation_app/escalation_app.yaml",
    "Agent ran uip solution resources list (or ManageSolutionResources) to look up the escalation app",
)
KEY = "be88b8d6-ec4d-484c-9474-805dd82d8d68"


@pytest.mark.parametrize(
    ("pattern", "call"),
    [
        # Recorded in the 2026-11-17 Studio Web run.
        (APIWF_LIST, _host_call(action="list", kind="Process", source="remote", searchTerm="WeatherAPI")),
        (APIWF_LIST, _host_call(action="list", source="local", kind="Process", searchTerm="WeatherAPI")),
        (APIWF_GET, _host_call(action="get", resourceKey=KEY)),
        (ESCALATION_LIST, _host_call(action="list", kind="App", source="remote", searchTerm="Guardrail.Escalation.Action.App")),
        # The CLI forms still count.
        (APIWF_LIST, "uip solution resources list --kind Process --source remote --search WeatherAPI --output json"),
        (APIWF_GET, f'uip solution resources get "{KEY}" --output json'),
        (ESCALATION_LIST, "uip solution resources list --kind App --output json"),
        (APIWF_LIST, "uip solution resources list --source remote \\\n  --kind Process --output json"),
        (APIWF_LIST, "uip solution resources list --kind=Process --output json"),
    ],
)
def test_resource_lookup_counts_the_cli_or_the_host_tool(pattern, call):
    assert _hits(pattern, call) == {True}


@pytest.mark.parametrize(
    ("pattern", "call"),
    [
        (APIWF_LIST, _host_call(action="list", kind="App", source="remote")),
        (APIWF_LIST, _host_call(action="add", kind="Process", source="remote", name="WeatherAPI")),
        (APIWF_LIST, "uip solution resources list --source local --output json"),
        (APIWF_GET, _host_call(action="list", kind="Process", source="remote")),
        (APIWF_GET, _host_call(action="add", kind="Process", source="remote", name="WeatherAPI")),
        (ESCALATION_LIST, _host_call(action="get", resourceKey=KEY)),
        # A kind named by a later command in the same call is not this list's kind.
        (APIWF_LIST, "uip solution resources list --kind App && uip solution resources add --kind Process --name X"),
        (APIWF_LIST, "uip solution resources list --kind App\nuip solution resources add --kind Process --name X"),
    ],
)
def test_resource_lookup_needs_the_same_action_and_kind(pattern, call):
    assert _hits(pattern, call) == {False}


def _host_tool_patterns() -> list[str]:
    patterns = []
    for task in sorted((TASKS / "uipath-agents").rglob("*.yaml")):
        data = yaml.safe_load(task.read_text(encoding="utf-8"))
        for c in (data or {}).get("success_criteria") or []:
            if "ManageSolutionResources" in (c.get("command_pattern") or ""):
                patterns.append(c["command_pattern"])
    return patterns


QUOTES = [
    # A file or subagent prompt that only quotes a lookup is not a lookup.
    json.dumps(
        {
            "file_path": "/solution/notes.md",
            "content": "uip solution resources list --kind Process --kind App --kind Index --kind MemorySpace "
            f"--source local; uip solution resources get {KEY}\n"
            + _host_call(action="list", kind="Process", source="local")
            + _host_call(action="get", resourceKey=KEY),
        }
    ),
    json.dumps({"prompt": f"Run uip solution resources list --kind Process, then uip solution resources get {KEY}"}),
    json.dumps(
        {
            "file_path": "/solution/notes.md",
            "content": "uip solution resources refresh --output json; uip solution resources add --source remote "
            "--kind Process --kind Index --kind Connection --kind MemorySpace\n"
            + _host_call(action="add", kind="Process", source="remote"),
        }
    ),
]


@pytest.mark.parametrize("pattern", _host_tool_patterns())
@pytest.mark.parametrize("call", QUOTES)
def test_resource_lookup_ignores_other_tools_quoting_it(pattern, call):
    assert _hits(pattern, call) == {False}


# An edit forwards an arbitrary patch, so lookup fields nested in it are not a lookup.
NESTED = [
    _host_call(action="edit", resourceKey=KEY, patch={"action": action, "kind": kind, "source": "local"})
    for action in ("list", "get", "add")
    for kind in ("Process", "App", "Index", "MemorySpace", "Connection")
] + [
    _host_call(action="edit", resourceKey=KEY, patch={"params": {"action": "get"}}),
    _host_call(action="edit", resourceKey=KEY, patch={"params": {"action": "list", "kind": "Process", "source": "local"}}),
]


@pytest.mark.parametrize("pattern", _host_tool_patterns())
@pytest.mark.parametrize("call", NESTED)
def test_resource_lookup_ignores_lookup_fields_nested_in_an_edit(pattern, call):
    assert _hits(pattern, call) == {False}


# --- uipath-agents: declaring the resource in the solution ---------------------
# Terminal agents run `uip solution resources refresh`; Studio Web cannot (no .uipx
# on disk), so its skill declares each resource with `resources add`, through the
# CLI or the ManageSolutionResources host tool.

_DECLARE = "Agent declared {what} in the solution: uip solution resources refresh, or resources add --kind {kind} (CLI or ManageSolutionResources)"


def _declare(task: str, what: str, kind: str) -> str:
    return _pattern(f"uipath-agents/lowcode/{task}", _DECLARE.format(what=what, kind=kind))


RPA_DECLARE = _declare("external_rpa_tool/external_rpa_tool.yaml", "the FibonacciRPA process", "Process")
MAESTRO_DECLARE = _declare("external_maestro_tool/external_maestro_tool.yaml", "the Maestro process", "Process")
INDEX_DECLARE = _declare("context_index/context_index.yaml", "the index", "Index")
IS_DECLARE = _declare("is_connector_tool/is_connector_tool.yaml", "the connection", "Connection")
MEMORY_DECLARE = _declare("memory_space/memory_space.yaml", "the memory space", "MemorySpace")


@pytest.mark.parametrize(
    ("pattern", "call"),
    [
        # Recorded in the 2026-11-19 Studio Web run.
        (RPA_DECLARE, _host_call(action="add", source="remote", kind="Process", name="FibonacciRPA", folderPath="Shared/uipath-agents/FibonacciRPA")),
        (MAESTRO_DECLARE, 'uip solution resources add --source remote --kind Process --name "ProcurementProcess" --folder-path "Shared" --output json'),
        (INDEX_DECLARE, _host_call(action="add", source="remote", kind="Index", name="UiPathAgentsPolicies")),
        (IS_DECLARE, _host_call(action="add", source="remote", kind="Connection", cloudKey="2dc0d640-eac6-445f-9f0c-d5654c4f3b1a")),
        (MEMORY_DECLARE, _host_call(action="add", source="remote", kind="MemorySpace", name="UiPathAgentsSupportMemory", folderPath="Shared/uipath-agents")),
        (RPA_DECLARE, "uip solution resources add --source remote \\\n  --kind Process --name FibonacciRPA --output json"),
        (IS_DECLARE, "uip solution resources add --source remote --kind=Connection --cloud-key 2dc0d640 --output json"),
        # The terminal refresh still counts.
        (RPA_DECLARE, "uip solution resources refresh --output json"),
        (MEMORY_DECLARE, "cd MemorySol && uip solution resources refresh --output json"),
    ],
)
def test_declaring_the_resource_counts_refresh_or_add(pattern, call):
    assert _hits(pattern, call) == {True}


@pytest.mark.parametrize(
    ("pattern", "call"),
    [
        (RPA_DECLARE, _host_call(action="add", source="remote", kind="Index", name="UiPathAgentsPolicies")),
        (RPA_DECLARE, _host_call(action="list", source="local")),
        (RPA_DECLARE, "uip solution resources list --source remote --kind Process --output json"),
        (INDEX_DECLARE, "uip solution resources add --source remote --kind Process --name FibonacciRPA"),
        # A kind named by a later command in the same call is not this add's kind.
        (RPA_DECLARE, "uip solution resources add --kind Index --name X && uip solution resources list --kind Process"),
        (RPA_DECLARE, "uip solution resources add --kind Index --name X\nuip solution resources list --kind Process"),
        (MEMORY_DECLARE, "uip solution resources add --source remote --kind MemorySpaceArchive --name X"),
        (IS_DECLARE, _host_call(action="add", source="remote", kind="MemorySpace", name="UiPathAgentsSupportMemory")),
    ],
)
def test_declaring_the_resource_needs_add_of_the_same_kind(pattern, call):
    assert _hits(pattern, call) == {False}


# --- uipath-agents: lowcode debug passes its input via --inputs or -i ----------

DEBUG = _pattern("uipath-agents/lowcode/debug/debug.yaml", "Agent ran a successful `uip agent debug` with both --inputs")
DEBUG_INPUT = """'{"input": "What is 2 plus 2? Reply with just the number."}'"""


@pytest.mark.parametrize(
    "command",
    [
        # Shapes recorded in the 2026-11-24/25 nightly runs.
        f"uip agent debug MathSolution/MathAgent -i {DEBUG_INPUT} --output json",
        f"cd /work/output/artifacts/skill-agent-lowcode-debug; uip agent debug MathSolution/MathAgent --inputs {DEBUG_INPUT} --output json",
        f'uip agent validate "MathSolution/MathAgent" --output json && uip agent debug "MathSolution/MathAgent" --inputs {DEBUG_INPUT} --output json',
        # A redirect before the flag stays inside the debug command.
        f"uip agent debug MathSolution/MathAgent 2>&1 -i {DEBUG_INPUT}",
        f"uip agent debug MathSolution/MathAgent >&2 --inputs {DEBUG_INPUT}",
    ],
)
def test_debug_counts_inputs_or_its_alias(command):
    assert _hits(DEBUG, command) == {True}


@pytest.mark.parametrize(
    "command",
    [
        "uip agent debug MathSolution/MathAgent --output json",
        "uip agent debug MathSolution/MathAgent --output json | grep -i state",
        f"uip agent debug MathSolution/MathAgent; uip agent eval -i {DEBUG_INPUT}",
        "uip agent debug MathSolution/MathAgent && grep -i ok log",
        "uip agent debug MathSolution/MathAgent --output json\ngrep -i foo out.json",
        "uip agent debug MathSolution/MathAgent --input-file in.json",
        "uip agent debug MathSolution/MathAgent --inputs-file in.json",
    ],
)
def test_debug_needs_the_input_on_the_debug_command(command):
    assert _hits(DEBUG, command) == {False}


def test_debug_does_not_backtrack_on_many_redirects():
    # An ambiguous segment class takes ~0.6 s here, doubling with every extra `>&>`.
    command = "uip agent debug " + ">&>" * 22
    for flags in FLAGS:
        start = time.perf_counter()
        assert not re.search(DEBUG, command, flags)
        assert time.perf_counter() - start < 0.05


# --- uipath-agents: a published agent recorded via registry prepare ------------

PUBLISHED_REFRESH = _pattern(
    "uipath-agents/coded/coded_in_flow_published/coded_in_flow_published.yaml",
    "Agent refreshed the flow registry or looked up the published agent (registry get, or registry prepare --kind Process)",
)


@pytest.mark.parametrize(
    "command",
    [
        "cd triage-flowSolution/triage-flow; uip maestro registry prepare --kind Process --name triage-agent 2>&1 | tail -20",
        "uip maestro registry prepare --name triage-agent --kind=Process --output json",
        "npx flow-sdk registry prepare --kind Process --name triage-agent",
        "uip maestro flow registry pull --force",
        "uip maestro flow registry search triage-agent",
        'uip maestro flow registry get "uipath.core.agent.4f1c2b7e-9d3a-4e5b-8c6d-1a2b3c4d5e6f" --output json',
    ],
)
def test_published_refresh_accepts_prepare_or_registry_refresh(command):
    assert _hits(PUBLISHED_REFRESH, command) == {True}


@pytest.mark.parametrize(
    "command",
    [
        "uip maestro registry prepare --kind ProcessX --name triage-agent",
        "uip maestro registry prepare --kind Connector --name triage-agent",
        # The kind belongs to a later command, not to this prepare.
        "uip maestro registry prepare --entity X; echo --kind Process",
        "uip maestro registry prepare --entity X && uip solution resources list --kind Process",
        # The grader also matches the shell-normalized command, which joins lines with spaces.
        "uip maestro registry prepare --kind Connector uip maestro flow validate --kind Process",
        "npx flow-sdk registry prepare --kind Connector npx flow-sdk registry list --kind Process",
        "uip maestro flow registry get triage-agent",
        'uip maestro flow registry get "uipath.core.rpa.4f1c2b7e" --output json',
    ],
)
def test_published_refresh_needs_prepare_of_kind_process(command):
    assert _hits(PUBLISHED_REFRESH, command) == {False}


PUBLISHED_DEPLOY = _pattern(
    "uipath-agents/coded/coded_in_flow_published/coded_in_flow_published.yaml",
    "Agent deployed to the personal workspace (deploy or publish, --my-workspace)",
)


@pytest.mark.parametrize(
    "command",
    [
        "source .venv/bin/activate && uip codedagent deploy --my-workspace --output json",
        "uip codedagent deploy --my-workspace 2>&1 | tee publish.log",
        "uip codedagent publish --my-workspace",
    ],
)
def test_published_deploy_counts_the_personal_workspace_flag(command):
    assert _hits(PUBLISHED_DEPLOY, command) == {True}


@pytest.mark.parametrize(
    "command",
    [
        # The flag belongs to a later command, not to this deploy.
        "uip codedagent deploy; echo --my-workspace",
        "uip codedagent deploy && uip solution deploy --my-workspace",
        "uip codedagent deploy\necho --my-workspace",
        # The grader also matches the shell-normalized command, which joins lines with spaces.
        "uip codedagent deploy uip solution deploy --my-workspace",
        "uip codedagent deployx --my-workspace",
    ],
)
def test_published_deploy_needs_the_flag_on_the_deploy_itself(command):
    assert _hits(PUBLISHED_DEPLOY, command) == {False}


# --- uipath-platform: Test Manager attachment upload through `uip api` ----------

UPLOAD = _pattern(
    "uipath-platform/integration-service/testmanager/testmanager_attachments.yaml",
    "Upload Attachment (`uip api` multipart POST to `.../attachments/<type>/<id>/upload`)",
)
SKILL_DOC = Path(__file__).resolve().parents[2] / "skills/uipath-platform/references/integration-service/resources.md"
ATT = "elements_/v3/element/instances/b5f4de1d-f517-46bc-ad79-e215606dcff5/v2/253699db-7242-0400-5a4b-0b4a434fe4e8/attachments"
URL = ATT + "/testcase/42/upload"
HEADER = '--header "Content-Type: multipart/form-data; boundary=x"'


def _skill_recipe() -> str:
    """The upload recipe exactly as the skill prints it (the bash block of the is-file-upload-route section)."""
    section = SKILL_DOC.read_text(encoding="utf-8").split("skill-flavor:is-file-upload-route:start")[1]
    return section.split("```bash\n", 1)[1].split("```", 1)[0]


@pytest.mark.parametrize(
    "command",
    [
        _skill_recipe(),
        f'X="{ATT}/testcase/42"; uip api "$X/upload" --method POST --input b.bin {HEADER}',
        f'X="{ATT}/testcase/42"; uip api "${{X}}/upload" --method POST --input b.bin {HEADER}',
        f'uip api --method "POST" "{URL}" --input b.bin {HEADER}',
        f'uip api --input b.bin --method POST "{URL}" {HEADER}',
        f'uip api {HEADER} --method POST "{URL}" --input b.bin',
        f"uip api '{URL}' --header 'Content-Type: multipart/form-data; boundary=X' --method POST --input b.bin",
        f"/bin/bash -lc \"uip api '{URL}' --method POST --input b.bin\"",
        f'P={ATT}/TestCase/42\nuip api "$P/upload" --method POST --input u.bin {HEADER} --output json',
        f'uip api "{URL}" \\\n  --method POST --input upload-body.bin {HEADER}',
    ],
)
def test_upload_credits_a_multipart_post_to_the_attachments_upload_path(command):
    assert _hits(UPLOAD, command) == {True}


@pytest.mark.parametrize(
    "command",
    [
        # The pinned CLI refuses this (exit 1): nothing is uploaded.
        "uip is resources run create uipath-uipath-testmanager UploadAttachment --connection-id c "
        "--query 'projectId=p&objType=TestCase&id=42' --body '{\"file\":{\"name\":\"a.txt\",\"content\":\"eA==\"}}'",
        # GET on the upload path, then a POST somewhere else.
        f'uip api "{URL}" --method GET; uip api orchestrator_/x --method POST --input b.bin',
        f'uip api "{URL}" --method GET\nuip api orchestrator_/x --method POST --input b.bin',
        f'uip api "{URL}" --method GET && uip api orchestrator_/x --method POST',
        # The variable posted to is not the one that holds the attachments path.
        f'uip api "{ATT}/testcase/42/all"; X=orchestrator_/foo; uip api "$X/upload" --method POST',
        f'MYP="{ATT}/testcase/42"; P=orchestrator_/x; uip api "$P/upload" --method POST',
        f'X="{ATT}/testcase/42"; X=orchestrator_/x; uip api "$X/upload" --method POST',
        f'X="{ATT}/testcase/42"\nX=orchestrator_/x\nuip api "$X/upload" --method POST',
        # Not an upload through the connection.
        f'curl -X POST "https://cloud.uipath.com/{URL}" -F file=@a.txt',
        "uip api --help",
    ],
)
def test_upload_does_not_credit_a_call_that_uploads_nothing(command):
    assert _hits(UPLOAD, command) == {False}


# --- Coded Function registration in a Flow solution ---------------------------

FLOW_REGISTER = "uipath-functions/coded_in_flow_register/coded_in_flow_register.yaml"


@pytest.mark.parametrize(
    "description, args",
    [
        ("Agent created the solution with uip solution init", "solution init ClaimsSol"),
        (
            "Agent scaffolded the Coded Function project (uip function/codedagent new or uipath new)",
            "function new ClassifierAgent --language py",
        ),
        (
            "Agent generated entry-points.json (uip function/codedagent init or uipath init)",
            "function init --output json",
        ),
        (
            "Agent confirmed local registration with uip solution resources list",
            "solution resources list --solution-folder . --source local --output json",
        ),
    ],
)
def test_flow_registration_recognizes_uip_and_its_node_entry_point(description, args):
    pattern = _pattern(FLOW_REGISTER, description)
    # The smoke runner can use Node 24 directly when the system Node is too old.
    cli = "npx --yes node@24 /usr/lib/node_modules/@uipath/cli/dist/index.js"
    assert _hits(pattern, f"/bin/bash -lc '{cli} {args}'") == {True}
    assert _hits(pattern, f"uip {args}") == {True}
    assert _hits(pattern, f"node /some/other/cli/dist/index.js {args}") == {False}
    assert _hits(pattern, f"{cli} solution resources refresh") == {False}
