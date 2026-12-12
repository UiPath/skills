"""Contract tests for tests/scripts/tenant_catalog.py."""

from __future__ import annotations

import json
import textwrap
from pathlib import Path

import pytest
import tenant_catalog as tc


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(text), encoding="utf-8")
    return path


def task_yaml(task_id: str, body: str = "") -> str:
    return f"task_id: {task_id}\ninitial_prompt: Build it.\n" + textwrap.dedent(body)


@pytest.fixture
def tasks_root(tmp_path: Path) -> Path:
    root = tmp_path / "tasks"
    write(
        root / "demo" / "_setup" / "preflight.py",
        """
        import subprocess
        subprocess.run(["uip", "is", "connections", "list", "uipath-salesforce-slack", "--output", "json"])
        """,
    )
    return root


def report(tasks_root: Path) -> dict:
    return tc.to_json(tc.build_catalog("demo", tasks_root))


def task(result: dict, task_id: str) -> dict:
    return next(t for t in result["tasks"] if t["task_id"] == task_id)


def test_pre_run_helper_makes_the_task_hard_and_records_helper_and_connector(tasks_root: Path) -> None:
    write(
        tasks_root / "demo" / "connector" / "connector.yaml",
        task_yaml(
            "demo-connector",
            """
            sandbox:
              template_sources:
                - type: template_dir
                  path: ../_setup
                  mount_point: _setup
            pre_run:
              - command: 'python3 "_setup/preflight.py"'
            """,
        ),
    )
    result = report(tasks_root)
    entry = task(result, "demo-connector")
    assert entry["tier"] == "hard"
    assert entry["helpers"] == ["preflight.py"]
    assert "connector:::uipath-salesforce-slack" in entry["dependencies"]
    assert entry["blocking"] == [{"dependency": "connector:::uipath-salesforce-slack", "disposition": "substitutable"}]
    assert entry["runs_on_automation_suite"] is False


def test_a_uip_family_without_a_services_rule_still_calls_the_tenant(tasks_root: Path) -> None:
    write(
        tasks_root / "demo" / "api" / "api.yaml",
        task_yaml(
            "demo-api",
            """
            pre_run:
              - command: "uip api-workflow run Main --output json"
            """,
        ),
    )
    entry = task(report(tasks_root), "demo-api")
    assert entry["tier"] == "hard"
    assert "api-workflow run" in entry["tier_evidence"][0]


def test_a_builder_sdk_check_is_offline(tasks_root: Path) -> None:
    write(
        tasks_root / "demo" / "sdk" / "sdk.yaml",
        task_yaml(
            "demo-sdk",
            """
            success_criteria:
              - type: run_command
                command: "uip maestro bpmn check Process.bpmn.ts --output json"
            """,
        ),
    )
    assert task(report(tasks_root), "demo-sdk")["tier"] == "local"


# The CLI's local Business Rules verbs, from its own catalog, so a verb dropped from
# OFFLINE_VERBS, or one the CLI adds under `rules eval`, fails here instead of tiering a task hard.
CATALOG = json.loads((tc.REPO / "assets" / "uip-catalog-snapshot.json").read_text(encoding="utf-8"))["verbs"]
RULES_LOCAL = ["rules refresh", "rules format", "rules validate"] + [
    verb for verb in CATALOG
    if verb.startswith("rules eval ") and verb.split()[2] not in ("runs", "run")
]


def test_the_catalog_lists_the_local_eval_verbs() -> None:
    assert {"rules eval create", "rules eval evaluators create", "rules eval sets delete"} <= set(RULES_LOCAL)


@pytest.mark.parametrize("verb", RULES_LOCAL)
def test_every_local_business_rules_verb_is_offline(verb: str) -> None:
    assert tc.verbs_in(f"uip {verb} --path RiskRules --output json") == set()


@pytest.mark.parametrize("command", [
    # The CLI's aliases, and a verb it may add later: everything under `rules eval` but `runs`.
    "uip rules eval add dp --set Smoke --path RiskRules",
    "uip rules eval remove dp --set Smoke --path RiskRules",
    "uip rules eval evaluator create e --type exact-match --path RiskRules",
    "uip rules eval set delete Smoke --path RiskRules",
    "uip rules eval export --set Smoke --path RiskRules",
])
def test_every_rules_eval_verb_but_runs_is_offline(command: str) -> None:
    assert tc.verbs_in(command) == set()


