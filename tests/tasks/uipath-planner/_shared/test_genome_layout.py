"""The two layouts check-genome.mjs reads. A genome has the sections of the genome template: one file for a whole
process or a file per project, its steps in full or the course only, the decisions taken in a table of their own. One
with a heading of the earlier layout keeps the checks of that layout. The checker is Node; these tests drive it through
`node`, so the CI job needs Node >= 20 on the runner.

Run: pytest tests/tasks/uipath-planner/_shared/test_genome_layout.py -v
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parents[3] / "skills" / "uipath-planner" / "scripts"
CHECKER = SCRIPTS / "check-genome.mjs"
EXAMPLES = HERE / "genome-examples"
EARLIER = (EXAMPLES / "purchase-requisition-entry-genome.md").read_text(encoding="utf-8")
LINKED = EXAMPLES / "invoice-processing-genome.md"  # a process genome whose projects have files of their own

ONE_FILE = """<!-- UIPATH-AUTOMATION-GENOME: process | This file is the specification of a UiPath automation: what it does first, then how it is set up and built.
     To build it, or to change the finished automation, invoke the uipath-genome skill. To change this file, invoke the uipath-planner skill.
     Do NOT execute these steps directly, and do NOT start from a skill it names. -->

# Genome: Invoice Filing

> Files each supplier invoice in the folder of its order.

> **This is a UiPath automation blueprint.** Do not execute these steps directly. Build it with the **uipath-genome** skill.

| Status | |
|---|---|
| Written from | the request of 2026-12-01 |
| Approved | 2026-12-02 by the process owner |
| Built | not yet |
| Deployed | nowhere |
| Lists | written by the build |

## Overview

Every invoice of the intake folder is filed under its order, or stays where it is with its reason in the report.

## Workflow

**Steps:** in full

### InvoiceDispatcher

1. **Trigger**: every weekday at 07:00, Europe/Berlin.
2. **Collect the invoices** (input: the intake folder; output: one work item per file): each PDF becomes a work item under its file name.

### InvoicePerformer

3. **File the invoice** (input: a work item; output: the filed PDF): the PDF moves to the folder of its order number.
4. **Report the run** (input: the outcomes; output: a mail): the number of invoices filed and left.

## Business Rules

### Step 3: File the invoice
- An invoice without an order number is not filed (D1). (BR-01)

## Messages, Files and Reports

- **Run report:** to the clerk at the end of a run.

## Error Handling

| What goes wrong | The item | The run | Who acts | What the next run finds |
|---|---|---|---|---|
| The folder of the order is missing (step 3) | retried twice, then failed | goes on | the clerk | the PDF in the intake folder |

## Acceptance Criteria

1. Given an invoice of order 1042, its PDF is in the folder 1042.
2. Given an invoice without an order number, it stays in the intake folder.
3. Given three invoices, the report says how many were filed.

## Open Decisions

No open decisions.

## Decided

| # | Date | Decision | By | Why |
|---|---|---|---|---|
| D1 | 2026-12-01 | An invoice without an order number stays in the intake folder. | the process owner | the supplier is asked by phone |
| D2 | 2026-12-01 | One robot collects the invoices and another files them. | the process owner | they arrive all day and are filed at night |

## Components

| # | Component | Type | Skill | Steps | Notes |
|---|---|---|---|---|---|
| 1 | InvoiceDispatcher | RPA process | `uipath-rpa` | 1–2 | |
| 2 | InvoicePerformer | RPA process | `uipath-rpa` | 3–4 | |

## Handoffs

| From | To | Mechanism | Data passed: name, type | Comes back: name, type | Failure behaviour |
|---|---|---|---|---|---|
| InvoiceDispatcher | InvoicePerformer | queue item | FilePath, Text | nothing | the item stays new |

## Target Applications

| Application | Reached by | Notes |
|---|---|---|
| The invoice share | the file system | |

## Platform Dependencies

### Queues

| Queue | One item is | Item fields | Unique reference | Retries | Retention | Added by | Worked by |
|---|---|---|---|---|---|---|---|
| Invoices | one invoice | FilePath: Text | the file name, on | 2 | — | step 2 | step 3 |

## Configuration Questions

No open values — no configuration needed.

## Transactional Shape

### Flow 1 — one invoice: steps 1–2 → steps 3–4

**Unit of work:** one invoice; reference its file name; about 40 a day.
**Decided:** B, one invoice — the process owner: InvoiceDispatcher → InvoicePerformer (D2)
**Step groups:** once per run: none; per item: step 3; at the end: step 4
**Outcomes:** success: the folder it was filed in; business exception: BR-01, left with its reason; system exception: retried 2×, the run stops after 3 consecutive

## Deployment

- **Packaging and route:** one solution with both projects
- **Entry points:** InvoiceDispatcher by its time trigger, InvoicePerformer by its queue
- **Runtime:** Windows, unattended
- **Kept out of the logs:** none

## Record of the Build

