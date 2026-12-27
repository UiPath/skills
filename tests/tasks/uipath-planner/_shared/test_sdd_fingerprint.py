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


STATUS = "| Status | |\n|---|---|\n| Approved | {} |\n| Built | {} |\n\n"
RECORD = "## Record of the Build\n\n{}\n\n"


def genome_text(approved: str, built: str, record: str, rule: str = "Above 5000 an approval is needed.") -> str:
    return ("# Genome: P\n\n" + STATUS.format(approved, built) + f"## Business Rules\n\n- {rule} (BR-01)\n\n"
            + RECORD.format(record) + "## Source Map\n\nNone.\n")


def test_what_the_build_records_leaves_a_genome_fingerprint_unchanged_and_a_rule_does_not(tmp_path):
    genome = tmp_path / "p-genome.md"
    genome.write_text(genome_text("not yet", "not yet", "Not built yet."), encoding="utf-8")
    before = genome_cli(genome)
    genome.write_text(genome_text("2026-12-01 by the process owner", "2026-12-02, 1.0.0", "| 1 | `P/Main.xaml` | — |"), encoding="utf-8")
    assert genome_cli(genome) == before
    genome.write_text(genome_text("not yet", "not yet", "Not built yet.", "Above 9000 an approval is needed."), encoding="utf-8")
    assert genome_cli(genome) != before


def test_a_table_of_an_items_statuses_is_part_of_a_genome_fingerprint(tmp_path):
    genome = tmp_path / "p-genome.md"
    rows = "# Genome: P\n\n## Business Rules\n\n| Status | Meaning |\n|---|---|\n| Held | {} |\n"
    genome.write_text(rows.format("waits for the buyer"), encoding="utf-8")
    before = genome_cli(genome)
    genome.write_text(rows.format("waits for the supplier"), encoding="utf-8")
    assert genome_cli(genome) != before