@pytest.mark.parametrize("command, verb", [
    *((f"uip {group} start --set Smoke --wait", group) for group in tc.TENANT_UNDER_OFFLINE),
    ("uip rules debug RiskRules --inputs '{}'", "rules debug"),
    ("uip rules describe Risk --folder-path Shared", "rules describe"),
])
def test_a_business_rules_tenant_verb_is_behind_the_preview_gate(command: str, verb: str, tasks_root: Path) -> None:
    assert tc.verbs_in(command) == {verb}
    assert "Business Rules" in tc.services_for_verb(verb)
    write(tasks_root / "demo" / "br" / "br.yaml", task_yaml("demo-br", f"""
        success_criteria:
          - type: run_command
            command: "{command.replace('"', chr(92) + '"')} --output json"
        """))
    entry = task(report(tasks_root), "demo-br")
    assert entry["tier"] == "hard"
    assert entry["blocking"] == [{"dependency": f"service:::{tc.BR_PREVIEW}", "disposition": "unavailable"}]


def test_rules_init_needs_studio_webs_project_flag_not_the_service_preview(tasks_root: Path) -> None:
    assert tc.verbs_in("uip rules init RiskRules --output json") == {"rules init"}
    assert tc.services_for_verb("rules init") == ("Studio Web",)
    write(tasks_root / "demo" / "init" / "init.yaml", task_yaml("demo-init", """
        pre_run:
          - command: "uip rules init RiskRules --output json"
        """))
    entry = task(report(tasks_root), "demo-init")
    assert entry["tier"] == "hard"
    assert entry["blocking"] == [{"dependency": f"service:::{tc.SW_BR_PROJECT}", "disposition": "unavailable"}]


def test_a_command_pattern_that_ends_in_the_verb_sends_the_agent_to_the_tenant(tasks_root: Path) -> None:
    write(tasks_root / "demo" / "scaffold" / "scaffold.yaml", task_yaml("demo-scaffold", r"""
        success_criteria:
          - type: command_executed
            tool_name: "Bash"
            command_pattern: 'uip\s+rules\s+init'
        """))
    entry = task(report(tasks_root), "demo-scaffold")
    assert entry["tier"] == "soft"
    assert entry["tier_evidence"] == ["command_executed requires: rules init"]


def test_a_uip_lookup_in_python_is_not_a_command() -> None:
    assert tc.verbs_in("UIP = shutil.which('uip') or 'uip'") == set()


def test_an_entity_definition_is_named_by_its_display_name(tasks_root: Path) -> None:
    write(tasks_root / "demo" / "entity" / "_setup" / "Thing.entity.json", '{"displayName": "ThingEntity", "fields": []}')
    write(
        tasks_root / "demo" / "entity" / "entity.yaml",
        task_yaml(
            "demo-entity",
            """
            sandbox:
              template_sources:
                - type: template_dir
                  path: _setup
                  mount_point: _setup
            pre_run:
              - command: 'python3 "_setup/ensure_folder_entity.py" _setup/Thing.entity.json'
            """,
        ),
    )
    write(tasks_root / "demo" / "entity" / "_setup" / "ensure_folder_entity.py", 'import subprocess\nsubprocess.run(["uip", "df", "entities", "create"])\n')
    entry = task(report(tasks_root), "demo-entity")
    assert "entity:::ThingEntity" in entry["dependencies"]


def test_offline_grader_keeps_the_task_local(tasks_root: Path) -> None:
    write(
        tasks_root / "demo" / "offline" / "offline.yaml",
        task_yaml(
            "demo-offline",
            """
            success_criteria:
              - type: run_command
                command: "uip maestro case validate Case/caseplan.case --output json"
            """,
        ),
    )
    assert task(report(tasks_root), "demo-offline")["tier"] == "local"


