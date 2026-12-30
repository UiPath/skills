"""br-coverage.mjs: every rule the source numbers is carried by the SDD under its own ID, with its rule beside it.

Run: pytest tests/tasks/uipath-planner/_shared/test_br_coverage.py -v
"""

import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
SCRIPT = REPO / "skills" / "uipath-planner" / "scripts" / "br-coverage.mjs"

PDD = """# Order to Cash — PDD

## 5. Business Rules

| Rule ID | Description | Source | Evidence status |
|---|---|---|---|
| [BR-001](../wiki/as-is/business-rules.md#br-001) | An invoice open more than 30 days goes to collections. | SOP.pdf, p. 4 | source-backed |
| [BR-F01](../wiki/to-be/business-rules.md#br-f01) | When SAP is down, show the last good list with a banner. | Workshop 2 | user-stated |

==TBD: verify BR-001 against the named source and owner==
"""

CASE_SDD = """# SDD — Order to Cash

## Action Required — SME Review Items

D1. Confirm BR-F01 with the collections lead.

## Section 1: Case Definition

### Business Rules

#### Rules Applied in the Case

| ID | Rule | When | What happens | Applied by |
|---|---|---|---|---|
| BR-001 | An invoice open more than 30 days goes to collections. | invoice age > 30 days | the Collections stage starts | Collections entry condition |
| BR-F01 | When SAP is down, show the last good list with a banner. | SAP call fails | the last good list shows, bannered | Review.Show worklist |
"""