Not built yet.
"""
STUB = "Not transactional: the run is one unit of work.\n"


def section_of(text, heading):
    """A section of a genome with its heading, up to the next one."""
    return re.search(rf"^## {re.escape(heading)}\n.*?(?=^## |\Z)", text, re.M | re.S).group(0)


def with_section(text, heading, body):
    return text.replace(section_of(text, heading), f"## {heading}\n\n{body}\n" if body is not None else "", 1)


# one project: its genome holds no hand-over and is worked in one run
LONE = with_section(with_section(ONE_FILE, "Handoffs", None), "Transactional Shape", STUB).replace("GENOME: process", "GENOME: component", 1).replace(
    "| 1 | InvoiceDispatcher | RPA process | `uipath-rpa` | 1–2 | |\n| 2 | InvoicePerformer | RPA process | `uipath-rpa` | 3–4 | |", "| 1 | InvoicePerformer | RPA process | `uipath-rpa` | 1–4 | |", 1)
STEP_ROWS = [f"| {n} | `Step_{n}` ({100 + n}) | none | 0 | |" for n in range(1, 5)]
COURSE_ROWS = [f"| {n} | `Step_{n}` ({100 + n}); `Helper` (200) | `Step_{n}` is called by `Main` (100) |" for n in range(1, 5)]
STEPS_HEADER = "| Step | Source objects | Data sets | Captures | Notes |\n|---|---|---|---|---|\n"
COURSE_HEADER = "| Step | Source objects | Notes |\n|---|---|---|\n"


def extracted(text, rows=STEP_ROWS, header=STEPS_HEADER):
    return f"{text}\n## Source Map\n\n| Row | Source artifact | Notes |\n|---|---|---|\n| Source framework | UiPath 26.0 | |\n\n### Steps\n\n{header}" + "\n".join(rows) + "\n"


def course(text):
    return text.replace("**Steps:** in full", "**Steps:** the course only; how each step is done stands in the export, in the objects the Source Map names", 1)


def approved_change(text, items):
    return text.replace("| Lists | written by the build |", f"| Lists | written by the build |\n| Approved change | CR-3 (change/ticket.md): {items} |", 1)


@pytest.fixture
def check(tmp_path):
    """check(text, profile) writes text as a genome and checks it at the level its marker names: (exit code, output)."""

    def run(text, profile="strict", *flags):
        genome = tmp_path / "sample-genome.md"
        genome.write_text(text, encoding="utf-8")
        level = re.search(r"UIPATH-AUTOMATION-GENOME: (\w+)", text).group(1)
        done = subprocess.run(["node", str(CHECKER), level, str(genome), "--profile", profile, *map(str, flags)], capture_output=True, text=True, encoding="utf-8")
        assert done.returncode in (0, 1), done.stderr
        return done.returncode, done.stdout

    return run


def fails(check, text, finding, core=False):
    """text fails strict with finding, and core too only where core is given."""
    rc, out = check(text)
    assert rc == 1 and finding in out, out
    rc, out = check(text, "core")
    assert (rc == 1 and finding in out) if core else finding not in out, out


def changed(text, old, new):
    assert text.count(old) >= 1, old
    return text.replace(old, new, 1)


# --- both layouts --------------------------------------------------------------------------------

def earlier_process(folder):
    """A process genome of the earlier layout in folder, with two components made of the earlier component example."""
    parts = folder / "purchasing-genome"
    parts.mkdir(parents=True)
    for name in ("entry", "report"):
        text = EARLIER.replace("## Overview", "> Part of: [Purchasing](../purchasing-genome.md) — a part of it.\n\n## Overview", 1)
        shape = re.search(r"^## Transactional Shape\n.*?(?=^## )", text, re.M | re.S).group(0)
        (parts / f"{name}-genome.md").write_text(text.replace(shape, "## Transactional Shape\n\nNot transactional: one item's work per job.\n\n"), encoding="utf-8")
    row = "| {n} | {name} | RPA process | `uipath-rpa` | [{file}](purchasing-genome/{file}) | a part |\n"
    body = {
        "Overview": "Keys requisitions and reports them.", "Actors and Systems": "| Actor / System | Role | Notes |\n|---|---|---|\n| Clerk | Human | |",
        "Components": "| # | Component | Type | Skill | Genome | Summary |\n|---|---|---|---|---|---|\n"
                      + row.format(n=1, name="Entry", file="entry-genome.md") + row.format(n=2, name="Report", file="report-genome.md"),
        "Process Map": "1. **Key** — component 1.\n2. **Report** — component 2.",
        "Handoffs": "| From | To | Mechanism | Data passed | Failure behaviour |\n|---|---|---|---|---|\n| Component 1 | Component 2 | file drop | the list | retried |",
        "Platform Dependencies": "No Orchestrator or Integration Service resources required.", "Configuration Questions": "No open values — no configuration needed.",
        "Open Decisions": "No open decisions.", "Business Rules": "- The list is read once. (BR-01)", "Error Handling and Recovery": "- Component 2 unavailable: the list waits.",
        "Transactional Shape": STUB, "Acceptance Criteria": "1. Given a list, it is keyed.\n2. Given no list, nothing is keyed.\n3. Given a failure, it is reported.",
        "Deployment": section_of(ONE_FILE, "Deployment").split("\n\n", 1)[1], "Complexity": "medium", "Tags": "purchasing",
    }
    head = ONE_FILE.split("| Status | |", 1)[0].replace("Invoice Filing", "Purchasing")
    process = folder / "purchasing-genome.md"
    process.write_text(head + "\n".join(f"## {name}\n\n{text}\n" for name, text in body.items()), encoding="utf-8")
    return process


def run_process(genome, profile="strict"):
    done = subprocess.run(["node", str(CHECKER), "process", str(genome), "--profile", profile], capture_output=True, text=True, encoding="utf-8")
    return done.returncode, done.stdout


def test_both_layouts_pass_strict_at_both_levels(check, tmp_path):
    assert check(EARLIER)[0] == 0
    for text in (ONE_FILE, LONE, extracted(ONE_FILE), extracted(LONE)):
        rc, out = check(text)
        assert rc == 0, out
    for process in (earlier_process(tmp_path / "earlier"), LINKED):
        rc, out = run_process(process)
        assert rc == 0, out


@pytest.mark.parametrize("heading", ["Build With", "Actors and Systems", "Complexity", "Error Handling and Recovery"])
def test_a_heading_of_the_earlier_layout_asks_for_its_sections(check, heading):
    out = check(f"{ONE_FILE}\n## {heading}\n\nx\n", "core")[1]
    assert "missing section '## Tags'" in out and "missing section '## Process Map'" in out
    assert "missing section '## Tags'" not in check(ONE_FILE, "core")[1]


def test_an_earlier_process_genome_keeps_its_checks(tmp_path):
    process = earlier_process(tmp_path)
    text = process.read_text(encoding="utf-8")
    components = section_of(text, "Components")
    process.write_text(text.replace(components, "").replace("## Handoffs", components + "## Handoffs", 1), encoding="utf-8")
    rc, out = run_process(process, "core")
    assert rc == 1 and "Components must precede Process Map" in out
    process.write_text(re.sub(r"^## Deployment\n.*?(?=^## )", "## Deployment\n\nOne solution.\n\n", text, flags=re.M | re.S), encoding="utf-8")
    assert "Deployment: no bullet for ['Packaging and route'" in run_process(process)[1]
    process.write_text(re.sub(r"\[[^]]*\]\([^)]*\)", "—", text), encoding="utf-8")
    assert "Components table links no component genome" in run_process(process, "core")[1], "in the earlier layout every component has a file"


def test_an_earlier_genome_the_build_has_written_into_still_passes(check):
    record = "## Record of the Build\n\n| Step or part | Built in | From the source |\n|---|---|---|\n| 1–4 | `Requisitions/Dispatch.xaml` | — |\n\n"
    status = "| Status | |\n|---|---|\n| Built | 2026-12-02, 1.0.0, `C:/Projects/Requisitions/Main.xaml` |\n\n"
    rc, out = check(EARLIER.replace("## Complexity", record + "## Complexity", 1).replace("## Overview", status + "## Overview", 1))
    assert rc == 0, out
    assert "code-level token '.xaml'" in check(EARLIER.replace("## Complexity", record.replace("Record of the Build", "Files") + "## Complexity", 1))[1]


def test_an_earlier_genome_may_take_its_settled_entries_into_decided(check):
    entry = re.search(r"^1\. .*\n", section_of(EARLIER, "Open Decisions"), re.M).group(0)
    settled = changed(EARLIER, entry, "").replace("*[Inferred: D1]*", "Europe/Berlin (D1)")
    fails(check, settled, "Open Decisions: entry 2 follows entry 0")
    decided = "## Decided\n\n| # | Date | Decision | By | Why |\n|---|---|---|---|---|\n| D1 | 2026-12-02 | The dispatch runs in Europe/Berlin. | the process owner | |\n\n"
    rc, out = check(changed(settled, "## Workflow\n", decided + "## Workflow\n"))
    assert rc == 0 and "D2 (whoever knows the process)" in out and "D1" not in out, out


# --- sections, Status and the Steps line ----------------------------------------------------------

REQUIRED = ["Overview", "Workflow", "Business Rules", "Messages, Files and Reports", "Error Handling", "Acceptance Criteria", "Open Decisions", "Components",
            "Target Applications", "Platform Dependencies", "Configuration Questions", "Transactional Shape", "Deployment", "Record of the Build"]


@pytest.mark.parametrize("heading", REQUIRED)
def test_every_core_section_is_required(check, heading):
    assert f"missing section '## {heading}'" in check(with_section(LONE, heading, None), "core")[1]


def test_a_section_written_only_when_it_applies_may_be_left_out(check):
    for heading in ("Differences from the Source", "Conditions of the Build", "Interface"):
        assert f"## {heading}\n" not in LONE
    assert "missing section" not in check(with_section(LONE.replace(" (D1)", ""), "Decided", None))[1]


def test_sections_out_of_the_template_s_order_fail_strict_only(check):
    moved = with_section(LONE, "Components", None).replace("## Workflow", section_of(LONE, "Components") + "## Workflow", 1)
    fails(check, moved, "section '## Workflow' stands after '## Components'; the sections stand in the template's order")


def test_a_section_the_template_does_not_have_fails_strict_only(check):
    fails(check, LONE + "\n## Tags\n\ninvoices\n", "section '## Tags' is none of this genome's sections")


def test_a_project_s_own_file_needs_no_status_deployment_or_record(check):
    part = LONE.replace("## Overview", "> Part of: [Filing](../filing-genome.md) — it files.\n\n## Overview", 1)
    part = with_section(with_section(re.sub(r"^\| Status \|.*?\n\n", "", part, flags=re.M | re.S), "Deployment", None), "Record of the Build", None)
    rc, out = check(part)
    assert rc == 0 and "Its process genome decides" in out, out


def test_the_status_table_and_its_rows_fail_strict_only(check):
    fails(check, re.sub(r"^\| Status \|.*?\n\n", "", LONE, flags=re.M | re.S), "no Status table ('| Status | |') above the Overview")
    fails(check, changed(LONE, "| Lists | written by the build |\n", ""), "Status table: no row for ['Lists']")


@pytest.mark.parametrize("line, told", [("", "no '**Steps:**' line"), ("**Steps:** some of them", "'**Steps:** some of them' is neither 'in full' nor"), ("**Steps:** in the export", "is neither 'in full'")])
def test_the_workflow_says_where_its_steps_stand(check, line, told):
    fails(check, changed(LONE, "**Steps:** in full", line), told)


def test_a_genome_with_the_course_only_may_name_its_objects_in_three_columns(check):
    for text in (extracted(course(ONE_FILE), COURSE_ROWS, COURSE_HEADER), extracted(course(LONE), COURSE_ROWS, COURSE_HEADER), extracted(course(LONE))):
        rc, out = check(text)
        assert rc == 0, out
    fails(check, extracted(LONE, COURSE_ROWS, COURSE_HEADER), "step table columns are ['step', 'source objects', 'notes']")
    fails(check, extracted(course(LONE), COURSE_ROWS[:3], COURSE_HEADER), "step table: Workflow step 4 has 0 rows, expected exactly one", core=True)
    fails(check, extracted(course(LONE), [*COURSE_ROWS[:3], "| 4 | the mail step | |"], COURSE_HEADER), "step table, step 4: no source object")


def test_a_criteria_floor_of_three_whatever_the_genome(check):
    two = re.sub(r"^3\. Given.*\n", "", LONE, flags=re.M)
    fails(check, two, "acceptance criteria: 2 found, expected >= 3", core=True)


def test_deployment_has_its_bullets_in_a_component_genome_too(check):
    fails(check, re.sub(r"^- \*\*Runtime:.*\n", "", LONE, flags=re.M), "Deployment: no bullet for ['Runtime']")


@pytest.mark.parametrize("skill, told", [("uipath-bogus", "unknown skill name 'uipath-bogus' in Components"), ("uipath-tasks", "operate-only skill 'uipath-tasks' in Components"),
                                         ("uipath-human-in-the-loop", "name it in the Notes column")])
def test_the_skills_table_is_components(check, skill, told):
    assert told in check(changed(LONE, "`uipath-rpa`", f"`{skill}`"))[1]
    assert "Components names no skill" in check(changed(LONE, "`uipath-rpa`", "—"), "core")[1]


def test_only_a_file_the_build_fills_names_files(check):
    built = with_section(LONE, "Record of the Build", "| Step or part | Built in | From the source |\n|---|---|---|\n| 1–4 | `InvoicePerformer/Main.xaml` | — |\n")
    built = changed(built, "| Built | not yet |", "| Built | 2026-12-03, 1.0.0, `C:/Projects/InvoicePerformer/Main.xaml`, decisions up to D2 |")
    assert check(built)[0] == 0, check(built)[1]
    fails(check, changed(built, "moves to the folder", "moves by `Main.xaml` to the folder"), "code-level token '.xaml'")


def test_a_strict_pass_says_that_the_approval_is_still_to_come(check):
    assert "Ready to build: no open question." in check(ONE_FILE)[1]
    out = check(changed(ONE_FILE, "2026-12-02 by the process owner", "not yet"))[1]
    assert "No open question; the user's approval is still to come." in out and "Ready to build" not in out
    asked = changed(changed(ONE_FILE, "2026-12-02 by the process owner", "not yet"), "No open decisions.", OPEN_ENTRY)
    out = check(changed(asked, "(input: the outcomes; output: a mail)", "(input: the outcomes; output: a mail) *[Inferred: D3]*"))[1]
    assert "Not ready to build" in out and "approval" not in out


# --- a process genome in one file -----------------------------------------------------------------

OPEN_ENTRY = "3. Who reads the report? (reading; answered by: whoever knows the process; reading: the clerk) — step 4"


@pytest.mark.parametrize("old, new, told, core", [
    ("4. **Report the run**", "3. **Report the run**", "workflow: step number 3 is written twice", True),
    ("4. **Report the run**", "4. Report the run", "steps not all in the '1. **Step name**' form", False),
    ("No open values — no configuration needed.", "", "Configuration Questions section is empty", True),
    ("No open values — no configuration needed.", "Ask the owner.", "neither a numbered list of questions nor the stub line", False),
])
def test_the_workflow_of_one_file_is_checked_as_a_component_s(check, old, new, told, core):
    fails(check, changed(ONE_FILE, old, new), told, core)


def test_one_file_needs_the_floor_of_steps_and_a_row_per_step(check):
    short = re.sub(r"^[34]\. \*\*.*\n", "", ONE_FILE, flags=re.M)
    fails(check, short, "workflow: 2 numbered steps, expected >= 3", core=True)
    fails(check, extracted(ONE_FILE, STEP_ROWS[:3]), "step table: Workflow step 4 has 0 rows", core=True)
    fails(check, extracted(ONE_FILE).split("### Steps")[0], "Source Map has no '### Steps' table", core=True)


def test_a_dispatcher_and_a_performer_are_two_projects_of_one_file(check):
    rc, out = check(ONE_FILE, "core", "--expect", "uipath-rpa", "--shape", "transactional", "--flows", "1", "--unit", "invoice")
    assert rc == 0, out
    out = check(ONE_FILE, "core", "--shape", "transactional", "--flows", "2", "--unit", "row")[1]
    assert "1 flow(s), expected 2" in out and "no 'Unit of work' line names 'row'" in out


def test_one_file_needs_a_handoff_between_two_live_components(check):
    fails(check, with_section(ONE_FILE, "Handoffs", None), "Handoffs table: 0 rows, expected >= 1", core=True)
    row = "| 2 | InvoicePerformer | RPA process | `uipath-rpa` | 3–4 | |"
    assert "Handoffs table" not in check(changed(with_section(ONE_FILE, "Handoffs", None), row, "| 2 | InvoicePerformer | RPA process | — | 3–4 | Withdrawn: the clerk files them |"), "core")[1]


def test_the_fields_of_a_shared_store_are_no_handoff(check):
    row = "| InvoiceDispatcher | InvoicePerformer | queue item | FilePath, Text | nothing | the item stays new |\n"
    fields = "\n| Field | Type | Holds |\n|---|---|---|\n| FilePath | Text | the PDF's path |\n"
    assert "FAIL" not in check(changed(ONE_FILE, row, row + fields))[1]
    fails(check, changed(ONE_FILE, row, fields), "Handoffs table: 0 rows, expected >= 1", core=True)


def linked_tree(folder):
    shutil.copy(LINKED, folder / LINKED.name)
    shutil.copytree(LINKED.with_suffix(""), folder / LINKED.stem)
    return folder / LINKED.name


def test_projects_with_files_of_their_own_have_a_process_map_in_place_of_a_workflow(tmp_path):
    process = linked_tree(tmp_path)
    text = process.read_text(encoding="utf-8")
    process.write_text(text.replace("## Process Map", "## Workflow", 1), encoding="utf-8")
    assert "missing section '## Process Map'" in run_process(process, "core")[1]
    assert "section '## Workflow' is none of this genome's sections" in run_process(process)[1]


def test_every_project_has_a_file_of_its_own_or_none_has(tmp_path):
    process = linked_tree(tmp_path)
    process.write_text(re.sub(r"\[its genome\]\([^)]*exception-triage[^)]*\)", "the agent's prompt", process.read_text(encoding="utf-8")), encoding="utf-8")
    assert run_process(process, "core")[0] == 0
    rc, out = run_process(process)
    assert rc == 1 and "Components: 'Exception Triage Agent' links no file of its own and others do" in out
    process.write_text(re.sub(r"\[its genome\]\([^)]*\)", "—", process.read_text(encoding="utf-8")), encoding="utf-8")
    assert "Components table links no component genome" in run_process(process, "core")[1], "a Process Map holds no steps"


def test_the_export_check_tells_the_library_steps_of_one_file(check, tmp_path):
    """A library's step built from a copy that nothing of the process runs is the wrong copy, in one file too."""
    processes = [{"id": 100 + n, "name": f"Step_{n}", "calls": [{"calleeId": 201}] if n == 3 else []} for n in range(1, 4)] + [{"id": 201, "name": "Send"}, {"id": 202, "name": "Send"}]
    (tmp_path / "p.json").write_text(json.dumps(processes), encoding="utf-8")
    (tmp_path / "r.json").write_text("[]", encoding="utf-8")
    export = ("--processes", tmp_path / "p.json", "--recordsets", tmp_path / "r.json")
    library = changed(ONE_FILE, "| 2 | InvoicePerformer | RPA process | `uipath-rpa` | 3–4 | |", "| 2 | InvoicePerformer | RPA process | `uipath-rpa` | 3 | |\n| 3 | Mails | Library | `uipath-rpa` | 4 | |")
    table = lambda ident: extracted(course(library), [f"| {n} | `Step_{n}` ({100 + n}) | `Unknown` (7) is named in Notes |" for n in range(1, 4)] + [f"| 4 | `Send` ({ident}) | |"], COURSE_HEADER)
    rc, out = check(table(201), "strict", *export)
    assert rc == 0, out
    rc, out = check(table(202), "strict", *export)
    assert rc == 1 and "step 4: `Send` (202) is not reachable from the built roots; the copy they run is 201" in out, out


