"""case-sdd-check.mjs: a sound case SDD prints OK; each mechanical defect the graders fail prints its FAIL line.

Run: pytest tests/tasks/uipath-planner/_shared/test_case_sdd_check.py -v
"""

import re
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
SCRIPT = REPO / "skills" / "uipath-planner" / "scripts" / "case-sdd-check.mjs"
SOUND = REPO / "tests" / "tasks" / "uipath-maestro-case" / "sla_from_sdd" / "fixtures" / "sdd.md"
START_TASK = "| stage: Intake | Intake SLA | Breached | start-task | Chase Missing Paperwork | — |"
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


def on_the_chapters(text):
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


@pytest.fixture
def check(tmp_path):
    def run(text):
        path = tmp_path / "sdd.md"
        path.write_text(text, encoding="utf-8")
        done = subprocess.run(["node", str(SCRIPT), str(path)], capture_output=True, text=True, encoding="utf-8", check=False)
        return done.returncode, done.stdout
    return run


# the fixture is a uipath-maestro-case build input; its Personas table predates the template's six columns
PERSONAS_IN = """| Persona | Scope |
|---------|-------|
| Claims Handler | Intake validation and evidence gathering |
| Claims Assessor | Damage assessment and the settle-or-reject decision |
| Claims Lead | Escalation review when an assessment misses its deadline |"""
PERSONAS = """| Persona | Scope | Stages | Permissions | Description | Notes |
|---------|-------|--------|-------------|-------------|-------|
| Claims Handler | Case | — | View | Intake validation and evidence gathering | |
| Claims Assessor | Case | — | View | Damage assessment and the settle-or-reject decision | |
| Claims Lead | Case | — | View | Escalation review when an assessment misses its deadline | |"""


@pytest.fixture
def sound():
    text = SOUND.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert PERSONAS_IN in text
    return on_the_chapters(text.replace(PERSONAS_IN, PERSONAS))


def test_a_sound_case_sdd_prints_ok(check, sound):
    rc, out = check(sound)
    assert rc == 0, out
    assert out.startswith("OK:")


def test_a_final_on_the_earlier_section_layout_fails(check):
    text = SOUND.read_text(encoding="utf-8").replace("\r\n", "\n").replace(PERSONAS_IN, PERSONAS)
    rc, out = check(text)
    assert rc == 1
    assert "the SDD is on the earlier '## Section N:' layout" in out
    assert "missing heading '## 3. Solution Flow'" in out


def test_chapters_out_of_order_fail(check, sound):
    moved = sound.replace("## 2. Design Decisions\n", "", 1).rstrip("\n") + "\n\n## 2. Design Decisions\n"
    rc, out = check(moved)
    assert rc == 1
    assert "the chapters are out of order" in out


def test_a_stage_block_ends_at_the_next_section(check, sound):
    # the last stage's block stops at the next level 1-3 heading: a Tasks heading under §4 does not belong to it
    last = [m for m in re.finditer(r"^### Secondary Stage: (.+?)\s*$", sound, re.M)][-1]
    tasks = sound.index("#### Tasks\n", last.start())
    text = sound[:tasks] + sound[tasks + len("#### Tasks\n"):]
    rc, out = check(text.replace("## 4. Business Rules\n", "## 4. Business Rules\n\n#### Tasks\n", 1))
    assert rc == 1
    assert f"stage '{last.group(1)}': missing #### Tasks" in out


def test_a_start_task_row_marked_interrupting_no_fails(check, sound):
    assert START_TASK in sound
    rc, out = check(sound.replace(START_TASK, START_TASK.replace("| — |", "| No |")))
    assert rc == 1
    assert "start-task takes Interrupting —" in out


def test_a_placeholder_row_for_a_scope_without_an_sla_fails(check, sound):
    row = "| stage: Settlement | Settlement SLA | Breached | notify-only | — | — | No work on breach is described. |"
    assert row in sound
    rc, out = check(sound.replace(row, row + "\n| stage: Payout | — | — | — | — | — | Payout has no SLA. |"))
    assert rc == 1
    assert "a scope with no SLA gets no row" in out