def test_imported_function_verbs_count_only_when_the_checker_calls_them(tasks_root: Path) -> None:
    write(
        tasks_root / "demo" / "_shared" / "helpers.py",
        '''
        """Mentions `uip maestro case debug` in prose only."""

        def run_debug(path):
            return ["uip", "maestro", "case", "debug", path]

        def validate(path):
            return ["uip", "maestro", "case", "validate", path]
        ''',
    )
    write(tasks_root / "demo" / "_shared" / "check_live.py", "from helpers import run_debug\nrun_debug('x')\n")
    write(tasks_root / "demo" / "_shared" / "check_static.py", "from helpers import validate\nvalidate('x')\n")
    for name in ("live", "static"):
        write(
            tasks_root / "demo" / name / f"{name}.yaml",
            task_yaml(
                f"demo-{name}",
                f"""
                reference:
                  directory: ..
                success_criteria:
                  - type: run_command
                    command: "python3 $REFERENCE_DIR/_shared/check_{name}.py"
                """,
            ),
        )
    result = report(tasks_root)
    assert task(result, "demo-live")["tier"] == "hard"
    assert task(result, "demo-static")["tier"] == "local"


def test_wrapper_calls_with_literal_arguments_are_tenant_verbs(tasks_root: Path) -> None:
    write(
        tasks_root / "demo" / "diag" / "check.py",
        """
        def uip(*args):
            pass
        uip("maestro", "case", "processes", "list")
        """,
    )
    write(
        tasks_root / "demo" / "diag" / "diag.yaml",
        task_yaml(
            "demo-diag",
            """
            success_criteria:
              - type: run_command
                command: "python3 $REFERENCE_DIR/check.py"
            """,
        ),
    )
    entry = task(report(tasks_root), "demo-diag")
    assert entry["tier"] == "hard"
    assert "maestro case processes" in entry["tier_evidence"][0]


def test_a_wrapper_that_takes_one_list_of_words_is_a_tenant_verb(tasks_root: Path) -> None:
    write(
        tasks_root / "demo" / "pull" / "check.py",
        """
        def _uip(args, timeout):
            pass
        _uip(["maestro", "case", "registry", "pull", "--force"], 240)
        """,
    )
    write(
        tasks_root / "demo" / "pull" / "pull.yaml",
        task_yaml(
            "demo-pull",
            """
            success_criteria:
              - type: run_command
                command: "python3 $REFERENCE_DIR/check.py"
            """,
        ),
    )
    entry = task(report(tasks_root), "demo-pull")
    assert entry["tier"] == "hard"
    assert "maestro case registry" in entry["tier_evidence"][0]


def test_a_child_case_block_is_a_case_management_resource() -> None:
    sdd = textwrap.dedent(
        """
        **Child Case:** Task agentic case
        **Folder Path:** Shared/uipath-maestro-case/CM-Golden-Expense-Reporting-106
        **Resource Identity:** caseManagementId `deecae87-ce5a-4351-b777-92348aff3226` (v1.0.6)
        **Binding Sub-Type:** CaseManagement
        """
    )
    assert tc.extract_sdd_resources(sdd) == [
        (
            "process",
            "casemanagement",
            "Task agentic case",
            "Shared/uipath-maestro-case/CM-Golden-Expense-Reporting-106",
            "deecae87-ce5a-4351-b777-92348aff3226",
            2,
        )
    ]


def test_post_run_cleanup_does_not_raise_the_tier(tasks_root: Path) -> None:
    write(
        tasks_root / "demo" / "_setup" / "cleanup.py",
        'import subprocess\nsubprocess.run(["uip", "solution", "delete", "x"])\n',
    )
    write(
        tasks_root / "demo" / "clean" / "clean.yaml",
        task_yaml(
            "demo-clean",
            """
            sandbox:
              template_sources:
                - type: template_dir
                  path: ../_setup
                  mount_point: _setup
            post_run:
              - command: "python3 _setup/cleanup.py"
            """,
        ),
    )
    assert task(report(tasks_root), "demo-clean")["tier"] == "local"


