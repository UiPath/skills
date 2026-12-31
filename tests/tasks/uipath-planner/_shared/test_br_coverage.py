"""br-coverage.mjs: every rule the source numbers is carried by the SDD under its own ID, with its rule beside it.

Run: pytest tests/tasks/uipath-planner/_shared/test_br_coverage.py -v
"""

import json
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
        for index, sdd in enumerate(sdds):
            name, text = sdd if isinstance(sdd, tuple) else (f"sdd-{index}.md", sdd)
            path = tmp_path / name
            path.parent.mkdir(parents=True, exist_ok=True)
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


def dmn(name, *origins, prefix="uipath"):
    hints = "".join(
        f'<inputData id="i{index}" name="input{index}"><extensionElements><{prefix}:inputHints>{origin.replace("uipath:", prefix + ":")}</{prefix}:inputHints></extensionElements></inputData>\n'
        for index, origin in enumerate(origins)
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<definitions xmlns="https://www.omg.org/spec/DMN/20230324/MODEL/" xmlns:{prefix}="https://uipath.com/schema/1.0/dmn/extensions" name="{name}">\n'
        f"{hints}</definitions>\n"
    )


FROM_DOCUMENT = '<uipath:fromDocument source="Claim form"><uipath:instructions>The billed amount.</uipath:instructions></uipath:fromDocument>'
FROM_SYSTEM = '<uipath:fromSystem source="Member record" />'
CLAIM_DMN = "dmns/claim-amount-check/claimAmountCheck/Business rule.dmn"
MODELS = """
## Decision Models

| Decision | Description | Steps |
| --- | --- | --- |
| [claim-amount-check](dmns/claim-amount-check/claimAmountCheck/Business%20rule.dmn) | Checks the billed amount. | Extract claim |
| [member-eligibility](dmns/member-eligibility/memberEligibility/Business%20rule.dmn) | Checks the member. | — |

# 6. Data Model
"""
STEPS = """
### Steps

| # | Node Key | Step Kind | Description | Inputs | Outputs | Integrated Component | Notes |
|---|---|---|---|---|---|---|---|
| 2 | `extractRuleInputs` | Call | Runs the rule-input Flow. | case file | rule inputs | `ruleInputs` | — |
| 3 | `readInvoice` | Call | Reads the supplier invoice. | invoice | total | `InvoiceModel` | — |
"""
FLOWS = """
### Maestro Flows Invoked

| Flow Name | Called From Node | Rule Document Inputs | Purpose |
|---|---|---|---|
| `ruleInputs` | `extractRuleInputs` | ClaimAmountCheck: Claim form | Its Extract document node reads the rule inputs. |
"""
IXP = """
### IXP / Document Understanding Models

| Model / Project | Called From Node | Document Types | Purpose |
|---|---|---|---|
| `InvoiceModel` | `readInvoice` | Supplier invoice (PDF) | The invoice total. |
"""
PROJECTS = """
### Business Rules Projects

| Rules Project | Decisions | Called From Node |
|---|---|---|
| `ClaimAmountCheck` | billed amount check | `checkAmount` |
| `MemberEligibility` | member eligibility | `checkMember` |
"""
BPMN = CASE_SDD + STEPS + FLOWS + IXP + PROJECTS


@pytest.fixture
def models(tmp_path):
    def write(claim=(FROM_DOCUMENT, FROM_SYSTEM), member=(FROM_SYSTEM,), prefix="uipath", claim_folder="claim-amount-check/claimAmountCheck"):
        for folder, name, origins in [(claim_folder, "claimAmountCheck", claim), ("member-eligibility/memberEligibility", "memberEligibility", member)]:
            path = tmp_path / "dmns" / folder / "Business rule.dmn"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(dmn(name, *origins, prefix=prefix), encoding="utf-8")
    return write


def test_a_bpmn_sdd_on_the_template_places_prints_ok(check, models):
    models()
    rc, out = check([BPMN], source=PDD + MODELS)
    assert rc == 0, out
    assert out.strip().endswith("; 2 decision models named")


def test_a_decision_model_the_sdd_drops_fails(check, models):
    models()
    rc, out = check([BPMN.replace("| `MemberEligibility` | member eligibility | `checkMember` |\n", "")], source=PDD + MODELS)
    assert rc == 1
    assert "FAIL: the PDD's decision model memberEligibility is in no SDD" in out


def test_a_decision_model_ruled_out_in_prose_needs_no_extract_node(check, models):
    models()
    sdd = BPMN.replace("| `ClaimAmountCheck` | billed amount check | `checkAmount` |\n", "").replace("ClaimAmountCheck: Claim form", "—")
    sdd += "\nThe source PDD also links `claimAmountCheck`; the build must not invoke it. [DEFAULT]\n"
    rc, out = check([sdd], source=PDD + MODELS)
    assert rc == 0, out


def test_a_document_input_with_no_rule_document_inputs_line_fails_with_a_quoted_command(check, models):
    models()
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "—")], source=PDD + MODELS)
    assert rc == 1
    assert 'FAIL: claimAmountCheck reads 1 document input from "Claim form" and no row names its Extract document node' in out
    assert 'add the line "claimAmountCheck: Claim form" (lines joined by <br>) to the Rule Document Inputs cell' in out
    assert f"--dmn '{CLAIM_DMN}' --from document --format taxonomy" in out


def test_a_decision_model_reading_only_system_inputs_needs_no_node(check, models):
    models(claim=(FROM_SYSTEM,))
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "—")], source=PDD + MODELS)
    assert rc == 0, out


