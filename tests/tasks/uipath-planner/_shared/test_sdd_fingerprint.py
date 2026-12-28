"""Guard: uipath-planner's sdd-fingerprint.mjs CLI prints what its exported sddFingerprint returns.

The planner records an SDD's fingerprint on a genome's `Designed in:` line with the CLI; check-genome.mjs
imports sddFingerprint to fail a genome whose SDD changed. This test fails the moment the two disagree.

    python3 -m pytest tests/tasks/uipath-planner/_shared/test_sdd_fingerprint.py
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[4]
PLANNER = REPO / "skills" / "uipath-planner" / "scripts" / "sdd-fingerprint.mjs"

SDDS = {
    "lf": "# SDD\n\n## Planner Handoff\n\n| **Status** | ready |\n| **Tasks file** | `x-tasks.md` (written by `plan`) |\n",
    "crlf-bom-genome-row": "﻿# SDD\r\n\r\n| **Status** | ready |\r\n| **Genome** | `x-genome.md` |\r\n## 1. Overview\r\n",
    "no-handoff": "# SDD\n\nBody only.\n",
}


def planner(path: Path) -> str:
    return subprocess.run(["node", str(PLANNER), str(path)], capture_output=True, text=True, check=True).stdout.strip()


def checker(path: Path) -> str:
    """The exported function's result, or 'error: <message>' when it throws."""
    script = (f"import {{ sddFingerprint }} from {json.dumps(PLANNER.as_uri())};"
              f"try {{ process.stdout.write(sddFingerprint({json.dumps(str(path))})); }}"
              f"catch (e) {{ process.stdout.write(`error: ${{e.message}}`); }}")
    return subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True).stdout


@pytest.mark.parametrize("name", SDDS)
def test_cli_and_exported_function_agree(tmp_path, name):
    sdd = tmp_path / f"{name}.md"
    sdd.write_bytes(SDDS[name].encode("utf-8"))
    assert planner(sdd) == checker(sdd)


def test_late_handoff_rows_leave_the_fingerprint_unchanged(tmp_path):
    sdd = tmp_path / "x-sdd.md"
    sdd.write_text("# SDD\n\n| **Status** | ready |\n", encoding="utf-8")
    before = planner(sdd)
    sdd.write_text("# SDD\n\n| **Status** | ready |\n| **Tasks file** | `x-tasks.md` |\n| **Genome** | `x-genome.md` |\n", encoding="utf-8")
    assert planner(sdd) == before


def test_the_data_models_fields_and_links_listing_leaves_the_fingerprint_unchanged(tmp_path):
    # the listing is a copy of the model, written again when the model changes: the design did not change
    def sdd(listing_row, source="UiPath"):
        return ("# SDD\n\n### Data model\n\nOntology: schema.ofn\n\n| Object | Source of record | Written by | Read by | Existing |\n"
                f"|---|---|---|---|---|\n| Order | {source} | Intake | Billing | — |\n\nFields and links, copied from the model; the build reads the model:\n\n"
                f"| Object | Fields | Links |\n|---|---|---|\n{listing_row}\nLifecycle: *not modelled*\n")

    path = tmp_path / "x-sdd.md"
    path.write_text(sdd("| Order | number: xsd:string | — |\n"), encoding="utf-8")
    before = planner(path)
    path.write_text(sdd("| Order | number: xsd:string (required), total: xsd:decimal | customer → Customer (to-one) |\n"), encoding="utf-8")
    assert planner(path) == before
    path.write_text(sdd("| Order | number: xsd:string | — |\n", source="Salesforce"), encoding="utf-8")
    assert planner(path) != before


