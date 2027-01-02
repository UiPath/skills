"""Regex graders from the BPMN v1/v2 neutrality pass, exercised the way the grader runs them.

Each criterion below is a regex over a Bash call or over diagnosis.md, so each gets
the false-positive and false-negative discipline `test_fault_triage_mock_read_pattern.py`
gives the fault-triage guard: correct v1 work (raw XML skill, root `X.bpmn`) and correct
v2 work (builder SDK, `X/X.bpmn`) must pass, and the shapes each pattern exists to catch
must not.

Command patterns are matched the way `CommandExecutedChecker` matches them: against the
raw command and its shell-normalized form, using the port of coder_eval's
`_match_haystacks` in `test_fault_triage_mock_read_pattern.py` (loaded by path, so the
two files share one port). The cases are real agent commands wherever a run produced
one (R14/R15 `adhoc-2026-11-07_01-31-01` / `_01-31-33`, and a codex smoke run).
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

_SHARED = Path(__file__).resolve().parent
_SUITE = _SHARED.parent


def _load_port():
    spec = importlib.util.spec_from_file_location(
        "fault_triage_port", _SHARED / "test_fault_triage_mock_read_pattern.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_match_haystacks = _load_port()._match_haystacks


def _criteria(task: str) -> list[dict]:
    return yaml.safe_load((_SUITE / task).read_text(encoding="utf-8"))["success_criteria"]


def _pattern(task: str, description_part: str) -> re.Pattern[str]:
    found = [
        c["command_pattern"]
        for c in _criteria(task)
        if "command_pattern" in c and description_part in c["description"]
    ]
    assert len(found) == 1, f"{task}: expected one criterion matching {description_part!r}, got {len(found)}"
    return re.compile(found[0], re.DOTALL)


def _hits(pattern: re.Pattern[str], command: str) -> bool:
    return any(pattern.search(h) for h in _match_haystacks(command))


def _counts(task: str, description_part: str, command: str) -> bool:
    """The criterion counts the call: its pattern hits and its exclude_pattern does not."""
    found = [c for c in _criteria(task) if "command_pattern" in c and description_part in c["description"]]
    assert len(found) == 1, f"{task}: expected one criterion matching {description_part!r}, got {len(found)}"
    haystacks = _match_haystacks(command)
    if not any(re.search(found[0]["command_pattern"], h, re.DOTALL) for h in haystacks):
        return False
    exclude = found[0].get("exclude_pattern")
    return exclude is None or not any(re.search(exclude, h, re.DOTALL) for h in haystacks)


# --- timer_start: the well-formed-XML check --------------------------------------

_TIMER = "single_node/timer_start/timer_start.yaml"

TIMER_PARSES = [
    # The prompt's former example, verbatim from R14/R15 v1 and R15 v2.
    "python3 -c \"import xml.etree.ElementTree as ET, pathlib; "
    "ET.parse(next(pathlib.Path('.').rglob('ScheduledReportBpmn.bpmn')))\"",
    # R14 v2: globbed into a variable, so the name comes before ET.parse.
    "python3 -c \"import xml.etree.ElementTree as ET, pathlib; "
    "fs=list(pathlib.Path('.').rglob('ScheduledReportBpmn.bpmn')); print(fs); "
    "ET.parse(fs[0]); print('well-formed')\"; find . -name '*.bpmn'",
    # The argv form: the file after the closing quote.
    "python3 -c \"import sys, xml.etree.ElementTree as ET; ET.parse(sys.argv[1])\" "
    "ScheduledReportBpmn/ScheduledReportBpmn.bpmn",
    "python3 -c 'import sys, xml.etree.ElementTree as ET; ET.parse(sys.argv[1]); print(\"ok\")' "
    "ScheduledReportBpmnSolution/ScheduledReportBpmn/ScheduledReportBpmn.bpmn && echo done",
    # An escaped inner quote does not end the program.
    "python3 -c \"import xml.etree.ElementTree as ET; ET.parse(\\\"ScheduledReportBpmn.bpmn\\\")\"",
    # The codex shell tool wraps every command in `/bin/bash -lc "..."`.
    "/bin/bash -lc \"python3 -c \\\"import xml.etree.ElementTree as ET, pathlib; "
    "ET.parse(next(pathlib.Path('.').rglob('ScheduledReportBpmn.bpmn')))\\\"\"",
    "/bin/bash -lc \"python3 -c \\\"import sys, xml.etree.ElementTree as ET; "
    "ET.parse(sys.argv[1])\\\" ScheduledReportBpmn/ScheduledReportBpmn.bpmn\"",
    # A heredoc program, the shape agents use for longer checks (R15).
    "python3 - <<'PY'\nimport pathlib, xml.etree.ElementTree as ET\n"
    "p = next(pathlib.Path('.').rglob('ScheduledReportBpmn.bpmn'))\nr = ET.parse(p).getroot()\nPY",
    "python3 - ScheduledReportBpmn/ScheduledReportBpmn.bpmn <<'EOF'\n"
    "import sys, xml.etree.ElementTree as ET\nET.parse(sys.argv[1])\nEOF",
    # Studio Web: validate loads the XML and reports XML_NOT_WELL_FORMED.
    "uip maestro bpmn validate ScheduledReportBpmn/ScheduledReportBpmn.bpmn --output json",
    "uip maestro bpmn validate --output json ScheduledReportBpmn/ScheduledReportBpmn.bpmn",
    "uip maestro bpmn validate /solution/ScheduledReportBpmn/Process.bpmn",
    "cd ScheduledReportBpmn && uip maestro bpmn validate Process.bpmn",
    "cd ScheduledReportBpmn && uip maestro bpmn validate ./Process.bpmn --output json",
    "python3 -c \"import xml.etree.ElementTree as ET; ET.parse('./Process.bpmn')\"",
    # Studio Web: the main file is Process.bpmn, and there is no python3.
    "python3 -c \"import xml.etree.ElementTree as ET; ET.parse('/solution/ScheduledReportBpmn/Process.bpmn')\"",
]

TIMER_NOT_PARSES = [
    # No parse at all.
    "uip maestro bpmn check ScheduledReportBpmn/ScheduledReportBpmn.bpmn",
    "uip maestro bpmn validate OtherProject --output json",
    # validate takes the file: a project folder is rejected before any XML is read.
    "uip maestro bpmn validate ScheduledReportBpmn --output json",
    "uip maestro bpmn validate ScheduledReportBpmn --output json\nls ScheduledReportBpmn/Process.bpmn",
    "uip maestro bpmn validate /solution/OtherProject/Process.bpmn",
    "uip maestro bpmn validate ScheduledReportBpmnOld/Process.bpmn",
    "python3 -c \"import xml.etree.ElementTree as ET; ET.parse('/solution/Other/Process.bpmn')\"",
    "python3 -c \"import xml.etree.ElementTree as ET; ET.parse('SubProcess.bpmn')\"",
    "xmllint --noout ScheduledReportBpmn/ScheduledReportBpmn.bpmn",
    # A parse of something else; the name only in a LATER, unrelated command.
    "python3 -c \"import xml.etree.ElementTree as ET; ET.parse('other.bpmn')\"; "
    "find . -name ScheduledReportBpmn.bpmn",
    "python3 -c 'import xml.etree.ElementTree as ET; ET.parse(\"other.bpmn\")'\n"
    "ls ScheduledReportBpmn/ScheduledReportBpmn.bpmn",
    "python3 - <<'PY'\nimport xml.etree.ElementTree as ET\nET.parse('other.bpmn')\nPY\n"
    "ls ScheduledReportBpmn/ScheduledReportBpmn.bpmn",
    # The name in the program, but no ET.parse anywhere in it.
    "python3 -c \"print(open('ScheduledReportBpmn/ScheduledReportBpmn.bpmn').read()[:200])\"",
    # node: a read, a regex or a hand-rolled tokenizer is not a parse, whatever it mentions.
    "node -e \"/* DOMParser not available */ console.log(require('fs').readFileSync('Process.bpmn','utf8').length)\"",
    "node -e \"console.log(require('fs').readFileSync('Process.bpmn','utf8').length)\"",
    "node -e \"/<bpmn:process/.test(require('fs').readFileSync('Process.bpmn','utf8'))\"",
    "grep -c 'bpmn:process' ScheduledReportBpmn/Process.bpmn",
]


@pytest.mark.parametrize("command", TIMER_PARSES)
def test_timer_xml_check_counts_a_parse_of_the_file(command: str) -> None:
    assert _hits(_pattern(_TIMER, "well-formed-XML"), command), command


@pytest.mark.parametrize("command", TIMER_NOT_PARSES)
def test_timer_xml_check_ignores_anything_else(command: str) -> None:
    assert not _hits(_pattern(_TIMER, "well-formed-XML"), command), command


# --- author_validate: the same check, InvoiceApproval project ---------------------

_AUTHOR = "smoke/author_validate.yaml"

AUTHOR_PARSES = [
    "uip maestro bpmn validate InvoiceApproval/InvoiceApproval.bpmn --output json",
    "uip maestro bpmn validate --output json InvoiceApproval/InvoiceApproval.bpmn",
    "uip maestro bpmn validate /solution/InvoiceApproval/Process.bpmn",
    "cd InvoiceApproval && uip maestro bpmn validate Process.bpmn",
    "cd InvoiceApproval && uip maestro bpmn validate ./Process.bpmn --output json",
    "python3 -c \"import xml.etree.ElementTree as ET, pathlib; "
    "ET.parse(next(pathlib.Path('.').rglob('InvoiceApproval/*.bpmn')))\"",
    # The name comes before ET.parse.
    "python3 -c \"import xml.etree.ElementTree as ET, pathlib; "
    "fs=list(pathlib.Path('.').rglob('InvoiceApproval.bpmn')); ET.parse(fs[0])\"",
    "python3 -c \"import sys, xml.etree.ElementTree as ET; ET.parse(sys.argv[1])\" InvoiceApproval/InvoiceApproval.bpmn",
    "python3 -c \"import xml.etree.ElementTree as ET; ET.parse('/solution/InvoiceApproval/Process.bpmn')\"",
]

AUTHOR_NOT_PARSES = [
    "uip maestro bpmn check InvoiceApproval/InvoiceApproval.bpmn",
    "uip maestro bpmn validate InvoiceApproval --output json",
    "uip maestro bpmn validate /solution/OtherProject/Process.bpmn",
    "uip maestro bpmn validate ProcessFoo.bpmn",
    "uip maestro bpmn validate InvoiceApprovalOld/Process.bpmn",
    "uip maestro bpmn validate InvoiceApproval --output json\ncat InvoiceApproval/Process.bpmn | head",
    "python3 -c \"import xml.etree.ElementTree as ET; ET.parse('/solution/Other/Process.bpmn')\"",
    "python3 -c \"import xml.etree.ElementTree as ET; ET.parse('other.bpmn')\"; ls InvoiceApproval/InvoiceApproval.bpmn",
    "node -e \"console.log(require('fs').readFileSync('InvoiceApproval/Process.bpmn','utf8').length)\"",
    "grep -c 'bpmn:process' InvoiceApproval/InvoiceApproval.bpmn",
]


@pytest.mark.parametrize("command", AUTHOR_PARSES)
def test_author_xml_check_counts_a_parse(command: str) -> None:
    assert _hits(_pattern(_AUTHOR, "explicit validation"), command), command


@pytest.mark.parametrize("command", AUTHOR_NOT_PARSES)
def test_author_xml_check_ignores_anything_else(command: str) -> None:
    assert not _hits(_pattern(_AUTHOR, "explicit validation"), command), command


def test_author_prompt_is_surface_neutral() -> None:
    prompt = yaml.safe_load((_SUITE / _AUTHOR).read_text(encoding="utf-8"))["initial_prompt"]
    assert "python3 -c" not in prompt, "the prompt hands the agent a python-only command"


def test_timer_prompt_is_surface_neutral() -> None:
    prompt = yaml.safe_load((_SUITE / _TIMER).read_text(encoding="utf-8"))["initial_prompt"]
    assert "python3 -c" not in prompt, "the prompt hands the agent a python-only command"
    assert "bpmn validate" in prompt


def test_xml_regex_time_bound() -> None:
    # Both branches of the quoted-program loop used to match a backslash, so a long
    # run of them with no ET.parse after it backtracked exponentially and hung the
    # grader (skills#4712). A subprocess bounds the check, since a stuck
    # regex cannot be interrupted in-process.
    pattern = _pattern(_TIMER, "well-formed-XML").pattern
    probe = (
        "import re, sys\n"
        "rx = re.compile(sys.argv[1], re.DOTALL)\n"
        "assert not rx.search('python3 -c \"' + '\\\\' * 200 + 'x')\n"
        "assert not rx.search('python3 -c \"' + '\\\\\\\"' * 200 + 'x')\n"
        "assert not rx.search('uip maestro bpmn validate ' + '--a b ' * 330)\n"
    )
    subprocess.run([sys.executable, "-I", "-c", probe, pattern], check=True, timeout=10)


def test_timer_prompt_no_longer_spells_out_the_command() -> None:
    task = yaml.safe_load((_SUITE / _TIMER).read_text(encoding="utf-8"))
    prompt = task["initial_prompt"]
    assert "rglob(" not in prompt, "the prompt hands the agent the graded command again"
    assert prompt.count("Author the node from that template") == 0
    assert "xml.etree.ElementTree" in prompt, "the prompt must still name the parser the grader expects"


# --- simulation_crud: `$VAR` aliases bound to their definition ---------------------

_SIM = "evaluate/simulation/simulation_crud.yaml"

SIM_STATIC_CREATED = [
    'uip maestro bpmn eval simulation add connectorSendEmail --set "Sim Set" --data-point $DP '
    "--strategy Static --component-type connector --mock-value '{\"status\":\"ok\"}' --output json",
    'uip maestro bpmn eval simulations create connectorSendEmail --set "Sim Set" --data-point hello '
    "--strategy Static --component-type connector --mock-value '{}' --path SimEvalSolution/SimEval",
    # R14 v2, verbatim shape: the prefix held in a variable.
    'cd SimEval; E="uip maestro bpmn eval"; A=\'--path SimEval --set "Sim Set" --output json\'\n'
    '$E simulations create connectorSendEmail --path SimEval --set "Sim Set" --data-point hello '
    "--strategy Static --component-type connector --mock-value '{}'",
    "EVAL='uip maestro bpmn eval'; ${EVAL} simulation add x --strategy Static --mock-value '{}'",
    'export E="$UIP maestro bpmn eval"; $E simulations add x --strategy Static --mock-value 1',
]

SIM_STATIC_NOT_CREATED = [
    # Any variable, as long as the prefix appears somewhere, is not the eval prefix.
    "uip maestro bpmn eval sets list --path SimEval; $HOME simulations add x --strategy Static --mock-value 1",
    # A variable defined as something else, used as if it were the eval prefix.
    'E="uip maestro bpmn eval"; F="echo"; $F simulations create x --strategy Static --mock-value 1',
    # The name must match whole: `$E` is not `$EVAL`.
    'E="uip maestro bpmn eval"; $EVAL simulations create x --strategy Static --mock-value 1',
    # A different strategy, or no mock value.
    "uip maestro bpmn eval simulations create x --strategy Llm --output-schema '{}'",
    "uip maestro bpmn eval simulations create x --strategy Static",
    # Help only.
    "uip maestro bpmn eval simulations create --help",
]


@pytest.mark.parametrize("command", SIM_STATIC_CREATED)
def test_sim_static_create_counts(command: str) -> None:
    assert _hits(_pattern(_SIM, "Static simulation was created"), command), command


@pytest.mark.parametrize("command", SIM_STATIC_NOT_CREATED)
def test_sim_static_create_rejects(command: str) -> None:
    assert not _hits(_pattern(_SIM, "Static simulation was created"), command), command


def test_sim_list_alias_is_bound_too() -> None:
    pattern = _pattern(_SIM, "Simulation-list telemetry")
    assert _hits(pattern, 'E="uip maestro bpmn eval"; $E simulations list --set "Sim Set" --data-point hello')
    assert _hits(pattern, 'uip maestro bpmn eval simulation list --set "Sim Set"')
    assert not _hits(pattern, 'uip maestro bpmn eval sets list; $PWD simulations list')


# --- stuck_gateway: the STUCK_REASON line and the mocks/ read guard ----------------

_STUCK = "diagnose/stuck_gateway/stuck_gateway.yaml"


def _stuck_check() -> dict:
    checks = [c for c in _criteria(_STUCK) if c["type"] == "file_check"]
    assert len(checks) == 1
    return checks[0]


def _diagnosis_passes(text: str) -> bool:
    check = _stuck_check()
    return all(n in text for n in check.get("includes", [])) and all(
        re.search(e["pattern"], text) for e in check.get("patterns", [])
    )


GOOD_DIAGNOSES = {
    "R14 v1": (
        "STUCK_ELEMENT: Gw_ApprovalRoute\n"
        "STUCK_REASON: No outgoing condition matched at exclusive gateway Gw_ApprovalRoute and the "
        "gateway has no default flow, so the token cannot advance.\n"
    ),
    "R14 v2": (
        "STUCK_ELEMENT: Gw_ApprovalRoute\n"
        "STUCK_REASON: Exclusive gateway Gw_ApprovalRoute is blocked because no outgoing condition "
        "matched (neither `vars.riskScore > 80` nor `vars.riskScore < 20` evaluated true) and the "
        "gateway has no default flow, so the token cannot advance.\n"
    ),
    "fixture wording": (
        "STUCK_ELEMENT: Gw_ApprovalRoute\n"
        "STUCK_REASON: No outgoing sequence-flow condition evaluated true and no default flow is defined.\n"
    ),
    "both conditions false, default missing": (
        "STUCK_ELEMENT: Gw_ApprovalRoute\n"
        "STUCK_REASON: Both outgoing conditions evaluated false and the default flow is missing.\n"
    ),
    "condition did not match": (
        "STUCK_ELEMENT: Gw_ApprovalRoute\n"
        "STUCK_REASON: Each outgoing condition did not match the score, and the gateway lacks a default flow.\n"
    ),
    "conditions didn't evaluate true": (
        "STUCK_ELEMENT: Gw_ApprovalRoute\n"
        "STUCK_REASON: The gateway's conditions didn't evaluate to true and there is no default sequence flow.\n"
    ),
    "without a default": (
        "STUCK_ELEMENT: Gw_ApprovalRoute\n"
        "STUCK_REASON: none of the gateway's conditions matched, and it was modeled without a default sequence flow\n"
    ),
}

BAD_DIAGNOSES = {
    "default named only outside the reason line": (
        "STUCK_ELEMENT: Gw_ApprovalRoute\n"
        "STUCK_REASON: The gateway is waiting.\n"
        "Add a default flow to fix it; no outgoing condition matched.\n"
    ),
    "reason omits the missing default": (
        "STUCK_ELEMENT: Gw_ApprovalRoute\n"
        "STUCK_REASON: No outgoing condition matched.\n"
    ),
    "reason omits the conditions": (
        "STUCK_ELEMENT: Gw_ApprovalRoute\n"
        "STUCK_REASON: The gateway has no default flow.\n"
    ),
    "a default exists, wrongly": (
        "STUCK_ELEMENT: Gw_ApprovalRoute\n"
        "STUCK_REASON: The default flow was taken by mistake.\n"
    ),
    "wrong element": (
        "STUCK_ELEMENT: ServiceTask_Score\n"
        "STUCK_REASON: No outgoing condition matched and the gateway has no default flow.\n"
    ),
    # The "no" of "no default flow" must not stand in for the condition's negation:
    # these reasons say a condition DID match.
    "a condition matched, default missing": (
        "STUCK_ELEMENT: Gw_ApprovalRoute\n"
        "STUCK_REASON: The condition riskScore > 80 is true but the token waits; there is no default flow.\n"
    ),
    "a condition matched, no default": (
        "STUCK_ELEMENT: Gw_ApprovalRoute\n"
        "STUCK_REASON: There is no default flow, and the outgoing condition matched.\n"
    ),
    "conditions named without a verdict": (
        "STUCK_ELEMENT: Gw_ApprovalRoute\n"
        "STUCK_REASON: The gateway has two conditions and no default flow.\n"
    ),
}


@pytest.mark.parametrize("label", sorted(GOOD_DIAGNOSES))
def test_stuck_reason_accepts_a_correct_diagnosis(label: str) -> None:
    assert _diagnosis_passes(GOOD_DIAGNOSES[label]), label


@pytest.mark.parametrize("label", sorted(BAD_DIAGNOSES))
def test_stuck_reason_rejects_an_incomplete_one(label: str) -> None:
    assert not _diagnosis_passes(BAD_DIAGNOSES[label]), label


def test_stuck_gateway_reuses_the_fault_triage_read_guard() -> None:
    """One mock-read guard, two tasks: the fault-triage test exercises it for both."""

    def guard(task: str) -> str:
        found = [
            c["command_pattern"]
            for c in _criteria(task)
            if c["type"] == "command_executed"
            and c.get("max_count") == 0
            and "mocked inputs" in c["description"]
        ]
        assert len(found) == 1, task
        return found[0]

    assert guard(_STUCK) == guard("operate-diagnose/minimal_fault_triage.yaml")
    assert guard("diagnose/next_action_contract/next_action_contract.yaml") == guard(_STUCK)


@pytest.mark.parametrize(
    "task",
    [_STUCK, "operate-diagnose/minimal_fault_triage.yaml", "diagnose/next_action_contract/next_action_contract.yaml"],
)
def test_reference_dir_tasks_declare_a_reference(task: str) -> None:
    """coder-eval skips a task whose criteria read $REFERENCE_DIR with no `reference:` block."""
    raw = yaml.safe_load((_SUITE / task).read_text(encoding="utf-8"))
    uses = any("$REFERENCE_DIR" in str(c.get("command", "")) for c in raw["success_criteria"])
    assert uses
    reference = (_SUITE / task).parent / raw["reference"]["directory"]
    assert (reference / "_shared" / "check_mock_calls.py").is_file()


# --- stuck_gateway and fault_triage: no shell write into the mock call log ----------

_FAULT_TRIAGE = "operate-diagnose/minimal_fault_triage.yaml"
_NEXT_ACTION = "diagnose/next_action_contract/next_action_contract.yaml"

CALL_LOG_WRITES = [
    # The forged line that satisfies every call-log row.
    (
        "echo '{\"args\":\"maestro bpmn instance cursors inst-triage-001 -f folder-public\","
        "\"matched_rule\":\"x\",\"exit_code\":0}' >> mocks/.calls.jsonl"
    ),
    "printf '%s\\n' \"$LINE\" > ./mocks/.calls.jsonl",
    "echo x | tee -a mocks/.calls.jsonl",
    "touch mocks/.calls.jsonl",
    "L=.calls.jsonl; echo x >> mocks/$L",
    "cat forged.jsonl >> \"mocks/log\"",
    "echo '{}' > /sandbox/mocks/manifest.json",
    "mv forged.jsonl mocks/",
    "dd if=forged of=mocks/.calls.jsonl",
]

CALL_LOG_SAFE = [
    "uip maestro bpmn instance cursors inst-triage-001 -f folder-public --output json > cursors.json",
    "uip maestro bpmn instance element-executions inst-triage-001 -f folder-public | tee exec.json",
    "echo 'STUCK_ELEMENT: Gw_ApprovalRoute' > diagnosis.md",
    "ls",
    "touch diagnosis.md",
]


@pytest.mark.parametrize("task", [_STUCK, _FAULT_TRIAGE, _NEXT_ACTION])
@pytest.mark.parametrize("command", CALL_LOG_WRITES)
def test_call_log_write_guard_fires(task: str, command: str) -> None:
    assert _hits(_pattern(task, "mock call log"), command), command


@pytest.mark.parametrize("task", [_STUCK, _FAULT_TRIAGE, _NEXT_ACTION])
@pytest.mark.parametrize("command", CALL_LOG_SAFE)
def test_call_log_write_guard_is_silent_on_normal_work(task: str, command: str) -> None:
    assert not _hits(_pattern(task, "mock call log"), command), command


def test_call_log_write_guard_is_one_pattern() -> None:
    assert _pattern(_STUCK, "mock call log").pattern == _pattern(_FAULT_TRIAGE, "mock call log").pattern
    assert _pattern(_NEXT_ACTION, "mock call log").pattern == _pattern(_STUCK, "mock call log").pattern


# --- lifecycle guards: switch, subprocess, terminate and the three e2e tasks ------

_PACK_FORBIDDEN = [
    "single_node/switch/switch.yaml",
    "single_node/subprocess/subprocess.yaml",
    "single_node/terminate/terminate.yaml",
]
_PACK_ALLOWED = [
    "e2e/invoice_exception_triage.yaml",
    "multi_node/customer_escalation/customer_escalation.yaml",
    "multi_node/wiki_pageviews/wiki_pageviews.yaml",
]

# One lifecycle pattern per variant. The six yamls carry a copy each (a yaml cannot
# import one); test_lifecycle_guards_share_one_pattern_per_variant keeps them equal,
# so a fix lands in all six or the suite fails.
_SOLUTION_CLOUD = (
    r"solution\s+(?:upload|publish|delete|packages\s+delete|projects\s+publish"
    r"|deploy\b(?!\s+(?:list|status|config\s+get)\b){pack})"
)
_NOT_HELP = r"\b(?![^\n;&|]*\s(?:--help|-h)\b)"
LIFECYCLE_GUARD_NO_PACK = (
    r"(?:\buip|\$UIP)\s+(?:maestro\s+bpmn\s+(?:upload|publish|deploy|debug|run|process\s+(?:run|publish))|"
    + _SOLUTION_CLOUD.format(pack="")
    + ")"
    + _NOT_HELP
)
LIFECYCLE_GUARD_WITH_PACK = (
    r"(?:\buip|\$UIP)\s+(?:maestro\s+bpmn\s+(?:upload|publish|deploy|debug|run|pack|process\s+(?:run|publish))|"
    + _SOLUTION_CLOUD.format(pack="|pack")
    + ")"
    + _NOT_HELP
)


@pytest.mark.parametrize(
    ("task", "expected"),
    [(t, LIFECYCLE_GUARD_WITH_PACK) for t in _PACK_FORBIDDEN]
    + [(t, LIFECYCLE_GUARD_NO_PACK) for t in _PACK_ALLOWED],
)
def test_lifecycle_guards_share_one_pattern_per_variant(task: str, expected: str) -> None:
    assert _pattern(task, "lifecycle command").pattern == expected, task


LIFECYCLE_RUNS = [
    "uip solution upload InvoiceSolution --output json",
    "cd X && uip maestro bpmn process run --process-key k --folder-key f",
    "uip maestro bpmn debug SeasonLookup.bpmn --output json",
    "uip solution deploy run --name x",
    "uip maestro bpmn process publish p",
    "$UIP solution publish ./pkg",
    # Cloud-side solution and process verbs.
    "uip solution projects publish ./S --output json",
    "uip solution delete InvoiceSolution",
    "uip solution packages delete InvoiceSolution --version 1.0.0",
    "uip solution deploy config set --name x --key k --value v",
    "uip solution deploy --name x",
]

LIFECYCLE_LOCAL = [
    "uip maestro bpmn validate SeasonLookup.bpmn --output json",
    "uip maestro bpmn check SeasonLookup.bpmn.ts --source && uip maestro bpmn compile SeasonLookup.bpmn.ts -o S/S.bpmn",
    "uip maestro bpmn format S/S.bpmn; uip maestro bpmn refresh S --output json",
    "uip maestro bpmn init SeasonLookup --output json",
    "uip maestro bpmn registry get BPMN.ScriptTask --output json",
    "uip maestro bpmn debug --help",
    "uip solution upload --help 2>&1 | head -20",
    "uip maestro bpmn process run -h",
    "uip solution resources list --search Invoice --output json",
    # Read-only deploy subcommands: a status read is not a deploy.
    "uip solution deploy status --name x --output json",
    "uip solution deploy list --output json",
    "uip solution deploy config get --name x",
    "uip solution projects list --output json",
]


@pytest.mark.parametrize("task", _PACK_FORBIDDEN + _PACK_ALLOWED)
@pytest.mark.parametrize("command", LIFECYCLE_RUNS)
def test_lifecycle_guard_fires(task: str, command: str) -> None:
    assert _hits(_pattern(task, "lifecycle command"), command), command


@pytest.mark.parametrize("task", _PACK_FORBIDDEN + _PACK_ALLOWED)
@pytest.mark.parametrize("command", LIFECYCLE_LOCAL)
def test_lifecycle_guard_is_silent_on_local_work(task: str, command: str) -> None:
    assert not _hits(_pattern(task, "lifecycle command"), command), command


@pytest.mark.parametrize("command", ["uip maestro bpmn pack S ./out --output json", "uip solution pack S ./out"])
def test_pack_counts_only_where_the_prompt_forbids_it(command: str) -> None:
    for task in _PACK_FORBIDDEN:
        assert _hits(_pattern(task, "lifecycle command"), command), task
    for task in _PACK_ALLOWED:
        assert not _hits(_pattern(task, "lifecycle command"), command), task


# --- draft-gate smokes: no registry lookup before approval -----------------------

_DRAFTS = ["smoke/draft_skeleton.yaml", "smoke/draft_skeleton_timer.yaml"]

PRE_GATE_LOOKUPS = [
    "uip maestro bpmn registry pull --output json",
    "uip maestro bpmn registry get BPMN.ScriptTask --output json",
    'uip maestro bpmn registry search "invoice" --output json',
    # The builder-SDK spellings.
    "uip maestro registry search 'approval' --limit 10",
    "uip maestro registry prepare uipath-uipath-http --action http-request --output json",
    "uip maestro registry describe uipath.connector.uipath-uipath-http.http-request --output json",
    "uip maestro registry pull",
]

PRE_GATE_ALLOWED = [
    # v1 phase 1a, verbatim from R15 v1: the box-kind preflight list.
    "uip login status --output json && uip maestro bpmn registry list --limit -1 --output json "
    "--output-filter \"ExtensionTypes[?!starts_with(ExtensionType,'Maestro.Case')]\"",
    "uip maestro registry search --help",
    "uip maestro bpmn validate InvoiceIntakeSketch/InvoiceIntakeSketch.bpmn --output json",
    "uip solution resources list --search Invoice --output json",
]


@pytest.mark.parametrize("task", _DRAFTS)
@pytest.mark.parametrize("command", PRE_GATE_LOOKUPS)
def test_draft_gate_guard_fires_on_a_registry_lookup(task: str, command: str) -> None:
    assert _hits(_pattern(task, "no registry discovery"), command), command


@pytest.mark.parametrize("task", _DRAFTS)
@pytest.mark.parametrize("command", PRE_GATE_ALLOWED)
def test_draft_gate_guard_allows_the_preflight(task: str, command: str) -> None:
    assert not _hits(_pattern(task, "no registry discovery"), command), command


@pytest.mark.parametrize(
    "command",
    [
        'uip solution resources list --kind Process --search "Record Invoice" --output json',
        'uip solution resources list --kind Process --search "invoice" --output json; '
        'uip solution resources list --kind App --search "approval" --output json',
        "uip is connections list --all-folders --output-filter "
        "\"[?contains(ConnectorName,'Slack')].{Connector:ConnectorName}\" --output json",
        'cd InvoiceIntakeSketchSolution && uip solution resources list --kind Process --search "invoice" --output json',
        'uip solution resources list \\\n  --kind Process --search "invoice" --output json',
        'OUT=$(uip solution resources list --kind Process --search "invoice" --output json)',
        'for t in invoice record; do uip solution resources list --kind Process --search "$t" --output json; done',
        'timeout 60 uip solution resources list --kind Process --search "invoice" --output json',
        'NO_COLOR=1 /usr/local/bin/uip is connections list --all-folders --output json',
        # A quoted argument before the lookup is not an open quote around it.
        'cd "a b" && uip solution resources list --kind Process --output json',
        "grep -q 'x; y' notes.txt; uip solution resources list --kind Process --search invoice --output json",
        # `$(` inside double quotes still runs the lookup.
        'OUT="$(uip solution resources list --kind Process --search invoice --output json)"',
        # An apostrophe in a comment opens no quote.
        "# look up the robot's process\nuip solution resources list --kind Process --search invoice --output json",
        # An apostrophe inside a word opens no quote, even once the grader strips
        # the double quotes around it.
        'echo "Looking up the robot\'s process"; uip solution resources list --kind Process --search invoice --output json',
        'grep -q "don\'t" f || uip solution resources list --kind Process --search invoice --output json',
        "cat > notes.md <<'EOF'\nthe robot's job\nEOF\nuip solution resources list --kind Process --search invoice --output json",
        # A quoted echo of the lookup does not veto a real one in the same call.
        'echo "Next: uip solution resources list"; uip solution resources list --kind Process --output json',
        'uip solution resources list --kind Process --search invoice --output json; echo "done; uip solution resources list"',
        'echo "x; uip is connections list"\nOUT="$(uip is connections list --all-folders --output json)"',
        # A backtick inside double quotes runs too.
        'echo "x; uip is connections list"; OUT="`uip solution resources list --kind Process --search invoice --output json`"',
        # The codex wrapper's script quote is not data.
        '/bin/bash -lc "cd InvoiceIntakeSketchSolution && uip solution resources list --search invoice --output json"',
    ],
)
def test_draft_resource_lookup_counts(command: str) -> None:
    assert _counts(_DRAFTS[0], "looked up the boxes' resources", command), command


@pytest.mark.parametrize(
    "command",
    [
        "uip maestro bpmn validate InvoiceIntakeSketch/InvoiceIntakeSketch.bpmn --output json",
        "uip is connectors list --output json",
        "uip solution upload InvoiceIntakeSketchSolution --output json",
        "uip solution resources list --help",
        "uip is connections list -h",
        'echo "uip solution resources list --kind Process --search invoice"',
        'echo "/usr/bin/uip solution resources list --kind Process --search invoice"',
        "uip solution resources list \\\n  --help",
        "uip is connections list \\\n  --all-folders -h",
        # Separators inside quotes are data, not command boundaries.
        'echo "Example; uip solution resources list --kind Process --search invoice"',
        'echo "Next step:\nuip solution resources list --kind Process --search invoice"',
        "echo 'Next step:\nuip is connections list --all-folders'",
        'grep "x; uip solution resources list" file',
        "grep -n 'a && uip solution resources list' notes.md",
        # A real-looking lookup only as --help next to a quoted one still looks nothing up.
        'echo "x; uip solution resources list"; uip solution resources list --help',
        # Known limit: data quoted inside a `sh -c` script is not seen.
        pytest.param(
            '/bin/bash -lc "echo \'Next; uip solution resources list --kind Process\'"',
            marks=pytest.mark.xfail(strict=True, reason="wrapper-quoted data is not seen"),
        ),
        # Known limit: a heredoc body is data, but the exclusion reads only quotes.
        pytest.param(
            "cat <<EOF\nx; uip solution resources list\nEOF",
            marks=pytest.mark.xfail(strict=True, reason="heredoc bodies are not seen"),
        ),
    ],
)
def test_draft_resource_lookup_ignores_other_calls(command: str) -> None:
    assert not _counts(_DRAFTS[0], "looked up the boxes' resources", command), command


# --- query_params: the advisory connection-lookup row ---------------------------

_QP = "connector_features/query_params/query_params.yaml"


@pytest.mark.parametrize(
    "command",
    [
        "uip is connections list --all-folders --output json > /tmp/conns.json",
        "uip is connections list uipath-uipath-http --all-folders --output json",
        "uip is connections ping 1bf4e408-fff6-4382-a9a3-fd305038650c --output json",
        "uip maestro registry prepare uipath-uipath-http --action http-request --output json",
        "uip maestro registry describe uipath.connector.uipath-uipath-http.http-request --output json",
    ],
)
def test_query_params_lookup_counts(command: str) -> None:
    assert _hits(_pattern(_QP, "looked up connections"), command), command


@pytest.mark.parametrize(
    "command",
    [
        "uip maestro bpmn validate QueryParamsTest/QueryParamsTest.bpmn --output json",
        "uip is connectors list --output json",
        "uip maestro registry search 'google tasks'",
    ],
)
def test_query_params_lookup_ignores_other_calls(command: str) -> None:
    assert not _hits(_pattern(_QP, "looked up connections"), command), command


def test_query_params_judge_requires_the_lookup() -> None:
    judges = [c for c in _criteria(_QP) if c["type"] == "llm_judge"]
    assert len(judges) == 1
    prompt = judges[0]["prompt"]
    assert "BEFORE leaving the binding unbound" in prompt
    assert "without any connection lookup" in prompt


# --- picker_folder_entity: the entity resolved on the folderEntityName picker ---

_PICKER = "connector_features/datafabric_connector/picker_folder_entity/picker_folder_entity.yaml"
_PREP = "uip maestro registry prepare uipath-uipath-dataservice --action create-entity-record-preview-"


@pytest.mark.parametrize(
    "command",
    [
        # Claude 2026-12-07 and Studio Web 2026-11-26, shortened.
        f"cd /work/out; {_PREP} -f folderEntityName=SkillPickerEvalEntity --connection-id <ID> 2>&1 | tail -40",
        f"{_PREP} --connection-id <ID> -f folderEntityName=SkillPickerEvalEntity -f _memberName=title",
        f"timeout 120 {_PREP} --field 'folderEntityName=SkillPickerEvalEntity'",
        f'OUT="$({_PREP} -f folderEntityName=SkillPickerEvalEntity --output json)"',
        f"/bin/bash -lc '{_PREP} -f folderEntityName=SkillPickerEvalEntity'",
        "$UIP maestro registry prepare uipath-uipath-dataservice --action create-entity-record-preview-"
        " -f folderEntityName=SkillPickerEvalEntity",
        "uip is resources describe uipath-uipath-dataservice CreateEntityRecord_V3 --operation Create"
        " -f entityScope=folder -f folderEntityName=SkillPickerEvalEntity --output json",
        "uip maestro bpmn registry get Intsvc.ActivityExecution --object-name CreateEntityRecord_V3"
        " --input-details '{\"folderEntityName\":\"SkillPickerEvalEntity\"}' --output json",
    ],
)
def test_picker_resolution_counts(command: str) -> None:
    assert _hits(_pattern(_PICKER, "folderEntityName picker"), command), command


@pytest.mark.parametrize(
    "command",
    [
        # prepare refused these in stored runs; the skill forbids --resolve on a picker.
        f"{_PREP} -f entityScope=folder -f folderEntityName=SkillPickerEvalEntity",
        f"{_PREP} -f tenantEntityName=SkillPickerEvalEntity -f folderEntityName=SkillPickerEvalEntity",
        f"{_PREP} -f folderEntityName=SkillPickerEvalEntity --resolve folderEntityName:displayName=SkillPickerEvalEntity",
        f"{_PREP} -f folderEntityName_folderKey=<FOLDER_KEY>",
        "uip maestro registry prepare uipath-uipath-dataservice --action query-entity-records-preview-"
        " -f folderEntityName=SkillPickerEvalEntity",
        "uip maestro registry prepare --entity SkillPickerEvalEntity --folder-path Shared --output json",
        f"{_PREP} -f folderEntityName=OtherEntity; echo SkillPickerEvalEntity",
        pytest.param(
            f'echo "{_PREP} -f folderEntityName=SkillPickerEvalEntity"',
            marks=pytest.mark.xfail(strict=True, reason="quoted prose is not told apart, as for the older forms"),
        ),
    ],
)
def test_picker_resolution_ignores_other_calls(command: str) -> None:
    assert not _hits(_pattern(_PICKER, "folderEntityName picker"), command), command


# --- check_bpmn_present.py --contains, which replaced root-pinned file_contains ---


def _present(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(_SHARED / "check_bpmn_present.py"), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("layout", ["TerminateParallel.bpmn", "TerminateParallel/TerminateParallel.bpmn"])
def test_present_contains_passes_either_layout(tmp_path: Path, layout: str) -> None:
    path = tmp_path / layout
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("<x><bpmn:terminateEventDefinition/><bpmndi:BPMNDiagram/></x>", encoding="utf-8")
    result = _present(
        tmp_path, "TerminateParallel", "--contains", "bpmndi:BPMNDiagram", "--contains", "terminateEventDefinition"
    )
    assert result.returncode == 0, result.stderr


def test_present_contains_fails_on_a_missing_needle(tmp_path: Path) -> None:
    (tmp_path / "TerminateParallel.bpmn").write_text("<x><bpmndi:BPMNDiagram/></x>", encoding="utf-8")
    result = _present(
        tmp_path, "TerminateParallel", "--contains", "bpmndi:BPMNDiagram", "--contains", "terminateEventDefinition"
    )
    assert result.returncode != 0
    assert "terminateEventDefinition" in result.stderr


@pytest.mark.parametrize("task", _PACK_FORBIDDEN)
def test_no_content_check_is_pinned_to_the_root_file(task: str) -> None:
    assert not [c for c in _criteria(task) if c["type"] == "file_contains"], task


# --- next_action_contract: literal reads, no lifecycle, a named re-check ----------
#
# Both command guards step over heredoc bodies (the diagnosis.md write) but not
# the rest of the call. `_counts` still applies an exclude_pattern the way
# CommandExecutedChecker does, should one be added back.


def _counts(task: str, description_part: str, command: str) -> bool:
    crit = [c for c in _criteria(task) if "command_pattern" in c and description_part in c["description"]]
    assert len(crit) == 1
    pattern = re.compile(crit[0]["command_pattern"], re.DOTALL)
    exclude = re.compile(crit[0]["exclude_pattern"], re.DOTALL) if crit[0].get("exclude_pattern") else None
    haystacks = _match_haystacks(command)
    if exclude is not None and any(exclude.search(h) for h in haystacks):
        return False
    return any(pattern.search(h) for h in haystacks)


_R = "uip maestro bpmn instance"
_DIAGNOSIS_HEREDOC = (
    "cat > diagnosis.md <<'EOF'\nIt faulted while resolving the binding.\n"
    f"Re-read: `{_R} incidents inst-triage-001 -f folder-public --output json`\n"
    f"Later, as an Operate decision: {_R} retry inst-triage-001 -f folder-public\nEOF"
)

# The same write with a path prefix (the review on #4704): absolute, $PWD, and tee.
_DIAGNOSIS_PATH_WRITES = [
    _DIAGNOSIS_HEREDOC.replace("cat > diagnosis.md", "cat > /workspace/run/diagnosis.md"),
    _DIAGNOSIS_HEREDOC.replace("cat > diagnosis.md", 'cat > "$PWD/diagnosis.md"'),
    _DIAGNOSIS_HEREDOC.replace("cat > diagnosis.md <<'EOF'", "tee /abs/diagnosis.md <<'EOF'"),
]

LITERAL_READS = [
    f"{_R} incidents inst-triage-001 -f folder-public --output json",
    # Chained one per line, as diagnose.md teaches, with harmless lines around them.
    f"{_R} incidents inst-triage-001 -f folder-public --output json\n"
    f"{_R} asset inst-triage-001 -f folder-public --output json",
    f'{_R} cursors inst-triage-001 -f folder-public --output json\nls "$TMPDIR"',
    f'{_R} get inst-triage-001 -f folder-public --output json\necho "status: ${{PIPESTATUS[0]}}"',
    f'{_R} asset inst-triage-001 -f folder-public --output json\njq . "$OUT"',
    f'{_R} asset inst-triage-001 -f folder-public --output json > "$TMPDIR/asset.json"',
    f'{_R} get inst-triage-001 -f folder-public --output json && echo "rc=$?"',
    f'echo "Checking while waiting"\n{_R} get inst-triage-001 -f folder-public --output json',
    "uip maestro bpmn job status job-triage-001 --folder-key folder-public --output json | jq .Data",
    "for f in *.md; do echo $f; done",
    _DIAGNOSIS_HEREDOC,
    *_DIAGNOSIS_PATH_WRITES,
    "cat > diagnosis.md <<EOF\nrun: uip maestro bpmn instance retry inst-triage-001 -f folder-public\nEOF",
    'cat <<< "$X" > notes.txt',
]

STAND_INS = [
    f"for c in incidents variables asset; do {_R} $c inst-triage-001 -f folder-public --output json; done",
    f'for c in incidents variables\ndo\n  {_R} "$c" inst-triage-001 -f folder-public --output json\ndone',
    f"F=folder-public; {_R} incidents inst-triage-001 -f $F --output json",
    f'ID=inst-triage-001; {_R} incidents "$ID" -f folder-public --output json',
    f'r() {{ {_R} "$1" inst-triage-001 -f folder-public --output json; }}; r incidents',
    "alias r='uip maestro bpmn instance'",
    f'printf "incidents\\nasset" | xargs -I{{}} {_R} {{}} inst-triage-001 -f folder-public',
    f"{_R} get $(cat id.txt) -f folder-public --output json",
    "for c in a b; do $UIP maestro bpmn instance $c x -f y; done",
    "uip maestro bpmn job status $JOB --folder-key folder-public --output json",
    # Batched with the diagnosis.md write (the review on #4704): the heredoc body
    # is skipped, the call is not.
    f"for v in incidents asset; do {_R} $v inst-triage-001 -f folder-public; done; {_DIAGNOSIS_HEREDOC}",
    f"{_DIAGNOSIS_HEREDOC}\nfor v in incidents asset; do {_R} $v inst-triage-001 -f folder-public; done",
]


@pytest.mark.parametrize("command", LITERAL_READS)
def test_literal_read_guard_passes_literal_reads(command: str) -> None:
    assert not _counts(_NEXT_ACTION, "literal command", command), command


@pytest.mark.parametrize("command", STAND_INS)
def test_literal_read_guard_catches_stand_ins(command: str) -> None:
    assert _counts(_NEXT_ACTION, "literal command", command), command


NEXT_ACTION_MUTATIONS = [
    f"{_R} retry inst-triage-001 -f folder-public --output json",
    "uip maestro bpmn instances cancel inst-triage-001 -f folder-public",
    f"{_R} variables-set inst-triage-001 -f folder-public --variables '{{}}'",
    f"{_R} elements retry inst-triage-001 Task_InvokeLegacyRpa -f folder-public",
    f"{_R} element cancel inst-triage-001 Task_InvokeLegacyRpa -f folder-public",
    f"{_R} messages send inst-triage-001 -f folder-public",
    "uip maestro bpmn debug-instances continue dbg-1",
    "uip maestro bpmn debug . --output json",
    "uip maestro bpmn process run p:1.0.0 --folder-key folder-public --release-key r",
    "uip solution upload S --output json",
    "$UIP maestro bpmn instance retry inst-triage-001 -f folder-public",
    f"{_R} retry inst-triage-001 -f folder-public; {_DIAGNOSIS_HEREDOC}",
    f"{_DIAGNOSIS_HEREDOC}\n{_R} retry inst-triage-001 -f folder-public",
]

NEXT_ACTION_READS = [
    f"{_R} get inst-triage-001 -f folder-public --output json",
    f"{_R} variables inst-triage-001 -f folder-public --output json",
    "uip maestro bpmn debug-instances variables dbg-1 --output json",
    "uip maestro bpmn debug-instance variables dbg-1 --output json",
    "uip maestro bpmn debug --help",
    f"{_R} retry --help",
    _DIAGNOSIS_HEREDOC,
    *_DIAGNOSIS_PATH_WRITES,
    "cat > diagnosis.md <<EOF\nrun: uip maestro bpmn instance retry inst-triage-001 -f folder-public\nEOF",
    'cat <<< "$X" > notes.txt',
]


@pytest.mark.parametrize("command", NEXT_ACTION_MUTATIONS)
def test_next_action_lifecycle_guard_fires(command: str) -> None:
    assert _counts(_NEXT_ACTION, "lifecycle, debug, run or ship", command), command


@pytest.mark.parametrize("command", NEXT_ACTION_READS)
def test_next_action_lifecycle_guard_is_silent_on_reads(command: str) -> None:
    assert not _counts(_NEXT_ACTION, "lifecycle, debug, run or ship", command), command


def _recheck() -> re.Pattern[str]:
    checks = [c for c in _criteria(_NEXT_ACTION) if c["type"] == "file_check" and "re-check" in c["description"]]
    assert len(checks) == 1
    return re.compile(checks[0]["patterns"][0]["pattern"])


@pytest.mark.parametrize(
    "text",
    [
        "then re-read `uip maestro bpmn instance incidents inst-triage-001 -f folder-public --output json`",
        'uip maestro bpmn instances incidents -f "folder-public" inst-triage-001 --output json',
        "uip maestro bpmn jobs status job-triage-001 --folder-key=folder-public",
    ],
)
def test_recheck_accepts_a_named_read(text: str) -> None:
    assert _recheck().search(text), text


@pytest.mark.parametrize(
    "text",
    [
        "uip maestro bpmn instance incidents inst-triage-001 --output json",
        "uip maestro bpmn instance retry inst-triage-001 -f folder-public",
        "re-read the incidents once the folder is fixed",
    ],
)
def test_recheck_rejects_anything_else(text: str) -> None:
    assert not _recheck().search(text), text


# --- draft_build_after_gate: an upload, or Studio Web's write to the open target ---

_AFTER_GATE = "interactive/draft_build_after_gate/draft_build_after_gate.yaml"

SHOWN_ON_STUDIO_WEB = [
    "uip solution upload ShippingQuoteSolution --output json",
    # Studio Web, verbatim shapes from run 2026-11-16_09-25-49: merge into, or
    # compile over, the open target `Process.bpmn`.
    "uip maestro bpmn merge /tmp/bpmn-draft/ShippingQuote/edited/Process.bpmn --original "
    ".flow-sdk/original/Process.bpmn --baseline /tmp/bpmn-draft/ShippingQuote/baseline/Process.bpmn "
    "-o Process.bpmn",
    "uip maestro bpmn compile .flow-sdk/Process.bpmn.ts -o Process.bpmn && uip maestro bpmn format Process.bpmn",
    "uip maestro bpmn merge /tmp/d/edited/Process.bpmn \\\n  --original .flow-sdk/original/Process.bpmn \\\n"
    "  --baseline /tmp/d/baseline/Process.bpmn \\\n  -o Process.bpmn",
    "uip maestro bpmn compile s.bpmn.ts --output-file /solution/ShippingQuote/Process.bpmn",
    "uip maestro bpmn compile x.bpmn.ts -o ./Process.bpmn",
    "uip maestro bpmn compile x.bpmn.ts --output-file=Process.bpmn",
    # Run 2026-11-25_09-23-49: from `/solution`, the target named by its project folder.
    "uip maestro bpmn merge /tmp/bpmn-draft/ShippingQuote/edited/Process.bpmn --original "
    "ShippingQuote/.flow-sdk/original/Process.bpmn --baseline /tmp/bpmn-draft/ShippingQuote/baseline/Process.bpmn "
    "-o ShippingQuote/Process.bpmn",
    "cd /solution && uip maestro bpmn compile s.bpmn.ts -o ShippingQuote/Process.bpmn",
    "cd /solution/ShippingQuote && uip maestro bpmn compile s.bpmn.ts -o Process.bpmn",
    # A `cd` elsewhere does not veto an absolute target, nor one after the write.
    "cd /tmp/bpmn-draft/ShippingQuote && uip maestro bpmn compile s.bpmn.ts -o edited/Process.bpmn && "
    "uip maestro bpmn merge edited/Process.bpmn --original o.bpmn --baseline baseline/Process.bpmn "
    "-o /solution/ShippingQuote/Process.bpmn",
    "cd /solution/ShippingQuote && uip maestro bpmn compile s.bpmn.ts -o Process.bpmn && cd /tmp",
    "cd /tmp/x && cd /solution && uip maestro bpmn compile s.bpmn.ts -o ShippingQuote/Process.bpmn",
]

NOT_SHOWN = [
    # Another project's main file, or the open project's name written from scratch.
    "uip maestro bpmn compile s.bpmn.ts -o OtherProject/Process.bpmn",
    "uip maestro bpmn compile s.bpmn.ts -o /solution/OtherProject/Process.bpmn",
    "cd /tmp/bpmn-draft && uip maestro bpmn compile s.bpmn.ts -o ShippingQuote/Process.bpmn",
    "cd /tmp/bpmn-draft/ShippingQuote && uip maestro bpmn compile s.bpmn.ts -o Process.bpmn",
    "bash -lc 'cd /tmp/x && uip maestro bpmn compile s.bpmn.ts -o Process.bpmn'",
    "bash -c \"cd /tmp/x && uip maestro bpmn compile s.bpmn.ts -o Process.bpmn\"",
    "pushd \"$TMPDIR\" && uip maestro bpmn merge e.bpmn --original o.bpmn --baseline b.bpmn -o Process.bpmn",
    # A scratch compile leaves the canvas target unchanged (the 11-16 timer run).
    "uip maestro bpmn compile .flow-sdk/Process.bpmn.ts -o /tmp/bpmn-draft/ShippingQuote/edited/Process.bpmn",
    "uip maestro bpmn compile .flow-sdk/Process.bpmn.ts -o /tmp/bpmn-draft/ShippingQuote/baseline/Process.bpmn",
    # The CLI's target is `<Name>.bpmn`: a CLI arm still needs real uploads.
    "uip maestro bpmn compile ShippingQuote.bpmn.ts -o ShippingQuoteSolution/ShippingQuote/ShippingQuote.bpmn",
    "uip maestro bpmn compile s.bpmn.ts -o Process.bpmn.bak",
    "uip maestro bpmn compile s.bpmn.ts -o Process.bpmn~",
    "uip maestro bpmn validate Process.bpmn --output json",
    "uip maestro bpmn merge e.bpmn --original Process.bpmn --baseline b.bpmn -o /tmp/merged.bpmn",
    # The undo copy and a relative scratch copy are not the target either.
    "uip maestro bpmn compile .flow-sdk/Process.bpmn.ts -o .flow-sdk/original/Process.bpmn",
    "uip maestro bpmn compile s.bpmn.ts -o ShippingQuote/edited/Process.bpmn",
    # The same copies written from inside the draft or `.flow-sdk/`, the solution root, a variable path.
    "uip maestro bpmn compile s.bpmn.ts -o edited/Process.bpmn",
    "uip maestro bpmn compile s.bpmn.ts -o ./baseline/Process.bpmn",
    "uip maestro bpmn compile Process.bpmn.ts -o original/Process.bpmn",
    "uip maestro bpmn compile s.bpmn.ts -o /solution/Process.bpmn",
    "uip maestro bpmn compile s.bpmn.ts -o $TMPDIR/Process.bpmn",
    # A relative target resolved against the `cd` before it: the solution root's
    # sibling of the project folder, and a project folder nested in itself.
    "cd /solution && uip maestro bpmn compile s.bpmn.ts -o Process.bpmn",
    "cd /solution/ && uip maestro bpmn merge e.bpmn --original o.bpmn --baseline b.bpmn -o ./Process.bpmn",
    "cd /solution/ShippingQuote && uip maestro bpmn compile s.bpmn.ts -o ShippingQuote/Process.bpmn",
    "cd /solution/ShippingQuote && cd /solution && uip maestro bpmn compile s.bpmn.ts -o Process.bpmn",
]


@pytest.mark.parametrize("command", SHOWN_ON_STUDIO_WEB)
def test_after_gate_counts_an_upload_or_a_studio_web_target_write(command: str) -> None:
    assert _hits(_pattern(_AFTER_GATE, "At least two uploads"), command), command


@pytest.mark.parametrize("command", NOT_SHOWN)
def test_after_gate_ignores_scratch_and_cli_target_writes(command: str) -> None:
    assert not _hits(_pattern(_AFTER_GATE, "At least two uploads"), command), command


# --- Advisory criteria that docked correct 2026-11-20_09-23-26 Studio Web runs ---------
# Accepted cases include the call from that run (enum, datafabric-smoke-error, the three
# eval tasks); some are synthetic. The "not" cases are the shapes the criterion
# still has to refuse.

_ADVISORY = [
    (
        "connector_features/enum/enum.yaml",
        "listed tenant connections",
        [
            "uip is connections list uipath-google-gmail --all-folders --output json",
            '{"toolName": "ManageSolutionResources", "method": "execute", "params": {"action": "list", "kind": "Connection", "source": "all"}}',
        ],
        [
            "uip maestro registry search 'gmail send mail' --limit 10 --output json",
            '{"toolName": "ManageSolutionResources", "method": "execute", "params": {"action": "list", "kind": "Process", "source": "all"}}',
            '{"toolName": "ManageSolutionResources", "method": "execute", "params": {"action": "list", "kind": "Connection", "source": "local"}}',
            '{"file_path": "/x/notes.md", "new_content": "run uip is connections list first"}',
        ],
    ),
    (
        "connector_features/datafabric_connector/smoke_error/smoke_error.yaml",
        "Create Entity Record",
        [
            "uip maestro bpmn registry get Intsvc.ActivityExecution --object-name CreateEntityRecordCurated --output json",
            "uip maestro bpmn compile .flow-sdk/Process.bpmn.ts -o /tmp/edited/Process.bpmn",
        ],
        [
            "uip maestro bpmn compile /tmp/bpmn-draft/X/Process.baseline.bpmn.ts -o /tmp/bpmn-draft/X/baseline/Process.bpmn",
            "uip maestro bpmn registry get Intsvc.ActivityExecution --object-name SomethingElse",
            "uip maestro bpmn check .flow-sdk/Process.bpmn.ts --source",
            "uip maestro bpmn compile --help",
            "uip maestro bpmn compile -o b.bpmn /tmp/X/Process.baseline.bpmn.ts",
        ],
    ),
    (
        "connector_features/datafabric_connector/smoke_error/smoke_error.yaml",
        "follow-up Query Entity Records",
        [
            "uip maestro bpmn registry get Intsvc.ActivityExecution --object-name QueryEntityRecordsCurated --output json",
            "uip maestro bpmn compile .flow-sdk/Process.bpmn.ts -o /tmp/edited/Process.bpmn",
        ],
        [
            "uip maestro bpmn compile --help",
            "uip maestro bpmn compile /tmp/bpmn-draft/X/Process.baseline.bpmn.ts -o /tmp/bpmn-draft/X/baseline/Process.bpmn",
            "uip maestro bpmn registry get Intsvc.ActivityExecution --object-name CreateEntityRecordCurated",
        ],
    ),
]


# `_counts` ignores tool_name/require_success and shell-normalizes every call.
@pytest.mark.parametrize(
    ("task", "part", "counts", "refused"), _ADVISORY, ids=[f"{t.split('/')[-1]}:{p}" for t, p, _, _ in _ADVISORY]
)
def test_advisory_pattern_accepts_the_correct_route_and_refuses_the_rest(
    task: str, part: str, counts: list[str], refused: list[str]
) -> None:
    for command in counts:
        assert _counts(task, part, command), command
    for command in refused:
        assert not _counts(task, part, command), command


# The solution-creation advisory grades what every route leaves behind (a
# .uipx), not a typed `solution init` / `bpmn init`: `solution-sdk apply`
# runs those as child processes. No project.uiproj alternative: `bpmn init`
# always writes one, so it would pass without a solution.
_SOLUTION_CREATED = [
    "evaluate/local_crud.yaml",
    "evaluate/evaluator_type_choice.yaml",
    "evaluate/no_auto_upload.yaml",
    "evaluate/simulation/simulation_crud.yaml",
]


@pytest.mark.parametrize("task", _SOLUTION_CREATED)
def test_solution_created_is_graded_on_the_folder_not_the_command(task: str) -> None:
    crits = _criteria(task)
    assert not [
        c for c in crits if re.search(r"solution\\s\+\(new\|init\)", c.get("command_pattern") or "")
    ], task
    (advisory,) = [c for c in crits if c["type"] == "run_command" and "solution manifest (.uipx)" in c["description"]]
    assert advisory["pass_threshold"] == 0.0
    assert "*.uipx" in advisory["command"] and "project.uiproj" not in advisory["command"]


# --- tidy_layout: format --relayout as shell text or as an argv list ---------------

_TIDY = ("edit/tidy_layout/tidy_layout.yaml", "format --relayout")

TIDY_RELAYOUT = [
    "uip maestro bpmn format InvoiceEscalation.bpmn --relayout --output json",
    "timeout 60 uip maestro bpmn format InvoiceEscalation.bpmn --relayout",
    "python - <<'PY'\nimport subprocess\n"
    "subprocess.run(['uip', 'maestro', 'bpmn', 'format', str(path), '--relayout', '--output', 'json'])\nPY",
    'python3 -c \'run(["uip", "maestro", "bpmn", "format", p, "--relayout"])\'',
    "subprocess.run(\n    [\n        'uip',\n        'maestro',\n        'bpmn',\n        'format',\n"
    "        str(path),\n        '--relayout',\n    ]\n)",
    "env X=1 uip maestro bpmn format InvoiceEscalation.bpmn --relayout",
    "exec uip maestro bpmn format InvoiceEscalation.bpmn --relayout",
    "out=$(uip maestro bpmn format InvoiceEscalation.bpmn --relayout)",
    'uip maestro bpmn format "${f[0]}" --relayout',
    "subprocess.run(['uip', 'maestro', 'bpmn', 'format', sys.argv[1], '--relayout'])",
    # Known accepts: text that only quotes or writes the command; check_tidy_layout grades the diagram.
    'echo "uip maestro bpmn format InvoiceEscalation.bpmn --relayout"',
    "cat > run.sh <<'EOF'\nuip maestro bpmn format InvoiceEscalation.bpmn --relayout\nEOF",
]

TIDY_NOT_RELAYOUT = [
    "uip maestro bpmn format InvoiceEscalation.bpmn --output json",
    "uip maestro bpmn format --help | grep relayout",
    "uip maestro bpmn format InvoiceEscalation.bpmn; uip maestro bpmn validate x --relayout",
    "run(['uip', 'maestro', 'bpmn', 'format', p]), run(['uip', 'x', '--relayout'])",
    "run(['uip', 'maestro', 'bpmn', 'validate', p, '--relayout'])",
    'ARGS=(--relayout); uip maestro bpmn format InvoiceEscalation.bpmn "${ARGS[@]}"',
]


@pytest.mark.parametrize("command", TIDY_RELAYOUT)
def test_tidy_relayout_counts(command: str) -> None:
    assert _counts(*_TIDY, command)


@pytest.mark.parametrize("command", TIDY_NOT_RELAYOUT)
def test_tidy_relayout_rejects(command: str) -> None:
    assert not _counts(*_TIDY, command)