@pytest.mark.parametrize("change, expected", [
    (("| `InvoiceModel` | `readInvoice` |", "| `InvoiceModel` | `extractRuleInputs`, `readInvoice` |"), 'calls the IXP / Document Understanding model "InvoiceModel" from "extractRuleInputs"'),
    (("### Business Rules Projects", "### Agents Invoked\n\n| Agent Name | Called From Node | Purpose |\n|---|---|---|\n| `ClaimReader` | `extractRuleInputs` | reads the claim |\n\n### Business Rules Projects"), 'calls the agent "ClaimReader" from "extractRuleInputs"'),
    (("| rule inputs | `ruleInputs` |", "| rule inputs | `InvoiceModel` |"), 'names "InvoiceModel" as the component of "extractRuleInputs"'),
])
def test_an_extractor_on_the_node_that_reads_rule_documents_fails(check, models, change, expected):
    models()
    rc, out = check([BPMN.replace(*change)], source=PDD + MODELS)
    assert rc == 1
    assert f"{expected}, the step" in out


def test_an_ixp_model_on_another_node_passes(check, models):
    models()
    rc, out = check([BPMN], source=PDD + MODELS)
    assert rc == 0, out


def test_one_node_row_per_source(check, models):
    models(member=('<uipath:fromDocument source="Claim form" />',))
    one_row = BPMN.replace("ClaimAmountCheck: Claim form", "ClaimAmountCheck: Claim form<br>MemberEligibility: Claim form")
    rc, out = check([one_row], source=PDD + MODELS)
    assert rc == 0, out
    two_rows = BPMN.replace("| Its Extract document node reads the rule inputs. |\n", "| Its Extract document node reads the rule inputs. |\n| `memberInputs` | `extractMember` | MemberEligibility: Claim form | Its Extract document node. |\n")
    rc, out = check([two_rows], source=PDD + MODELS)
    assert rc == 1
    assert 'each run an Extract document node for "Claim form" — one node per source: list every' in out


@pytest.mark.parametrize("source", ["", "   "])
def test_inputs_that_name_no_source_take_a_line_with_nothing_after_the_colon(check, models, source):
    models(claim=(f'<uipath:fromDocument source="{source}" />',))
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "ClaimAmountCheck:")], source=PDD + MODELS)
    assert rc == 0, out


def test_inputs_that_name_no_source_need_their_own_line_beside_a_named_source(check, models):
    models(claim=('<uipath:fromDocument />', '<uipath:fromDocument source="Claim form" />'))
    rc, out = check([BPMN], source=PDD + MODELS)
    assert rc == 1
    assert "claimAmountCheck reads 1 document input from the one document each request comes with" in out


def test_a_source_is_read_with_its_xml_entities_decoded(check, models):
    models(claim=('<uipath:fromDocument source="Claim &amp; invoice" />',))
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "ClaimAmountCheck: Claim & invoice")], source=PDD + MODELS)
    assert rc == 0, out


CASE_PLACES = CASE_SDD + """
### Processes & RPA

| Resource | Type | Folder | Resource ID (+version) | Used By Tasks | Rule Document Inputs |
|---|---|---|---|---|---|
| ruleInputs | flow-process | <UNRESOLVED> | <UNRESOLVED> | Extract rule inputs | ClaimAmountCheck: Claim form |

### Business Rules

| Project | Decisions | Called from | Skill |
|---|---|---|---|
| ClaimAmountCheck | billed amount check | check-amount | `uipath-rules` |
| MemberEligibility | member eligibility | check-member | `uipath-rules` |

### IXP / Document Understanding Models

| Model / Project | Called From Task | Document Types | Purpose |
|---|---|---|---|
| InvoiceModel | Read invoice | Supplier invoice (PDF) | The invoice total. |
"""


def test_a_case_sdd_reads_its_flow_process_row(check, models):
    models()
    rc, out = check([CASE_PLACES], source=PDD + MODELS)
    assert rc == 0, out
    rc, out = check([CASE_PLACES.replace("| InvoiceModel | Read invoice |", "| InvoiceModel | Extract rule inputs |")], source=PDD + MODELS)
    assert rc == 1
    assert 'calls the IXP / Document Understanding model "InvoiceModel" from "Extract rule inputs"' in out


FLOW_PLACES = CASE_SDD + """
### Nodes Inventory

| # | Node Key | Step Kind | Description | Inputs | Outputs | Notes |
|---|---|---|---|---|---|---|
| 2 | `extractClaim` | Call | Extract document | claim file | fields | ClaimAmountCheck reads Claim form |
"""


def test_a_flow_sdd_row_needs_its_host_row(check, models):
    models()
    rc, out = check([BPMN, FLOW_PLACES], source=PDD + MODELS)
    assert rc == 0, out
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "—"), FLOW_PLACES], source=PDD + MODELS)
    assert rc == 1
    assert "no row names its Extract document node" in out


def test_a_host_sdd_and_its_flow_sdd_record_one_node(check, models):
    models()
    rc, out = check([BPMN, FLOW_PLACES], source=PDD + MODELS)
    assert rc == 0, out
    second = FLOW_PLACES + "| 3 | `extractClaimAgain` | Call | Extract document | claim file | fields | ClaimAmountCheck reads Claim form |\n"
    rc, out = check([BPMN, second], source=PDD + MODELS)
    assert rc == 1
    assert 'each run an Extract document node for "Claim form"' in out


def test_a_flow_sdd_without_its_host_asks_for_the_host_table(check, models):
    models()
    rc, out = check([FLOW_PLACES], source=PDD + MODELS)
    assert rc == 1
    assert "to the BPMN or Case SDD that evaluates the rules" in out


def test_a_source_with_a_comma_is_one_rule_document_input(check, models):
    models(claim=('<uipath:fromDocument source="Bill of lading, page 1" />',))
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "ClaimAmountCheck: Bill of lading, page 1")], source=PDD + MODELS)
    assert rc == 0, out


def test_a_source_inside_a_longer_source_is_not_read_by_its_row(check, models):
    models(claim=('<uipath:fromDocument source="Invoice" />', '<uipath:fromDocument source="Invoice copy" />'))
    flow = FLOW_PLACES.replace("ClaimAmountCheck reads Claim form", "ClaimAmountCheck reads Invoice")
    flow += "| 3 | `extractCopy` | Call | Extract document | copy file | fields | ClaimAmountCheck reads Invoice copy |\n"
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "ClaimAmountCheck: Invoice<br>ClaimAmountCheck: Invoice copy"), flow], source=PDD + MODELS)
    assert rc == 0, out