def test_the_entities_copied_from_the_entity_set_leave_the_fingerprint_unchanged(tmp_path):
    # the build fills `### Data Fabric entities` after the SDD is agreed: the table is a copy of the created entity set
    def sdd(entities, reader="Billing"):
        return ("# SDD\n\n### Data model\n\nOntology: schema.ofn\n\n| Object | Read by |\n|---|---|\n"
                f"| Order | {reader} |\n\n### Data Fabric entities\n\n{entities}\n---\n\n## 6. People and Human Tasks\n\nNone.\n")

    path = tmp_path / "x-sdd.md"
    path.write_text(sdd("Entities: written once the entity set is created.\n"), encoding="utf-8")
    before = planner(path)
    copied = ("| Object | Entities | Fields covered |\n|---|---|---|\n"
              "| Order | Order (native): OrderNumber | 1 of 2 (not covered: total) |\n| Line | — | 0 of 1 |\n")
    path.write_text(sdd(copied), encoding="utf-8")
    assert planner(path) == before
    # a rerun of the build covers more: still a copy
    path.write_text(sdd(copied.replace("OrderNumber | 1 of 2 (not covered: total)", "OrderNumber, Total | 2 of 2")), encoding="utf-8")
    assert planner(path) == before
    # who reads an object is the design: a change there is a change to the SDD
    path.write_text(sdd(copied, reader="Intake"), encoding="utf-8")
    assert planner(path) != before
    # and so is the text after the section
    path.write_text(sdd(copied).replace("None.", "One approval."), encoding="utf-8")
    assert planner(path) != before


def test_a_table_of_the_listings_header_outside_the_data_model_is_part_of_the_fingerprint(tmp_path):
    # only the listing under `### Data model` is a copy of the model: the same header elsewhere, or with one more
    # column, is design
    def sdd(row, extra="", section="## 6. Decisions"):
        return (f"# SDD\n\n### Data model\n\nOntology: schema.ofn\n\n{extra}{section}\n\n"
                f"| Object | Fields | Links |\n|---|---|---|\n{row}\nEnd.\n")

    path = tmp_path / "x-sdd.md"
    path.write_text(sdd("| Order | number | — |\n"), encoding="utf-8")
    before = planner(path)
    path.write_text(sdd("| Order | number, total | — |\n"), encoding="utf-8")
    assert planner(path) != before
    wide = "| Object | Fields | Links | Owner |\n|---|---|---|---|\n{row}\n"
    path.write_text(sdd("| Order | number | — |\n", extra=wide.format(row="| Order | number | — | Intake |")), encoding="utf-8")
    before = planner(path)
    path.write_text(sdd("| Order | number | — |\n", extra=wide.format(row="| Order | number | — | Billing |")), encoding="utf-8")
    assert planner(path) != before


def test_entity_lines_outside_their_section_are_part_of_the_fingerprint(tmp_path):
    def sdd(fields):
        return ("# SDD\n\n### Data Fabric entities\n\nEntities: written once the entity set is created.\n\n"
                f"## 6. Decisions\n\n| Object | Entities | Fields covered |\n|---|---|---|\n| Order | Order (native): {fields} | 1 of 1 |\n")

    path = tmp_path / "x-sdd.md"
    path.write_text(sdd("OrderNumber"), encoding="utf-8")
    before = planner(path)
    path.write_text(sdd("OrderNumber, Total"), encoding="utf-8")
    assert planner(path) != before


@pytest.mark.parametrize("pending", [
    "Entities: written once the entity set is created.\n\n",
    "Entities: written once the entity set is created.\n",
    "   Entities: written once the entity set is created.\n",
    "\nEntities: written once the entity set is created.\n\n\n",
])
def test_recording_the_entities_keeps_the_fingerprint_however_the_pending_line_was_spaced(tmp_path, pending):
    recorded = "| Object | Entities | Fields covered |\n|---|---|---|\n| Order | Order (native): OrderNumber | 1 of 1 |\n| Line | — | 0 of 1 |\n\n"
    sdd = "# SDD\n\n### Data Fabric entities\n\n{body}---\n\n## 6. People and Human Tasks\n\nNone.\n"
    path = tmp_path / "x-sdd.md"
    path.write_text(sdd.format(body=pending), encoding="utf-8")
    before = planner(path)
    path.write_text(sdd.format(body=recorded), encoding="utf-8")
    assert planner(path) == before
    # a line of the section that the print does not write is design
    path.write_text(sdd.format(body=recorded + "Reviewed by the data owner.\n\n"), encoding="utf-8")
    assert planner(path) != before


