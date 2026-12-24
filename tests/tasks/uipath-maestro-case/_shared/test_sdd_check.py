"""Deterministic guards for case-design SDD authoring and plan checks."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sdd_check import (  # noqa: E402
    _colon_issues,
    _name_only,
    _return_to_origin_pairing_issue,
    _sdd_frontend_issues,
    _sdd_template_shape_issues,
)


def _run_checker(text: str) -> tuple[int, str]:
    checker = Path(__file__).with_name("sdd_check.py")
    with tempfile.TemporaryDirectory() as workdir:
        Path(workdir, "sdd.md").write_text(text, encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(checker)],
            cwd=workdir,
            capture_output=True,
            text=True,
            check=False,
        )
    return result.returncode, result.stdout + result.stderr


def test_stage_label_colon_is_rejected_but_heading_separator_is_allowed():
    text = "### Stage 1: Intake\n### Stage 2: Review: Legal"
    issues = _colon_issues(text)
    assert len(issues) == 1
    assert "stage name contains ':'" in issues[0]


def test_sla_title_colon_is_rejected():
    text = "| SLA Title | Notify: Manager |\n- display-name: \"Notify: Manager\""
    issues = _colon_issues(text)
    assert len(issues) == 1
    assert "SLA title contains ':'" in issues[0]


def test_names_without_colons_are_allowed():
    assert _colon_issues("### Secondary Stage: Exception Handling") == []


def test_summary_sdd_is_rejected_as_non_template_shape():
    text = """
# Supplier Onboarding - Solution Design Document

## Source
/Users/example/Downloads/supplier-onboarding-bpmn-requirements.md

## Case Objective
Manage supplier onboarding.

## Stages
- Intake
- Review

## Task Plan
- T01 create case
"""
    issues = _sdd_template_shape_issues(text)
    assert any("first heading must be '# SDD" in issue for issue in issues)
    assert any("missing required heading '## 1. Solution Overview'" in issue for issue in issues)
    assert any("summary-only heading '## Source'" in issue for issue in issues)
    assert any("summary-only heading '## Task Plan'" in issue for issue in issues)


TEMPLATE_SHAPED_SDD = """
# SDD — SupplierOnboarding

Case Definition Blueprint.

## Table of Contents