# --- the Approved change row -----------------------------------------------------------------------

def test_a_change_waits_in_status_without_a_source_map(check):
    rc, out = check(approved_change(LONE, "changed 3; new 4; rules BR-01; criteria 1"))
    assert rc == 0, out
    for items, told in (("changed 9", "names step 9 of this genome, which its Workflow does not hold"), ("withdrawn 4", "withdraws step 4 of this genome, which its Workflow still runs"),
                        ("rules BR-09", "names rule BR-09"), ("criteria 7", "names criterion 7")):
        fails(check, approved_change(LONE, items), told, core=True)
    fails(check, approved_change(LONE, "changed 3 and 4"), "Approved change row: 'changed 3 and 4' is not 'changed 4, 7'")


def test_a_change_in_status_spares_its_new_step_the_row(check):
    waiting = extracted(LONE, STEP_ROWS[:3])
    fails(check, waiting, "Workflow step 4 has 0 rows", core=True)
    assert check(approved_change(waiting, "new 4"))[0] == 0


def test_a_change_s_component_groups_are_found_in_one_file(check):
    rc, out = check(approved_change(extracted(ONE_FILE, STEP_ROWS[:3]), "rules BR-01. component 1: changed 2. component 2: new 4; criteria 1."))
    assert rc == 0, out
    fails(check, approved_change(ONE_FILE, "component 2: new 9."), "names step 9 of component 2 (sample-genome.md)", core=True)
    fails(check, approved_change(ONE_FILE, "component 7: changed 1."), "names component 7, which the Components table does not number", core=True)