def test_a_project_sdds_objects_and_its_pointer_to_the_overview_are_part_of_the_fingerprint(tmp_path):
    # a solution's project SDD holds no entity table: its two lines are written at design, and the build never writes them
    def sdd(access="reads", pointer="Entities: see the solution overview SDD."):
        return f"# SDD\n\n### Data Fabric entities\n\nObjects used: Order ({access})\n\n{pointer}\n\n---\n\n## 6. People and Human Tasks\n\nNone.\n"

    path = tmp_path / "x-sdd.md"
    path.write_text(sdd(), encoding="utf-8")
    before = planner(path)
    path.write_text(sdd(access="reads, writes"), encoding="utf-8")
    assert planner(path) != before
    path.write_text(sdd(pointer="Entities: see the overview."), encoding="utf-8")
    assert planner(path) != before


def test_a_section_of_that_name_the_planner_did_not_write_is_hashed_as_it_stands(tmp_path):
    # an SDD written before `### Data Fabric entities` was the planner's may hold a section of that name of its own, with
    # neither the pending line nor the entity table: its fingerprint stays the one its genome recorded, the sha256 of
    # the SDD as it stands, blank lines included
    text = ("# SDD\n\n## 5. Data\n\n### Data Fabric entities\n\nThe process stores its invoices in one entity.\n\n"
            "| Entity | Fields |\n|---|---|\n| Invoice | Number, Total |\n\n## 6. People and Human Tasks\n\nNone.\n")
    path = tmp_path / "x-sdd.md"
    path.write_text(text, encoding="utf-8")
    assert planner(path) == checker(path) == hashlib.sha256(text.encode("utf-8")).hexdigest()
    closer = text.replace("one entity.\n\n", "one entity.\n")
    path.write_text(closer, encoding="utf-8")
    assert planner(path) == hashlib.sha256(closer.encode("utf-8")).hexdigest()
    # a solution's project SDD holds neither as well: the build never writes it, and it is hashed as it stands too
    project = "# SDD\n\n### Data Fabric entities\n\nObjects used: Order (reads)\n\nEntities: see the solution overview SDD.\n\n## 6. Decisions\n\nNone.\n"
    path.write_text(project, encoding="utf-8")
    assert planner(path) == hashlib.sha256(project.encode("utf-8")).hexdigest()


def test_unreadable_sdd_is_a_usage_error(tmp_path):
    r = subprocess.run(["node", str(PLANNER), str(tmp_path / "missing.md")], capture_output=True, text=True)
    assert r.returncode == 1 and "cannot read" in r.stderr


ROOT_SDD = """# Claims Solution SDD

## Planner Handoff

| **Status** | ready |
| **SDD scope** | solution |
| **Solution root SDD** | `claims-solution-sdd.md` |
| **Project SDD role** | root |

## Per-Project SDD Index

| SDD | Scope |
|---|---|
| [Intake](projects/intake-sdd.md) | reads the claims |
| `review-sdd.md` | reviews them |
| [Intake again](projects/intake-sdd.md#overview) | listed twice |
| dispatch-sdd.md | dispatches them |
"""


def solution(tmp_path: Path) -> Path:
    (tmp_path / "projects").mkdir()
    (tmp_path / "projects" / "intake-sdd.md").write_text("# Intake\n\n| **Project SDD role** | child |\n", encoding="utf-8")
    (tmp_path / "review-sdd.md").write_text("# Review\r\n\r\n| **Project SDD role** | child |\r\n", encoding="utf-8", newline="")
    (tmp_path / "dispatch-sdd.md").write_text("# Dispatch\n\n| **Project SDD role** | child |\n", encoding="utf-8")
    root = tmp_path / "claims-solution-sdd.md"
    root.write_text(ROOT_SDD, encoding="utf-8")
    return root