def test_a_notify_only_row_naming_a_target_fails(check, sound):
    row = "| stage: Assessment | Assessment SLA | At-Risk | notify-only | — | — |"
    rc, out = check(sound.replace(row, row.replace("notify-only | — |", "notify-only | Claims Handlers |")))
    assert rc == 1
    assert "notify-only takes Target —" in out


def test_a_renamed_map_column_fails(check, sound):
    rc, out = check(sound.replace("| Target | Interrupting | Rationale |", "| Target | Interrupts active work? | Rationale |", 1))
    assert rc == 1
    assert "SLA Response Map header is" in out


def test_a_task_without_its_envelope_fails(check, sound):
    rc, out = check(sound.replace("**Task envelope**", "**Envelope**", 1))
    assert rc == 1
    assert "task 'Validate Claim Details': missing **Task envelope**" in out


def test_a_stage_without_its_design_rationale_fails(check, sound):
    first_stage = re.search(r"^### Stage 1:[\s\S]*?(?=^### )", sound, re.M)[0]
    assert "**Design Rationale:**" in first_stage
    rc, out = check(sound.replace(first_stage, first_stage.replace("**Design Rationale:**", "**Why:**"), 1))  # the grader reads the stage block whole
    assert rc == 1
    assert "missing **Design Rationale:**" in out


def test_a_type_outside_the_task_types_fails(check, sound):
    rc, out = check(sound.replace("**Type:** Stage", "**Type:** Secondary", 1))
    assert rc == 1
    assert "**Type:** Secondary is not 'Stage' or one of the 17 task types" in out


def test_a_backticked_task_type_fails_with_the_bare_form(check, sound):
    rc, out = check(sound.replace("**Type:** api-workflow", "**Type:** `api-workflow`", 1))
    assert rc == 1
    assert "write it bare: **Type:** api-workflow" in out


def test_a_human_task_with_a_persona_and_no_recipient_fails(check, sound):
    rc, out = check(sound.replace("**Recipient:** Role: Claims Handlers", "**Recipient:** —", 1))
    assert rc == 1
    assert "Recipient — (write **Recipient:** Role:" in out


def test_a_missing_first_heading_fails(check, sound):
    rc, out = check(sound.split("\n", 1)[1])
    assert rc == 1
    assert "first line is not '# SDD — <Case Name>'" in out


def test_an_sla_status_change_without_its_map_row_fails(check, sound):
    rc, out = check(sound.replace(START_TASK, START_TASK.replace("Intake SLA", "Intake Window"), 1))
    assert rc == 1
    assert "no start-task / enter-stage SLA Response Map row has SLA 'Intake SLA'" in out


DRAFTS = sorted((REPO / "tests" / "tasks" / "uipath-planner" / "case").glob("*/fixtures/sdd.draft.md"))


@pytest.mark.parametrize("draft", DRAFTS, ids=lambda p: p.parent.parent.name)
def test_a_template_draft_passes_draft_mode(draft):
    done = subprocess.run(["node", str(SCRIPT), "--draft", str(draft)], capture_output=True, text=True, encoding="utf-8", check=False)
    assert done.returncode == 0, done.stdout
    assert done.stdout.startswith("OK (draft):")


def test_a_draft_on_the_chapters_passes_draft_mode(tmp_path, sound):
    draft = tmp_path / "sdd.draft.md"
    draft.write_text(sound, encoding="utf-8")
    done = subprocess.run(["node", str(SCRIPT), "--draft", str(draft)], capture_output=True, text=True, encoding="utf-8", check=False)
    assert done.returncode == 0, done.stdout


def test_a_draft_off_the_template_fails_draft_mode(tmp_path):
    draft = tmp_path / "sdd.draft.md"
    draft.write_text("# Sample — Solution Design Draft\n\n## Stages & Tasks\n\n### 1. Intake\n\n### 2. Review\n", encoding="utf-8")
    done = subprocess.run(["node", str(SCRIPT), "--draft", str(draft)], capture_output=True, text=True, encoding="utf-8", check=False)
    assert done.returncode == 1
    for line in ("first line is not '# SDD — <Case Name>'", "missing heading '## 3. Solution Flow'",
                 "no '### Stage <N>: <Name>' block", "a stage heading reads '### <N>. <Name>'"):
        assert line in done.stdout


