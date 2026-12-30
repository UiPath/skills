"""One test per finding check-genome.mjs reports: each breaks the worked example in one place and asserts the
message the author sees and the exit code the grader gets. The checker is Node; these tests drive it through
`node`, so the CI job needs Node >= 20 on the runner.

Run: pytest tests/tasks/uipath-planner/_shared/test_genome_check_findings.py -v
"""

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
SCRIPT = REPO / "skills" / "uipath-planner" / "scripts" / "check-genome.mjs"
FINGERPRINT = REPO / "skills" / "uipath-planner" / "scripts" / "sdd-fingerprint.mjs"


def node(*args):
    """Runs the checker; returns (exit code, stdout, stderr)."""
    done = subprocess.run(["node", str(SCRIPT), *map(str, args)], capture_output=True, text=True, encoding="utf-8", check=False)
    return done.returncode, done.stdout, done.stderr


def cli(*args):
    """Runs the checker; returns (exit code, stdout)."""
    return node(*args)[:2]


def node_call(function, *args):
    """Calls one of the checker's exported functions with JSON arguments; returns its JSON result."""
    script = (f"import * as c from {json.dumps(SCRIPT.as_uri())};"
              f"process.stdout.write(JSON.stringify(c.{function}(...{json.dumps(list(args))})));")
    done = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(done.stdout)


EXAMPLES = REPO / "tests" / "tasks" / "uipath-planner" / "_shared" / "genome-examples"  # known-good genomes, kept with the planner tests
COMPONENT = (EXAMPLES / "purchase-requisition-entry-genome.md").read_text(encoding="utf-8")
PROCESS = EXAMPLES / "invoice-processing-genome.md"
PROCESS_DIR = EXAMPLES / "invoice-processing-genome"


@pytest.fixture
def check(tmp_path):
    """check(text, ...) writes text as a genome, runs the checker, returns (exit code, stdout)."""

    def run(text, level="component", profile="core", extra=()):
        target = tmp_path / "sample-genome.md"
        target.write_text(text, encoding="utf-8")
        return cli(level, target, "--profile", profile, *extra)

    return run


@pytest.fixture
def process_tree(tmp_path):
    """A writable copy of the process example and its component genomes."""
    root = tmp_path / "tree"
    root.mkdir()
    shutil.copy(PROCESS, root / PROCESS.name)
    shutil.copytree(PROCESS_DIR, root / PROCESS_DIR.name)
    return root / PROCESS.name


@pytest.fixture
def check_process(process_tree):
    def run(extra=(), profile="core", transform=None):
        if transform:
            process_tree.write_text(transform(process_tree.read_text(encoding="utf-8")), encoding="utf-8")
        return cli("process", process_tree, "--profile", profile, *extra)

    return run


def section(text, heading, until):
    return text[text.index(heading):text.index(until)]


def split_row(text, prefix):
    return next(l for l in text.splitlines() if l.startswith(prefix))


def replace_row(text, prefix, new):
    return text.replace(split_row(text, prefix), new, 1)


# --- shared checks -------------------------------------------------------------------------------

def test_missing_preamble_comment_fails_core(check):
    text = re.sub(r"<!--.*?-->", "", COMPONENT, count=1, flags=re.S)
    rc, out = check(text)
    assert rc == 1
    assert "missing preamble comment 'UIPATH-AUTOMATION-GENOME: component'" in out


def test_preamble_not_written_exactly_fails_strict_only(check):
    text = COMPONENT.replace("UIPATH-AUTOMATION-GENOME: component", "uipath-automation-genome: component", 1)
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "preamble comment not written exactly" in out


def test_missing_blueprint_blockquote_fails_core(check):
    rc, out = check(COMPONENT.replace("automation blueprint", "automation spec"))
    assert rc == 1
    assert "missing blueprint blockquote" in out


def test_blueprint_blockquote_not_worded_as_the_template_fails_strict_only(check):
    text = COMPONENT.replace("This is a UiPath automation blueprint", "Here is a UiPath automation blueprint", 1)
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "blueprint blockquote not written as the template words it" in out


BUILDER = "uipath-genome"


def test_blockquote_must_name_the_builder(check):
    text = COMPONENT.replace(f"Build it with the **{BUILDER}** skill", "Build it with the build skill", 1)
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert f"blueprint blockquote does not name {BUILDER}" in out


def test_blockquote_naming_an_unshipped_builder_name_fails_strict(check):
    text = COMPONENT.replace(f"Build it with the **{BUILDER}** skill", "Build it with the **uipath-genome-builder** skill", 1)
    assert text != COMPONENT
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert f"blueprint blockquote does not name {BUILDER}" in out


def sdd_fingerprint(sdd):
    return subprocess.run(["node", str(FINGERPRINT), str(sdd)], capture_output=True, text=True, check=True).stdout.strip()


def designed_in(text, line):
    return re.sub(r"^(> \*\*This is a UiPath automation blueprint\.\*\*.*)$", lambda m: f"{m[1]}\n\n{line}", text, count=1, flags=re.M)