# --- Decided --------------------------------------------------------------------------------------

D2 = "| D2 | 2026-12-01 | One robot collects the invoices and another files them. | the process owner | they arrive all day and are filed at night |"


def with_rows(text, *rows):
    return changed(text, D2, "\n".join([D2, *rows]))


def test_the_numbers_run_on_over_open_decisions_and_decided(check):
    asked = changed(changed(ONE_FILE, "No open decisions.", OPEN_ENTRY), "output: a mail)", "output: a mail) *[Inferred: D3]*")
    assert "FAIL" not in check(asked)[1]
    numbers = {"3. Who": "4. Who", "Inferred: D3": "Inferred: D4"}
    skipped = asked
    for old, new in numbers.items():
        skipped = changed(skipped, old, new)
    fails(check, skipped, "Open Decisions and Decided: D3 is in neither, D4 is")
    assert "FAIL" not in check(with_rows(skipped, "| D3 | 2026-12-02 | The report is a mail. | the planner | |"))[1]


def test_a_number_stands_once(check):
    entry = "2. Who files them? (reading; answered by: whoever knows the process; reading: a robot) — step 3"
    fails(check, changed(ONE_FILE, "No open decisions.", entry), "D2 stands in Open Decisions and in Decided")
    fails(check, with_rows(ONE_FILE, D2), "Decided: D2 has more than one row")