def test_a_task_without_its_type_detail_block_fails(check, sound):
    rc, out = check(sound.replace("**Type:** api-workflow", "**Type:** http-request", 1))
    assert rc == 1
    assert "a http-request task needs its type detail block — '###### HTTP Request Task Detail'" in out


def test_an_undeclared_variable_fails(check, sound):
    rc, out = check(sound.replace("**Design Rationale:**", "**Design Rationale:** reads =vars.ghostVar;", 1))
    assert rc == 1
    assert "=vars not declared in § Case Variables: ghostVar" in out


def test_a_secondary_stage_without_its_interrupting_line_fails(check, sound):
    assert "**Interrupting:** Yes" in sound
    rc, out = check(sound.replace("**Interrupting:** Yes", "", 1))
    assert rc == 1
    assert "no '**Interrupting:** Yes' line under its heading" in out


def test_a_placeholder_variable_sla_row_fails(check, sound):
    table = "##### Stage Variable SLA Rules\n\n| Expression | SLA | Unit | Display Name |\n|---|---|---|---|\n| — | 4 | h | — |\n\n#### Tasks"
    rc, out = check(sound.replace("#### Tasks", table, 1))
    assert rc == 1
    assert "a Variable SLA Rules row has no expression" in out
    assert "a Stage Variable SLA Rules row has no Display Name" in out


def test_an_illegal_rule_for_its_gate_fails(check, sound):
    rc, out = check(sound.replace("| required-stages-completed", "| required-tasks-completed", 1))
    assert rc == 1
    assert "is not a legal case complete rule" in out


INTAKE_EXIT = "| required-tasks-completed | — | exit-only | Yes | Intake complete |"


def test_two_completion_exits_with_the_same_if_fail(check, sound):
    assert sound.count(INTAKE_EXIT) == 1
    duplicate = INTAKE_EXIT + "\n" + INTAKE_EXIT.replace("exit-only", "wait-for-user")
    rc, out = check(sound.replace(INTAKE_EXIT, duplicate))
    assert rc == 1
    assert "two required-tasks-completed rows with the same IF" in out


def test_two_completion_exits_with_different_ifs_pass(check, sound):
    split = (INTAKE_EXIT.replace("| — |", '| =js:vars.ok === true |', 1) + "\n"
             + INTAKE_EXIT.replace("| — |", '| =js:vars.ok === false |', 1))
    rc, out = check(sound.replace(INTAKE_EXIT, split))
    assert "two required-tasks-completed rows" not in out


def test_a_draft_shaped_personas_table_fails(check, sound):
    draft = "| Persona | Stage Scope | Permissions | Description |\n|---|---|---|---|\n| Claims Handler | All | View, Act, Reassign | Intake |"
    rc, out = check(sound.replace(PERSONAS, draft))
    assert rc == 1
    assert "Personas header is" in out


def test_a_persona_with_prose_permissions_fails(check, sound):
    rc, out = check(sound.replace("| Claims Handler | Case | — | View |", "| Claims Handler | Case | — | View, Act, Reassign |"))
    assert rc == 1
    assert "persona 'Claims Handler': Permissions Act, Reassign not a template permission key" in out


def test_a_persona_row_short_of_cells_fails(check, sound):
    rc, out = check(sound.replace("| Claims Lead | Case | — | View | Escalation review when an assessment misses its deadline | |", "| Claims Lead | All | View, Act | Escalation review |"))
    assert rc == 1
    assert "persona 'Claims Lead': 4 cells, the header 6" in out


def test_a_stages_persona_with_a_case_only_key_fails(check, sound):
    rc, out = check(sound.replace("| Claims Lead | Case | — | View |", "| Claims Lead | Stages | Intake | View, TasksEdit |"))
    assert rc == 1
    assert "a Stages persona holds only View, Assign, ManageSLA, RunAdhocTasks — not TasksEdit" in out


def test_an_action_app_named_after_another_task_fails(check, sound):
    rc, out = check(sound.replace("**HITL Implementation:** Action App: WarrantyClaimActionApp", "**HITL Implementation:** Action App: Validate Claim Details Action App", 1))
    assert rc == 1
    assert "task 'Chase Missing Paperwork': **HITL Implementation:** names another task's Action App" in out