def pinned(tmp_path, fingerprint=None):
    """A genome text whose Designed in: line links x-sdd.md in tmp_path, pinned to fingerprint or the SDD's own."""
    sdd = tmp_path / "x-sdd.md"
    sdd.write_text("# SDD\n\n| **Status** | agreed |\n| **Genome** | sample-genome.md |\n", encoding="utf-8")
    recorded = fingerprint or sdd_fingerprint(sdd)
    return designed_in(COMPONENT, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {recorded}")


ASKED_SDD = "# SDD\n\n## Action Required — SME Review Items\n\n**D1. Which CRM address?**\n- **Default:** the sandbox. [SME REVIEW] D1: production URL\n\n## 1. Overview\n"
NOT_CARRIED = "has Action Required items and the genome carries none"
DECISIONS = re.compile(r"(## Open Decisions\n\n)(?:\d+\. .*\n)+")
D_MARK = re.compile(r" ?\*\[Inferred: D\d+\]\*")


def asked(tmp_path, text):
    """text with a Designed in: line linking an SDD whose Action Required holds one item."""
    sdd = tmp_path / "x-sdd.md"
    sdd.write_text(ASKED_SDD, encoding="utf-8")
    return designed_in(text, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {sdd_fingerprint(sdd)}")


def with_decisions(text, entries):
    """text with its Open Decisions entries replaced by entries and their D marks removed."""
    return D_MARK.sub("", DECISIONS.sub(lambda m: m[1] + entries, text))


def test_sdd_items_the_component_genome_drops_fail_strict_only(check, tmp_path):
    text = asked(tmp_path, with_decisions(COMPONENT, "No open decisions.\n"))
    assert NOT_CARRIED not in check(text)[1]
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert f"x-sdd.md {NOT_CARRIED}" in out


def test_sdd_items_carried_as_entries_have_no_carry_finding(check, tmp_path):
    assert NOT_CARRIED not in check(asked(tmp_path, COMPONENT), profile="strict")[1]


MISPLACED = "Action Required asks"
ENTRY_QUESTION = re.compile(r"(?m)^(\d+)\. (.*?) \((business outcome|run behaviour|reading|material); answered by: ")
CQ_QUESTION = re.compile(r"(?m)^(\d+)\. (.*?) \((setting|constant); default: (.*)$")
BUSINESS_ENTRY = "1. Is a requisition over its budget sent for approval? (business outcome; answered by: the process owner; builds now: no)\n"


def genome_items(text):
    """The (id, heading) pairs of an Action Required written from the genome: its open entries but readings, then
    its Configuration Questions whole."""
    entries = [(f"D{n}", q) for n, q, tier in ENTRY_QUESTION.findall(text) if tier != "reading"]
    return entries + [(f"CQ{n}", f"{q} ({kind}; default: {default}") for n, q, kind, default in CQ_QUESTION.findall(text)]


def action_required(items):
    return ("# SDD\n\n## Action Required — SME Review Items\n\n"
            + "".join(f"**{i}. {h}**\n- **Answer (by the process owner):**\n\n" for i, h in items) + "## 1. Overview\n")


def designed_with(tmp_path, text, items):
    """text with a Designed in: line linking an SDD whose Action Required holds items."""
    sdd = tmp_path / "x-sdd.md"
    sdd.write_text(action_required(items), encoding="utf-8")
    return designed_in(text, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {sdd_fingerprint(sdd)}")


def test_action_required_under_the_genomes_ids_has_no_misplaced_finding(check, tmp_path):
    text = with_decisions(COMPONENT, BUSINESS_ENTRY)
    items = genome_items(text)
    assert [i for i, _ in items] == ["D1"] + [f"CQ{n}" for n in range(1, 12)]
    items[0] = ("D1", "Is an over-budget requisition sent for approval?")
    items.append(("D1", "What is today's handling time per requisition?"))
    assert MISPLACED not in check(designed_with(tmp_path, text, items), profile="strict")[1]


def test_action_required_under_other_ids_fails_strict_only(check, tmp_path):
    text = with_decisions(COMPONENT, BUSINESS_ENTRY)
    items = genome_items(text)
    shifted = [("D1", "What is today's handling time per requisition?")] + [
        (f"CQ{n}", h) for n, (_, h) in enumerate(items[2:], start=1)]
    designed = designed_with(tmp_path, text, shifted)
    assert MISPLACED not in check(designed)[1]
    rc, out = check(designed, profile="strict")
    assert rc == 1
    assert ('x-sdd.md: Action Required asks 12 of the genome\'s open entries and Configuration Questions under another id '
            'or not at all; write it again from the genome, each under the genome\'s id: D1 "Is a requisition over its '
            'budget sent for approval?" is asked as "What is today\'s handling time per requisition?"') in out
    assert 'CQ11 "Is a delivery date equal to the run date accepted?" has no item' in out


def test_action_required_of_an_sdd_written_from_the_genome_is_checked_too(check, tmp_path):
    (tmp_path / "sample-sdd.md").write_text(action_required(genome_items(COMPONENT)[1:]), encoding="utf-8")
    rc, out = check(COMPONENT, profile="strict")
    assert rc == 1
    assert 'sample-sdd.md: Action Required asks 1 of' in out and 'CQ1 "Which workbook holds the requisitions' in out


def test_action_required_with_no_item_ids_is_not_checked(check, tmp_path):
    sdd = tmp_path / "x-sdd.md"
    sdd.write_text("# SDD\n\n## Action Required\n\n| # | Item | Answer |\n|---|---|---|\n| 1 | Which CRM address? | |\n\n## 1. Overview\n",
                   encoding="utf-8")
    text = designed_in(COMPONENT, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {sdd_fingerprint(sdd)}")
    assert MISPLACED not in check(text, profile="strict")[1]


NO_QUESTION = "has no question before its parenthesis"


def test_decided_entry_without_its_question_fails_strict_only(check):
    text = with_decisions(COMPONENT, "1. (decided 2026-01-02: dates are checked; totals are checked)\n")
    assert NO_QUESTION not in check(text)[1]
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert f"Open Decisions entry 1 {NO_QUESTION}: an entry keeps its own question and number when decided or withdrawn" in out


def test_entries_leading_with_their_question_have_no_question_finding(check):
    text = with_decisions(COMPONENT, "1. Must the total be above zero? (decided 2026-01-02: yes)\n"
                                     "2. Are credit notes entered? (withdrawn: none arrive)\n")
    assert NO_QUESTION not in check(text, profile="strict")[1]
    assert NO_QUESTION not in check(COMPONENT, profile="strict")[1]


def test_entry_withdrawn_as_a_question_without_its_cq_mark_fails_strict(check):
    text = with_decisions(COMPONENT, "1. Which portal address? (withdrawn: asked as Configuration Question 4) — SDD item 1\n")
    finding = "Open Decisions entry 1 is withdrawn as Configuration Question 4, and no line carries *[Inferred: CQ4]*"
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert finding in out
    marked = text.replace("held as a Text asset)", "held as a Text asset) *[Inferred: CQ4]* (SDD [SME REVIEW]: portal)", 1)
    assert marked != text
    assert finding not in check(marked, profile="strict")[1]


def test_entry_withdrawn_as_a_cq_numbered_question_is_checked_too(check):
    text = with_decisions(COMPONENT, "1. (withdrawn: asked as Configuration Question CQ4) — portal address\n")
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "Open Decisions entry 1 is withdrawn as Configuration Question 4, and no line carries *[Inferred: CQ4]*" in out


CASE_SDD ="# SDD — Sample\n\n## Section 1: Case Definition\n\n### Case Metadata\n"
NO_CASE_INPUT = "case component: Interface names no case SDD as its build input; name sample-case-sdd.md"


def case_component(text):
    """text built with uipath-maestro-case instead of uipath-rpa."""
    return text.replace("| `uipath-rpa` |", "| `uipath-maestro-case` |")


def test_case_component_beside_a_case_sdd_must_name_it_strict_only(check, tmp_path):
    (tmp_path / "sample-case-sdd.md").write_text(CASE_SDD, encoding="utf-8")
    text = case_component(COMPONENT)
    assert text != COMPONENT
    assert NO_CASE_INPUT not in check(text)[1]
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert NO_CASE_INPUT in out
    named = re.sub(r"(## Interface\n)", r"\1\nBuild input: [the case SDD](sample-case-sdd.md).\n", text, count=1)
    assert NO_CASE_INPUT not in check(named, profile="strict")[1]


def test_case_component_with_no_case_sdd_beside_it_has_no_build_input_finding(check):
    assert "case component:" not in check(case_component(COMPONENT), profile="strict")[1]


def test_designed_in_line_without_fingerprint_fails_strict_only(check, tmp_path):
    text = designed_in(COMPONENT, "> Designed in: [Design](x-sdd.md)")
    assert text != COMPONENT
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "Designed in: line has no sdd-sha256 fingerprint" in out
    assert check(pinned(tmp_path), profile="strict")[0] == 0


def test_designed_in_sdd_without_its_genome_row_fails_strict_only(check, tmp_path):
    text = pinned(tmp_path)
    sdd = tmp_path / "x-sdd.md"
    sdd.write_text(sdd.read_text(encoding="utf-8").replace("| **Genome** | sample-genome.md |\n", ""), encoding="utf-8")
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "x-sdd.md has no '| **Genome** | sample-genome.md |' row" in out


def test_designed_in_sdd_whose_genome_row_names_another_genome_fails_strict(check, tmp_path):
    text = pinned(tmp_path)
    sdd = tmp_path / "x-sdd.md"
    sdd.write_text(sdd.read_text(encoding="utf-8").replace("sample-genome.md", "other-genome.md"), encoding="utf-8")
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "x-sdd.md: its 'Genome' handoff row does not name sample-genome.md" in out


def test_designed_in_sdd_with_no_handoff_table_needs_no_genome_row(check, tmp_path):
    # a host's published copy of the SDD drops the Planner Handoff, so it has no table to hold the row
    sdd = tmp_path / "x-sdd.md"
    sdd.write_text("# SDD\n\n## Design\n\nRead the form and save it.\n", encoding="utf-8")
    text = designed_in(COMPONENT, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {sdd_fingerprint(sdd)}")
    rc, out = check(text, profile="strict")
    assert rc == 0, out
    assert "Genome' handoff row" not in out
    assert "has no '| **Genome** |" not in out


def test_designed_in_fingerprint_that_no_longer_matches_fails_strict_only(check, tmp_path):
    text = pinned(tmp_path, "a" * 64)
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "Designed in: sdd-sha256 does not match x-sdd.md; the SDD changed since the genome was written" in out


LISTED_SDD = ("# SDD\n\n| **Status** | agreed |\n| **Project SDD role** | root |\n| **Genome** | sample-genome.md |\n\n### Data model\n\nOntology: schema.ofn\n\n"
              "| Object | Source of record | Written by | Read by | Existing |\n|---|---|---|---|---|\n| Order | UiPath | step 3 | step 5 | — |\n\n"
              "Fields and links, copied from the model; the build reads the model:\n\n| Object | Fields | Links |\n|---|---|---|\n| Order | number | — |\n")
LISTED_SCHEMA = "Ontology(<https://acme.example/ontology/p>\n  Declaration(Class(:Order))\n  Declaration(DataProperty(:Order.number))\n{more})\n"


def test_designed_in_sdd_whose_fields_and_links_listing_left_the_model_fails_strict_only(check, tmp_path):
    sdd = tmp_path / "x-sdd.md"
    sdd.write_text(LISTED_SDD, encoding="utf-8")
    (tmp_path / "schema.ofn").write_text(LISTED_SCHEMA.format(more=""), encoding="utf-8")
    text = designed_in(COMPONENT, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {sdd_fingerprint(sdd)}")
    assert ", Data model:" not in check(text, profile="strict")[1]
    # the model gains a field after the SDD was agreed: the SDD's copy is now behind it
    (tmp_path / "schema.ofn").write_text(LISTED_SCHEMA.format(more="  Declaration(DataProperty(:Order.total))\n"), encoding="utf-8")
    assert ", Data model:" not in check(text)[1]
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "Designed in: x-sdd.md, Data model: Order, Fields: 'total' is missing" in out
    # repairing the listing keeps the fingerprint the genome recorded
    sdd.write_text(LISTED_SDD.replace("| Order | number | — |", "| Order | number, total | — |"), encoding="utf-8")
    out = check(text, profile="strict")[1]
    assert ", Data model:" not in out and "sdd-sha256 does not match" not in out


def test_designed_in_single_project_sdd_holds_the_listing_and_one_that_left_the_model_fails_strict(check, tmp_path):
    # a single project's SDD is the only one its readers sign off: it holds the listing a solution's overview holds
    sdd = tmp_path / "x-sdd.md"
    single = LISTED_SDD.replace("| **Project SDD role** | root |\n", "")
    sdd.write_text(single, encoding="utf-8")
    (tmp_path / "schema.ofn").write_text(LISTED_SCHEMA.format(more=""), encoding="utf-8")
    text = designed_in(COMPONENT, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {sdd_fingerprint(sdd)}")
    assert ", Data model:" not in check(text, profile="strict")[1]
    sdd.write_text(single.replace("| Order | number | — |", "| Order | number, total | — |"), encoding="utf-8")
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "Designed in: x-sdd.md, Data model: Order, Fields: 'total' is not in the model: remove it" in out


def test_designed_in_sdd_with_no_listing_and_no_entities_section_passes_strict(check, tmp_path):
    # an SDD written before the listing and the section existed: strict asks for neither
    sdd = tmp_path / "x-sdd.md"
    sdd.write_text(ENTITY_SDD.format(handoff="", section=""), encoding="utf-8")
    (tmp_path / "schema.ofn").write_text(LISTED_SCHEMA.format(more=""), encoding="utf-8")
    text = designed_in(COMPONENT, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {sdd_fingerprint(sdd)}")
    rc, out = check(text, profile="strict")
    assert rc == 0, out
    assert ", Data model:" not in out and "Data Fabric entities" not in out


def test_designed_in_sdd_whose_existing_cell_names_no_entity_fails_strict(check, tmp_path):
    sdd = tmp_path / "x-sdd.md"
    sdd.write_text(ENTITY_SDD.format(handoff="", section="").replace("| step 5 | — |", "| step 5 | ontology object model |"), encoding="utf-8")
    (tmp_path / "schema.ofn").write_text(LISTED_SCHEMA.format(more=""), encoding="utf-8")
    text = designed_in(COMPONENT, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {sdd_fingerprint(sdd)}")
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "Designed in: x-sdd.md, Data model: 'Order', Existing 'ontology object model': the cell is '—', or the one name of the tenant entity the build reuses" in out


ENTITY_SDD = ("# SDD\n\n| **Status** | agreed |\n| **Genome** | sample-genome.md |\n{handoff}\n### Data model\n\nOntology: schema.ofn\n\n"
              "| Object | Source of record | Written by | Read by | Existing |\n|---|---|---|---|---|\n| Order | UiPath | step 3 | step 5 | — |\n\n"
              "Fields and links: see the model.\n\n{section}")
ENTITY_SECTION = "### Data Fabric entities\n\n{entities}\n"
ENTITIES_PENDING = "Entities: written once the entity set is created."
ENTITIES_COPIED = "| Object | Entities | Fields covered |\n|---|---|---|\n| Order | Order (native): {fields} | 1 of 1 |"
ENTITY_MANIFEST = '{"entities": {"Order": {"kind": "native", "realizes": [{"class": "Order", "role": "owner"}], "fields": {"OrderNumber": {"type": "STRING", "length": 20, "property": "Order.number"}}}}}'
ENTITY_RESULT = '{"created": {"entity Order": {"id": "guid-order"}}, "readBack": {"entity Order": {"columns": [{"name": "OrderNumber"}]}}, "trace": []}'


def test_designed_in_sdd_whose_entities_are_not_recorded_is_a_note_and_a_wrong_name_fails_strict_only(check, tmp_path):
    sdd = tmp_path / "x-sdd.md"
    sdd.write_text(ENTITY_SDD.format(handoff="", section=ENTITY_SECTION.format(entities=ENTITIES_PENDING)), encoding="utf-8")
    (tmp_path / "schema.ofn").write_text(LISTED_SCHEMA.format(more=""), encoding="utf-8")
    (tmp_path / "p-entities.json").write_text(ENTITY_MANIFEST, encoding="utf-8")
    text = designed_in(COMPONENT, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {sdd_fingerprint(sdd)}")
    assert "Data Fabric entities" not in check(text, profile="strict")[1]
    # the build creates the entity set after the SDD was agreed: the SDD still says none exists
    (tmp_path / "p-result.json").write_text(ENTITY_RESULT, encoding="utf-8")
    assert "Data Fabric entities" not in check(text)[1]
    # recording them is the user's to decline: strict notes it and passes
    rc, out = check(text, profile="strict")
    assert rc == 0
    assert "NOTE: sample-genome.md: Designed in: x-sdd.md, Data Fabric entities: p-result.json holds created entities, and the section lists none" in out
    assert "FAIL" not in out
    # a section with neither the pending line nor a table is wrong, not out of date
    sdd.write_text(ENTITY_SDD.format(handoff="", section=ENTITY_SECTION.format(entities="")), encoding="utf-8")
    rc, out = check(designed_in(COMPONENT, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {sdd_fingerprint(sdd)}"), profile="strict")
    assert rc == 1 and "FAIL: sample-genome.md: Designed in: x-sdd.md, Data Fabric entities:" in out
    # a field name the build did not produce
    filled = ENTITY_SDD.format(handoff="", section=ENTITY_SECTION.format(entities=ENTITIES_COPIED))
    sdd.write_text(filled.format(fields="Number"), encoding="utf-8")
    out = check(text, profile="strict")[1]
    assert "Designed in: x-sdd.md, Data Fabric entities: Order, Entities: 'Order (native): Number' is 'Order (native): OrderNumber' in the entity set" in out
    # a count the entity set does not give
    sdd.write_text(filled.format(fields="OrderNumber").replace("1 of 1", "2 of 2"), encoding="utf-8")
    out = check(text, profile="strict")[1]
    assert "Designed in: x-sdd.md, Data Fabric entities: Order, Fields covered: '2 of 2' is '1 of 1' in the entity set" in out
    # filling the section from the entity set keeps the fingerprint the genome recorded
    sdd.write_text(filled.format(fields="OrderNumber"), encoding="utf-8")
    out = check(text, profile="strict")[1]
    assert "Data Fabric entities" not in out and "sdd-sha256 does not match" not in out


def test_designed_in_solution_holds_the_entity_table_in_its_overview_and_none_in_a_project_sdd(check, tmp_path):
    table = ENTITIES_COPIED.format(fields="OrderNumber")
    root = tmp_path / "x-sdd.md"
    root.write_text(ENTITY_SDD.format(handoff="| **Project SDD role** | root |\n", section=ENTITY_SECTION.format(entities=table)
                                      + "\n## Projects\n\n| Project | SDD |\n|---|---|\n| Intake | intake-sdd.md |\n"), encoding="utf-8")
    child = tmp_path / "intake-sdd.md"
    project = "# Intake\n\n| **Project SDD role** | child |\n| **Solution root SDD** | x-sdd.md |\n\n### Data Fabric entities\n\nObjects used: Order (reads, writes)\n\n{entities}\n"
    child.write_text(project.format(entities=table), encoding="utf-8")
    (tmp_path / "schema.ofn").write_text(LISTED_SCHEMA.format(more=""), encoding="utf-8")
    (tmp_path / "p-entities.json").write_text(ENTITY_MANIFEST, encoding="utf-8")
    text = designed_in(COMPONENT, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {sdd_fingerprint(root)}")
    rc, out = check(text, profile="strict")
    assert rc == 1
    # the project SDD holds a table that is the overview's; the overview's own table has no result to be read against,
    # which is a note
    assert "FAIL: sample-genome.md: Designed in: intake-sdd.md, Data Fabric entities: the entities are listed once for the solution, in its overview SDD (x-sdd.md)" in out
    assert "NOTE: sample-genome.md: Designed in: x-sdd.md, Data Fabric entities: the table is not checked against the entity set: no p-result.json sits beside the schema" in out
    assert "FAIL: sample-genome.md: Designed in: x-sdd.md, Data Fabric entities" not in out
    (tmp_path / "p-result.json").write_text(ENTITY_RESULT, encoding="utf-8")
    child.write_text(project.format(entities="Entities: see the solution overview SDD."), encoding="utf-8")
    text = designed_in(COMPONENT, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {sdd_fingerprint(root)}")
    rc, out = check(text, profile="strict")
    assert "Data Fabric entities" not in out and "sdd-sha256 does not match" not in out


def test_designed_in_sdd_whose_table_has_no_finished_result_to_be_read_against_is_a_note(check, tmp_path):
    # the table was recorded from an earlier run. An SDD carried without the build's files, or a rerun that stopped
    # partway, says nothing against it: removing a table that may be right is not the genome check's to ask
    sdd = tmp_path / "x-sdd.md"
    filled = ENTITY_SDD.format(handoff="", section=ENTITY_SECTION.format(entities=ENTITIES_COPIED))
    sdd.write_text(filled.format(fields="OrderNumber"), encoding="utf-8")
    (tmp_path / "schema.ofn").write_text(LISTED_SCHEMA.format(more=""), encoding="utf-8")
    (tmp_path / "p-entities.json").write_text(ENTITY_MANIFEST, encoding="utf-8")
    text = designed_in(COMPONENT, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {sdd_fingerprint(sdd)}")
    rc, out = check(text, profile="strict")
    assert rc == 0 and "FAIL" not in out
    assert "NOTE: sample-genome.md: Designed in: x-sdd.md, Data Fabric entities: the table is not checked against the entity set: no p-result.json sits beside the schema" in out
    (tmp_path / "p-result.json").write_text(ENTITY_RESULT[:-1] + ', "failed": {"step": "entity Order"}}', encoding="utf-8")
    rc, out = check(text, profile="strict")
    assert rc == 0 and "FAIL" not in out
    assert "NOTE: sample-genome.md: Designed in: x-sdd.md, Data Fabric entities: the table is not checked against the entity set: p-result.json records a creation that stopped partway" in out
    # the note is strict's alone
    assert "Data Fabric entities" not in check(text)[1]
    # a finished result the table differs from still fails
    (tmp_path / "p-result.json").write_text(ENTITY_RESULT, encoding="utf-8")
    sdd.write_text(filled.format(fields="Number"), encoding="utf-8")
    rc, out = check(text, profile="strict")
    assert rc == 1 and "FAIL: sample-genome.md: Designed in: x-sdd.md, Data Fabric entities: Order, Entities:" in out


def test_designed_in_sdd_with_an_entities_section_of_its_own_and_no_ontology_is_not_checked(check, tmp_path):
    # the heading alone fails nothing: with no `Ontology:` line the section is the SDD's own
    sdd = tmp_path / "x-sdd.md"
    sdd.write_text("# SDD\n\n| **Status** | agreed |\n| **Genome** | sample-genome.md |\n\n### Data Fabric entities\n\n"
                   "The process stores its orders in one entity.\n\n| Entity | Fields |\n|---|---|\n| Order | Number |\n", encoding="utf-8")
    text = designed_in(COMPONENT, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {sdd_fingerprint(sdd)}")
    rc, out = check(text, profile="strict")
    assert rc == 0 and "Data Fabric entities" not in out
    # a project SDD carried without its solution overview: whether an ontology ships is not known, so it is a note
    sdd.write_text("# SDD\n\n| **Status** | agreed |\n| **Genome** | sample-genome.md |\n| **Solution root SDD** | missing-sdd.md |\n\n"
                   "### Data Fabric entities\n\nObjects used: Order (reads)\n\nEntities: see the solution overview SDD.\n", encoding="utf-8")
    text = designed_in(COMPONENT, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {sdd_fingerprint(sdd)}")
    rc, out = check(text, profile="strict")
    assert rc == 0 and "FAIL" not in out
    assert "NOTE: sample-genome.md: Designed in: x-sdd.md, Data Fabric entities: the section is not checked: the solution overview 'missing-sdd.md' is not found relative to the SDD" in out


def test_designed_in_solution_whose_project_sdd_holds_a_fields_and_links_listing_fails_strict(check, tmp_path):
    root = tmp_path / "x-sdd.md"
    root.write_text(LISTED_SDD + "\n## Projects\n\n| Project | SDD |\n|---|---|\n| Intake | intake-sdd.md |\n", encoding="utf-8")
    child = tmp_path / "intake-sdd.md"
    child.write_text(LISTED_SDD.replace("| root |", "| child |").replace("| **Genome** | sample-genome.md |\n", "| **Solution root SDD** | x-sdd.md |\n"), encoding="utf-8")
    (tmp_path / "schema.ofn").write_text(LISTED_SCHEMA.format(more=""), encoding="utf-8")
    text = designed_in(COMPONENT, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {sdd_fingerprint(root)}")
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "Designed in: intake-sdd.md, Data model: the `| Object | Fields | Links |` listing is in a project SDD of a solution" in out
    assert "Designed in: x-sdd.md, Data model:" not in out


def test_an_entity_set_file_that_holds_no_object_fails_strict_with_one_line(check, tmp_path):
    sdd = tmp_path / "x-sdd.md"
    sdd.write_text(ENTITY_SDD.format(handoff="", section=ENTITY_SECTION.format(entities=ENTITIES_PENDING)), encoding="utf-8")
    (tmp_path / "schema.ofn").write_text(LISTED_SCHEMA.format(more=""), encoding="utf-8")
    (tmp_path / "p-entities.json").write_text(ENTITY_MANIFEST, encoding="utf-8")
    (tmp_path / "p-result.json").write_text("null", encoding="utf-8")
    text = designed_in(COMPONENT, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {sdd_fingerprint(sdd)}")
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "Designed in: x-sdd.md, Data Fabric entities: p-result.json does not hold a JSON object" in out


def test_designed_in_sdd_with_an_ontology_line_and_no_listing_passes_strict(check, tmp_path):
    # an SDD agreed before the listing existed: `Fields and links: see the model.` under the table
    sdd = tmp_path / "x-sdd.md"
    sdd.write_text(LISTED_SDD.split("Fields and links, copied")[0] + "Fields and links: see the model.\n", encoding="utf-8")
    text = designed_in(COMPONENT, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {sdd_fingerprint(sdd)}")
    assert ", Data model:" not in check(text, profile="strict")[1]


def test_designed_in_sdd_that_cannot_be_read_fails_strict_only(check, tmp_path):
    text = pinned(tmp_path)
    (tmp_path / "x-sdd.md").unlink()
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "Designed in: x-sdd.md or a child SDD it lists cannot be read" in out


def test_designed_in_fingerprint_taken_over_the_whole_sdd_still_matches(check, tmp_path):
    body = action_required(genome_items(COMPONENT)) + "\nBody.\n"
    whole = hashlib.sha256(body.encode("utf-8")).hexdigest()
    body += "| **Genome** | sample-genome.md |\n"
    (tmp_path / "x-sdd.md").write_text(body, encoding="utf-8")
    assert whole != sdd_fingerprint(tmp_path / "x-sdd.md")
    text = designed_in(COMPONENT, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {whole}")
    assert check(text, profile="strict")[0] == 0
    (tmp_path / "x-sdd.md").write_text(body.replace("Body.", "Changed."), encoding="utf-8")
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "Designed in: sdd-sha256 does not match x-sdd.md" in out


def test_designed_in_root_sdd_with_an_unreadable_child_fails_strict(check, tmp_path):
    (tmp_path / "x-sdd.md").write_text("| **Project SDD role** | root |\n| **Genome** | sample-genome.md |\n\n[Child](child-sdd.md)\n", encoding="utf-8")
    (tmp_path / "child-sdd.md").write_text("# Child\n", encoding="utf-8")
    text = designed_in(COMPONENT, f"> Designed in: [Design](x-sdd.md) · sdd-sha256 {sdd_fingerprint(tmp_path / 'x-sdd.md')}")
    assert check(text, profile="strict")[0] == 0
    (tmp_path / "child-sdd.md").unlink()
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "Designed in: x-sdd.md or a child SDD it lists cannot be read" in out


def test_retired_skill_name_fails_core(check):
    rc, out = check(COMPONENT + "\nOlder drafts used uipath-coded-agents.\n")
    assert rc == 1
    assert "retired skill name 'uipath-coded-agents' present" in out


def test_unknown_skill_name_in_build_with_fails_core(check):
    rc, out = check(COMPONENT.replace("`uipath-rpa`", "`uipath-bogus`", 1))
    assert rc == 1
    assert "unknown skill name 'uipath-bogus' in Build With" in out


@pytest.mark.parametrize("skill, reason", [
    ("uipath-human-in-the-loop", "the containing component's skill owns the checkpoint; name it in the Rationale column"),
    ("uipath-solution", "solution packaging is recorded under Deployment"),
])
def test_a_skill_that_owns_no_row_in_build_with_fails_strict_only(check, skill, reason):
    text = COMPONENT.replace("`uipath-rpa`", f"`{skill}`", 1)
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert f"'{skill}' in the Skill column of Build With; {reason}" in out


def test_too_few_criteria_for_the_complexity_fails_strict_only(check):
    kept = [l for l in COMPONENT.splitlines() if not re.match(r"(?:[5-9]|1\d)\. Given", l)]
    text = "\n".join(kept) + "\n"
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "acceptance criteria: 4 found, expected >= 5 for the stated complexity" in out


def test_too_few_criteria_fails_core(check):
    kept = [l for l in COMPONENT.splitlines() if not re.match(r"(?:[3-9]|1\d)\. Given", l)]
    rc, out = check("\n".join(kept) + "\n")
    assert rc == 1
    assert "acceptance criteria: 2 found, expected >= 3" in out


def test_generic_acceptance_criterion_fails_core(check):
    text = COMPONENT.replace("17. Given three robots", "17. The automation completes successfully.\n18. Given three robots", 1)
    rc, out = check(text)
    assert rc == 1
    assert "generic acceptance criterion: 17. The automation completes successfully." in out


def renumbered_criteria(text, renumber):
    def swap(match):
        return f"{renumber.get(match.group(1), match.group(1))}. Given"

    start = text.index("## Acceptance Criteria")
    end = text.index("\n## ", start + 1)
    return text[:start] + re.sub(r"^(\d+)\. Given", swap, text[start:end], flags=re.M) + text[end:]


def test_acceptance_criteria_out_of_order_fail_strict_only(check):
    text = renumbered_criteria(COMPONENT, {"4": "7", "7": "4"})   # 1, 2, 3, 7, 5, 6, 4, …
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "acceptance criteria are numbered 1, 2, 3, 7…; they run 1, 2, 3 … in order" in out


def test_acceptance_criterion_number_twice_is_reported_once(check):
    text = renumbered_criteria(COMPONENT, {"5": "4"})             # 1, 2, 3, 4, 4, 6, …
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "acceptance criteria: number 4 is written twice" in out
    assert "acceptance criteria are numbered" not in out


def test_withdrawn_acceptance_criterion_keeps_its_place_in_the_order(check):
    text = re.sub(r"^3\. Given.*$", "3. Withdrawn: the portal no longer sends a receipt.", COMPONENT, count=1, flags=re.M)
    assert "3. Withdrawn:" in text
    assert "acceptance criteria are numbered" not in check(text, profile="strict")[1]


def test_acceptance_criteria_in_order_pass_strict(check):
    assert "acceptance criteria are numbered" not in check(COMPONENT, profile="strict")[1]


# --- Transactional Shape -------------------------------------------------------------------------

def shape_of(text):
    return section(text, "## Transactional Shape", "## Acceptance Criteria")


def with_shape(text, new_shape):
    return text.replace(shape_of(text), "## Transactional Shape\n\n" + new_shape + "\n\n")


def test_verdict_in_the_shape_fails_strict_only(check):
    text = COMPONENT.replace("**Flows:**", "**Recommendation:** split it.\n\n**Flows:**", 1)
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "carries a verdict" in out


def test_shape_that_is_neither_stub_nor_flows_fails_core(check):
    rc, out = check(with_shape(COMPONENT, "The queue is described elsewhere."))
    assert rc == 1
    assert "Transactional Shape is neither the stub nor flows naming their unit of work" in out


def test_flows_line_is_strict_only(check):
    text = COMPONENT.replace(split_row(COMPONENT, "**Flows:**"), "", 1)
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert "Transactional Shape has no 'Flows:' line" in out


def test_template_placeholder_in_the_shape_fails_strict(check):
    text = COMPONENT.replace("**Flows:** Flow 1 — requisition row", "**Flows:** Flow 1 — {unit}", 1)
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "leaves a template placeholder unfilled: — {unit}" in out


def test_component_in_a_process_needs_role_and_pointer(check):
    text = COMPONENT.replace("# Genome: Purchase Requisition Entry", "# Genome: Purchase Requisition Entry\n\n> Part of: Procurement", 1)
    rc, out = check(text)
    assert rc == 1
    assert "a component inside a process has no 'Role:' line" in out
    rc, out = check(text, profile="strict")
    assert "does not point to the process genome's split options" in out


def test_unit_of_work_line_is_strict_only(check):
    text = COMPONENT.replace("**Unit of work:**", "Unit of work:", 1)
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert "no '**Unit of work:**' line" in out


def test_missing_split_options_fails_strict(check):
    text = re.sub(r"^\| one requisition (row|line) \|.*$", "", COMPONENT, flags=re.M)
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "no Split options table and no 'outside this genome' line" in out


def test_missing_as_is_table_fails_strict(check):
    rc, out = check(COMPONENT.replace("| Aspect | As-is |", "| Aspect | Today |", 1), profile="strict")
    assert rc == 1
    assert "no As-is table" in out


def test_outcomes_without_retry_and_stop_fail_strict(check):
    text = re.sub(r"retr\w*|consecutive", "again", COMPONENT, flags=re.I)
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "outcomes do not state the item retry and the consecutive-failure stop" in out


def test_unit_missing_an_option_fails_strict(check):
    text = re.sub(r"^\| one requisition line \| C \|.*$", "", COMPONENT, flags=re.M)
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "unit 'one requisition line' lacks option(s) ['C']" in out


def _decided(text: str, line: str) -> str:
    return re.sub(r"^(\*\*Evidence:\*\*.*)$", lambda m: m.group(1) + "\n" + line, text, count=1, flags=re.M)


def test_a_decided_split_keeps_every_row(check):
    text = _decided(COMPONENT, "**Decided:** B, one requisition row — the SDD §11")
    rc, out = check(text, profile="strict")
    assert "lacks option(s)" not in out and "Split options row" not in out and "'Decided:'" not in out, out
    rc, out = check(re.sub(r"^\| one requisition row \| [AC] \|.*\n", "", text, flags=re.M), profile="strict")
    assert rc == 1
    assert "unit 'one requisition row' lacks option(s) ['A', 'C']" in out


def test_a_decided_option_needs_its_row(check):
    text = re.sub(r"^\| one requisition line \| B \|.*$", "", COMPONENT, flags=re.M)
    text = _decided(text, "**Decided:** B, one requisition line — the request")
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "decided option B of 'one requisition line' has no Split options row" in out


def test_a_decided_line_names_its_option_first(check):
    rc, out = check(_decided(COMPONENT, "**Decided:** the SDD chose two projects"), profile="strict")
    assert rc == 1
    assert "the 'Decided:' line does not start with the option letter" in out


def test_a_decided_b_line_with_a_project_chain_passes(check):
    rc, out = check(_decided(COMPONENT, "**Decided:** B, one requisition line — the SDD §11: ReqDispatcher → ReqPerformer → ReqReporter"), profile="strict")
    assert "'Decided:'" not in out, out


def test_a_decided_chain_on_option_a_fails_strict(check):
    text = _decided(COMPONENT, "**Decided:** A, one requisition line — the SDD §11: ReqDispatcher → ReqPerformer")
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "the 'Decided:' line of option A names a project chain — only option B names its projects" in out


def test_a_decided_chain_naming_one_project_fails_strict(check):
    rc, out = check(_decided(COMPONENT, "**Decided:** B, one requisition line — the SDD §11: ReqDispatcher"), profile="strict")
    assert rc == 1
    assert "the 'Decided:' project chain 'ReqDispatcher' does not name two or more projects separated by ' → '" in out


@pytest.mark.parametrize("chain", [
    "InvoiceDispatcher -> InvoicePerformer",
    "InvoiceDispatcher, InvoicePerformer and InvoiceReporter",
    "InvoiceDispatcher → InvoicePerformer, InvoiceReporter",
])
def test_a_decided_chain_not_separated_by_arrows_fails_strict(check, chain):
    rc, out = check(_decided(COMPONENT, f"**Decided:** B, one requisition line — the SDD §11: {chain}"), profile="strict")
    assert rc == 1
    assert f"the 'Decided:' project chain '{chain}' separates its projects with '->', ',' or ' and ' — separate them with ' → '" in out


def test_a_decided_source_quoting_the_request_is_no_chain(check):
    rc, out = check(_decided(COMPONENT, '**Decided:** B, one requisition line — the request: "retry lines individually"'), profile="strict")
    assert "project chain" not in out, out


def test_alternative_units_need_split_options_for_each(check):
    text = re.sub(r"^\| one requisition line \|.*$", "", COMPONENT, flags=re.M)
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "alternative units of work named but split options cover only one unit" in out


def test_split_columns_out_of_order_fail_strict(check):
    text = COMPONENT.replace("| Unit of work | Option | Requires | Changes against as-is |",
                             "| Unit of work | Option | Changes against as-is | Requires |", 1)
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "Split options columns are" in out


def test_split_table_without_requires_columns_fails_strict(check):
    text = COMPONENT.replace("| Unit of work | Option | Requires | Changes against as-is |",
                             "| Unit of work | Option | Notes | Effect |", 1)
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "Split options table has no Requires and Changes against as-is columns" in out


def test_empty_option_cell_fails_strict(check):
    text = replace_row(COMPONENT, "| one requisition row | B |", "| one requisition row | B |  | something |")
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "option B of 'one requisition row' has an empty Requires or Changes cell" in out


def test_ranking_the_options_fails_strict(check):
    text = replace_row(COMPONENT, "| one requisition row | B |", "| one requisition row | B | the recommended route | something |")
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "option B of 'one requisition row' ranks the options" in out


# --- --shape assertions --------------------------------------------------------------------------

def test_stub_expected_but_flows_found_fails(check):
    rc, out = check(COMPONENT, extra=["--shape", "stub"])
    assert rc == 1
    assert "expected the 'Not transactional' stub" in out


def test_flows_expected_but_stub_found_fails(check):
    rc, out = check(with_shape(COMPONENT, "Not transactional: one run, one report."), extra=["--shape", "transactional"])
    assert rc == 1
    assert "expected flow blocks, found the stub" in out


def test_flows_expected_but_none_found_fails(check):
    rc, out = check(with_shape(COMPONENT, "The queue is described elsewhere."), extra=["--shape", "transactional"])
    assert rc == 1
    assert "expected flows naming their unit of work, found none" in out


def test_flow_count_is_asserted(check):
    rc, out = check(COMPONENT, extra=["--shape", "transactional", "--flows", "2"])
    assert rc == 1
    assert "1 flow(s), expected 2" in out


def test_unit_token_must_appear_on_the_unit_of_work_line(check):
    rc, out = check(COMPONENT, extra=["--shape", "transactional", "--unit", "invoice"])
    assert rc == 1
    assert "no 'Unit of work' line names 'invoice'" in out


# --- Source Map step table -----------------------------------------------------------------------

STEP_ROW = "| {n} | `Step_{n}` ({pid}) | {data} | 0 | |"
HEADER = "| Step | Source objects | Data sets | Captures | Notes |\n|---|---|---|---|---|\n"


def step_count():
    return len(node_call("workflowSteps", COMPONENT))


def good_rows():
    return [STEP_ROW.format(n=k, pid=100 + k, data="none") for k in range(1, step_count() + 1)]


def extracted(rows=None, header=HEADER, with_table=True):
    rows = rows if rows is not None else good_rows()
    table = "\n\n### Steps\n\n" + header + "\n".join(rows) + "\n" if with_table else "\n"
    return COMPONENT.rstrip() + "\n\n## Source Map\n\n| Row | Source artifact | Notes |\n|---|---|---|\n| Dead code | none | |" + table


def test_source_map_without_steps_table_fails_core(check):
    rc, out = check(extracted(with_table=False))
    assert rc == 1
    assert "Source Map has no '### Steps' table" in out


def test_step_table_columns_are_strict_only(check):
    text = extracted(header="| Step | Objects | Data sets | Captures | Notes |\n|---|---|---|---|---|\n")
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "step table columns are" in out


def test_step_row_without_source_object_fails_strict(check):
    rows = good_rows()
    rows[0] = "| 1 |  | none | 0 | |"
    rc, out = check(extracted(rows), profile="strict")
    assert rc == 1
    assert "step table, step 1: no source object" in out


def test_step_row_with_prose_data_set_fails_strict(check):
    rows = good_rows()
    rows[0] = "| 1 | `Step_1` (101) | the order rows | 0 | |"
    rc, out = check(extracted(rows), profile="strict")
    assert rc == 1
    assert "is not a reference — move it to Notes" in out


def test_step_row_with_empty_data_sets_fails_strict(check):
    rows = good_rows()
    rows[0] = "| 1 | `Step_1` (101) |  | 0 | |"
    rc, out = check(extracted(rows), profile="strict")
    assert rc == 1
    assert "Data sets is empty — write 'none'" in out


def test_step_row_with_non_numeric_captures_fails_strict(check):
    rows = good_rows()
    rows[0] = "| 1 | `Step_1` (101) | none | several | |"
    rc, out = check(extracted(rows), profile="strict")
    assert rc == 1
    assert "Captures 'several' is not a count" in out


def test_step_row_naming_no_workflow_step_fails_core(check):
    rows = good_rows() + [STEP_ROW.format(n=99, pid=199, data="none")]
    rc, out = check(extracted(rows))
    assert rc == 1
    assert "row '99' names no Workflow step" in out


# --- component structure -------------------------------------------------------------------------

def test_build_with_after_workflow_fails_core(check):
    bw = section(COMPONENT, "## Build With", "## Platform Dependencies")
    text = COMPONENT.replace(bw, "")
    text = text.replace("## Business Rules", bw + "## Business Rules", 1)
    rc, out = check(text)
    assert rc == 1
    assert "Build With must precede Workflow" in out


def test_build_with_naming_no_skill_fails_core(check):
    bw = section(COMPONENT, "## Build With", "## Platform Dependencies")
    rc, out = check(COMPONENT.replace(bw, re.sub(r"uipath-[a-z-]+", "rpa", bw)))
    assert rc == 1
    assert "Build With names no skill" in out


def test_steps_without_bold_names_fail_strict_only(check):
    wf = section(COMPONENT, "## Workflow", "## Business Rules")
    text = COMPONENT.replace(wf, re.sub(r"^(\d+\. )\*\*([^*]*)\*\*", r"\1\2", wf, flags=re.M))
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "steps not all in the '1. **Step name**' form" in out


def test_empty_configuration_questions_fail_core(check):
    cq = section(COMPONENT, "## Configuration Questions", "## Open Decisions")
    rc, out = check(COMPONENT.replace(cq, "## Configuration Questions\n\n"))
    assert rc == 1
    assert "Configuration Questions section is empty" in out


def test_configuration_questions_without_list_or_stub_fail_strict_only(check):
    cq = section(COMPONENT, "## Configuration Questions", "## Open Decisions")
    text = COMPONENT.replace(cq, "## Configuration Questions\n\nAsk the owner.\n\n")
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert "neither a numbered list of questions nor the stub line" in out


def test_source_map_expectations_need_a_source_map(check):
    rc, out = check(COMPONENT, extra=["--source-map", "Dead"])
    assert rc == 1
    assert "missing or empty '## Source Map' section" in out


def test_source_map_token_must_be_mentioned(check):
    rc, out = check(extracted(), extra=["--source-map", "Dead", "Missing token"])
    assert rc == 1
    assert "Source Map does not mention 'Missing token'" in out
    assert "does not mention 'Dead'" not in out


def test_expected_token_missing_fails_core(check):
    rc, out = check(COMPONENT, extra=["--expect", "Coupa", "SAP S/4HANA"])
    assert rc == 1
    assert "expected token 'SAP S/4HANA' not found" in out
    assert "expected token 'Coupa' not found" not in out


# --- process level -------------------------------------------------------------------------------

def test_process_example_passes_core(check_process):
    rc, out = check_process()
    assert rc == 0
    assert out.startswith("OK (core)")


def test_components_after_process_map_fail_core(check_process):
    def swap(text):
        comp = section(text, "## Components", "## Process Map")
        return text.replace(comp, "").replace("## Handoffs", comp + "## Handoffs", 1)

    rc, out = check_process(transform=swap)
    assert rc == 1
    assert "Components must precede Process Map" in out


def test_components_table_needs_two_skill_rows(check_process):
    def one_row(text):
        return "\n".join(l for l in text.splitlines() if not re.match(r"\| [23] \|", l)) + "\n"

    rc, out = check_process(transform=one_row)
    assert rc == 1
    assert "Components table: fewer than 2 rows naming a skill" in out


def test_component_skill_expectation_fails_core(check_process):
    rc, out = check_process(extra=["--skills", "uipath-diagnostics"])
    assert rc == 1
    assert "Components table lacks skill 'uipath-diagnostics'" in out


def test_role_word_in_type_cell_fails_strict(check_process):
    rc, out = check_process(profile="strict", transform=lambda t: t.replace("| RPA process |", "| RPA performer |", 1))
    assert rc == 1
    assert "role word in the Type cell of 'Invoice Extraction and Matching'" in out


def test_process_genome_inside_its_component_folder_fails_strict_only(process_tree):
    folder = process_tree.parent / PROCESS_DIR.name
    inside = folder / PROCESS.name
    text = process_tree.read_text(encoding="utf-8").replace(f"]({PROCESS_DIR.name}/", "](")
    inside.write_text(text, encoding="utf-8")
    process_tree.unlink()
    finding = f"process genome sits inside its component folder {PROCESS_DIR.name}/"
    assert finding not in cli("process", inside, "--profile", "core")[1]
    rc, out = cli("process", inside, "--profile", "strict")
    assert rc == 1
    assert finding in out


def test_process_genome_inside_a_differently_spelled_component_folder_fails_strict(process_tree):
    """The folder's spelling need not match the file's slug: `InvoiceOps-genome/invoice-ops-genome.md`."""
    folder = process_tree.parent / PROCESS_DIR.name
    inside = folder / "renamed-process-genome.md"
    inside.write_text(process_tree.read_text(encoding="utf-8").replace(f"]({PROCESS_DIR.name}/", "]("), encoding="utf-8")
    process_tree.unlink()
    rc, out = cli("process", inside, "--profile", "strict")
    assert rc == 1
    assert f"process genome sits inside its component folder {PROCESS_DIR.name}/" in out


def test_process_example_beside_its_folder_has_no_placement_finding(check_process):
    assert "inside its component folder" not in check_process(profile="strict")[1]


def test_components_table_with_no_links_fails_core(check_process):
    rc, out = check_process(transform=lambda t: re.sub(r"\[[^\]]*\]\([^)]*-genome\.md\)", "n/a", t))
    assert rc == 1
    assert "Components table links no component genome" in out


def test_linked_component_missing_on_disk_fails_core(process_tree, check_process):
    (process_tree.parent / PROCESS_DIR.name / "invoice-extraction-genome.md").unlink()
    rc, out = check_process()
    assert rc == 1
    assert "linked component genome missing on disk: invoice-processing-genome/invoice-extraction-genome.md" in out


def test_component_without_part_of_line_fails_strict_only(process_tree, check_process):
    target = process_tree.parent / PROCESS_DIR.name / "invoice-extraction-genome.md"
    target.write_text(re.sub(r"^> Part of:.*\n", "", target.read_text(encoding="utf-8"), flags=re.M), encoding="utf-8")
    assert check_process()[0] == 0
    rc, out = check_process(profile="strict")
    assert rc == 1
    assert "invoice-extraction-genome.md: component inside a process genome lacks the 'Part of:' line" in out


def test_a_process_deployment_missing_a_bullet_fails_strict(check_process):
    drop = lambda t: re.sub(r"^- \*\*Kept out of the logs:\*\*[^\n]*\n", "", t, count=1, flags=re.M)
    assert check_process(transform=drop)[0] == 0
    rc, out = check_process(profile="strict")
    assert rc == 1
    assert "invoice-processing-genome.md: Deployment: no bullet for ['Kept out of the logs']" in out


def handoff_rows(rows):
    table = "| From | To |\n|---|---|\n" + "".join(f"| a{i} | b{i} |\n" for i in range(rows))
    return lambda text: re.sub(r"(## Handoffs\n)(.*?)(?=^## )", rf"\1\n{table}\n", text, flags=re.S | re.M)


def test_handoffs_table_needs_a_row(check_process):
    rc, out = check_process(transform=handoff_rows(0))
    assert rc == 1
    assert "Handoffs table: 0 rows, expected >= 1" in out


def test_one_handoff_row_is_enough(check_process):
    _, out = check_process(transform=handoff_rows(1))
    assert "Handoffs table" not in out


def test_process_criteria_floor_is_the_core_floor(check_process):
    def three_criteria(text):
        head, body = text.split("## Acceptance Criteria\n", 1)
        crit, rest = body.split("\n## ", 1)
        kept = [l for l in crit.splitlines() if not re.match(r"[4-9]\. ", l)]
        return head + "## Acceptance Criteria\n" + "\n".join(kept) + "\n\n## " + rest

    _, out = check_process(profile="strict", transform=three_criteria)
    assert "acceptance criteria" not in out


def test_process_shape_and_tokens_are_asserted(check_process):
    rc, out = check_process(extra=["--shape", "transactional", "--expect", "Zebra"])
    assert rc == 1
    assert "expected flow blocks, found the stub" in out
    assert "expected token 'Zebra' not found" in out


# --- export cross-check --------------------------------------------------------------------------

def procs_for_rows():
    return [{"id": 100 + k, "name": f"Step_{k}", "calls": []} for k in range(1, step_count() + 1)]


def export_run(tmp_path, rows, procs, rsets):
    (tmp_path / "p.json").write_text(json.dumps(procs), encoding="utf-8")
    (tmp_path / "r.json").write_text(json.dumps(rsets), encoding="utf-8")
    target = tmp_path / "sample-genome.md"
    target.write_text(extracted(rows), encoding="utf-8")
    return cli("component", target, "--processes", tmp_path / "p.json", "--recordsets", tmp_path / "r.json")


def test_export_step_without_a_source_object_fails(tmp_path):
    rows = good_rows()
    rows[0] = "| 1 |  | none | 0 | |"
    rc, out = export_run(tmp_path, rows, procs_for_rows(), [])
    assert rc == 1
    assert "sample-genome.md step 1: no source object" in out


def test_export_data_set_problems_are_each_reported(tmp_path):
    rsets = [{"id": 1, "name": "Order_Rows"}, {"id": 2, "name": "Totals", "drives": False}, {"id": 3, "name": "Sheet::Lines"}]
    cases = {
        "`Order_Rows`": "data set `Order_Rows` has no id",
        "`Ghost` (77)": "data set `Ghost` (77) is no data set of the export",
        "`Step_2` (102)": "is no data set of the export — it is a process: move it to Source objects",
        "`Totals` (2)": "drives nothing",
        "`Other` (1)": "data set id 1 is `Order_Rows`, the row says `Other`",
    }
    for cell, expected in cases.items():
        rows = good_rows()
        rows[0] = f"| 1 | `Step_1` (101) | {cell} | 0 | |"
        rc, out = export_run(tmp_path, rows, procs_for_rows(), rsets)
        assert rc == 1, cell
        assert expected in out, cell
    rows = good_rows()
    rows[0] = "| 1 | `Step_1` (101) | `Lines` (3) | 0 | |"
    assert export_run(tmp_path, rows, procs_for_rows(), rsets)[0] == 0   # a sheet-qualified name matches its tail


def test_export_notes_a_library_workflow_nothing_calls(tmp_path):
    procs = procs_for_rows() + [{"id": 500, "name": "Shared_Util", "calls": []}]
    lib = tmp_path / "lib-genome.md"
    lib.write_text(extracted([f"| {k} | `Shared_Util` (500) | none | 0 | |" for k in range(1, step_count() + 1)]), encoding="utf-8")
    root = tmp_path / "root-genome.md"
    root.write_text(extracted(), encoding="utf-8")
    errors, notes = node_call("checkExport", [[str(root), False], [str(lib), True]], procs, [])
    assert errors == []
    assert any("`Shared_Util` (500) is a library workflow no built component calls" in n for n in notes)


def test_run_prints_the_export_notes(tmp_path, process_tree):
    # check-genome.py's test replaced check_export in-process; the Node checker runs as a command, so the note
    # comes from a real export: a component the Components table marks as a library, whose workflow no built
    # component calls.
    components = process_tree.parent / PROCESS_DIR.name
    root = components / "invoice-extraction-genome.md"
    lib = components / "exception-triage-agent-genome.md"
    procs = [{"id": 500, "name": "Shared_Util", "calls": []}]
    for genome in (root, lib):
        text = genome.read_text(encoding="utf-8")
        count = len(node_call("workflowSteps", text))
        if genome == root:
            procs += [{"id": 100 + k, "name": f"Step_{k}", "calls": []} for k in range(1, count + 1)]
            rows = [STEP_ROW.format(n=k, pid=100 + k, data="none") for k in range(1, count + 1)]
        else:
            rows = [f"| {k} | `Shared_Util` (500) | none | 0 | |" for k in range(1, count + 1)]
        genome.write_text(text.rstrip() + "\n\n## Source Map\n\n### Steps\n\n" + HEADER + "\n".join(rows) + "\n", encoding="utf-8")
    process_tree.write_text(process_tree.read_text(encoding="utf-8").replace("| Agent |", "| Agent library |", 1), encoding="utf-8")
    (tmp_path / "p.json").write_text(json.dumps(procs), encoding="utf-8")
    (tmp_path / "r.json").write_text("[]", encoding="utf-8")
    rc, out = cli("process", process_tree, "--processes", tmp_path / "p.json", "--recordsets", tmp_path / "r.json")
    assert rc == 0, out
    assert "NOTE: " in out
    assert "`Shared_Util` (500) is a library workflow no built component calls" in out


def test_export_over_a_process_genome_passes_when_no_component_has_a_step_table(tmp_path, process_tree):
    (tmp_path / "p.json").write_text("[]", encoding="utf-8")
    (tmp_path / "r.json").write_text("[]", encoding="utf-8")
    rc, out = cli("process", process_tree, "--processes", tmp_path / "p.json", "--recordsets", tmp_path / "r.json")
    assert rc == 0
    assert out.startswith("OK (core)")


# --- inventory files and arguments ---------------------------------------------------------------

def test_inventory_that_is_not_a_list_of_objects_fails_with_a_message(tmp_path):
    # check-genome.py exited through sys.exit(message), printing the FAIL line on stderr. The Node checker reports
    # every unreadable input as a FAIL line on stdout; the message and the exit code are unchanged.
    target = tmp_path / "sample-genome.md"
    target.write_text(COMPONENT, encoding="utf-8")
    (tmp_path / "p.json").write_text(json.dumps({"id": 1}), encoding="utf-8")
    (tmp_path / "r.json").write_text("[]", encoding="utf-8")
    rc, out = cli("component", target, "--processes", tmp_path / "p.json", "--recordsets", tmp_path / "r.json")
    assert rc == 1
    assert "FAIL: " in out
    assert "the process inventory is a list of objects with 'id' and 'name'" in out


def test_processes_and_recordsets_must_be_given_together(tmp_path):
    target = tmp_path / "sample-genome.md"
    target.write_text(COMPONENT, encoding="utf-8")
    (tmp_path / "p.json").write_text("[]", encoding="utf-8")
    rc, _, err = node("component", target, "--processes", tmp_path / "p.json")
    assert rc == 2
    assert "--processes and --recordsets go together" in err


def test_tokens_level_reports_file_count_and_missing_tokens(tmp_path):
    a = tmp_path / "a.md"
    a.write_text("alpha beta", encoding="utf-8")
    rc, out = cli("tokens", a, "--expect", "alpha", "beta")
    assert rc == 0
    assert "OK (tokens)" in out
    rc, out = cli("tokens", a, "--expect", "alpha", "gamma", "--files", "2")
    assert rc == 1
    assert "1 file(s) match, expected 2" in out
    assert "1/2 tokens found, expected >= 100%; missing: gamma" in out
    assert cli("tokens", a, "--expect", "alpha", "gamma", "--min", "0.5")[0] == 0
    rc, out = cli("tokens", tmp_path / "none.md", "--expect", "alpha")
    assert rc == 1
    assert "no file matches" in out


def test_script_runs_as_a_command(tmp_path):
    genome = tmp_path / "sample-genome.md"
    genome.write_text(COMPONENT, encoding="utf-8")
    rc, out = cli("component", genome, "--profile", "strict")
    assert rc == 0
    assert out.startswith("OK (strict)")


def open_decisions(text):
    return section(text, "## Open Decisions", "## Workflow")


def test_a_mark_naming_no_entry_fails_strict_only(check):
    text = COMPONENT.replace("*[Inferred: D1]*", "*[Inferred]*", 1)
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "mark(s) name no Open Decisions entry or Configuration Question" in out


def test_a_mark_naming_a_missing_entry_fails_strict(check):
    rc, out = check(COMPONENT.replace("*[Inferred: D1]*", "*[Inferred: D9]*", 1), profile="strict")
    assert rc == 1
    assert "names entry 9, which Open Decisions does not have" in out


def test_a_decided_entry_keeps_no_marker(check):
    od = open_decisions(COMPONENT)
    first = re.search(r"^1\. [^\n]*$", od, re.M).group(0)
    decided = first.split("? (", 1)[0] + "? (decided 2026-11-16: the robot machines' local time zone)"
    rc, out = check(COMPONENT.replace(first, decided), profile="strict")
    assert rc == 1
    assert "which is decided: a settled point keeps no marker" in out


def test_open_decisions_never_skip_a_number(check):
    od = open_decisions(COMPONENT)
    rc, out = check(COMPONENT.replace(od, od.replace("\n2. ", "\n3. ", 1)), profile="strict")
    assert rc == 1
    assert "entry 3 follows entry 1" in out


def test_an_entry_in_no_known_form_fails_strict(check):
    od = open_decisions(COMPONENT)
    first = re.search(r"^1\. [^\n]*$", od, re.M).group(0)
    rc, out = check(COMPONENT.replace(first, "1. Which time zone? (maybe the local one)"), profile="strict")
    assert rc == 1
    assert "Open Decisions entry 1 is none of" in out


def test_a_withdrawn_configuration_question_keeps_its_number(check):
    cq = section(COMPONENT, "## Configuration Questions", "## Open Decisions")
    first = re.search(r"^1\. [^\n]*$", cq, re.M).group(0)
    rc, out = check(COMPONENT.replace(first, "1. Withdrawn: the requisitions no longer arrive by mail."), profile="strict")
    assert "configuration question 1 does not name its kind" not in out


def test_an_sdd_written_from_the_genome_goes_stale_when_the_genome_changes(tmp_path):
    genome = tmp_path / "sample-genome.md"
    genome.write_text(COMPONENT, encoding="utf-8")
    fingerprint = subprocess.run(["node", str(FINGERPRINT), "--genome", str(genome)], capture_output=True, text=True, check=True).stdout.strip()
    sdd = tmp_path / "sample-sdd.md"
    sdd.write_text(f"# SDD\n\n## Planner Handoff\n\n| Field | Value |\n|---|---|\n| **Genome** | `sample-genome.md` · genome-sha256 {fingerprint} |\n", encoding="utf-8")
    assert cli("component", genome, "--profile", "strict")[0] == 0
    genome.write_text(COMPONENT.replace("## Tags\n", "## Tags\n\nchanged\n", 1), encoding="utf-8")
    rc, out = cli("component", genome, "--profile", "strict")
    assert rc == 1
    assert "sample-sdd.md: genome-sha256 does not match the genome" in out
    sdd.write_text("# SDD\n\n| **Genome** | `sample-genome.md` |\n", encoding="utf-8")
    assert "has no 'Genome' handoff row carrying its genome-sha256 fingerprint" in cli("component", genome, "--profile", "strict")[1]


def test_an_sdd_written_from_the_genome_that_names_a_field_the_build_did_not_create_fails_strict(tmp_path):
    genome = tmp_path / "sample-genome.md"
    genome.write_text(COMPONENT, encoding="utf-8")
    fingerprint = subprocess.run(["node", str(FINGERPRINT), "--genome", str(genome)], capture_output=True, text=True, check=True).stdout.strip()
    (tmp_path / "schema.ofn").write_text(LISTED_SCHEMA.format(more=""), encoding="utf-8")
    (tmp_path / "p-entities.json").write_text(ENTITY_MANIFEST, encoding="utf-8")
    (tmp_path / "p-result.json").write_text(ENTITY_RESULT, encoding="utf-8")
    handoff = f"## Planner Handoff\n\n| Field | Value |\n|---|---|\n| **Genome** | `sample-genome.md` · genome-sha256 {fingerprint} |\n"
    written = ENTITY_SDD.format(handoff=handoff, section=ENTITY_SECTION.format(entities=ENTITIES_COPIED))
    sdd = tmp_path / "sample-sdd.md"
    sdd.write_text(written.format(fields="OrderNumber"), encoding="utf-8")
    assert "Data Fabric entities" not in cli("component", genome, "--profile", "strict")[1]
    sdd.write_text(written.format(fields="OrderNumber, Total"), encoding="utf-8")
    assert "Data Fabric entities" not in cli("component", genome)[1]
    rc, out = cli("component", genome, "--profile", "strict")
    assert rc == 1
    assert "sample-sdd.md, Data Fabric entities: Order, Entities: 'Order (native): OrderNumber, Total' is 'Order (native): OrderNumber' in the entity set" in out


def test_an_open_entry_the_genome_never_names_fails_strict(check):
    od = open_decisions(COMPONENT)
    last = int(re.findall(r"^(\d+)\. ", od, re.M)[-1])
    extra = f"{last + 1}. Who reads the run summary? (reading; answered by: whoever knows the process; reading: the finance team) — step 13\n"
    text = COMPONENT.replace(od, od.rstrip("\n") + "\n" + extra + "\n", 1)
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert f"Open Decisions entry {last + 1} is named nowhere in the genome" in out


# --- Platform Dependencies ---------------------------------------------------------------------

def platform_dependencies(text):
    return section(text, "## Platform Dependencies", "## Interface")


def swap_tables(text, first, second):
    pd = platform_dependencies(text)
    blocks = re.split(r"(?=^### )", pd, flags=re.M)
    i, j = (next(n for n, b in enumerate(blocks) if b.startswith(f"### {name}\n")) for name in (first, second))
    blocks[i], blocks[j] = blocks[j], blocks[i]
    return text.replace(pd, "".join(blocks), 1)


def test_platform_dependencies_kinds_out_of_order_fail_strict_only(check):
    text = swap_tables(COMPONENT, "Queues", "Assets")
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "Platform Dependencies: '### Queues' out of the kinds' order" in out


def test_a_kind_after_another_service_fails_strict(check):
    service = "### Action Center\n\n| Resource | Used by | Purpose |\n|---|---|---|\n| Approvals | step 9 | the approver's task |\n\n"
    rc, out = check(COMPONENT.replace("### Triggers\n", service + "### Triggers\n", 1), profile="strict")
    assert rc == 1
    assert "Platform Dependencies: '### Triggers' after '### Action Center'" in out


def test_platform_dependencies_with_neither_tables_nor_stub_fails_strict(check):
    pd = platform_dependencies(COMPONENT)
    rc, out = check(COMPONENT.replace(pd, "## Platform Dependencies\n\nSome resources.\n\n", 1), profile="strict")
    assert rc == 1
    assert "Platform Dependencies: neither a table per kind nor the stub line" in out
    stub = COMPONENT.replace(pd, "## Platform Dependencies\n\nNo Orchestrator or Integration Service resources required.\n\n", 1)
    assert "Platform Dependencies: neither a table per kind" not in check(stub, profile="strict")[1]


DF_HEADER = "| Object | Source of record | Fields | Links | Written by | Read by | Existing |\n|---|---|---|---|---|---|---|\n"
DF_HEADER_EARLIER = "| Entity | Fields | Written by | Read by |\n|---|---|---|---|\n"


def with_entities(text, rows, header=DF_HEADER, heading="Data model objects"):
    table = f"### {heading}\n\n" + header + "".join(rows) + "\n"
    return text.replace("### Triggers\n", table + "### Triggers\n", 1)


NATIVE = "| Requisition | UiPath | Number: text, Total: number | Requisition.Supplier → Supplier (to-one) | step 3 | step 5 | — |\n"
FEDERATED = "| Supplier | SAP S/4HANA | Name: text | — | — | step 3 | — |\n"


def test_a_native_and_a_federated_entity_pass_strict(check):
    out = check(with_entities(COMPONENT, [NATIVE, FEDERATED]), profile="strict")[1]
    assert "Data model objects" not in out


def test_entities_in_the_earlier_columns_pass_strict(check):
    text = with_entities(COMPONENT, ["| Requisition | Number: text | step 3 | step 5 |\n"],
                         header="| Entity | Fields | Written by | Read by |\n|---|---|---|---|\n")
    assert "Data model objects" not in check(text, profile="strict")[1]


def test_the_earlier_heading_and_its_four_columns_still_pass_strict(check):
    text = with_entities(COMPONENT, ["| Requisition | Number: text | step 3 | step 5 |\n"],
                         header=DF_HEADER_EARLIER, heading="Data Fabric entities")
    out = check(text, profile="strict")[1]
    assert "Data model objects" not in out
    assert "Platform Dependencies" not in out


def test_an_existing_cell_names_one_entity_or_reads_a_dash(check):
    reused = "| Requisition | UiPath | Number: text | — | step 3 | step 5 | Requisition |\n"
    assert "Data model objects" not in check(with_entities(COMPONENT, [reused, FEDERATED]), profile="strict")[1]
    marked = "| Requisition | UiPath | Number: text | — | step 3 | step 5 | reuse Requisition |\n"
    rc, out = check(with_entities(COMPONENT, [marked]), profile="strict")
    assert rc == 1
    assert "'Requisition' existing 'reuse Requisition': the cell is '—', or the one name" in out


def test_the_never_shipped_entity_six_columns_fail_strict(check):
    six = "| Entity | Source of record | Fields | Links | Written by | Read by |\n|---|---|---|---|---|---|\n"
    row = "| Requisition | UiPath | Number: text | — | step 3 | step 5 |\n"
    rc, out = check(with_entities(COMPONENT, [row], header=six), profile="strict")
    assert rc == 1
    assert "Data model objects: columns" in out


def test_a_native_source_written_uipath_data_fabric_fails_strict(check):
    row = "| Requisition | UiPath Data Fabric | Number: text | — | step 3 | step 5 | — |\n"
    rc, out = check(with_entities(COMPONENT, [row]), profile="strict")
    assert rc == 1
    assert "'Requisition' source of record 'UiPath Data Fabric': write 'UiPath'" in out


def test_a_connector_paired_with_its_system_passes_strict(check):
    row = "| Approver | Workday REST (Workday) | Name: text | — | — | step 4 | — |\n"
    assert "Data model objects" not in check(with_entities(COMPONENT, [NATIVE, row]), profile="strict")[1]


def test_entities_in_other_columns_fail_strict_only(check):
    text = with_entities(COMPONENT, ["| Requisition | Number: text |\n"], header="| Entity | Fields |\n|---|---|\n")
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "Data model objects: columns" in out


def test_a_row_with_no_source_of_record_or_a_written_federated_row_is_no_finding(check):
    rows = ["| Requisition | — | Number: text | — | step 3 | step 5 | — |\n", "| Supplier | SAP S/4HANA | Name: text | — | step 4 | step 3 | — |\n"]
    assert "Data model objects" not in check(with_entities(COMPONENT, rows), profile="strict")[1]


def with_ontology(text, line, rows=(NATIVE,)):
    return with_entities(text, list(rows)).replace("### Triggers\n", line + "\n\n### Triggers\n", 1)


SCHEMA_REQUISITION = "Ontology(<https://acme.example/ontology/p>\n  Declaration(Class(:Requisition))\n)\n"
SCHEMA_TWO = "Ontology(<https://acme.example/ontology/p>\n  Declaration(Class(:Requisition))\n  Declaration(Class(:Supplier))\n)\n"


def test_an_ontology_line_with_its_files_present_passes_strict(check, tmp_path):
    (tmp_path / "model").mkdir()
    (tmp_path / "model" / "schema.ofn").write_text(SCHEMA_REQUISITION, encoding="utf-8")
    (tmp_path / "model" / "constraints.ttl").write_text("", encoding="utf-8")
    both = with_ontology(COMPONENT, "Ontology: model/schema.ofn · model/constraints.ttl")
    assert "Data model objects" not in check(both, profile="strict")[1]
    assert "Data model objects" not in check(with_ontology(COMPONENT, "Ontology: model/schema.ofn"), profile="strict")[1]


def test_with_an_ontology_line_the_five_columns_without_fields_and_links_pass_strict(check, tmp_path):
    (tmp_path / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    five = "| Object | Source of record | Written by | Read by | Existing |\n|---|---|---|---|---|\n"
    rows = ["| Requisition | UiPath | step 3 | step 5 | — |\n", "| Supplier | SAP S/4HANA | — | step 3 | Supplier |\n"]
    text = with_entities(COMPONENT, rows, header=five).replace("### Triggers\n", "Ontology: schema.ofn\n\n### Triggers\n", 1)
    assert "Data model objects" not in check(text, profile="strict")[1]


def test_an_ontology_line_naming_a_missing_file_fails_strict_only(check, tmp_path):
    (tmp_path / "schema.ofn").write_text("Ontology()", encoding="utf-8")
    text = with_ontology(COMPONENT, "Ontology: schema.ofn · constraints.ttl")
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "'Ontology:' names 'constraints.ttl', which does not exist relative to the genome" in out


def test_a_malformed_ontology_line_fails_strict(check, tmp_path):
    (tmp_path / "schema.owl").write_text("", encoding="utf-8")
    rc, out = check(with_ontology(COMPONENT, "Ontology: schema.owl"), profile="strict")
    assert rc == 1
    assert "'Ontology:' line 'Ontology: schema.owl' is not" in out



def test_with_an_ontology_line_every_class_needs_a_row_and_no_other_row_passes(check, tmp_path):
    (tmp_path / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    rc, out = check(with_ontology(COMPONENT, "Ontology: schema.ofn"), profile="strict")
    assert rc == 1
    assert "no row for the schema's ['Supplier']" in out
    extra = "| Incident | pending | Stage: text | — | step 6 | — | — |\n"
    rc, out = check(with_ontology(COMPONENT, "Ontology: schema.ofn", rows=(NATIVE, FEDERATED, extra)), profile="strict")
    assert rc == 1
    assert "['Incident'] not a class of 'schema.ofn'" in out
    assert "Data model objects" not in check(with_ontology(COMPONENT, "Ontology: schema.ofn", rows=(NATIVE, FEDERATED)), profile="strict")[1]


def test_a_pending_source_reads_pending_alone_or_with_its_inferred_mark(check, tmp_path):
    (tmp_path / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    pending = lambda cell: "| Supplier | " + cell + " | Name: text | — | — | step 3 | — |\n"
    for ok in ("pending", "pending *[Inferred: D3]*"):
        out = check(with_ontology(COMPONENT, "Ontology: schema.ofn", rows=(NATIVE, pending(ok))), profile="strict")[1]
        assert "a pending source reads" not in out, ok
    rc, out = check(with_ontology(COMPONENT, "Ontology: schema.ofn", rows=(NATIVE, pending("pending — proposed Coupa"))), profile="strict")
    assert rc == 1
    assert "'Supplier' source of record 'pending — proposed Coupa': a pending source reads 'pending' alone" in out

# --- Open Decisions: numbers and the forms that name an entry ------------------------------------

USE_HEADER = "| Component | Object | Access | With |\n|---|---|---|---|\n"
USE_WITH = "| Purchase Requisition Entry | Requisition | read | Supplier |\n"
USE_ALONE = "| Purchase Requisition Entry | Requisition | read-write | — |\n"


APPROVER = "| Approver | UiPath | Name: text | — | — | step 3 | — |\n"
SCHEMA_THREE = SCHEMA_TWO.replace("  Declaration(Class(:Supplier))\n", "  Declaration(Class(:Supplier))\n  Declaration(Class(:Approver))\n")


def with_use(text, rows, header=USE_HEADER, line="Ontology: schema.ofn", objects=(NATIVE, FEDERATED)):
    """text with a Data model objects table (two objects unless objects says otherwise), its `Ontology:` line unless line is None, and a Data model use table."""
    base = with_ontology(text, line, rows=objects) if line else with_entities(text, list(objects))
    table = "### Data model use\n\n" + header + "".join(rows) + "\n"
    return base.replace("### Triggers\n", table + "### Triggers\n", 1)


def test_a_data_model_use_table_under_an_ontology_line_passes_strict(check, tmp_path):
    (tmp_path / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    out = check(with_use(COMPONENT, [USE_WITH]), profile="strict")[1]
    assert "Data model use" not in out
    assert "out of the kinds' order" not in out


def test_two_rows_of_one_object_with_different_with_objects_pass_strict(check, tmp_path):
    (tmp_path / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    assert "Data model use" not in check(with_use(COMPONENT, [USE_WITH, USE_ALONE]), profile="strict")[1]


def test_a_data_model_use_table_without_an_ontology_line_fails_strict_only(check):
    text = with_use(COMPONENT, [USE_WITH, USE_ALONE], line=None)
    assert check(text)[0] == 0
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert "Data model use: written only under a Data model objects table with an 'Ontology:' line" in out


def test_a_data_model_use_table_in_other_columns_fails_strict(check, tmp_path):
    (tmp_path / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    header = "| Component | Object | Access | Reads |\n|---|---|---|---|\n"
    rc, out = check(with_use(COMPONENT, ["| Purchase Requisition Entry | Requisition | read | Supplier |\n"], header=header), profile="strict")
    assert rc == 1
    assert "Data model use: columns" in out


def test_a_five_column_table_with_an_extent_fails_strict_on_its_columns(check, tmp_path):
    (tmp_path / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    header = "| Component | Object | Access | Extent | With |\n|---|---|---|---|---|\n"
    rc, out = check(with_use(COMPONENT, ["| Purchase Requisition Entry | Requisition | read | all | Supplier |\n"], header=header), profile="strict")
    assert rc == 1
    assert "Data model use: columns ['component', 'object', 'access', 'extent', 'with'], expected ['component · object · access · with']" in out


@pytest.mark.parametrize("row, finding", [
    ("| Purchase Requisition Entry | Invoice | read | — |\n", "'Invoice' is no row of the Data model objects table"),
    ("| Purchase Requisition Entry | Requisition | reads | — |\n", "access 'reads' is not 'read', 'write' or 'read-write'"),
    ("| Purchase Requisition Entry | Requisition | Read | — |\n", "access 'Read' is not 'read', 'write' or 'read-write'"),
    ("| Purchase Requisition Entry | Requisition | read | Invoice |\n", "With names ['Invoice'], no row of the Data model objects table"),
])
def test_a_data_model_use_row_outside_its_vocabulary_fails_strict(check, tmp_path, row, finding):
    (tmp_path / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    rc, out = check(with_use(COMPONENT, [row]), profile="strict")
    assert rc == 1
    assert finding in out


def test_two_rows_of_one_pattern_fail_strict(check, tmp_path):
    (tmp_path / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    rc, out = check(with_use(COMPONENT, [USE_ALONE, USE_ALONE.replace("read-write", "write")]), profile="strict")
    assert rc == 1
    assert "Data model use: 'Purchase Requisition Entry' on 'Requisition' with With '—' has more than one row; one row per distinct access pattern" in out


@pytest.mark.parametrize("access", ["write", "read-write"])
def test_a_writing_row_with_objects_in_with_fails_strict(check, tmp_path, access):
    (tmp_path / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    rc, out = check(with_use(COMPONENT, [USE_WITH.replace("| read |", f"| {access} |")]), profile="strict")
    assert rc == 1
    assert (f"Data model use: 'Purchase Requisition Entry' on 'Requisition': access '{access}' with With 'Supplier'; a write reads "
            "no other object, so a 'write' or 'read-write' row's With is '—': write a 'read' row for the objects read with it") in out


def test_a_write_and_a_read_with_other_objects_as_two_rows_pass_strict(check, tmp_path):
    (tmp_path / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    rows = [USE_ALONE.replace("read-write", "write"), USE_WITH]
    assert "Data model use" not in check(with_use(COMPONENT, rows), profile="strict")[1]


def test_two_rows_whose_with_sets_differ_only_in_order_fail_strict(check, tmp_path):
    (tmp_path / "schema.ofn").write_text(SCHEMA_THREE, encoding="utf-8")
    rows = ["| Purchase Requisition Entry | Requisition | read | Supplier, Approver |\n",
            "| Purchase Requisition Entry | Requisition | read | Approver, Supplier |\n"]
    rc, out = check(with_use(COMPONENT, rows, objects=(NATIVE, FEDERATED, APPROVER)), profile="strict")
    assert rc == 1
    assert "on 'Requisition' with With 'Approver, Supplier' has more than one row" in out


def test_an_inferred_mark_on_the_with_cell_leaves_it_readable(check, tmp_path):
    (tmp_path / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    for marked in (USE_WITH.replace("| Supplier |", "| Supplier *[Inferred: D1]* |"), USE_ALONE.replace("| — |", "| — *[Inferred: D1]* |")):
        assert "Data model use" not in check(with_use(COMPONENT, [marked]), profile="strict")[1], marked


def use_in_process(rows, read_by="Invoice Extraction and Matching", supplier_read_by=None, supplier_written_by="—", written_by="—"):
    """A transform adding to the process example a Data model objects table (Requisition, and Supplier when
    supplier_read_by is given), its `Ontology:` line and a Data model use table."""
    supplier = f"| Supplier | SAP S/4HANA | {supplier_written_by} | {supplier_read_by} | — |\n" if supplier_read_by else ""
    objects = ("### Data model objects\n\n| Object | Source of record | Written by | Read by | Existing |\n|---|---|---|---|---|\n"
               f"| Requisition | UiPath | {written_by} | {read_by} | — |\n{supplier}\nOntology: schema.ofn\n\n")
    use = "### Data model use\n\n" + USE_HEADER + "".join(rows) + "\n"
    return lambda text: text.replace("### Triggers\n", objects + use + "### Triggers\n", 1)


def test_a_process_data_model_use_table_naming_its_components_passes_strict(process_tree, check_process):
    (process_tree.parent / "schema.ofn").write_text(SCHEMA_REQUISITION, encoding="utf-8")
    row = "| Invoice Extraction and Matching | Requisition | read | — |\n"
    assert "Data model use" not in check_process(profile="strict", transform=use_in_process([row]))[1]


def test_a_process_component_named_in_read_by_and_only_in_a_with_passes_strict(process_tree, check_process):
    (process_tree.parent / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    row = "| Invoice Extraction and Matching | Requisition | read | Supplier |\n"
    transform = use_in_process([row], supplier_read_by="Invoice Extraction and Matching")
    assert "Data model use" not in check_process(profile="strict", transform=transform)[1]


def test_a_process_with_object_whose_read_by_misses_the_component_fails_strict(process_tree, check_process):
    (process_tree.parent / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    row = "| Invoice Extraction and Matching | Requisition | read | Supplier |\n"
    rc, out = check_process(profile="strict", transform=use_in_process([row], supplier_read_by="Exception Triage Agent"))
    assert rc == 1
    assert "With names 'Supplier', but its Read by does not name the component; an object of With is read" in out


def test_a_process_data_model_use_row_naming_no_component_fails_strict(process_tree, check_process):
    (process_tree.parent / "schema.ofn").write_text(SCHEMA_REQUISITION, encoding="utf-8")
    rc, out = check_process(profile="strict", transform=use_in_process(["| Mailroom | Requisition | read | — |\n"]))
    assert rc == 1
    assert "'Mailroom' is no component of the Components table" in out


def test_a_process_data_model_use_row_must_match_written_by_and_read_by(process_tree, check_process):
    (process_tree.parent / "schema.ofn").write_text(SCHEMA_REQUISITION, encoding="utf-8")
    row = "| Invoice Extraction and Matching | Requisition | read-write | — |\n"
    rc, out = check_process(profile="strict", transform=use_in_process([row]))
    assert rc == 1
    assert "access 'read-write', but the object's Written by does not name the component" in out
    assert "the object's Read by does not name the component" not in out


def test_a_data_model_use_table_with_no_rows_fails_strict(check, tmp_path):
    (tmp_path / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    rc, out = check(with_use(COMPONENT, []), profile="strict")
    assert rc == 1
    assert "Data model use: no rows; delete the heading, or write one row per component per distinct access pattern" in out


def test_a_data_model_use_row_of_other_than_four_cells_fails_strict(check, tmp_path):
    (tmp_path / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    rc, out = check(with_use(COMPONENT, ["| Purchase Requisition Entry | Requisition | read | all | — |\n"]), profile="strict")
    assert rc == 1
    assert "has 5 cells, expected 4" in out


@pytest.mark.parametrize("cell", ["| Purchase Requisition Entry |", "| Requisition |", "| read |"])
def test_an_inferred_mark_off_the_with_cell_fails_strict(check, tmp_path, cell):
    (tmp_path / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    marked = USE_WITH.replace(cell, cell[:-2] + " *[Inferred: D1]* |", 1)
    rc, out = check(with_use(COMPONENT, [marked]), profile="strict")
    assert rc == 1
    assert "an *[Inferred]* mark goes on the With cell only" in out
    assert "is no row of the Data model objects table" not in out


@pytest.mark.parametrize("mark", ["*[Inferred: CQ1]*", "*[Inferred: process D1]*"])
def test_a_with_mark_naming_anything_but_an_open_decision_fails_strict(check, tmp_path, mark):
    (tmp_path / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    marked = USE_WITH.replace("| Supplier |", f"| Supplier {mark} |")
    rc, out = check(with_use(COMPONENT, [marked]), profile="strict")
    assert rc == 1
    assert "the With cell's mark names an Open Decisions entry, *[Inferred: D<n>]*" in out


def test_a_component_genomes_rows_name_its_own_component(check, tmp_path):
    (tmp_path / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    other = USE_ALONE.replace("| Purchase Requisition Entry |", "| Mailroom |")
    rc, out = check(with_use(COMPONENT, [other]), profile="strict")
    assert rc == 1
    assert "a component genome's rows name its own component, 'Purchase Requisition Entry'" in out


def test_a_component_genome_of_a_process_carries_no_data_model_use_table(check, tmp_path):
    (tmp_path / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    part = with_use(COMPONENT, [USE_WITH, USE_ALONE]).replace("## Overview", "> Part of: [Procure to Pay](../procure-to-pay-genome.md)\n\n## Overview", 1)
    out = check(part, profile="strict")[1]
    assert "Data model use: a component genome of a process carries no Data model use table" in out


def test_a_process_data_model_use_row_is_matched_on_the_whole_component_name(process_tree, check_process):
    (process_tree.parent / "schema.ofn").write_text(SCHEMA_REQUISITION, encoding="utf-8")
    row = "| Invoice Extraction and Matching | Requisition | read | — |\n"
    rc, out = check_process(profile="strict", transform=use_in_process([row], read_by="Invoice Extraction and Matching v2"))
    assert rc == 1
    assert "access 'read', but the object's Read by does not name the component" in out


def test_a_process_component_named_in_read_by_needs_its_row(process_tree, check_process):
    (process_tree.parent / "schema.ofn").write_text(SCHEMA_REQUISITION, encoding="utf-8")
    row = "| Invoice Extraction and Matching | Requisition | read | — |\n"
    rc, out = check_process(profile="strict", transform=use_in_process([row], read_by="Invoice Extraction and Matching, Exception Triage Agent"))
    assert rc == 1
    assert ("'Exception Triage Agent' is named in the Read by of 'Requisition' and has no 'read' or 'read-write' row starting at it "
            "and does not name it in a With; a 'write' row does not read") in out


def test_a_process_reader_whose_only_row_writes_fails_strict(process_tree, check_process):
    (process_tree.parent / "schema.ofn").write_text(SCHEMA_REQUISITION, encoding="utf-8")
    row = "| Invoice Extraction and Matching | Requisition | write | — |\n"
    rc, out = check_process(profile="strict", transform=use_in_process([row], written_by="Invoice Extraction and Matching"))
    assert rc == 1
    assert "'Invoice Extraction and Matching' is named in the Read by of 'Requisition' and has no 'read' or 'read-write' row starting at it" in out
    assert "is named in the Written by of 'Requisition'" not in out


def test_a_with_naming_its_own_object_fails_strict(check, tmp_path):
    (tmp_path / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    rc, out = check(with_use(COMPONENT, ["| Purchase Requisition Entry | Requisition | read | Requisition, Supplier |\n"]), profile="strict")
    assert rc == 1
    assert "Data model use: 'Purchase Requisition Entry' on 'Requisition': With names the Object 'Requisition'; an object of With is another object" in out


def test_a_process_component_named_in_written_by_and_only_in_a_with_fails_strict(process_tree, check_process):
    (process_tree.parent / "schema.ofn").write_text(SCHEMA_TWO, encoding="utf-8")
    row = "| Invoice Extraction and Matching | Requisition | read | Supplier |\n"
    transform = use_in_process([row], supplier_read_by="Invoice Extraction and Matching", supplier_written_by="Invoice Extraction and Matching")
    rc, out = check_process(profile="strict", transform=transform)
    assert rc == 1
    assert ("Data model use: 'Invoice Extraction and Matching' is named in the Written by of 'Supplier' and has no 'write' or "
            "'read-write' row starting at it; an object of With is read, never written") in out
    assert "is named in the Read by of 'Supplier'" not in out


def test_a_repeated_entry_number_fails_strict(check):
    od = open_decisions(COMPONENT)
    last = re.findall(r"^\d+\. [^\n]*$", od, re.M)[-1]
    rc, out = check(COMPONENT.replace(last, last + "\n" + last, 1), profile="strict")
    assert rc == 1
    assert f"Open Decisions: entry {last.split('.')[0]} appears more than once" in out


def test_a_cell_reference_names_no_entry(check):
    od = open_decisions(COMPONENT)
    n = int(re.findall(r"^(\d+)\. ", od, re.M)[-1]) + 1
    extra = f"{n}. Who reads the run summary? (reading; answered by: whoever knows the process; reading: the finance team) — step 13\n"
    text = COMPONENT.replace(od, od.rstrip("\n") + "\n" + extra + "\n", 1).replace("## Interface", f"The totals go to cell D{n} of the summary sheet.\n\n## Interface", 1)
    rc, out = check(text, profile="strict")
    assert rc == 1
    assert f"Open Decisions entry {n} is named nowhere in the genome" in out


def test_a_mark_naming_a_missing_configuration_question_fails_strict(check):
    rc, out = check(COMPONENT.replace("## Interface", "A value read at start *[Inferred: CQ99]*.\n\n## Interface", 1), profile="strict")
    assert rc == 1
    assert "*[Inferred: CQ99]* names Configuration Question 99, which this genome does not have" in out


def test_a_defect_ruling_naming_a_missing_configuration_question_fails_strict(check):
    defect = "**Source defect:** the path starts with one backslash. Evident intent: the share's path (ruling open: CQ{n})."
    rc, out = check(COMPONENT.replace("## Interface", defect.format(n=99) + "\n\n## Interface", 1), profile="strict")
    assert rc == 1
    assert "(ruling open: CQ99) names Configuration Question 99, which this genome does not have" in out
    assert "(ruling open: CQ1) names" not in check(COMPONENT.replace("## Interface", defect.format(n=1) + "\n\n## Interface", 1), profile="strict")[1]


def test_a_process_defect_index_may_name_a_components_configuration_question(check_process):
    row = "| Tracker path with one leading backslash | 2 Step 12 | source value (ruling open: CQ99) |\n\n## Transactional Shape"
    rc, out = check_process(profile="strict", transform=lambda text: text.replace("## Transactional Shape", row, 1))
    assert "(ruling open: CQ99) names" not in out


def test_a_process_mark_naming_a_missing_process_entry_fails_strict(process_tree, check_process):
    target = process_tree.parent / PROCESS_DIR.name / "invoice-extraction-genome.md"
    text = target.read_text(encoding="utf-8")
    target.write_text(text.replace("## Interface", "A value the process decides *[Inferred: process D9]*.\n\n## Interface", 1), encoding="utf-8")
    rc, out = check_process(profile="strict")
    assert rc == 1
    assert "*[Inferred: process D9]* names entry 9, which the process genome's Open Decisions does not have" in out


SPLIT_ONLY = "a dispatcher and a performer alone are ONE uipath-rpa component"


def two_rpa_rows(text):
    """the process example's Components table cut to a dispatcher and a performer"""
    rows = re.findall(r"^\| [123] \|.*$", text, flags=re.M)
    text = text.replace(rows[0], "| 1 | Invoice Dispatcher | RPA process | `uipath-rpa` | [invoice-orchestration-genome.md](invoice-processing-genome/invoice-orchestration-genome.md) | Queues one item per invoice |")
    text = text.replace(rows[1], "| 2 | Invoice Performer | RPA process | `uipath-rpa` | [invoice-extraction-genome.md](invoice-processing-genome/invoice-extraction-genome.md) | Works one queue item |")
    return text.replace(rows[2] + "\n", "")


def test_process_genome_of_a_dispatcher_and_performer_alone_fails_strict_only(check_process):
    assert SPLIT_ONLY not in check_process(transform=two_rpa_rows)[1]
    rc, out = check_process(profile="strict")
    assert rc == 1
    assert SPLIT_ONLY in out


def test_extracted_process_genome_of_a_dispatcher_and_performer_alone_passes(check_process):
    source_map = "\n## Source Map\n\n| Row | Value |\n|---|---|\n| Source framework | UiPath |\n"
    assert SPLIT_ONLY not in check_process(profile="strict", transform=lambda t: two_rpa_rows(t) + source_map)[1]


def test_process_example_has_no_dispatcher_performer_finding(check_process):
    assert SPLIT_ONLY not in check_process(profile="strict")[1]


BUILD_ASSUMPTIONS = (
    "## Build Assumptions\n\n| ID | Capability | Confirmed By | Relied On By | If It Does Not Hold |\n|---|---|---|---|---|\n"
    "| A1 | The flow reads an XLSX attachment | uipath-maestro-flow | step 2 | a coded function reads it |\n"
)
ASSUMED = "1. Can the flow read an XLSX attachment? (run behaviour; answered by: uipath-maestro-flow, at build, before the steps that rely on it; Builds now: as designed; instead: a coded function reads it) — SDD Build Assumption A1{of}\n"
NOT_ASSUMED = "Build Assumption A1 of"


def assuming(tmp_path, text, solution=False):
    """text with a Designed in: line linking an SDD, or a solution root and its child, whose table holds row A1."""
    sdd = tmp_path / "x-sdd.md"
    if solution:
        sdd = tmp_path / "x-solution-sdd.md"
        sdd.write_text("# SDD\n\n| **Project SDD role** | root |\n\n| Project | SDD |\n|---|---|\n| Child | child-sdd.md |\n", encoding="utf-8")
        (tmp_path / "child-sdd.md").write_text("# Child SDD\n\n" + BUILD_ASSUMPTIONS, encoding="utf-8")
    else:
        sdd.write_text("# SDD\n\n" + BUILD_ASSUMPTIONS, encoding="utf-8")
    return designed_in(text, f"> Designed in: [Design]({sdd.name}) · sdd-sha256 {sdd_fingerprint(sdd)}")


def test_a_build_assumption_carried_nowhere_fails_strict(check, tmp_path):
    rc, out = check(assuming(tmp_path, with_decisions(COMPONENT, "No open decisions.\n")), profile="strict")
    assert rc == 1
    assert f"{NOT_ASSUMED} x-sdd.md has no Open Decisions entry" in out


def test_a_build_assumption_carried_as_an_entry_passes(check, tmp_path):
    out = check(assuming(tmp_path, with_decisions(COMPONENT, ASSUMED.format(of=""))), profile="strict")[1]
    assert NOT_ASSUMED not in out


def test_a_decided_build_assumption_still_counts_as_carried(check, tmp_path):
    decided = "1. Can the flow read an XLSX attachment? (decided 2026-11-26: yes, confirmed by uipath-maestro-flow) — SDD Build Assumption A1\n"
    out = check(assuming(tmp_path, with_decisions(COMPONENT, decided)), profile="strict")[1]
    assert NOT_ASSUMED not in out


def test_a_child_sdds_build_assumption_carried_nowhere_fails_strict(check, tmp_path):
    rc, out = check(assuming(tmp_path, with_decisions(COMPONENT, "No open decisions.\n"), solution=True), profile="strict")
    assert rc == 1
    assert f"{NOT_ASSUMED} child-sdd.md has no Open Decisions entry: write one ending '— SDD Build Assumption A1 of child-sdd.md'" in out


def test_a_child_sdds_build_assumption_needs_the_child_in_its_trailer(check, tmp_path):
    unnamed = check(assuming(tmp_path, with_decisions(COMPONENT, ASSUMED.format(of="")), solution=True), profile="strict")[1]
    assert f"{NOT_ASSUMED} child-sdd.md" in unnamed
    named = check(assuming(tmp_path, with_decisions(COMPONENT, ASSUMED.format(of=" of child-sdd.md")), solution=True), profile="strict")[1]
    assert NOT_ASSUMED not in named