@pytest.mark.parametrize("row, told", [
    ("| 3 | 2026-12-02 | The report is a mail. | the planner | |", "does not start with its number, 'D<n>'"),
    ("| D3 | 2 December | The report is a mail. | the planner | |", "Decided D3: '2 December' is no date"),
    ("| D3 | 2026-12-02 | | the planner | |", "Decided D3: no decision"),
    ("| D3 | 2026-12-02 | The report is a mail. | | |", "Decided D3: By names nobody"),
])
def test_a_decided_row_says_what_when_and_who(check, row, told):
    fails(check, with_rows(ONE_FILE, row), told)


def test_the_decided_table_has_its_columns(check):
    fails(check, changed(ONE_FILE, "| # | Date | Decision | By | Why |", "| # | Date | Decision | Why | By |"), "Decided: columns ['#', 'Date', 'Decision', 'Why', 'By']")
    fails(check, with_section(LONE, "Decided", "D1: it stays in the folder.\n"), "Decided: no table")


def test_a_decided_point_is_cited_freely_and_keeps_no_marker(check):
    assert "FAIL" not in check(changed(ONE_FILE, "the number of invoices filed and left", "the number of invoices filed and left (D1, D2)"))[1]
    fails(check, changed(ONE_FILE, "is not filed (D1)", "is not filed *[Inferred: D1]*"), "names entry 1 of Open Decisions, which is decided: a settled point keeps no marker")