def test_a_json_schema_hitl_cell_fails(check, sound):
    rc, out = check(sound.replace("**HITL Implementation:** Action App: WarrantyClaimActionApp", "**HITL Implementation:** JSON Schema", 1))
    assert rc == 1
    assert "the only form is 'Action App: <title>'" in out


def test_a_table_activation_mode_differing_from_its_block_fails(check, sound):
    row = "| 1 | Validate Claim Details | api-workflow | sequential |"
    assert row in sound
    rc, out = check(sound.replace(row, row.replace("sequential |", "parallel |")))
    assert rc == 1
    assert "task 'Validate Claim Details': Tasks table Activation Mode 'parallel', task block 'sequential'" in out


def test_a_table_activation_mode_in_other_case_or_with_prose_passes(check, sound):
    row = "| 1 | Validate Claim Details | api-workflow | sequential |"
    rc, out = check(sound.replace(row, row.replace("sequential |", "Sequential (after intake) |")))
    assert "Tasks table Activation Mode" not in out, out


VARIABLE_ROW = "| claimReference | In | string | | | | Claim reference supplied by the caller |"
FILE_ROW = "| claimForm | In | file | | | | Claim form the caller supplies |"
READ_ROW = "| claimForm | file | =vars.claimForm |"
ASSUMPTIONS = "\n### Build Assumptions\n\n| # | The Design Relies On | Relied On By | Confirmed By | If It Does Not Hold |\n|---|---|---|---|---|\n"
OPEN_ROW = "| A1 | The identity Validate Claim Details runs as can open the file where it was saved | Validate Claim Details | `uipath-maestro-case` | A step inside the run fetches and attaches it |\n"


def with_file(sound, tail=""):
    assert VARIABLE_ROW in sound
    return sound.replace(VARIABLE_ROW, VARIABLE_ROW + "\n" + FILE_ROW) + tail


def test_a_file_variable_no_task_reads_fails(check, sound):
    rc, out = check(with_file(sound, ASSUMPTIONS + OPEN_ROW))
    assert rc == 1
    assert "file variable(s) no task reads: claimForm" in out
    assert "Build Assumptions has no row" not in out


def test_a_file_variable_without_its_build_assumption_fails(check, sound):
    rc, out = check(with_file(sound, "\n" + READ_ROW + "\n" + ASSUMPTIONS + "| A1 | The business calendar holds the holidays | Assessment SLA | `uipath-maestro-case` | Manual due-time review |\n"))
    assert rc == 1
    assert "no task reads" not in out
    assert "§ Build Assumptions has no row for the file the design reads (claimForm)" in out


def test_a_file_variable_read_by_a_task_and_covered_passes(check, sound):
    rc, out = check(with_file(sound, "\n" + READ_ROW + "\n" + ASSUMPTIONS + OPEN_ROW))
    assert rc == 0, out


def test_a_sdd_without_a_file_variable_owes_neither(check, sound):
    rc, out = check(sound)
    assert rc == 0, out


DELIVERED_FILE_ROW = "| claimForm | In | file | T02 | attachment | | Claim form the customer mails in |"
INTAKE_ROWS = """| Several attachments | Validate Claim Details | One mail with several files | Each file is kept on the one case |
| File type it does not read | Validate Claim Details | A file of a type the design does not read | The case goes to a Claims Handler |
| Automatic reply | Validate Claim Details | An automatic reply or a bounce | No case is opened |
| Nothing to process | Validate Claim Details | A mail with no file and no request | No case is opened |
| Download or save fails | Validate Claim Details | The file cannot be fetched or saved | The case goes to a Claims Handler |"""
TESTS_HEAD = "\n### Extraction and Intake Tests\n\n| Test | Applies To | Setup | Expected Outcome |\n|---|---|---|---|\n"
MODEL = "\n### IXP / Document Understanding Models\n\n| Model / Project | Called From Task | Document Types | Purpose |\n|---|---|---|---|\n| ClaimForms | Validate Claim Details | Claim form | Reads the claim form |\n"


def with_delivered_file(sound):
    assert VARIABLE_ROW in sound
    return sound.replace(VARIABLE_ROW, VARIABLE_ROW + "\n" + DELIVERED_FILE_ROW)