def test_a_source_inside_a_project_name_is_not_read(check, models):
    models(claim=('<uipath:fromDocument source="Claim" />',))
    flow = FLOW_PLACES.replace("ClaimAmountCheck reads Claim form", "ClaimAmountCheck reads the member card")
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "—"), flow], source=PDD + MODELS)
    assert rc == 1
    assert 'claimAmountCheck reads 1 document input from "Claim" and no row names its Extract document node' in out


def test_a_source_inside_another_projects_longer_source_is_not_read(check, models):
    models(claim=('<uipath:fromDocument source="Invoice" />',), member=('<uipath:fromDocument source="Invoice copy" />',))
    flow = FLOW_PLACES.replace("ClaimAmountCheck reads Claim form", "ClaimAmountCheck and MemberEligibility read Invoice copy")
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "—"), flow], source=PDD + MODELS)
    assert rc == 1
    assert 'claimAmountCheck reads 1 document input from "Invoice" and no row names its Extract document node' in out


@pytest.mark.parametrize("link", ["\\\\evil\\share\\a.dmn", "{dmn}", "file://{dmn}"])
def test_a_decision_models_link_that_is_no_relative_path_warns_and_is_never_read(check, models, tmp_path, link):
    models()
    outside = tmp_path / "outside" / "claimAmountCheck" / "Business rule.dmn"
    outside.parent.mkdir(parents=True)
    outside.write_text(dmn("claimAmountCheck", FROM_DOCUMENT), encoding="utf-8")
    link = link.format(dmn=outside.as_posix())
    source = PDD + MODELS.replace("(dmns/claim-amount-check/claimAmountCheck/Business%20rule.dmn)", f"(<{link}>)")
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "—")], source=source)
    assert rc == 0, out
    assert f"WARN: the source's Decision Models link {json.dumps(link)} is no relative path; its decision model is not checked" in out


@pytest.mark.parametrize("link", ["\\\\evil\\share\\a.dmn", "/etc/passwd", "file:///etc/passwd"])
def test_an_sdd_dmn_path_that_is_no_relative_path_fails(check, models, link):
    models()
    rc, out = check([BPMN + f"\nConfigure it from `uip rules inputs list --dmn {link}`.\n"], source=PDD + MODELS)
    assert rc == 1
    assert f": the .dmn path {json.dumps(link)} is no relative path" in out


def test_an_sdd_dmn_path_up_a_folder_still_resolves(check, models, tmp_path):
    models()
    (tmp_path / "host").mkdir()
    rc, out = check([("host/bpmn.md", BPMN + "\nConfigure it from `uip rules inputs list --dmn '../dmns/claim-amount-check/claimAmountCheck/Business rule.dmn'`.\n")], source=PDD + MODELS)
    assert rc == 0, out


def test_the_suggested_command_is_from_the_folder_of_the_sdd_with_the_rules_project(check, models):
    models()
    rc, out = check([CASE_SDD, ("host/bpmn.md", BPMN.replace("ClaimAmountCheck: Claim form", "—"))], source=PDD + MODELS)
    assert rc == 1
    assert f"--dmn '../{CLAIM_DMN}' --from document --format taxonomy" in out


def test_an_unquoted_dmn_path_in_inline_code_ends_before_the_backtick(check, models, tmp_path):
    models()
    (tmp_path / "dmns" / "rule.dmn").write_text("<definitions />", encoding="utf-8")
    rc, out = check([BPMN + "\nConfigure it from `uip rules inputs list --dmn dmns/rule.dmn`.\n"], source=PDD + MODELS)
    assert rc == 0, out


@pytest.mark.parametrize("change", [
    ("claim-amount-check/claimAmountCheck/Business%20rule.dmn)", "claim-amount-check/claimAmountCheck/100%.dmn)"),
    ("claim-amount-check/claimAmountCheck/Business%20rule.dmn)", "claim-amount-check/missing/Business%20rule.dmn)"),
])
def test_an_unreadable_link_warns_and_the_run_can_reach_ok(check, models, change):
    models()
    rc, out = check([BPMN], source=PDD + MODELS.replace(*change))
    assert rc == 0, out
    assert out.startswith("WARN: the source's Decision Models link") and "is not checked" in out


@pytest.mark.parametrize("folder", ["claim$HOME`id`", "claim\u2028OK"])
def test_a_link_with_shell_metacharacters_is_reported_never_run(check, models, folder):
    models(claim_folder=f"claim-amount-check/{folder}")
    rc, out = check([BPMN], source=PDD + MODELS.replace("claim-amount-check/claimAmountCheck/", f"claim-amount-check/{folder}/"))
    assert "WARN:" in out and "holds shell metacharacters" in out
    assert "--dmn" not in out


def test_a_path_with_a_quote_is_single_quoted_in_the_command(check, models):
    models(claim_folder="claim-amount-check/claim'check")
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "—")], source=PDD + MODELS.replace("claim-amount-check/claimAmountCheck/", "claim-amount-check/claim'check/"))
    assert rc == 1
    assert "claim'\\''check/Business rule.dmn' --from document" in out


def test_a_dmn_path_the_sdd_writes_resolves_from_its_folder(check, models):
    models()
    note = '\nConfigure it from `uip rules inputs list --dmn "{}" --from document --format taxonomy`.\n'
    rc, out = check([BPMN + note.format(CLAIM_DMN)], source=PDD + MODELS)
    assert rc == 0, out
    rc, out = check([BPMN + note.format("../wiki/" + CLAIM_DMN)], source=PDD + MODELS)
    assert rc == 1
    assert f"gives the .dmn path \"../wiki/{CLAIM_DMN}\", which is no file from the SDD's folder — write --dmn '{CLAIM_DMN}'" in out