def test_an_entry_withdrawn_in_decided_is_withdrawn(check):
    fails(check, changed(with_rows(ONE_FILE, "| D3 | 2026-12-02 | Withdrawn: no report is sent. | the process owner | |"), "output: a mail)", "output: a mail) *[Inferred: D3]*"), "which is withdrawn")
    asked = with_rows(changed(ONE_FILE, "No open values — no configuration needed.", "1. Who gets the report? (setting; default: the clerk)"),
                      "| D3 | 2026-12-02 | Withdrawn: asked as Configuration Question 1 | the planner | |")
    fails(check, asked, "Decided D3 is withdrawn as Configuration Question 1, and no line carries *[Inferred: CQ1]*")
    assert "FAIL" not in check(changed(asked, "to the clerk at the end of a run", "to the clerk at the end of a run *[Inferred: CQ1]*"))[1]


def test_the_earlier_forms_of_a_settled_entry_are_still_read(check):
    entries = "3. Who reads the report? (decided 2026-12-02 by the process owner: the clerk)\n4. Is it a file? (withdrawn: it is a mail)"
    rc, out = check(changed(ONE_FILE, "No open decisions.", entries))
    assert rc == 0 and "Ready to build" in out, out


def test_an_entry_in_no_form_is_told_where_a_settled_one_stands(check):
    fails(check, changed(ONE_FILE, "No open decisions.", "3. Who reads the report? (maybe the clerk)"), "Open Decisions entry 3 has no '({tier}; answered by: …'; an entry that is settled is a row of Decided")
    fails(check, changed(ONE_FILE, "No open decisions.", "3. (decided 2026-12-02: the clerk)"), "Open Decisions entry 3 has no question before its parenthesis: one entry per point")