def test_solution_fingerprint_covers_every_child_in_order(tmp_path):
    root = solution(tmp_path)
    fingerprint = planner(root)
    assert fingerprint == checker(root)
    texts = [root, tmp_path / "projects" / "intake-sdd.md", tmp_path / "review-sdd.md", tmp_path / "dispatch-sdd.md"]
    expected = hashlib.sha256(b"".join(p.read_bytes().replace(b"\r\n", b"\n") for p in texts)).hexdigest()
    assert fingerprint == expected


def test_a_child_change_changes_the_solution_fingerprint_and_the_genome_row_does_not(tmp_path):
    root = solution(tmp_path)
    before = planner(root)
    root.write_text(ROOT_SDD.replace("| **Project SDD role** | root |\n", "| **Project SDD role** | root |\n| **Genome** | `claims-genome.md` |\n"), encoding="utf-8")
    assert planner(root) == checker(root) == before
    (tmp_path / "review-sdd.md").write_text("# Review\n\nRevised.\n", encoding="utf-8")
    assert planner(root) == checker(root) != before


def test_a_change_to_a_child_listed_by_bare_filename_changes_the_solution_fingerprint(tmp_path):
    root = solution(tmp_path)
    before = planner(root)
    (tmp_path / "dispatch-sdd.md").write_text("# Dispatch\n\nRevised.\n", encoding="utf-8")
    assert planner(root) == checker(root) != before


def test_a_missing_child_leaves_the_solution_fingerprint_uncomputed(tmp_path):
    root = solution(tmp_path)
    (tmp_path / "review-sdd.md").unlink()
    r = subprocess.run(["node", str(PLANNER), str(root)], capture_output=True, text=True)
    assert r.returncode == 1 and "child SDD" in r.stderr and "review-sdd.md" in r.stderr
    assert checker(root).startswith("error: cannot read child SDD") and "review-sdd.md" in checker(root)


def test_importing_the_script_prints_nothing(tmp_path):
    script = f"import {{ sddFingerprint }} from {json.dumps(PLANNER.as_uri())};"
    r = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    assert r.stdout == r.stderr == ""


def test_the_open_questions_leave_the_fingerprint_unchanged(tmp_path):
    sdd = tmp_path / "x-sdd.md"
    sdd.write_text("# SDD\n\n| **Status** | ready |\n\n## Recommended Scope\n\nRPA\n\n## Table of Contents\n", encoding="utf-8")
    before = planner(sdd)
    sdd.write_text("# SDD\n\n| **Status** | ready |\n\n## Recommended Scope\n\nRPA\n\n## Action Required — SME Review Items\n\n**D1. Which mailbox?**\n- **Change:** ops@\n\n## Table of Contents\n", encoding="utf-8")
    assert planner(sdd) == before


def genome_cli(path: Path) -> str:
    return subprocess.run(["node", str(PLANNER), "--genome", str(path)], capture_output=True, text=True, check=True).stdout.strip()


def test_a_process_genome_fingerprint_covers_its_components(tmp_path):
    (tmp_path / "p-genome").mkdir()
    component = tmp_path / "p-genome" / "c-genome.md"
    component.write_text("# Genome: C\n", encoding="utf-8")
    process = tmp_path / "p-genome.md"
    process.write_text("# Genome: P\n\n## Components\n\n| # | Component | Genome |\n|---|---|---|\n| 1 | C | [c](p-genome/c-genome.md) |\n\n## Process Map\n", encoding="utf-8")
    before = genome_cli(process)
    script = (f"import {{ genomeFingerprint }} from {json.dumps(PLANNER.as_uri())};"
              f"process.stdout.write(genomeFingerprint({json.dumps(str(process))}));")
    assert subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True).stdout == before
    component.write_text("# Genome: C\n\nchanged\n", encoding="utf-8")
    assert genome_cli(process) != before