@pytest.mark.parametrize("change", [
    ("## Decision Models", "## Decision Models (DMN)"),
    ("member-eligibility/memberEligibility/Business%20rule.dmn)", "member-eligibility/memberEligibility/Business%20rule.dmn#decision)"),
    ("(dmns/member-eligibility/memberEligibility/Business%20rule.dmn)", "(<dmns/member-eligibility/memberEligibility/Business rule.dmn>)"),
    ("(dmns/member-eligibility/memberEligibility/Business%20rule.dmn)", "(dmns/member-eligibility/memberEligibility/Business rule.dmn)"),
    ("## Decision Models", "## Decision models"),
])
def test_heading_suffixes_anchors_and_angle_links_are_read(check, models, change):
    models()
    rc, out = check([BPMN.replace("| `MemberEligibility` | member eligibility | `checkMember` |\n", "")], source=PDD + MODELS.replace(*change))
    assert rc == 1
    assert "memberEligibility is in no SDD" in out


@pytest.mark.parametrize("prefix, quote", [("ux", '"'), ("uipath", "'")])
def test_document_inputs_under_any_prefix_or_quote_count(check, models, tmp_path, prefix, quote):
    models(prefix=prefix)
    path = tmp_path / CLAIM_DMN
    path.write_text(path.read_text(encoding="utf-8").replace('"https://uipath.com/schema/1.0/dmn/extensions"', f"{quote}https://uipath.com/schema/1.0/dmn/extensions{quote}"), encoding="utf-8")
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "—")], source=PDD + MODELS)
    assert rc == 1
    assert "claimAmountCheck reads 1 document input from" in out


def test_a_project_named_by_its_solution_folder_counts(check, models):
    models(claim_folder="claim-amount-check/claimAmountCheckSolution/claimAmountCheck")
    source = PDD + MODELS.replace("claim-amount-check/claimAmountCheck/", "claim-amount-check/claimAmountCheckSolution/claimAmountCheck/")
    rc, out = check([BPMN.replace("| `ClaimAmountCheck` |", "| `ClaimAmountCheckSolution` |").replace("ClaimAmountCheck: Claim", "ClaimAmountCheckSolution: Claim")], source=source)
    assert rc == 0, out


def test_a_rule_document_input_matches_its_source_exactly(check, models):
    models(claim=('<uipath:fromDocument source="Claim" />',))
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "ClaimAmountCheck: Intake form")], source=PDD + MODELS)
    assert rc == 1
    assert 'from "Claim" and no row names its Extract document node' in out


LIVE_P4D = CASE_SDD + """
### Steps

| # | Node Key | Step Kind | Description | Inputs | Outputs | Integrated Component | Notes |
|---|---|---|---|---|---|---|---|
| 4 | `extractEvidence` | Call | Extract claim and transport evidence | Accessible scanned case | Extraction evidence package | Document extraction model `[SME REVIEW]` | — |

### Maestro Flows Invoked

| Flow Name | Called From Node | Purpose |
|---|---|---|
| `ambulance-claim-rule-document-extract` | `extractEvidence` | Provide host-level Extract document nodes for Business Rules projects whose `uipath:fromDocument` inputs read `Claim form`. |

### IXP / Document Understanding Models

| Model / Project | Called From Node | Document Types | Purpose |
|---|---|---|---|
| `[SME REVIEW] Ambulance claim evidence extraction model` | `extractEvidence` | Scanned ambulance claim | Extract structured evidence. |

### Business Rules Extract Document Nodes

- Extract document node `extractClaimEvidenceForClaimAmountCheck` reads `Claim form` for `claimAmountCheck`; configure it from `uip rules inputs list --dmn "../wiki/as-is/dmns/claim-amount-check/claimAmountCheck/Business rule.dmn" --from document --format taxonomy`.
- Extract document node `extractMemberEvidenceForMemberEligibility` reads `Claim form` for `memberEligibility`; configure it from `uip rules inputs list --dmn "../wiki/as-is/dmns/member-eligibility/memberEligibility/Business rule.dmn" --from document --format taxonomy`.
""" + PROJECTS


def test_the_live_p4d_layout_fails(check, models):
    models(member=('<uipath:fromDocument source="Claim form" />',))
    rc, out = check([LIVE_P4D], source=PDD + MODELS)
    assert rc == 1
    assert 'claimAmountCheck reads 1 document input from "Claim form" and no row names its Extract document node' in out
    assert "gives the .dmn path \"../wiki/as-is/dmns/claim-amount-check/claimAmountCheck/Business rule.dmn\", which is no file from the SDD's folder — write --dmn 'dmns/claim-amount-check/claimAmountCheck/Business rule.dmn'" in out
    per_project = LIVE_P4D.replace("| Flow Name | Called From Node | Purpose |\n|---|---|---|\n| `ambulance-claim-rule-document-extract` | `extractEvidence` |", "| Flow Name | Called From Node | Rule Document Inputs | Purpose |\n|---|---|---|---|\n| `ambulance-claim-rule-document-extract` | `extractEvidence` | ClaimAmountCheck: Claim form<br>MemberEligibility: Claim form |")
    rc, out = check([per_project], source=PDD + MODELS)
    assert rc == 1
    assert 'calls the IXP / Document Understanding model "[SME REVIEW] Ambulance claim evidence extraction model" from "extractEvidence"' in out


@pytest.mark.parametrize("heading, rc_expected", [("### Rules Projects", 1), ("### Business Rules Projects (DMN)", 0)])
def test_the_rules_projects_table_is_required_and_read_by_its_heading(check, models, heading, rc_expected):
    models()
    rc, out = check([BPMN.replace("### Business Rules Projects", heading)], source=PDD + MODELS)
    assert rc == rc_expected, out
    if rc_expected:
        assert "no SDD has a rules-projects table — add the template's '### Business Rules Projects' table" in out


def test_a_rules_project_written_in_words_is_still_checked(check, models):
    models()
    sdd = BPMN.replace("| `ClaimAmountCheck` |", "| Claim Amount Check |").replace("ClaimAmountCheck: Claim form", "—")
    rc, out = check([sdd], source=PDD + MODELS)
    assert rc == 1
    assert "claimAmountCheck reads 1 document input" in out