1. [Case Definition](#section-1-case-definition)
2. [Stages & Tasks](#section-2-stages--tasks)
3. [Personas & App Views](#section-3-personas--app-views)
4. [Integrations](#section-4-integrations)

## Section 1: Case Definition

### Case Metadata

| Property | Value |
|---|---|
| Case Name | SupplierOnboarding |

### Case Triggers

| T# | Trigger Type | Source | Configuration |
|---|---|---|---|
| T02 | Manual | Manual | N/A |

### Case Exit Conditions

| WHEN | IF | Marks Case Complete | Display Name |
|---|---|---|---|
| required-stages-completed | — | Yes | Complete |

### Case Variables

| Name | Category | Type | Source Trigger | Source Field | Default | Description |
|---|---|---|---|---|---|---|
| supplierId | In | string | T02 | supplierId | — | Supplier identifier |

## Section 2: Stages & Tasks

### Stage 1: Intake

**Type:** Stage
**Design Rationale:** Intake starts the case and captures supplier details.
**Description:** Capture the supplier request.
**Required for Case Completion:** Yes

#### Stage Entry Conditions

| WHEN | IF | Interrupting | Display Name |
|---|---|---|---|
| case-entered | — | No | Entry |

#### Stage Exit Conditions

| WHEN | IF | Exit Type | Marks Stage Complete | Display Name |
|---|---|---|---|---|
| required-tasks-completed | — | exit-only | Yes | Complete |

#### Tasks

| # | Task Name | Type | Activation Mode | Starts When | Required | Run Only Once | Persona | SLA |
|---|---|---|---|---|---|---|---|---|
| 1 | Capture Supplier Details | action | parallel | stage enters | Yes | Yes | Supplier Manager | — |

##### Task 1.1: Capture Supplier Details

**Type:** action
**Activation Mode:** parallel
**Design Rationale:** A person reviews submitted supplier details.
**Description:** Capture and review supplier details.

**Entry Condition:**

| WHEN | IF | Display Name |
|---|---|---|
| current-stage-entered | — | Entry |

**Task envelope** (every task — render after the Entry Condition table):

| Required | Run Only Once | Skip Condition |
|---|---|---|
| Yes | Yes | — |

###### Action Task Detail (type: `action`)

**HITL Implementation:** Action App: Supplier Intake

## Section 3: Personas & App Views

### Personas

| Persona | Stage Scope | Permissions | Description |
|---|---|---|---|
| Supplier Manager | Intake | View, Act | Reviews supplier requests |

### Process App Views

| App | View | Persona | Purpose | Key Components |
|---|---|---|---|---|
| Supplier App | Case List | Supplier Manager | Track work | List |

## Section 4: Integrations

### Integration Service Connectors

> None.
"""


def test_template_shaped_sdd_is_accepted_by_shape_check():
    assert _sdd_template_shape_issues(TEMPLATE_SHAPED_SDD) == []


CHAPTERS = [
    "## 1. Solution Overview", "## 2. Design Decisions", "## 3. Solution Flow", "## 4. Business Rules", "## 5. Data",
    "## 6. People and Human Tasks", "## 7. Systems and Integrations", "## 8. Exceptions and Error Handling",
    "## 9. Running the Solution", "## 10. Testing and Acceptance", "## 11. Build Specification", "## 12. Next Steps",
]
# where case-sdd-template.md places each section of the earlier `## Section N:` layout, by chapter index
EARLIER = {"## Section 1: Case Definition": 0, "## Section 2: Stages & Tasks": 2,
           "## Section 3: Personas & App Views": 5, "## Section 4: Integrations": 6}
HOMES = {
    "Recommended Scope": 1, "Case Exit Conditions": 2, "Case Variables": 4,
    "Case Triggers": 8, "Trigger Filter": 8, "Business Events": 8, "Case-Level SLA Escalation Rules": 8,
    "SLA Response Map": 8, "Variable SLA Rules": 8,
}


def _on_the_chapters(text: str) -> str:
    """Move an SDD on the earlier `## Section N:` layout onto the twelve chapters, each section where the template puts it."""
    lines = text.split("\n")
    start = next(i for i, line in enumerate(lines) if line in EARLIER)
    front, body = lines[:start], lines[start:]
    chapters = [[] for _ in CHAPTERS]
    if "## Recommended Scope" in front:  # front matter on the earlier layout; §2 on the chapters
        at = front.index("## Recommended Scope")
        end = next((i for i in range(at + 1, len(front)) if front[i].startswith("## ")), len(front))
        chapters[1] += ["### Recommended Scope"] + front[at + 1:end]
        front = front[:at] + front[end:]
    home = target = None
    for line in body:
        if line in EARLIER:
            home = target = EARLIER[line]
            continue
        if line.startswith("### "):
            target = HOMES.get(line[4:].strip(), home)
        chapters[target].append(line)
    out = "\n".join(front).rstrip("\n") + "\n\n<!-- planner-sdd-body:v1 -->\n"
    for heading, content in zip(CHAPTERS, chapters):
        out += f"\n{heading}\n\n" + ("\n".join(content).strip("\n") or "None.") + "\n"
    return out


def test_an_sdd_on_the_twelve_chapters_is_accepted_by_shape_check():
    text = _on_the_chapters(TEMPLATE_SHAPED_SDD)
    assert "## Section" not in text
    assert _sdd_template_shape_issues(text) == []


def test_an_sdd_on_the_chapters_missing_one_is_rejected():
    text = _on_the_chapters(TEMPLATE_SHAPED_SDD).replace("## 5. Data\n", "", 1)
    assert any("missing required heading '## 5. Data'" in issue for issue in _sdd_template_shape_issues(text))


def test_the_last_stage_block_ends_at_the_next_chapter():
    # a Tasks heading under §4 does not satisfy the stage's own Tasks marker
    text = _on_the_chapters(TEMPLATE_SHAPED_SDD.replace("#### Tasks\n", "", 1))
    text = text.replace("## 4. Business Rules\n", "## 4. Business Rules\n\n#### Tasks\n", 1)
    assert any("missing '#### Tasks'" in issue for issue in _sdd_template_shape_issues(text))


def test_stage_names_must_be_unique_and_present():
    issues = _sdd_frontend_issues("### Stage 1: Intake\n### Stage 2: Intake\n### Secondary Stage:")
    assert any("duplicate stage name" in issue for issue in issues)
    assert any("stage name is missing" in issue for issue in issues)


def test_task_names_are_checked_for_colons():
    issues = _sdd_frontend_issues("##### Task 1.1: Review: Legal")
    assert any("task name contains ':'" in issue for issue in issues)


def test_sdd_sla_duration_bounds_are_checked():
    text = """
| Case-Level SLA | 0 d |
#### Stage SLA
| 1001 | min | 80% | Notify | Notify |
"""
    issues = _sdd_frontend_issues(text)
    assert any("count must be positive" in issue for issue in issues)
    assert any("minute count" in issue for issue in issues)


def test_return_to_origin_requires_canonical_completion_pairing():
    text = """
## Case Variables
| Name | Category | Type | Source Trigger | Source Field | Default | Description |
|---|---|---|---|---|---|---|
| caseId | In | String | Manual | caseId | — | Case identifier |

### Secondary Stage: Escalation
**Stage Kind:** secondary
**Interrupting:** Yes

#### Entry Conditions
| WHEN | IF |
|---|---|
| selected-stage-exited("Review") | — |

#### Exit Conditions
| WHEN | IF | Exit Type | Marks Stage Complete | Display Name |
|---|---|---|---|---|
| selected-tasks-completed("Notify") | — | return-to-origin | No | Return |

### Case Exit Conditions
| WHEN | IF | Marks Case Complete | Display Name |
|---|---|---|---|
| required-stages-completed | — | Yes | Complete |
"""
    returncode, output = _run_checker(text)

    assert returncode != 0
    assert (
        "return-to-origin requires 'required-tasks-completed' or "
        "'wait-for-connector' with Marks=Yes"
        in output
    )


def test_api_event_is_legal_in_every_gate_the_designer_offers():
    when = 'api-event("Claim Filed")'
    text = f"""
## Case Variables
| Name | Category | Type | Source Trigger | Source Field | Default | Description |
|---|---|---|---|---|---|---|
| caseId | In | String | Manual | caseId | — | Case identifier |

### Stage 1: Intake
#### Entry Conditions
| WHEN | IF |
|---|---|
| {when} | — |
#### Exit Conditions
| WHEN | IF | Exit Type | Marks Stage Complete | Display Name |
|---|---|---|---|---|
| {when} | — | exit-only | No | Withdrawn |
| {when} | — | exit-only | Yes | Accepted |
**Entry Conditions:**
| WHEN | IF |
|---|---|
| {when} | — |

### Case Exit Conditions
| WHEN | IF | Marks Case Complete | Display Name |
|---|---|---|---|
| {when} | — | Yes | Closed |
| {when} | — | No | Cancelled |
"""
    _, output = _run_checker(text)

    assert "no §Case Variables" not in output, output
    assert "'api-event'" not in output, output


def _gate_sdd(stage_entry: str, case_exit_rows: str) -> str:
    return f"""
## Case Variables
| Name | Category | Type | Source Trigger | Source Field | Default | Description |
|---|---|---|---|---|---|---|
| caseId | In | String | Manual | caseId | — | Case identifier |

### Stage 1: Intake
#### Entry Conditions
| WHEN | IF |
|---|---|
| case-entered | — |

### Stage 2: Review
#### Entry Conditions
| WHEN | IF |
|---|---|
| {stage_entry} | — |

### Case Exit Conditions
| WHEN | IF | Marks Case Complete | Display Name |
|---|---|---|---|
| required-stages-completed | — | Yes | Closed |
{case_exit_rows}
"""


def test_selected_tasks_completed_is_legal_on_stage_entry_and_case_exit():
    # cli#7222 (uip 1.210.0-dev.10619): a task from another stage gates a stage entry or a Marks No case exit.
    when = 'selected-tasks-completed("Validate Claim")'
    _, output = _run_checker(_gate_sdd(when, f"| {when} | — | No | Withdrawn |"))
    assert "'selected-tasks-completed' is not a legal stage-entry rule" not in output, output
    assert "'selected-tasks-completed' is not legal for case-exit exit" not in output, output


def test_selected_tasks_completed_stays_illegal_on_case_completion():
    when = 'selected-tasks-completed("Validate Claim")'
    _, output = _run_checker(_gate_sdd("case-entered", f"| {when} | — | Yes | Settled early |"))
    assert "'selected-tasks-completed' is not legal for case-exit completion (Marks=Yes)" in output, output


def test_return_to_origin_accepts_both_completing_triggers():
    assert _return_to_origin_pairing_issue(
        "required-tasks-completed", True, "Escalation"
    ) is None
    assert _return_to_origin_pairing_issue(
        "wait-for-connector", True, "Escalation"
    ) is None
    assert _return_to_origin_pairing_issue(
        "selected-tasks-completed", False, "Escalation"
    )


def test_stage_variable_sla_rules_are_checked():
    text = """
#### Stage SLA
| 1 | m | 80% | Notify | Notify |
##### Stage Variable SLA Rules
| Expression | SLA | Unit | Display Name |
|---|---|---|---|
| - | 0 | d | - |
| priority is Urgent | 10 | min | Urgent: SLA |
| priority is Standard | 5 | d | Standard SLA |
| priority is Escalated | 2 | w | Standard SLA |
"""
    issues = _sdd_frontend_issues(text)
    assert any("conditional rule requires an expression" in issue for issue in issues)
    assert any("count must be positive" in issue for issue in issues)
    assert any("minute count" in issue for issue in issues)
    assert any("SLA title is missing" in issue for issue in issues)
    assert any("SLA title contains ':'" in issue for issue in issues)
    assert any("duplicate SLA title 'Standard SLA'" in issue for issue in issues)


def test_sla_title_colon_ban_ignores_the_provenance_annotation():
    """A `_(source: ...)_` annotation is not part of the name.

    Nightly 2026-08-31 failed a finalized SDD with "SLA title contains ':'" for
    `| SLA Title | LoanOrigination Case SLA _(source: inferred-default:no title
    stated)_ |` — the colon was in the template's own provenance dialect, not
    in the title.
    """
    annotated = (
        "| SLA Title | LoanOrigination Case SLA "
        "_(source: inferred-default:no title stated)_ |"
    )
    assert _colon_issues(annotated) == []

    # A colon in the name itself is still a violation, annotation or not.
    violating = "| SLA Title | Loan: Origination _(source: inferred-default)_ |"
    assert any("SLA title contains ':'" in issue for issue in _colon_issues(violating))


def test_name_only_strips_annotations_but_keeps_the_name():
    assert (
        _name_only("LoanOrigination Case SLA _(source: inferred-default:no title stated)_")
        == "LoanOrigination Case SLA"
    )
    assert _name_only("Title (qualifier)") == "Title"
    assert _name_only("Plain Title") == "Plain Title"
    assert _name_only("Foo: Bar _(source: x:y)_") == "Foo: Bar"