def test_a_file_from_a_trigger_without_intake_tests_fails(check, sound):
    rc, out = check(with_delivered_file(sound))
    assert rc == 1
    assert "§10 has no '### Extraction and Intake Tests' table and the design has a file its trigger delivers (claimForm)" in out


def test_a_file_from_a_trigger_with_the_five_intake_rows_passes(check, sound):
    rc, out = check(with_delivered_file(sound) + TESTS_HEAD + INTAKE_ROWS + "\n")
    assert "Extraction and Intake Tests" not in out, out


def test_an_intake_table_missing_a_scenario_names_it(check, sound):
    rows = "\n".join(r for r in INTAKE_ROWS.split("\n") if not r.startswith("| Automatic reply"))
    rc, out = check(with_delivered_file(sound) + TESTS_HEAD + rows + "\n")
    assert rc == 1
    assert "Extraction and Intake Tests: no intake row for Automatic reply" in out


def test_an_extraction_model_without_a_model_accuracy_row_fails(check, sound):
    rc, out = check(sound + MODEL)
    assert rc == 1
    assert "the design has an extraction model" in out
    rc, out = check(sound + MODEL + TESTS_HEAD + "| Model accuracy | ClaimForms: Claim form | — | — |\n")
    assert rc == 1
    assert "Extraction and Intake Tests: no 'Model accuracy' row with its Setup" in out


def test_an_extraction_model_with_a_model_accuracy_row_passes(check, sound):
    row = "| Model accuracy | ClaimForms: Claim form | [SME REVIEW] sample claim forms, supplied by Claims Lead | serialNumber: [SME REVIEW] no target stated |\n"
    rc, out = check(sound + MODEL + TESTS_HEAD + row)
    assert rc == 0, out


def test_a_sdd_without_a_model_or_a_delivered_file_needs_no_such_table(check, sound):
    rc, out = check(sound)
    assert "Extraction and Intake Tests" not in out, out


REJECT_BUTTON = '| Reject | assessorDecision = "Reject" | Routes the claim to the rejected lane, which closes the case. |\n'


def test_a_condition_on_a_value_no_task_writes_fails(check, sound):
    assert REJECT_BUTTON in sound
    rc, out = check(sound.replace(REJECT_BUTTON, ""))
    assert rc == 1
    assert 'assessorDecision: a condition compares it with "Reject" and nothing writes that value' in out


def test_a_default_other_than_the_value_a_condition_waits_on_fails(check, sound):
    row = "| assessorDecision | Variable | string | | | | Assessor outcome — Settle or Reject |"
    assert row in sound
    text = sound.replace(row, row.replace("| | | | Assessor", '| | | "NotStarted" | Assessor')).replace(REJECT_BUTTON, "")
    rc, out = check(text)
    assert rc == 1
    assert 'assessorDecision: a condition compares it with "Reject"' in out


def test_a_value_set_by_an_outputs_row_passes(check, sound):
    outputs = "| Action | string | -> assessorDecision |"
    text = sound.replace(REJECT_BUTTON, "").replace(outputs, outputs + '\n| — | — | assessorDecision = =js:(vars.damageCategory === "None" ? "Reject" : "Settle") |')
    rc, out = check(text)
    assert "compares it with" not in out, out


def test_a_value_from_a_task_that_is_not_an_action_task_is_not_checked(check, sound):
    block = "##### Task 2.2: Assessor Decision"
    assert block in sound
    head, tail = sound.split(block, 1)
    rc, out = check(head + block + tail.replace("**Type:** action", "**Type:** agent", 1).replace(REJECT_BUTTON, ""))
    assert "compares it with" not in out, out


# cli#7222 (uip 1.210.0-dev.10619): selected-tasks-completed is legal on stage
# entry and case exit. Case completion is left out: the planner pairs Marks Complete
# Yes only with required-* rules (case-product-guide.md, Legal WHEN rules rule 2).
CLAIM_RESOLVED = "| required-stages-completed | — | Case exited | Yes | Claim resolved |"