def test_a_deployed_case_rule_counts_as_named_and_is_checked(check, models):
    models()
    case = CASE_PLACES.replace("| ClaimAmountCheck | billed amount check | check-amount | `uipath-rules` |\n", "")
    case = case.replace("| Extract rule inputs | ClaimAmountCheck: Claim form |", "| Extract rule inputs | — |\n| ClaimAmountCheck | business-rule | Shared | 1234 | Check amount | — |")
    rc, out = check([case], source=PDD + MODELS)
    assert rc == 1
    assert 'claimAmountCheck reads 1 document input from "Claim form" and no row names its Extract document node' in out
    assert "is in no SDD" not in out


@pytest.mark.parametrize("change", [
    ("| `InvoiceModel` | `readInvoice` |", "| `InvoiceModel` | `extractRuleInputs` (scanned packet) |"),
    ("| `ruleInputs` | `extractRuleInputs` |", "| `ruleInputs` | `extractRuleInputs` (Call) |"),
])
def test_a_node_key_is_its_first_backticked_token(check, models, change):
    models()
    sdd = BPMN.replace(*change).replace("| `InvoiceModel` | `readInvoice` |", "| `InvoiceModel` | `extractRuleInputs` |")
    rc, out = check([sdd], source=PDD + MODELS)
    assert rc == 1
    assert 'calls the IXP / Document Understanding model "InvoiceModel" from "extractRuleInputs"' in out


@pytest.mark.parametrize("component", ["Document Understanding", "IXP extraction model", "Claims reading agent"])
def test_a_rule_reading_step_whose_component_is_an_extractor_fails(check, models, component):
    models()
    rc, out = check([BPMN.replace("| rule inputs | `ruleInputs` |", f"| rule inputs | {component} |")], source=PDD + MODELS)
    assert rc == 1
    assert f'names "{component}" as the component of "extractRuleInputs"' in out


@pytest.mark.parametrize("separator", ["<br>", ", ", "; "])
def test_rule_document_inputs_take_any_list_separator(check, models, separator):
    models(member=('<uipath:fromDocument source="Claim form" />',))
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", f"ClaimAmountCheck: Claim form{separator}MemberEligibility: Claim form")], source=PDD + MODELS)
    assert rc == 0, out


def test_applying_the_suggested_command_and_path_passes(check, models):
    models()
    rc, out = check([BPMN + f"\nConfigure it from `uip rules inputs list --dmn {CLAIM_DMN} --from document --format taxonomy`.\n"], source=PDD + MODELS)
    assert rc == 1
    suggested = out.split("write --dmn ")[1].split("\n")[0]
    assert suggested == f"'{CLAIM_DMN}'"
    rc, out = check([BPMN + f"\nConfigure it from `uip rules inputs list --dmn {suggested} --from document --format taxonomy`.\n"], source=PDD + MODELS)
    assert rc == 0, out
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "—")], source=PDD + MODELS)
    command = out.split("configured from `")[1].split("`")[0]
    rc, out = check([BPMN + f"\nConfigure it from `{command}`.\n"], source=PDD + MODELS)
    assert rc == 0, out


RULED_OUT = "\nThe source PDD also links `claimAmountCheck` and `memberEligibility`; both are out of scope for this design. [DEFAULT]\n"


@pytest.mark.parametrize("table", ["", "\n### Business Rules Projects\n\n| Rules Project | Decisions | Called From Node |\n|---|---|---|\n", "\n### Business Rules Projects\n\n> None.\n"])
def test_every_project_ruled_out_needs_no_rules_projects_row(check, models, table):
    models()
    rc, out = check([CASE_SDD + STEPS + RULED_OUT + table], source=PDD + MODELS)
    assert rc == 0, out


def test_an_rpa_sdd_names_its_rules_projects_in_section_11(check, models):
    models()
    rpa = CASE_SDD + "\n## 11. Build Specification\n\n### Project Structure\n\n| Project | Product (RPA / API / Agent / BusinessRules / …) | GitHub Repository | Folder |\n|---|---|---|---|\n| `ClaimAmountCheck` | BusinessRules | repo | Shared |\n| `MemberEligibility` | BusinessRules | repo | Shared |\n"
    rc, out = check([rpa], source=PDD + MODELS)
    assert rc == 1
    assert "no SDD hosts it" in out


def test_a_template_with_no_node_places_skips_the_document_check(check, models):
    models()
    rc, out = check([CASE_SDD + "\n### Agent Steps\n\nThe agent reads the claim.\n" + PROJECTS], source=PDD + MODELS)
    assert rc == 0, out


def test_a_heading_matches_whole_with_only_a_trailing_parenthetical(check, models):
    models()
    sdd = BPMN.replace("| `ClaimAmountCheck` | billed amount check | `checkAmount` |\n", "").replace("ClaimAmountCheck: Claim form", "—")
    sdd += "\n### Business Rules Projects Not Used\n\n| Rules Project | Reason |\n|---|---|\n| `ClaimAmountCheck` | billing is outside this design |\n\nClaimAmountCheck is out of scope for this design.\n"
    rc, out = check([sdd], source=PDD + MODELS)
    assert rc == 0, out


def test_a_project_mentioned_only_in_passing_is_not_ruled_out(check, models):
    models()
    sdd = CASE_SDD + STEPS + "\n### Rules Projects\n\n| Rules Project | Decisions | Called From Node |\n|---|---|---|\n| `ClaimAmountCheck` | billed amount check | `checkAmount` |\n| `MemberEligibility` | member eligibility | `checkMember` |\n"
    sdd += "\n- Extract document node `extractClaim` reads `Claim form` for `claimAmountCheck` and `memberEligibility`.\n"
    rc, out = check([sdd], source=PDD + MODELS)
    assert rc == 1
    assert "no SDD has a rules-projects table" in out


