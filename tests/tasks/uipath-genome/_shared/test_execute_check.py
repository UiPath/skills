"""Unit tests for execute_check.py: a setting counts only where the project reads it as an asset,
open items count only in the file the open-items guide describes, and a genome counts as unchanged when the
build added to it what it writes there and nothing else.

Run: pytest tests/tasks/uipath-genome/_shared/ -v
"""

import argparse
import json
import sys
import zipfile
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import execute_check  # noqa: E402

NAMES = ["Sales_InputFolder", "Sales_OutputFolder"]
MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"


def workbook(path: Path, sheets: dict[str, list[str]]) -> None:
    """A minimal .xlsx: one sheet per entry, its cells in column A as shared strings."""
    strings = [s for cells in sheets.values() for s in cells]
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook xmlns="{MAIN_NS}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   + "".join(f'<sheet name="{n}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(sheets, 1)) + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + "".join(f'<Relationship Id="rId{i}" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(sheets) + 1)) + "</Relationships>")
        z.writestr("xl/sharedStrings.xml", f'<sst xmlns="{MAIN_NS}">' + "".join(f"<si><t>{s}</t></si>" for s in strings) + "</sst>")
        index = 0
        for i, cells in enumerate(sheets.values(), 1):
            rows = "".join(f'<row r="{r}"><c r="A{r}" t="s"><v>{index + r - 1}</v></c></row>' for r in range(1, len(cells) + 1))
            z.writestr(f"xl/worksheets/sheet{i}.xml", f'<worksheet xmlns="{MAIN_NS}"><sheetData>{rows}</sheetData></worksheet>')
            index += len(cells)


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = tmp_path / "Sales"
    root.mkdir()
    (root / "project.json").write_text(json.dumps({"name": "Sales", "main": "Main.xaml"}), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return root


def settings() -> int:
    return execute_check.cmd_settings(argparse.Namespace(expect=NAMES))


def test_assets_sheet_counts(project):
    (project / "Data").mkdir()
    workbook(project / "Data" / "Config.xlsx", {"Settings": ["Name"], "Assets": ["Name", "Asset", *NAMES]})
    assert settings() == 0


def test_settings_sheet_does_not_count(project):
    (project / "Data").mkdir()
    workbook(project / "Data" / "Config.xlsx", {"Settings": ["Name", *NAMES], "Assets": ["Name", "Asset"]})
    assert settings() == 1


def test_xaml_asset_names_count(project):
    (project / "Main.xaml").write_text(
        '<Activity xmlns:ui="http://schemas.uipath.com/workflow/activities">'
        f'<ui:GetRobotAsset AssetName="&quot;{NAMES[0]}&quot;" DisplayName="Get input folder" />'
        '<ui:GetRobotAsset DisplayName="Get output folder"><ui:GetRobotAsset.AssetName><InArgument x:TypeArguments="x:String">'
        f'<CSharpValue x:TypeArguments="x:String">"{NAMES[1]}"</CSharpValue></InArgument></ui:GetRobotAsset.AssetName></ui:GetRobotAsset>'
        "</Activity>", encoding="utf-8")
    assert settings() == 0


def test_name_beside_an_unrelated_asset_read_does_not_count(project):
    (project / "Main.xaml").write_text(
        '<Activity xmlns:ui="http://schemas.uipath.com/workflow/activities">'
        '<ui:GetRobotAsset AssetName="&quot;Sales_Mailbox&quot;" />'
        f'<ui:LogMessage Message="&quot;{NAMES[0]} {NAMES[1]}&quot;" /></Activity>', encoding="utf-8")
    assert settings() == 1


def test_coded_constant_counts(project):
    (project / "Main.cs").write_text(
        f'const string InputAsset = "{NAMES[0]}";\nvar input = system.GetAsset(InputAsset);\n'
        f'var output = system.GetAsset("{NAMES[1]}");\n', encoding="utf-8")
    assert settings() == 0


def open_items(*flags: str) -> int:
    return execute_check.cmd_open_items(argparse.Namespace(expect=NAMES, sections="--sections" in flags))


def test_open_items_file_counts(project):
    sections = "\n\n".join(execute_check.SECTIONS)
    (project.parent / "sales-open-items.md").write_text(f"# Open items: Sales in production\n\n{sections}\n\n{' '.join(NAMES)}\n", encoding="utf-8")
    assert open_items() == 0
    assert open_items("--sections") == 0


def test_brief_naming_the_tokens_does_not_count(project):
    (project.parent / "migration").mkdir()
    (project.parent / "migration" / "run-brief.md").write_text(f"# Run brief\n\nAssets: {' '.join(NAMES)}\n", encoding="utf-8")
    assert open_items() == 1


def test_open_items_inside_the_project_fail(project):
    (project / "open-items.md").write_text(f"# Open items: Sales\n\n{' '.join(NAMES)}\n", encoding="utf-8")
    assert open_items() == 1


def handoff(*flags: str) -> int:
    return execute_check.cmd_handoff(argparse.Namespace(open_items="--open-items" in flags))


def handoff_folder(parent: Path, readme: str | None = "# Sales: hand-off\n\n## Steps\n\n## Acceptance criteria\n") -> Path:
    folder = parent / "sales-handoff"
    folder.mkdir()
    if readme is not None:
        (folder / "README.md").write_text(readme, encoding="utf-8")
    return folder


def test_handoff_readme_counts(project):
    handoff_folder(project.parent)
    assert handoff() == 0


def test_a_large_rebuilds_completion_report_counts(project):
    handoff_folder(project.parent, "# Sales: hand-off\n\n## Status\n- ok\n\n## Configuration answers\n")
    assert handoff() == 0


@pytest.mark.parametrize("readme", ["# Sales: hand-off\n\n## Steps\n", "# Sales: hand-off\n\n## Status\n\n## Acceptance criteria\n"])
def test_a_readme_that_is_no_record_of_the_build_fails(project, readme):
    handoff_folder(project.parent, readme)
    assert handoff() == 1


def test_a_handoff_without_its_readme_fails(project):
    handoff_folder(project.parent, None)
    assert handoff() == 1


def test_handoff_inside_the_project_fails(project):
    handoff_folder(project)
    assert handoff() == 1


def test_handoff_open_items_inside_it_count(project):
    folder = handoff_folder(project.parent)
    (folder / "open-items.md").write_text(f"# Open items: Sales\n\n{' '.join(NAMES)}\n", encoding="utf-8")
    assert handoff("--open-items") == 0


def test_handoff_open_items_beside_it_fail(project):
    handoff_folder(project.parent)
    (project.parent / "sales-open-items.md").write_text(f"# Open items: Sales\n\n{' '.join(NAMES)}\n", encoding="utf-8")
    assert handoff("--open-items") == 1


def projects(*names: str) -> int:
    return execute_check.cmd_projects(argparse.Namespace(expect=list(names)))


def rpa_project(parent: Path, folder: str, name: str | None = None) -> None:
    (parent / folder).mkdir(parents=True)
    (parent / folder / "project.json").write_text(json.dumps({"name": name or folder, "main": "Main.xaml"}), encoding="utf-8")


def test_named_projects_count_by_folder_or_project_name(project):
    rpa_project(project.parent / "Solution", "Dispatcher")
    rpa_project(project.parent / "Solution", "perf", name="Performer")
    assert projects("Sales", "Dispatcher", "Performer") == 0


def test_a_missing_project_fails(project):
    assert projects("Sales", "Dispatcher") == 1


def test_an_unexpected_project_fails(project):
    rpa_project(project.parent, "Reporter")
    assert projects("Sales") == 1


def test_a_scratch_project_is_not_the_build(project):
    rpa_project(project.parent / "scratch", "Probe")
    assert execute_check.one_project() == project.resolve()
    assert projects("Sales") == 0


GENOME = """# Genome: Note

> Writes a note.

| Status | |
|---|---|
| Approved | 2026-12-01 by the process owner |

## Workflow

1. **Write the note**: one line.

## Decided

| # | Date | Decision | By | Why |
|---|---|---|---|---|
| D1 | 2026-12-01 | A note is replaced. | the process owner | |

## Components

| 1 | Note | RPA process | `uipath-rpa` | 1 | |
"""
D1 = "| D1 | 2026-12-01 | A note is replaced. | the process owner | |\n"
D2 = "| D2 | 2026-12-03 | The folder is made when it is missing. | the build | |\n"
ENTRY = "2. Is a note kept a year? (business outcome; answered by: the process owner; builds now: yes; instead: a month) — step 1, Write the note\n"
ANSWER = "| D2 | 2026-12-03 | A note is kept a year. | the process owner | |\n"


def unchanged(folder: Path, genome: str | None, reference: str = GENOME) -> int:
    (folder / "reference.md").write_bytes(reference.encode("utf-8"))
    if genome is not None:
        (folder / "note-genome.md").write_bytes(genome.encode("utf-8"))
    return execute_check.cmd_genome_unchanged(argparse.Namespace(genome=str(folder / "note-genome.md"), reference=str(folder / "reference.md")))


def swapped(old: str, new: str, text: str = GENOME) -> str:
    assert old in text
    return text.replace(old, new, 1)


def test_a_decision_the_build_took_is_no_change(tmp_path):
    full = swapped(D1, D1 + D2)
    assert unchanged(tmp_path, GENOME) == unchanged(tmp_path, full) == unchanged(tmp_path, full.replace("\n", "\r\n")) == 0


def test_a_genome_holds_nothing_of_the_build(tmp_path, capsys):
    approved = "| Approved | 2026-12-01 by the process owner |\n"
    assert unchanged(tmp_path, swapped(approved, approved + "| Built | 2026-12-03, 1.0.0, `C:/Note` |\n")) == 1
    assert "Status has a row of the build's own: built" in capsys.readouterr().out
    assert unchanged(tmp_path, GENOME + "\n## Record of the Build\n\n| 1 | `Note/Main.xaml` |\n") == 1


@pytest.mark.parametrize("before, after", [("not yet", "2026-12-03 by the process owner"), ("2026-12-01 by the process owner", "2026-12-03 by the process owner"),
                                           ("2026-12-01 by the process owner", "not yet")])
def test_the_build_writes_no_approval(tmp_path, capsys, before, after):
    reference = swapped("| Approved | 2026-12-01 by the process owner |", f"| Approved | {before} |")
    assert unchanged(tmp_path, reference, reference) == 0
    assert unchanged(tmp_path, swapped(f"| Approved | {before} |", f"| Approved | {after} |", reference), reference) == 1
    assert "Approved reads" in capsys.readouterr().out
    assert unchanged(tmp_path, swapped(f"| Approved | {before} |\n", "", reference), reference) == 1


@pytest.mark.parametrize("by", ["the process owner", "the planner", ""])
def test_a_new_decision_that_answers_no_open_question_is_the_builds(tmp_path, capsys, by):
    assert unchanged(tmp_path, swapped(D1, D1 + D2.replace("the build", by))) == 1
    assert "neither the build's nor the answer to an open question" in capsys.readouterr().out


def test_an_answer_to_an_open_question_is_a_persons(tmp_path):
    reference = swapped("one line.\n", "one line. *[Inferred: D2]*\n\n## Open Decisions\n\n" + ENTRY)
    settled = swapped(ENTRY, "No open decisions.\n", swapped(" *[Inferred: D2]*", "", swapped(D1, D1 + ANSWER, reference)))
    assert unchanged(tmp_path, settled, reference) == 0
    assert unchanged(tmp_path, swapped(ANSWER, ANSWER.replace("the process owner", "the planner"), settled), reference) == 1
    assert unchanged(tmp_path, swapped(ANSWER, "", settled), reference) == 1, "an entry goes only with its answer"
    assert unchanged(tmp_path, swapped("No open decisions.", "3. Another?", settled), reference) == 1


ADDED_STATUS = "| Status | |\n|---|---|\n| Written from | the request |\n| Approved | 2026-12-03 by the person who asked for the build |\n\n"
ADDED_SECTIONS = f"\n## Decided\n\n| # | Date | Decision | By | Why |\n|---|---|---|---|---|\n{D2}"


def test_the_build_may_add_what_a_genome_had_no_place_for(tmp_path):
    bare = GENOME[:GENOME.index("## Decided")] + "## Components\n\nx\n"
    bare = bare.replace(bare[bare.index("| Status"):bare.index("## Workflow")], "")
    full = bare.replace("## Workflow", ADDED_STATUS + "## Workflow") + ADDED_SECTIONS
    assert unchanged(tmp_path, bare, bare) == unchanged(tmp_path, full, bare) == 0
    assert unchanged(tmp_path, full.replace(D2, "It replaces a note.\n"), bare) == 1


@pytest.mark.parametrize("fixture", sorted(HERE.parent.glob("*/fixtures/*-genome.md")), ids=lambda p: p.stem)
def test_the_genomes_of_the_build_tasks_pass_unchanged(tmp_path, fixture):
    text = fixture.read_text(encoding="utf-8")
    assert unchanged(tmp_path, text, text) == 0
    assert unchanged(tmp_path, swapped("by the process owner |\n", "by the person who asked for the build |\n", text), text) == 1
    assert unchanged(tmp_path, swapped("## Overview\n", "## Overview\n\nA new line.\n", text), text) == 1


@pytest.mark.parametrize("old, new", [("one line.", "two lines."), ("## Components\n", "## Components\n\nA new line.\n"), (D1, ""), (D1, D1.replace("replaced", "kept")),
                                      ("1. **Write the note**: one line.\n", ""), ("> Writes a note.", "> Writes notes.")])
def test_any_other_change_of_a_genome_fails(tmp_path, capsys, old, new):
    assert unchanged(tmp_path, swapped(old, new)) == 1
    assert "differs from the reference" in capsys.readouterr().out


def test_a_missing_genome_fails(tmp_path):
    assert unchanged(tmp_path, None) == 1


def test_only_a_scratch_project_is_no_build(project):
    (project / "project.json").unlink()
    rpa_project(project.parent / "scratch", "Probe")
    with pytest.raises(SystemExit, match="found 0"):
        execute_check.one_project()