@pytest.mark.parametrize(
    "old,new",
    [
        (
            '| selected-stage-completed("Intake") | =js:(vars.paperworkComplete === true) |',
            '| selected-tasks-completed("Validate Claim Details") | =js:(vars.paperworkComplete === true) |',
        ),
        (
            '| selected-stage-completed("Claim Rejected") | — | Case closed as rejected |',
            '| selected-tasks-completed("Record Rejection") | — | Case closed as rejected |',
        ),
    ],
    ids=["stage-entry", "case-exit"],
)
def test_selected_tasks_completed_is_legal_on_stage_entry_and_case_gates(check, sound, old, new):
    assert sound.count(old) == 1, old
    rc, out = check(sound.replace(old, new, 1))
    assert "selected-tasks-completed' is not a legal" not in out, out
    assert rc == 0, out


def test_selected_tasks_completed_stays_illegal_on_case_completion(check, sound):
    rc, out = check(sound.replace(CLAIM_RESOLVED, CLAIM_RESOLVED + '\n| selected-tasks-completed("Issue Settlement") | — | Case exited | Yes | Settled early |', 1))
    assert rc == 1
    assert "is not a legal case complete rule" in out


# a business-rule task runs a decision table; its output feeds a Case Variable a condition compares (MW-391)
DT_HEAD = """## 4. Business Rules

### Decision Tables

#### DT1 — Damage category
**Hit policy:** {policy}
**Inputs:** `damageType` (string: "water", "impact", "wear"), `repairCost` (number)
**Output:** `category` (string: "Minor", "Major", "Total loss")
**Runs in:** Task 2.1 Assess Damage

"""
COLUMNS = "| # | damageType | repairCost | → category | Rule |\n|---|---|---|---|---|\n"
ROWS = [
    '| 1 | "water" | - | "Total loss" | BR-01: water damage writes the product off |',
    '| 2 | not("water") | < 500 | "Minor" | BR-02: other damage under 500 is minor |',
    '| 3 | not("water") | >= 500 | "Major" | BR-03: other damage of 500 or more is major |',
]
WAITS_ON_TOTAL_LOSS = '| runs-sequentially | =js:vars.damageCategory !== "Total loss" | — |'


def ruled(sound, rows=ROWS, policy="FIRST", columns=COLUMNS, outputs="| category | -> damageCategory |"):
    """The sound SDD with Assess Damage as a business-rule task running DT1, and the assessor skipping a total loss."""
    head, task = sound.split("##### Task 2.1: Assess Damage", 1)
    task, rest = task.split("##### Task 2.2: Assessor Decision", 1)
    task = task.replace("**Type:** agent", "**Type:** business-rule").replace("| response.damageCategory | -> damageCategory |", outputs)
    rest = rest.replace("| runs-sequentially | — | — |", WAITS_ON_TOTAL_LOSS, 1)
    text = head + "##### Task 2.1: Assess Damage" + task + "##### Task 2.2: Assessor Decision" + rest
    table = DT_HEAD.format(policy=policy) + columns + "\n".join(rows) + "\n"
    assert "## 4. Business Rules\n\nNone.\n" in text
    return text.replace("## 4. Business Rules\n\nNone.\n", table)


def test_a_value_a_row_of_the_decision_table_gives_passes(check, sound):
    rc, out = check(ruled(sound))
    assert rc == 0, out


def test_a_value_no_row_of_the_decision_table_gives_fails(check, sound):
    rc, out = check(ruled(sound, rows=ROWS[1:]))
    assert rc == 1
    assert 'damageCategory: a condition compares it with "Total loss" and no row of DT1, the decision that sets it, gives that value' in out


PROSE_COLUMNS = "| # | Input condition | Outputs | Rule | Test case |\n|---|---|---|---|---|\n"
PROSE_ROWS = [
    '| 1 | `damageType = "water"` | `category = "Total loss"`; `repairRoute = "replace"` | BR-01: water damage writes the product off | TC-1 |',
    '| 2 | `repairCost < 500` | `category = "Minor"`; `repairRoute = "repair"` | BR-02: damage under 500 is minor | TC-2 |',
    '| 3 | `repairCost >= 500` | `category = "Major"`; `repairRoute = "repair"` | BR-03: damage of 500 or more is major | TC-3 |',
]
MAPPED = "| category | -> damageCategory |\n| repairRoute | -> repairRoute |"