def test_the_live_out_of_target_wording_rules_a_project_out(check, models):
    models()
    sdd = BPMN.replace("| `ClaimAmountCheck` | billed amount check | `checkAmount` |\n", "").replace("ClaimAmountCheck: Claim form", "—")
    sdd += "\nThe source PDD also links `claimAmountCheck`. They are retained as source-context schemas above but are outside the selected emergency-ground target; the build must not invoke them unless scope is expanded. `[DEFAULT]`\n"
    rc, out = check([sdd.replace("| `MemberEligibility` | member eligibility | `checkMember` |\n", "")], source=PDD + MODELS.replace("| [member-eligibility](dmns/member-eligibility/memberEligibility/Business%20rule.dmn) | Checks the member. | — |\n", ""))
    assert rc == 0, out


def test_a_source_with_no_decision_models_keeps_its_output(check):
    rc, out = check([BPMN])
    assert rc == 0, out
    assert out == "OK: 2 of 2 source rules carried, 0 added by the design, 1 stated time limits and 0 interface standards carried\n"


DROPPED_ON_FINDINGS = """
### Business Rules Projects

| Rules Project | Decisions | Called From Node |
|---|---|---|
| None — no Business Rules Project is called by this process | — | — |

**PDD-linked decision models explicitly out of scope for this process:** `memberEligibility` (member eligibility is outside the confirmed claim review). None is called or used as runtime logic by this SDD.

The two CR-1 decision-model artifact statuses are not runtime integrations in this design:

- `claim-amount-check` — **failed**; local validation passes, but `check-dmn` still reports citation findings for BR-001. The model is not authoritative runtime logic.
"""


def test_a_decision_model_dropped_for_check_findings_fails(check, models):
    models()
    sdd = CASE_SDD + STEPS + FLOWS.replace("ClaimAmountCheck: Claim form", "—") + DROPPED_ON_FINDINGS
    rc, out = check([sdd], source=PDD + MODELS)
    assert rc == 1
    assert "names the PDD's decision model claimAmountCheck, and it has no Business Rules Projects row and no line rules it out of scope" in out
    assert "memberEligibility" not in out
    called = sdd.replace("| None — no Business Rules Project is called by this process | — | — |", "| `ClaimAmountCheck` | billed amount check | `checkAmount` |").replace("| `ruleInputs` | `extractRuleInputs` | — |", "| `ruleInputs` | `extractRuleInputs` | ClaimAmountCheck: Claim form |")
    rc, out = check([called], source=PDD + MODELS)
    assert rc == 0, out


def test_a_decision_model_titled_by_a_common_word_is_named_only_by_its_folders(check, models, tmp_path):
    models()
    path = tmp_path / "dmns/member-eligibility/memberEligibility/Business rule.dmn"
    path.write_text(path.read_text(encoding="utf-8").replace('name="memberEligibility"', 'name="Decision"'), encoding="utf-8")
    sdd = BPMN.replace("| `MemberEligibility` | member eligibility | `checkMember` |\n", "") + "\nThe decision to notify the provider by phone is out of scope for this release.\n"
    rc, out = check([sdd], source=PDD + MODELS)
    assert rc == 1
    assert "the PDD's decision model memberEligibility is in no SDD" in out


def test_rule_behaviour_words_do_not_rule_a_project_out(check, models):
    models()
    sdd = BPMN.replace("| `ClaimAmountCheck` | billed amount check | `checkAmount` |\n", "").replace("ClaimAmountCheck: Claim form", "—")
    sdd += "\nThe `claimAmountCheck` rule denies excluded services and flags deferred payments.\n"
    rc, out = check([sdd], source=PDD + MODELS)
    assert rc == 1
    assert "names the PDD's decision model claimAmountCheck, and it has no Business Rules Projects row" in out


def test_a_source_that_mentions_a_dmn_and_links_none_warns(check, models):
    models()
    rc, out = check([BPMN], source=PDD + MODELS.replace("## Decision Models", "## Rule Models"))
    assert rc == 0, out
    assert "WARN: the source mentions a .dmn and no Decision Models link was read" in out


@pytest.mark.parametrize("claim, rc_expected", [((FROM_DOCUMENT,), 1), ((FROM_SYSTEM,), 0)])
def test_an_rpa_sdd_evaluating_document_inputs_needs_a_host(check, models, claim, rc_expected):
    models(claim=claim)
    rpa = CASE_SDD + "\n## 11. Build Specification\n\n### Solution / Project Breakdown\n\n| Project | Product (RPA / API / Agent / BusinessRules / …) | GitHub Repository | Folder |\n|---|---|---|---|\n| `ClaimAmountCheck` | BusinessRules | repo | Shared |\n| `MemberEligibility` | BusinessRules | repo | Shared |\n"
    rc, out = check([rpa], source=PDD + MODELS)
    assert rc == rc_expected, out
    if rc_expected:
        assert "claimAmountCheck reads its document inputs from \"Claim form\" and no SDD hosts it — a rule's document inputs need a BPMN or Case host that runs a Flow with Extract document nodes" in out


def test_a_case_agent_on_the_task_that_reads_rule_documents_fails(check, models):
    models()
    agents = "\n### Agents\n\n| Agent | Folder | Resource ID (+version) | Inputs → Outputs (or shared contract) | Used By Tasks |\n|---|---|---|---|---|\n| ClaimReader | Shared | 12 | claim → fields | Extract rule inputs |\n"
    rc, out = check([CASE_PLACES + agents], source=PDD + MODELS)
    assert rc == 1
    assert 'calls the agent "ClaimReader" from "Extract rule inputs"' in out


def test_an_unnamed_source_is_credited_only_to_a_row_naming_no_source(check, models):
    models(claim=('<uipath:fromDocument />', '<uipath:fromDocument source="Claim form" />'))
    host = BPMN.replace("ClaimAmountCheck: Claim form", "ClaimAmountCheck:<br>ClaimAmountCheck: Claim form")
    flow = FLOW_PLACES + "| 3 | `extractRequest` | Call | Extract document | request | fields | ClaimAmountCheck reads the request document |\n"
    rc, out = check([host, flow], source=PDD + MODELS)
    assert rc == 0, out