def test_sdd_task_detail_and_caseplan_binding_become_resources_and_folders(tasks_root: Path) -> None:
    write(
        tasks_root / "demo" / "sdd" / "sdd.yaml",
        task_yaml(
            "demo-sdd",
            """
            description: The uip CLI is already authenticated.
            """,
        ),
    )
    write(
        tasks_root / "demo" / "sdd" / "fixtures" / "sdd.md",
        """
        **Type:** api-workflow

        **Resolved Resource:** WeatherAPI
        **Folder Path:** Shared/uipath-agents/WeatherAPI
        **Resource Identity:** be88b8d6-ec4d-484c-9474-805dd82d8d68
        **Binding Sub-Type:** Api
        """,
    )
    write(
        tasks_root / "demo" / "sdd" / "fixtures" / "caseplan.case",
        """
        {"bindings": [
          {"resource": "process", "resourceSubType": "Agent", "resourceKey": "Shared/Agents.Drafter",
           "propertyAttribute": "name", "default": "Drafter"},
          {"resource": "process", "resourceSubType": "Agent", "resourceKey": "Shared/Agents.Drafter",
           "propertyAttribute": "folderPath", "default": "Shared/Agents"}
        ]}
        """,
    )
    result = report(tasks_root)
    entry = task(result, "demo-sdd")
    assert entry["tier"] == "soft"
    assert "process:api:Shared/uipath-agents/WeatherAPI:WeatherAPI" in entry["dependencies"]
    assert "process:agent:Shared/Agents:Drafter" in entry["dependencies"]
    assert "folder:::Shared/uipath-agents/WeatherAPI" in entry["dependencies"]
    weather = next(d for d in result["dependencies"] if d["name"] == "WeatherAPI")
    assert weather["pinned_ids"] == ["be88b8d6-ec4d-484c-9474-805dd82d8d68"]
    assert weather["disposition"] == "creatable"


def test_connection_id_on_the_line_after_its_connector_key_is_pinned(tasks_root: Path) -> None:
    write(
        tasks_root / "demo" / "conn" / "conn.yaml",
        task_yaml(
            "demo-conn",
            """
            initial_prompt: |
              Use the target tenant.
              **Connector Key:** `uipath-salesforce-slack`
              **Connection:** sandbox · **Connection ID:** `e03f734e-0f80-4e8a-a7c1-0ece309b0ca4`
            """,
        ),
    )
    slack = next(d for d in report(tasks_root)["dependencies"] if d["name"] == "uipath-salesforce-slack")
    assert slack["pinned_ids"] == ["e03f734e-0f80-4e8a-a7c1-0ece309b0ca4"]


def test_an_unknown_connector_is_unclassified_and_fails_strict(
    tasks_root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    write(
        tasks_root / "demo" / "new" / "new.yaml",
        task_yaml(
            "demo-new",
            """
            pre_run:
              - command: "uip is connections list uipath-acme-shipping --output json"
            """,
        ),
    )
    entry = task(report(tasks_root), "demo-new")
    assert entry["blocking"] == [{"dependency": "connector:::uipath-acme-shipping", "disposition": "unclassified"}]
    monkeypatch.setattr(tc, "TASKS_ROOT", tasks_root)
    assert tc.main(["--skill", "demo", "--strict", "--out", str(tasks_root / "out.json")]) == 1
    assert "connector:::uipath-acme-shipping" in capsys.readouterr().err


def test_ixp_project_calls_are_unavailable_on_automation_suite(tasks_root: Path) -> None:
    write(
        tasks_root / "demo" / "ixp" / "ixp.yaml",
        task_yaml(
            "demo-ixp",
            """
            success_criteria:
              - type: run_command
                command: "uip ixp projects list --output json"
            """,
        ),
    )
    entry = task(report(tasks_root), "demo-ixp")
    assert entry["blocking"] == [{"dependency": "service:::IXP projects", "disposition": "unavailable"}]


def test_every_tenant_dependency_in_the_case_suite_has_a_disposition() -> None:
    """A dependency added to a case task fails here until a rule in tenant_catalog.py classifies it."""
    result = tc.to_json(tc.build_catalog("uipath-maestro-case"))
    unclassified = sorted(
        {b["dependency"] for t in result["tasks"] for b in t["blocking"] if b["disposition"] == "unclassified"}
    )
    assert unclassified == []
    assert any(t["tier"] == "hard" for t in result["tasks"])