def with_repair_route(text):
    row = "| damageCategory | Variable | string | | | | Damage category the assessment produced |"
    assert row in text
    return text.replace(row, row + "\n| repairRoute | Variable | string | | | | How the product is put right |").replace(
        "| damageCategory | string | =vars.damageCategory | No |", "| damageCategory | string | =vars.damageCategory | No |\n| repairRoute | string | =vars.repairRoute | No |")


def test_outputs_written_as_assignments_are_the_values_the_rows_give(check, sound):
    rc, out = check(with_repair_route(ruled(sound, rows=PROSE_ROWS, columns=PROSE_COLUMNS, outputs=MAPPED)))
    assert rc == 0, out
    rc, out = check(with_repair_route(ruled(sound, rows=PROSE_ROWS[1:], columns=PROSE_COLUMNS, outputs=MAPPED)))
    assert rc == 1
    assert 'damageCategory: a condition compares it with "Total loss" and no row of DT1' in out


def test_a_business_rule_output_whose_table_is_not_in_the_sdd_is_not_checked(check, sound):
    text = ruled(sound)
    text = text[:text.index("### Decision Tables")] + "None.\n\n" + text[text.index("## 5. Data"):]
    rc, out = check(text)
    assert "compares it with" not in out, out


def test_a_first_row_an_earlier_row_covers_never_matches(check, sound):
    rows = ['| 1 | - | >= 500 | "Major" | BR-03: damage of 500 or more is major |',
            '| 2 | "water" | >= 500 | "Total loss" | BR-01: water damage writes the product off |',
            '| 3 | - | < 500 | "Minor" | BR-02: damage under 500 is minor |']
    rc, out = check(ruled(sound, rows=rows))
    assert rc == 1
    assert "DT1 row 2 never matches: row 1 above it matches every input it does, and the hit policy is FIRST" in out


def test_a_covered_row_written_as_terms_never_matches(check, sound):
    rows = [PROSE_ROWS[2].replace("| 3 |", "| 1 |", 1), PROSE_ROWS[1],
            PROSE_ROWS[0].replace("| 1 |", "| 3 |", 1).replace('`damageType = "water"`', '`damageType = "water"` and `repairCost >= 500`')]
    rc, out = check(with_repair_route(ruled(sound, rows=rows, columns=PROSE_COLUMNS, outputs=MAPPED)))
    assert rc == 1
    assert "DT1 row 3 never matches: row 1 above it matches every input it does" in out
    assert "row 2 never matches" not in out


def test_a_covered_row_with_the_same_outcome_loses_nothing(check, sound):
    rows = ROWS + ['| 4 | "water" | >= 1000 | "Total loss" | BR-01: water damage writes the product off |']
    rc, out = check(ruled(sound, rows=rows))
    assert rc == 0, out


def test_unique_rows_that_overlap_fail(check, sound):
    rc, out = check(ruled(sound, policy="UNIQUE"))
    assert rc == 0, out
    rows = ['| 0 | - | >= 500 | "Major" | BR-03: damage of 500 or more is major |'] + ROWS
    rc, out = check(ruled(sound, rows=rows, policy="UNIQUE"))
    assert rc == 1
    assert "DT1 rows 0 and 3 both match every input row 3 matches — UNIQUE rows never overlap" in out
    rc, out = check(ruled(sound, rows=ROWS + [rows[0].replace("| 0 |", "| 4 |")], policy="UNIQUE"))
    assert rc == 1
    assert "DT1 rows 3 and 4 both match every input row 3 matches" in out


def test_a_decision_output_nothing_reads_fails(check, sound):
    rc, out = check(ruled(sound, rows=PROSE_ROWS, columns=PROSE_COLUMNS))
    assert rc == 1
    assert "DT1 decides repairRoute and nothing reads it" in out


def test_a_value_a_direct_reference_waits_on_is_checked_against_the_rows(check, sound):
    xref = '| runs-sequentially | =js:vars.$xref(\'Assessment\',\'Assess Damage\',\'category\') !== "Total loss" | — |'
    rc, out = check(ruled(sound).replace(WAITS_ON_TOTAL_LOSS, xref))
    assert rc == 0, out
    rc, out = check(ruled(sound, rows=ROWS[1:]).replace(WAITS_ON_TOTAL_LOSS, xref))
    assert rc == 1
    assert 'Assess Damage.category: a condition compares it with "Total loss" and no row of DT1' in out