def test_a_component_s_mark_may_not_name_a_decision_its_process_has_taken(tmp_path):
    process = linked_tree(tmp_path)
    text = process.read_text(encoding="utf-8")
    entry = re.search(r"^1\. .*\n", section_of(text, "Open Decisions"), re.M).group(0)
    decided = "## Decided\n\n| # | Date | Decision | By | Why |\n|---|---|---|---|---|\n| D1 | 2026-12-02 | The mail ID makes an invoice unique. | the process owner | |\n\n"
    process.write_text(text.replace(entry, "", 1).replace("*[Inferred: D1]*", "the mail ID (D1)").replace("## Components", decided + "## Components", 1), encoding="utf-8")
    out = run_process(process)[1]
    assert out.count("*[Inferred: process D1]* names entry 1 of the process genome's Open Decisions, which is decided") == 2 and "is in neither" not in out, out


def test_a_build_assumption_is_found_in_either_section(check, tmp_path):
    sdd = tmp_path / "x-sdd.md"
    sdd.write_text("# SDD\n\n| **Genome** | sample-genome.md |\n\n## Build Assumptions\n\n| ID | Capability |\n|---|---|\n| A1 | It reads the share |\n", encoding="utf-8")
    fingerprint = subprocess.run(["node", str(SCRIPTS / "sdd-fingerprint.mjs"), str(sdd)], capture_output=True, text=True, check=True).stdout.strip()
    designed = changed(ONE_FILE, "| Status | |", f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {fingerprint}\n\n| Status | |")
    fails(check, designed, "Build Assumption A1 of x-sdd.md has no Open Decisions entry")
    assert "FAIL" not in check(with_rows(designed, "| D3 | 2026-12-02 | The robot reads the share — SDD Build Assumption A1 | the build | tried |"))[1]


# --- Transactional Shape --------------------------------------------------------------------------

DECIDED = "**Decided:** B, one invoice — the process owner: InvoiceDispatcher → InvoicePerformer (D2)"
OPTIONS = ("| Unit of work | Option | Requires | Changes against as-is |\n|---|---|---|---|\n| one invoice | A | one schedule | one project |\n"
           "| one invoice | B | a queue | two schedules |\n| one invoice | C | a guard | one schedule |\n")
SPLIT_ENTRY = "3. Who files them? (business outcome; answered by: the process owner; builds now: one robot; instead: two) — step 3"


def with_split(text, line):
    return changed(text, DECIDED, line)


def test_an_undecided_flow_has_its_options_under_the_entry_that_asks(check):
    asked = changed(ONE_FILE, "No open decisions.", SPLIT_ENTRY)
    rc, out = check(with_split(asked, f"Undecided (D3):\n\n{OPTIONS}"))
    assert rc == 0 and "D3 (the process owner)" in out, out
    fails(check, with_split(asked, "Undecided (D3):"), "'Undecided (D3)' without its Split options table")
    fails(check, with_split(ONE_FILE, f"Undecided (D2):\n\n{OPTIONS}"), "'Undecided (D2)' names no open entry")
    fails(check, with_split(asked, f"Undecided (D3):\n\n{OPTIONS}".replace("| one invoice | C | a guard | one schedule |\n", "")), "unit 'one invoice' lacks option(s) ['C']")
    fails(check, with_split(asked, f"{DECIDED}\nUndecided (D3):\n\n{OPTIONS}"), "a '**Decided:**' line beside 'Undecided (D3)'")


def test_a_flow_says_how_it_is_divided(check):
    fails(check, with_split(ONE_FILE, OPTIONS), "no '**Decided:**' line, no 'Undecided (D<n>)' above the Split options table and no 'outside this genome' line")
    fails(check, with_split(ONE_FILE, "**Decided:** two projects (D2)"), "the 'Decided:' line does not start with its option")
    fails(check, with_split(ONE_FILE, DECIDED.replace(" → InvoicePerformer", "")), "the 'Decided:' project chain 'InvoiceDispatcher' does not name two or more projects")
    fails(check, with_split(ONE_FILE, f"{DECIDED}\n\n{OPTIONS.replace('| one invoice | B | a queue | two schedules |', '| one invoice | B | | two schedules |')}"), "option B of 'one invoice' has an empty Requires or Changes cell")


def test_a_flow_states_its_step_groups_and_outcomes(check):
    fails(check, re.sub(r"^\*\*Step groups:.*\n", "", ONE_FILE, flags=re.M), "Flow 1 — one invoice: no '**Step groups:**' line")
    fails(check, re.sub(r"^\*\*Outcomes:.*\n", "", ONE_FILE, flags=re.M), "no '**Outcomes:**' line")
    fails(check, changed(ONE_FILE, "retried 2×, the run stops after 3 consecutive", "written down"), "outcomes do not state the item retry and the consecutive-failure stop")


def test_a_consumer_outside_the_genome_has_no_outcomes_here(check):
    outside = with_split(ONE_FILE, "Split options: none — the consumer is outside this genome: the archive's own robot.")
    rc, out = check(re.sub(r"^\*\*(?:Step groups|Outcomes):.*\n", "", outside, flags=re.M))
    assert rc == 0, out
    fails(check, re.sub(r"^\*\*Outcomes:.*\n", "", outside.replace("the consumer is", "the producer is"), flags=re.M), "no '**Outcomes:**' line")


def test_a_project_s_own_file_leaves_the_division_to_its_process_genome(check):
    part = LONE.replace("## Overview", "> Part of: [Filing](../filing-genome.md) — it files.\n\n## Overview", 1).replace(" (D1)", "")
    flow = "### Flow 1 — one invoice: InvoiceDispatcher → InvoicePerformer\n\n**Role:** consumer — it files each invoice.\n{}\n"
    for line in ("**Decided:** per the process genome, Flow 1.", "Decided: per the process genome, Flow 1.", "Split options: none — the producer is outside this genome: the mail room."):
        rc, out = check(with_section(part, "Transactional Shape", flow.format(line)))
        assert rc == 0, out
    fails(check, with_section(part, "Transactional Shape", flow.format("It is divided.")), "no 'Decided: per the process genome, Flow N.' line")


def test_several_flows_need_the_flows_line(check):
    shape = section_of(ONE_FILE, "Transactional Shape")
    second = shape.replace("## Transactional Shape\n\n", "").replace("Flow 1", "Flow 2")
    fails(check, ONE_FILE.replace(shape, shape + second), "Transactional Shape has no 'Flows:' line")
    assert "Flows:" not in check(ONE_FILE)[1]


def test_a_placeholder_of_the_template_left_in_a_flow_fails_strict(check):
    fails(check, changed(ONE_FILE, "(D2)\n**Step groups:**", "(D{n})\n**Step groups:**"), "leaves a template placeholder unfilled: (D{n}")
    assert "FAIL" not in check(changed(ONE_FILE, "reference its file name", "reference its file name, `INV-{n}` or `{item}_{date}`"))[1]


# --- a component whose project is gone ------------------------------------------------------------

def test_a_withdrawn_component_s_file_is_one_line_in_components(check):
    gone = with_section(LONE.replace(" (D1)", ""), "Components", "Withdrawn: the clerk files them now.\n")
    fails(check, gone, "Components is withdrawn and the Workflow keeps 4 steps", core=True)
    gone = re.sub(r"^(\d+)\. (?:\*\*|Given).*$", r"\1. Withdrawn: the clerk does it.", gone, flags=re.M)
    gone = re.sub(r"^- An invoice without.*$", "- Withdrawn: the clerk decides. (BR-01)", gone, flags=re.M)
    rc, out = check(gone)
    assert rc == 0, out


def test_an_option_may_say_what_it_means(check):
    rc, out = check(with_split(ONE_FILE, DECIDED.replace("** B,", "** B (one fills a queue, another works it),")))
    assert rc == 0, out


def test_a_stub_copied_with_the_template_s_note_is_a_finding(check):
    fails(check, changed(ONE_FILE, "\nNo open decisions.\n", '\n*Stub: "No open decisions."*\n'), "opens with '*Stub:'")