@pytest.fixture
def check(tmp_path):
    def run(sdds, source=PDD):
        src = tmp_path / "pdd.md"
        src.write_text(source, encoding="utf-8")
        paths = []
        for index, text in enumerate(sdds):
            path = tmp_path / f"sdd-{index}.md"
            path.write_text(text, encoding="utf-8")
            paths.append(str(path))
        done = subprocess.run(
            ["node", str(SCRIPT), "--source", str(src), *paths],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        return done.returncode, done.stdout
    return run


def test_an_sdd_carrying_every_source_rule_prints_ok(check):
    rc, out = check([CASE_SDD])
    assert rc == 0, out
    assert out.startswith("OK: 2 of 2 source rules carried")


def test_a_source_rule_the_sdd_drops_fails(check):
    sdd = "\n".join(line for line in CASE_SDD.split("\n") if not line.startswith("| BR-F01"))
    rc, out = check([sdd])
    assert rc == 1
    assert "BR-F01 is in the source and in no SDD" in out


def test_a_rule_named_only_in_action_required_is_not_carried(check):
    sdd = CASE_SDD.replace("| BR-F01 | When SAP is down", "| BR-F99 | When SAP is down")
    rc, out = check([sdd])
    assert rc == 1
    assert "BR-F01 is in the source and in no SDD" in out


def test_a_rule_cited_by_its_id_alone_fails(check):
    sdd = CASE_SDD + "\n| # | invoiceAge | → route | Rule |\n|---|---|---|---|\n| 1 | > 30 | collections | BR-001 |\n"
    sdd = sdd.replace("| BR-001 | An invoice open more than 30 days goes to collections. | invoice age > 30 days | the Collections stage starts | Collections entry condition |\n", "")
    rc, out = check([sdd])
    assert rc == 1
    assert "BR-001 is cited by its ID alone" in out


def test_a_renumbered_rule_fails_both_ways(check):
    rc, out = check([CASE_SDD.replace("| BR-001 |", "| BR-01 |")])
    assert rc == 1
    assert "BR-001 is in the source and in no SDD" in out
    assert "BR-01 is in the SDD and not in the source" in out


def test_a_rule_the_design_adds_passes_with_its_marker(check):
    added = "| BR-002 | An invoice number is 10 digits. [DEFAULT] | invoice received | rejected when not | Intake.Validate |\n"
    rc, out = check([CASE_SDD + added])
    assert rc == 0, out
    assert "1 added by the design" in out


def test_an_sdd_with_no_business_rules_section_fails(check):
    rc, out = check([CASE_SDD.replace("### Business Rules", "### Rules")])
    assert rc == 1
    assert "no SDD has a Business Rules section" in out


def test_a_solution_carries_a_rule_in_any_of_its_sdds(check):
    lines = CASE_SDD.split("\n")
    root = "\n".join(line for line in lines if not line.startswith("| BR-F01"))
    child = "# SDD — Worklist App\n\n## 9. Business Rules\n\n" + next(line for line in lines if line.startswith("| BR-F01")) + "\n"
    rc, out = check([root, child])
    assert rc == 0, out


@pytest.mark.parametrize("heading", ["## 4. Business Rules", "## 3. Business Rules and Decisions", "## 2. Agent Framework, Steps and Business Rules", "### Business Rules"])
def test_every_template_heading_counts_as_the_section(check, heading):
    rc, out = check([CASE_SDD.replace("### Business Rules", heading)])
    assert rc == 0, out


def test_a_source_that_numbers_no_rules_checks_the_section_only(check):
    rc, out = check([CASE_SDD.replace("BR-001", "BR-01").replace("BR-F01", "BR-02")], source="# PDD\n\nInvoices over 30 days go to collections.\n")
    assert rc == 0, out
    assert "the source numbers no rules" in out


def test_a_time_limit_the_sdd_defers_to_configuration_fails(check):
    sdd = CASE_SDD.replace("open more than 30 days", "open past the configured ageing period").replace("invoice age > 30 days", "invoice age > ageing period")
    rc, out = check([sdd])
    assert rc == 1
    assert "BR-001 states '30 days' and no SDD line carries it" in out


@pytest.mark.parametrize("written", ["30-day ageing timer", "| 30 | d |", "Value: P30D", "30 calendar days from the invoice date"])
def test_a_limit_written_as_the_templates_write_it_is_carried(check, written):
    sdd = CASE_SDD.replace("open more than 30 days", "open past its ageing period").replace("invoice age > 30 days", written)
    rc, out = check([sdd])
    assert rc == 0, out
    assert "1 stated time limits and 0 interface standards carried" in out


ROW = "\n| Element | What it does |\n|---|---|\n| `{}` | {} |\n"


@pytest.mark.parametrize("deferred, phrase", [
    ("the ageing period, per payer configuration", "per payer configuration"),
    ("the ageing deadline set by the tenant configuration", "by the tenant configuration"),
    ("a configurable reminder", "configurable"),
    ("the response window, to be bound at build", "to be bound"),
    ("the filing window per company policy", "per company policy"),
    ("the ageing period, set in the tenant configuration", "set in the tenant configuration"),
    ("the ageing period, per payer configuration [DEFAULT]", "per payer configuration"),
])
def test_a_line_that_leaves_a_limit_to_configuration_fails_although_another_carries_it(check, deferred, phrase):
    rc, out = check([CASE_SDD + ROW.format("Collections_Wait", deferred)])
    assert rc == 1
    assert f"an SDD line has '{phrase}' where a time limit's value belongs" in out and "Collections_Wait" in out
    assert "no SDD line carries it" not in out


@pytest.mark.parametrize("stated", [
    "the ageing period of 30 days, configurable",
    "the ageing period per configuration `AgeingDays`",
    "the ageing period, per payer configuration [SME REVIEW]",
    "the collections system, a connection to be bound at build",
    "the sign-in kept in Windows Credential Manager, no secret in configuration",
    "the text of the reminder mail, kept in configuration",
])
def test_a_line_that_gives_the_limit_or_leaves_none_open_passes(check, stated):
    rc, out = check([CASE_SDD + ROW.format("Collections_Start", stated)])
    assert rc == 0, out


def test_a_deferred_limit_in_action_required_is_a_question(check):
    rc, out = check([CASE_SDD.replace("D1. Confirm BR-F01", "D2. Is the ageing period set per payer configuration?\n\nD1. Confirm BR-F01")])
    assert rc == 0, out


def test_a_source_that_states_no_limit_leaves_the_setting_to_the_design(check):
    source = PDD.replace("open more than 30 days", "open too long")
    rc, out = check([CASE_SDD + ROW.format("Collections_Wait", "the ageing period, per payer configuration")], source=source)
    assert rc == 0, out


def test_a_limit_counts_by_its_amount_not_its_spelling(check):
    source = PDD.replace("more than 30 days", "more than three business days").replace("show the last good list", "retry after 4 hours, then show the last good list")
    sdd = CASE_SDD.replace("more than 30 days", "more than 3 business days").replace("SAP is down, show", "SAP is down, retry after 240 min, then show")
    rc, out = check([sdd], source=source)
    assert rc == 0, out


def test_hours_never_stand_for_days(check):
    source = PDD.replace("more than 30 days", "more than 24 hours")
    sdd = CASE_SDD.replace("more than 30 days", "more than 1 day").replace("invoice age > 30 days", "invoice age > 1 day")
    rc, out = check([sdd], source=source)
    assert rc == 1
    assert "BR-001 states '24 hours'" in out


def test_a_limit_named_only_in_action_required_is_not_carried(check):
    sdd = CASE_SDD.replace("open more than 30 days", "open too long").replace("invoice age > 30 days", "invoice age too long")
    sdd = sdd.replace("D1. Confirm BR-F01", "D2. Confirm the 30 days ageing limit.\n\nD1. Confirm BR-F01")
    rc, out = check([sdd])
    assert rc == 1
    assert "BR-001 states '30 days'" in out


def test_a_rule_ids_digits_state_no_limit(check):
    source = PDD.replace("| [BR-F01]", "| BR-002 | A credit note is matched per BR-001 days and amounts. | SOP.pdf | source-backed |\n| [BR-F01]")
    sdd = CASE_SDD + "| BR-002 | A credit note is matched per BR-001 by its amounts. | credit note received | matched | Intake.Match |\n"
    rc, out = check([sdd], source=source)
    assert rc == 0, out


def test_an_interface_standard_the_sdd_drops_fails(check):
    source = PDD.replace("goes to collections.", "goes to collections; the dunning letter goes out as an EDI 810 through SFTP.")
    rc, out = check([CASE_SDD], source=source)
    assert rc == 1
    assert "the source names the interface standard 'X12 810' and no SDD line carries it" in out
    assert "the source names the interface standard 'SFTP'" in out
    sdd = CASE_SDD.replace("goes to collections.", "goes to collections; the dunning letter goes out as an X12 810 over SFTP.")
    rc, out = check([sdd], source=source)
    assert rc == 0, out
    assert "2 interface standards carried" in out


def test_a_standard_named_only_in_action_required_is_not_carried(check):
    source = PDD.replace("show the last good list", "show the last good list read over HL7 FHIR")
    sdd = CASE_SDD.replace("D1. Confirm BR-F01", "D1. Confirm the HL7 FHIR endpoint for BR-F01")
    rc, out = check([sdd], source=source)
    assert rc == 1
    assert "'FHIR'" in out and "'HL7'" in out


def test_a_soap_note_is_no_interface(check):
    rc, out = check([CASE_SDD], source=PDD.replace("goes to collections.", "goes to collections; the SOAP note is attached."))
    assert rc == 0, out


def test_a_source_that_numbers_no_rules_still_checks_its_standards(check):
    rc, out = check([CASE_SDD], source="# PDD\n\nClaims arrive as X12 837 files.\n")
    assert rc == 1
    assert "'X12 837'" in out