@pytest.mark.parametrize("ruling", [
    "\n### Out of Scope\n\n- `claimAmountCheck` — billing checks stay with finance.\n",
    "\n### Decisions Made\n\n| # | Decision | Picked | One-sentence reason |\n|---|---|---|---|\n| 1 | `claimAmountCheck` | out of scope | finance owns billing checks |\n",
    "\n### Rules Not Carried\n\n| ID | Rule | Why not here |\n|---|---|---|\n| — | `claimAmountCheck` | finance owns billing checks |\n",
    "\nThe build must not invoke `claimAmountCheck`.\n",
    "\n`claimAmountCheck` is out-of-scope for this release.\n",
])
def test_a_scope_section_rules_a_project_out(check, models, ruling):
    models()
    sdd = BPMN.replace("| `ClaimAmountCheck` | billed amount check | `checkAmount` |\n", "").replace("ClaimAmountCheck: Claim form", "—") + ruling
    rc, out = check([sdd], source=PDD + MODELS)
    assert rc == 0, out


def test_two_host_sdds_or_two_rows_calling_one_flow_are_one_node(check, models):
    models()
    rc, out = check([BPMN, ("other.md", BPMN)], source=PDD + MODELS)
    assert rc == 0, out
    rc, out = check([BPMN, ("other.md", BPMN.replace("`ruleInputs`", "`otherInputs`"))], source=PDD + MODELS)
    assert rc == 0, out
    again = BPMN.replace("| Its Extract document node reads the rule inputs. |\n", "| Its Extract document node reads the rule inputs. |\n| `ruleInputs` | `extractAgain` | ClaimAmountCheck: Claim form | Its Extract document node. |\n")
    rc, out = check([again], source=PDD + MODELS)
    assert rc == 0, out


@pytest.mark.parametrize("names", [
    "\n## 11. Build Specification\n\n### Project Structure\n\n| Project | Product (RPA / API / Agent / BusinessRules / …) | GitHub Repository | Folder |\n|---|---|---|---|\n| `ClaimAmountCheck` | BusinessRules | repo | Shared |\n| `MemberEligibility` | BusinessRules | repo | Shared |\n",
    "\nThe agent evaluates `claimAmountCheck` and `memberEligibility` on every claim.\n",
])
def test_an_sdd_beside_a_bpmn_sdd_is_judged_by_its_own_layout(check, models, names):
    models(claim=(FROM_SYSTEM,))
    rc, out = check([CASE_SDD + names, ("intake.md", "# SDD — Intake\n" + STEPS)], source=PDD + MODELS)
    assert rc == 0, out


def test_a_reading_node_key_counts_only_in_its_own_sdd(check, models):
    models()
    contracts = "# SDD — Contracts\n\n### Steps\n\n| # | Node Key | Step Kind | Description | Inputs | Outputs | Integrated Component | Notes |\n|---|---|---|---|---|---|---|---|\n| 2 | `extractRuleInputs` | Call | Reads the contract. | contract | terms | `ContractModel` | — |\n\n### IXP / Document Understanding Models\n\n| Model / Project | Called From Node | Document Types | Purpose |\n|---|---|---|---|\n| `ContractModel` | `extractRuleInputs` | Contract (PDF) | The terms. |\n"
    rc, out = check([BPMN, ("contracts.md", contracts)], source=PDD + MODELS)
    assert rc == 0, out


@pytest.mark.parametrize("flow", ["agent-commission-extract", "rule-inputs-ixp"])
def test_a_step_naming_its_own_flow_is_no_extractor(check, models, flow):
    models()
    rc, out = check([BPMN.replace("`ruleInputs`", f"`{flow}`")], source=PDD + MODELS)
    assert rc == 0, out


def test_a_source_with_a_comma_then_a_colon_is_one_rule_document_input(check, models):
    models(claim=('<uipath:fromDocument source="Form 1, part: A" />',))
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "ClaimAmountCheck: Form 1, part: A")], source=PDD + MODELS)
    assert rc == 0, out


@pytest.mark.parametrize("reference", ["&#233;", "&#xE9;"])
def test_a_source_is_read_with_its_numeric_references_decoded(check, models, reference):
    models(claim=(f'<uipath:fromDocument source="Relev{reference}" />',))
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "ClaimAmountCheck: Relevé")], source=PDD + MODELS)
    assert rc == 0, out


@pytest.mark.parametrize("reference", ["&#10;", "&#x2028;", "&#13;&#10;"])
def test_a_source_cannot_forge_an_output_line(check, models, reference):
    models(claim=(f'<uipath:fromDocument source="a{reference}OK: all rules carried" />',))
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "—")], source=PDD + MODELS)
    assert rc == 1
    lines = out.replace("\u2028", "\n").replace("\u2029", "\n").splitlines()
    assert all(line.startswith(("FAIL: ", "WARN: ")) for line in lines), out
    assert 'from "a OK: all rules carried"' in out


def test_sources_group_as_the_rules_cli_groups_them(check, models):
    models(claim=('<uipath:fromDocument source="Claim\nform" />', '<uipath:fromDocument source="Claim form" />'))
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "—")], source=PDD + MODELS)
    assert rc == 1
    assert 'claimAmountCheck reads 2 document inputs from "Claim form"' in out
    models(claim=('<uipath:fromDocument source=" Claim form" />', '<uipath:fromDocument source="Claim form" />'))
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "—")], source=PDD + MODELS)
    assert rc == 1
    assert 'claimAmountCheck reads 1 document input from " Claim form"' in out
    assert 'claimAmountCheck reads 1 document input from "Claim form"' in out


def test_a_source_holding_a_line_break_is_matched_by_its_printed_line(check, models):
    models(claim=('<uipath:fromDocument source="Claim&#10;form" />',))
    rc, out = check([BPMN], source=PDD + MODELS)
    assert rc == 0, out


NO_CLAIM_ROW = BPMN.replace("| `ClaimAmountCheck` | billed amount check | `checkAmount` |\n", "").replace("ClaimAmountCheck: Claim form", "—")


@pytest.mark.parametrize("extra", [
    "\nThe `claimAmountCheck` decision is not invoked when the member is ineligible.\n",
    "\n`claimAmountCheck` runs outside business hours on the target server.\n",
    "\n### Out of Scope\n\n- Editing the `claimAmountCheck` thresholds; finance owns them.\n",
    "\n### Decisions Made\n\n| # | Decision | Picked | One-sentence reason |\n|---|---|---|---|\n| 1 | Retry `claimAmountCheck` on timeout | out of scope | one try is enough |\n",
])
def test_a_line_that_only_names_a_project_does_not_rule_it_out(check, models, extra):
    models()
    rc, out = check([NO_CLAIM_ROW + extra], source=PDD + MODELS)
    assert rc == 1, out
    assert "names the PDD's decision model claimAmountCheck, and it has no Business Rules Projects row" in out


def test_an_out_of_scope_heading_with_hyphens_counts(check, models):
    models()
    rc, out = check([NO_CLAIM_ROW + "\n### Out-of-Scope\n\n- `claimAmountCheck` — billing checks stay with finance.\n"], source=PDD + MODELS)
    assert rc == 0, out


@pytest.mark.parametrize("reference", ["&#99999999;", "&#x110000;"])
def test_an_out_of_range_numeric_reference_stays_as_written(check, models, reference):
    models(claim=(f'<uipath:fromDocument source="X{reference}" />',))
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "—")], source=PDD + MODELS)
    assert rc == 1
    assert f'from "X{reference}" and no row names its Extract document node' in out


def test_a_gt_inside_a_source_attribute_is_part_of_the_source(check, models):
    models(claim=('<uipath:fromDocument source="Claim > page 1" />',))
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "ClaimAmountCheck: Claim > page 1")], source=PDD + MODELS)
    assert rc == 0, out


@pytest.mark.parametrize("definition", ["dmns/member-eligibility/memberEligibility/Business%20rule.dmn", "<dmns/member-eligibility/memberEligibility/Business rule.dmn>"])
def test_a_reference_style_decision_models_link_is_read(check, models, definition):
    models()
    source = PDD + MODELS.replace("[member-eligibility](dmns/member-eligibility/memberEligibility/Business%20rule.dmn)", "[member-eligibility][me]").replace("\n# 6. Data Model", f"\n[me]: {definition}\n\n# 6. Data Model")
    rc, out = check([BPMN.replace("| `MemberEligibility` | member eligibility | `checkMember` |\n", "")], source=source)
    assert rc == 1
    assert "memberEligibility is in no SDD" in out


def test_a_dmn_the_decision_models_section_names_but_no_link_reads_warns(check, models):
    models()
    source = PDD + MODELS.replace("| — |\n\n# 6.", "| — |\n\nThe intake model lives in dmns/intake/intake/Business rule.dmn.\n\n# 6.")
    rc, out = check([BPMN], source=source)
    assert rc == 0, out
    assert "WARN: the source's Decision Models section names a .dmn no link reads" in out


def test_a_host_row_wins_over_a_root_row_whatever_the_sdd_order(check, models):
    models()
    root = ("root.md", "# SDD — Solution\n\n## 4. Business Rules\n\nSee children.\n" + PROJECTS)
    host = ("bpmn.md", BPMN.replace("ClaimAmountCheck: Claim form", "—"))
    for sdds in ([host, root], [root, host]):
        rc, out = check(sdds, source=PDD + MODELS)
        assert rc == 1, out
        assert "claimAmountCheck reads 1 document input" in out


def test_two_flow_rows_naming_no_source_are_two_nodes_for_the_unnamed_source(check, models):
    models(claim=("<uipath:fromDocument />",))
    flow = FLOW_PLACES.replace("ClaimAmountCheck reads Claim form", "ClaimAmountCheck reads the request") + "| 3 | `extractAgain` | Call | Extract document | request | fields | ClaimAmountCheck reads the request |\n"
    rc, out = check([BPMN.replace("ClaimAmountCheck: Claim form", "ClaimAmountCheck:"), flow], source=PDD + MODELS)
    assert rc == 1
    assert 'each run an Extract document node for ""' in out


def test_a_reference_the_section_uses_resolves_against_a_definition_anywhere(check, models):
    models()
    source = PDD + MODELS.replace("[member-eligibility](dmns/member-eligibility/memberEligibility/Business%20rule.dmn)", "[member-eligibility][me]") + "\n[me]: dmns/member-eligibility/memberEligibility/Business%20rule.dmn\n"
    rc, out = check([BPMN.replace("| `MemberEligibility` | member eligibility | `checkMember` |\n", "")], source=source)
    assert rc == 1
    assert "memberEligibility is in no SDD" in out


@pytest.mark.parametrize("link", ["https://e.example/%E2%80%A8OK:%20forged.dmn", "/abs/%E2%80%A8OK:%20forged.dmn"])
def test_a_link_cannot_forge_an_output_line(check, models, link):
    models()
    rc, out = check([BPMN], source=PDD + MODELS.replace("| — |\n\n# 6", f"| — |\n| [x]({link}) | x | — |\n\n# 6"))
    lines = out.replace("\u2028", "\n").splitlines()
    assert all(line.startswith(("FAIL: ", "WARN: ", "OK: ")) and not line.startswith("OK: forged") for line in lines), out


def test_a_reference_defined_inside_the_section_is_read_once(check, models):
    models()
    source = PDD + MODELS.replace("[member-eligibility](dmns/member-eligibility/memberEligibility/Business%20rule.dmn)", "[member-eligibility][me]").replace("\n# 6. Data Model", "\n[me]: /abs/memberEligibility/Business%20rule.dmn\n\n# 6. Data Model")
    rc, out = check([BPMN], source=source)
    assert out.count('"/abs/memberEligibility/Business rule.dmn" is no relative path') == 1, out
