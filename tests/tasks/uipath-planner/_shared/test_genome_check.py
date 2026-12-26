"""Unit tests for the skill's scripts/check-genome.mjs, the checker the genome tasks grade with:
the known-good genomes kept with the tests pass the strict profile, a format slip fails strict but not core,
and a broken contract fails core. The checker is Node (users need no Python); these tests drive it
through `node`, so the CI job needs Node >= 20 on the runner.

Run: pytest tests/tasks/uipath-planner/_shared/test_genome_check.py -v
"""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
CHECKER = REPO / "skills" / "uipath-planner" / "scripts" / "check-genome.mjs"
FINGERPRINT = REPO / "skills" / "uipath-planner" / "scripts" / "sdd-fingerprint.mjs"


def node(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["node", str(CHECKER), *args], capture_output=True, text=True, encoding="utf-8")


def node_call(function: str, *args):
    """Call one of the checker's exported functions with JSON arguments; returns its JSON result."""
    script = (f"import * as c from {json.dumps(CHECKER.as_uri())};"
              f"process.stdout.write(JSON.stringify(c.{function}(...{json.dumps(list(args))})));")
    r = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(r.stdout)


def sdd_fingerprint(sdd) -> str:
    return subprocess.run(["node", str(FINGERPRINT), str(sdd)], capture_output=True, text=True, check=True).stdout.strip()


class genome_check:
    """The checker's surface as these tests use it."""

    @staticmethod
    def main(argv: list[str]) -> int:
        r = node(*argv)
        sys.stdout.write(r.stdout)
        return r.returncode

    @staticmethod
    def check_export(genomes, processes, recordsets):
        errors, notes = node_call("checkExport", [[str(p), lib] for p, lib in genomes], processes, recordsets)
        return errors, notes

    @staticmethod
    def workflow_steps(text: str) -> list[str]:
        return node_call("workflowSteps", text)

    @staticmethod
    def skills() -> dict:
        return json.loads(node("skills").stdout)


EXAMPLES = REPO / "tests" / "tasks" / "uipath-planner" / "_shared" / "genome-examples"  # known-good genomes, kept with the planner tests; the skill ships the templates only
MAPPING_GUIDE = REPO / "skills" / "uipath-planner" / "references" / "shared" / "skill-mapping-guide.md"
COMPONENT_EXAMPLE = EXAMPLES / "purchase-requisition-entry-genome.md"  # transactional, two units of work
PROCESS_EXAMPLE = EXAMPLES / "invoice-processing-genome.md"


def run(tmp_path, text, level="component", profile="core", extra=()):
    target = tmp_path / "sample-genome.md"
    target.write_text(text, encoding="utf-8")
    return genome_check.main([level, str(target), "--profile", profile, *extra])


def level_of(path: Path) -> str:
    return re.search(r"UIPATH-AUTOMATION-GENOME: (\w+)", path.read_text(encoding="utf-8")).group(1)


@pytest.mark.parametrize("example", sorted(EXAMPLES.glob("*-genome.md")), ids=lambda p: p.name)
def test_every_example_passes_strict(example):
    assert genome_check.main([level_of(example), str(example), "--profile", "strict"]) == 0


def test_code_token_fails_strict_only(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8").replace("## Workflow\n", "## Workflow\n\nReads `in_Folder`.\n", 1)
    assert run(tmp_path, text, profile="core") == 0
    assert run(tmp_path, text, profile="strict") == 1


def test_file_name_passes_only_inside_a_quoted_text(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8")
    quoted = text.replace("## Workflow\n", "## Workflow\n\nLogs `Main.xaml ended with {count} errors`.\n", 1)
    assert run(tmp_path, quoted, profile="strict") == 0
    for line in ("Runs `Main.xaml`.", 'Runs "Process Invoice.xaml".', 'Reads the 5" label, then Main.xaml writes "x y".'):
        assert run(tmp_path, text.replace("## Workflow\n", f"## Workflow\n\n{line}\n", 1), profile="strict") == 1


def test_unmarked_question_fails_strict_only(tmp_path):
    text = re.sub(r"\((setting|constant); default:", "(default:", COMPONENT_EXAMPLE.read_text(encoding="utf-8"), count=1)
    assert run(tmp_path, text, profile="core") == 0
    assert run(tmp_path, text, profile="strict") == 1


def test_domain_outcome_row_fails_strict_only(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8").replace("| Success |", "| Approved |", 1)
    assert run(tmp_path, text, profile="core") == 0
    assert run(tmp_path, text, profile="strict") == 1


def test_preamble_without_uipath_genome_fails_strict_only(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8").replace("uipath-genome", "the build skills")
    assert run(tmp_path, text, profile="core") == 0
    assert run(tmp_path, text, profile="strict") == 1


def test_missing_section_fails_core(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8").replace("## Acceptance Criteria", "## Checks", 1)
    assert run(tmp_path, text, profile="core") == 1


def test_split_options_layout_is_strict_only(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8").replace("| Unit of work | Option |", "| Item | Choice |")
    assert run(tmp_path, text, profile="core") == 0
    assert run(tmp_path, text, profile="strict") == 1


def test_external_consumer_line_replaces_split_options(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8")
    ts_start = text.index("**Split options**")
    ts_end = text.index("**Evidence:**", ts_start)
    text = text[:ts_start] + "Split options: none — the consumer is outside this genome: the posting process.\n\n" + text[ts_end:]
    assert run(tmp_path, text, profile="core") == 0


def test_a_value_pattern_is_no_template_placeholder(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8")
    at = text.index("**Unit of work:**")
    pattern = text[:at] + "Items are tagged `{kind};{region}` and {region}/{unit}, referenced `{item}_{date}` and INV-{n}.\n\n" + text[at:]
    assert run(tmp_path, pattern, profile="strict") == 0
    for leftover in ("Items are tagged {which of: status text, tags, data fields, output}.", "Each item is recorded as done with {result}."):
        assert run(tmp_path, text[:at] + leftover + "\n\n" + text[at:], profile="strict") == 1


def test_process_example_core_with_skills():
    assert genome_check.main(["process", str(PROCESS_EXAMPLE), "--skills", "uipath-rpa", "uipath-agents"]) == 0


def test_glob_needs_exactly_one_match(tmp_path, monkeypatch):
    (tmp_path / "a-genome.md").write_text("x", encoding="utf-8")
    (tmp_path / "b-genome.md").write_text("x", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert genome_check.main(["component", "*-genome.md"]) == 1
    assert genome_check.main(["tokens", "*-genome.md", "--files", "2", "--expect", "x"]) == 0


def test_shape_checks_advisory_moves_flow_findings_to_strict(tmp_path):
    text = re.sub(r"units? of work", "item", COMPONENT_EXAMPLE.read_text(encoding="utf-8"), flags=re.I)
    assert run(tmp_path, text, profile="core") == 1
    assert run(tmp_path, text, profile="core", extra=["--shape-checks", "advisory"]) == 0
    assert run(tmp_path, text, profile="strict", extra=["--shape-checks", "advisory"]) == 1


def test_bullet_criteria_count_but_fail_strict(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8")
    start, end = text.index("## Acceptance Criteria"), text.index("## Complexity")
    bullets = re.sub(r"^\d+\. ", "- [ ] ", text[start:end], flags=re.M)
    assert run(tmp_path, text[:start] + bullets + text[end:], profile="core") == 0
    assert run(tmp_path, text[:start] + bullets + text[end:], profile="strict") == 1


def test_minimums_follow_the_genome_complexity(tmp_path, capsys):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8")
    workflow = text[text.index("## Workflow"):text.index("## Business Rules")]
    keep = []
    for line in workflow.splitlines():
        m = re.match(r"(\d+)\. ", line)
        if m and int(m.group(1)) > 3:
            break
        keep.append(line)
    three_steps = text.replace(workflow, "\n".join(keep) + "\n\n")
    medium = re.sub(r"(## Complexity\s+)\S+", r"\1medium", three_steps)
    assert run(tmp_path, medium, profile="core") == 0     # core gates only on the floor of 3 steps
    capsys.readouterr()
    run(tmp_path, medium, profile="strict")
    assert "numbered steps" not in capsys.readouterr().out  # an authored genome counts its steps in its rating: the floor only
    workflow3 = medium[medium.index("## Workflow"):medium.index("## Business Rules")]
    two_steps = medium.replace(workflow3, workflow3.split("\n3. ")[0] + "\n\n")
    assert run(tmp_path, two_steps, profile="core") == 1  # below the floor
    extracted = EXAMPLES / "salesforce-accounts-and-contacts-genome.md"  # extracted, 7 steps, rated from source signals
    complex_ = re.sub(r"(## Complexity\s+)\S+", r"\1complex", extracted.read_text(encoding="utf-8"))
    capsys.readouterr()
    run(tmp_path, complex_, profile="strict")
    assert "numbered steps" not in capsys.readouterr().out  # the source decides how many steps an extracted genome has


def test_part_of_line_is_strict_only(tmp_path):
    text = PROCESS_EXAMPLE.read_text(encoding="utf-8")
    assert genome_check.main(["process", str(PROCESS_EXAMPLE), "--skills", "uipath-rpa"]) == 0
    folder = PROCESS_EXAMPLE.with_suffix("")
    copy = tmp_path / folder.name
    copy.mkdir()
    for f in folder.glob("*-genome.md"):
        (copy / f.name).write_text(re.sub(r"^> Part of:.*\n", "", f.read_text(encoding="utf-8"), flags=re.M), encoding="utf-8")
    process = tmp_path / PROCESS_EXAMPLE.name
    process.write_text(text, encoding="utf-8")
    assert genome_check.main(["process", str(process), "--skills", "uipath-rpa"]) == 0
    assert genome_check.main(["process", str(process), "--profile", "strict", "--skills", "uipath-rpa"]) == 1


def test_format_variants_pass_core_fail_strict(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8")
    text = re.sub(r"^### Flow \d+.*$", "", text, flags=re.M)               # flow without its heading
    cq_start = text.index("## Configuration Questions")
    cq_end = text.index("## Open Decisions")
    table = "## Configuration Questions\n\n| # | Question | Default |\n|---|---|---|\n| 1 | Which queue? | PR_Requisitions |\n\n"
    text = text[:cq_start] + table + text[cq_end:]                          # questions as a table
    assert run(tmp_path, text, profile="core", extra=["--shape", "transactional", "--unit", "requisition"]) == 0
    assert run(tmp_path, text, profile="strict") == 1


def test_operate_skill_in_build_with_is_strict_only(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8")
    row = "| Queues and assets for the run | `uipath-platform` | Tenant resources the run reads |\n"
    text = text.replace("## Platform Dependencies", row + "\n## Platform Dependencies", 1)
    assert run(tmp_path, text, profile="core") == 0
    assert run(tmp_path, text, profile="strict") == 1


def test_numbered_criteria_count(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8")
    start, end = text.index("## Acceptance Criteria"), text.index("## Complexity")
    numbered = "## Acceptance Criteria\n\n" + "".join(f"{i}. Given input {i}, the automation records outcome {i}.\n" for i in range(1, 6)) + "\n"
    assert run(tmp_path, text[:start] + numbered + text[end:], profile="core") == 0


def test_unit_is_read_from_the_unit_of_work_line_only(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8")
    unit = re.search(r"^\*\*Unit of work:\*\*.*$", text, re.M).group(0)
    shape = ["--shape", "transactional", "--unit"]
    assert run(tmp_path, text, profile="core", extra=[*shape, "requisition"]) == 0
    whole_workbook = text.replace(unit, "**Unit of work:** the whole workbook, worked in one throw.", 1)
    whole_workbook = whole_workbook.replace("**Alternative units of work:**", "**Alternative units of work:** a sheet row;", 1)
    assert run(tmp_path, whole_workbook, profile="core", extra=[*shape, "row"]) == 1


def test_skill_lists_cover_the_shipped_skills():
    shipped = {p.name for root in (REPO / "skills", REPO / "preview" / "skills") if root.is_dir()
               for p in root.iterdir() if (p / "SKILL.md").is_file()}
    names = genome_check.skills()
    listed = set(names["build"]) | set(names["operate"]) | {"uipath-genome"}
    assert shipped - listed == set(), (
        "add each new skill to VALID_SKILLS or OPERATE_SKILLS in skills/uipath-planner/scripts/check-genome.mjs"
        " and to skills/uipath-planner/references/shared/skill-mapping-guide.md")
    assert listed - shipped == set(), "a listed skill no longer ships"


def test_mapping_guide_names_every_build_skill():
    guide = MAPPING_GUIDE.read_text(encoding="utf-8")
    assert {s for s in genome_check.skills()["build"] if f"`{s}`" not in guide} == set()


def test_checker_reads_rules_not_lookalikes(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8")
    cq = text.index("## Configuration Questions")
    pointer = text[:cq] + text[cq:].replace("\n1. ", "\n1. The shared mailbox: process Configuration Question 2.\n2. ", 1)
    assert run(tmp_path, pointer, profile="strict") == 0                    # a pointer to the process genome's question
    login = text.replace("## Workflow\n", "## Workflow\n\nSigns in on the login_page form.\n", 1)
    assert run(tmp_path, login, profile="strict") == 0                      # 'in_' counts only at a word start
    field = text.replace("## Workflow\n", "## Workflow\n\nStores the message id in the reply's `in_reply_to` field.\n", 1)
    assert run(tmp_path, field, profile="strict") == 0                      # and in a word holding a capital, as UiPath names arguments
    typed = text.replace("## Workflow\n", "## Workflow\n\nReads the path from in_strFilePath.\n", 1)
    assert run(tmp_path, typed, profile="strict") == 1                      # a type prefix after 'in_' still counts


def test_unfilled_cross_part_reference_fails_strict_only(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8").replace("## Workflow\n", "## Workflow\n\nThe totals come from component 2, step {{ref:totals.sum_lines}}.\n", 1)
    assert run(tmp_path, text, profile="core") == 0
    assert run(tmp_path, text, profile="strict") == 1


def test_test_cases_are_the_depth_of_a_test_component(tmp_path, capsys):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8")
    workflow = text[text.index("## Workflow"):text.index("## Business Rules")]
    cases = "## Workflow\n\n1. **Test case: Key one requisition**\n   a. Key it.\n2. **Test case: Reject a closed cost centre**\n   a. Reject it.\n\n"
    run(tmp_path, text.replace(workflow, cases), profile="strict")
    assert "numbered steps" not in capsys.readouterr().out                  # the step minimums do not apply to test cases
    ts = text[text.index("## Transactional Shape"):text.index("## Acceptance Criteria")]
    two = "## Workflow\n\n1. **Sign in**\n   a. Sign in.\n2. **Sign out**\n   a. Sign out.\n\n"
    library = text.replace(workflow, two).replace(ts, "## Transactional Shape\n\nNot transactional: a library.\n\n")
    run(tmp_path, library, profile="strict")
    assert "numbered steps" not in capsys.readouterr().out                  # nor to a library's public workflows


def test_split_option_cell_holds_its_letter_only(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8").replace("| one requisition row | A |", "| one requisition row | A — one process, both roles |", 1)
    assert run(tmp_path, text, profile="core") == 0
    assert run(tmp_path, text, profile="strict") == 1


STEP_ROW = "| {n} | `Step_{n}` ({pid}, lines 1–9) | {data} | 0 | |"


def extracted(steps: int, rows: list[str] | None = None, framework: str | None = "UiPath — Studio 26.0", text: str | None = None) -> str:
    """The component example as an extracted genome: its Source Map with a step table of one row per step."""
    text = text if text is not None else COMPONENT_EXAMPLE.read_text(encoding="utf-8")
    rows = rows if rows is not None else [STEP_ROW.format(n=n, pid=100 + n, data="none") for n in range(1, steps + 1)]
    table = "| Step | Source objects | Data sets | Captures | Notes |\n|---|---|---|---|---|\n" + "\n".join(rows)
    framework_row = f"| Source framework | {framework} | |\n" if framework else ""
    return (text.rstrip() + "\n\n## Source Map\n\n| Row | Source artifact | Notes |\n|---|---|---|\n" + framework_row
            + "| Dead code | none | |\n\n### Steps\n\n" + table + "\n")


def example_steps() -> int:
    return len(genome_check.workflow_steps(COMPONENT_EXAMPLE.read_text(encoding="utf-8")))


def test_extracted_genome_needs_one_step_row_per_step(tmp_path):
    n = example_steps()
    assert run(tmp_path, extracted(n), profile="strict") == 0
    no_table = extracted(n).split("### Steps")[0]
    assert run(tmp_path, no_table, profile="core") == 1
    rows = [STEP_ROW.format(n=k, pid=100 + k, data="none") for k in range(1, n)]  # last step missing
    assert run(tmp_path, extracted(n, rows), profile="core") == 1
    rows = [STEP_ROW.format(n=k, pid=100 + k, data="none").replace(f"| {k} |", f"| Step {k} |", 1) for k in range(1, n + 1)]
    assert run(tmp_path, extracted(n, rows), profile="core") == 1


def test_step_table_cells_hold_references_only(tmp_path):
    n = example_steps()
    rows = [STEP_ROW.format(n=k, pid=100 + k, data="none") for k in range(1, n + 1)]
    rows[0] = "| 1 | `Step_1` (101); called by `Main` (100) at line 4 | none | 0 | |"
    assert run(tmp_path, extracted(n, rows), profile="core") == 0
    assert run(tmp_path, extracted(n, rows), profile="strict") == 1
    rows[0] = STEP_ROW.format(n=1, pid=101, data="")
    assert run(tmp_path, extracted(n, rows), profile="strict") == 1


STEP_4 = "\n4. **Mark the row dispatched**"


def table_rows(numbers) -> list[str]:
    return [STEP_ROW.format(n=k, pid=100 + k, data="none") for k in numbers]


def test_step_added_later_takes_the_next_number(tmp_path):
    n = example_steps()
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8").replace(
        STEP_4, f"\n{n + 1}. **Log the dispatch** (input: the row; output: a log line){STEP_4}", 1)
    assert run(tmp_path, extracted(n + 1, table_rows(range(1, n + 2)), text=text), profile="strict") == 0


def test_withdrawn_step_keeps_its_number_and_needs_no_row(tmp_path):
    n = example_steps()
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8")
    line = next(l for l in text.splitlines() if l.startswith("4. **Mark the row dispatched**"))
    text = text.replace(line, "4. Withdrawn: step 3 now writes the dispatch timestamp.", 1)
    assert run(tmp_path, extracted(n, table_rows(k for k in range(1, n + 1) if k != 4), text=text), profile="strict") == 0


def test_duplicate_step_number_fails_core(tmp_path):
    n = example_steps()
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8").replace(
        STEP_4, f"\n4. **Log the dispatch** (input: the row; output: a log line){STEP_4}", 1)
    assert run(tmp_path, extracted(n, table_rows(range(1, n + 1)), text=text), profile="core") == 1


def test_rule_without_its_id_fails_strict_only(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8").replace(" (BR-01)", "", 1)
    assert run(tmp_path, text, profile="core") == 0
    assert run(tmp_path, text, profile="strict") == 1


def test_duplicate_rule_id_fails_strict_only(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8").replace("(BR-02)", "(BR-01)", 1)
    assert run(tmp_path, text, profile="core") == 0
    assert run(tmp_path, text, profile="strict") == 1


def test_withdrawn_rule_keeps_its_id(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8")
    line = next(l for l in text.splitlines() if l.endswith("(BR-02)"))
    assert run(tmp_path, text.replace(line, "- Withdrawn: merged into BR-03. (BR-02)", 1), profile="strict") == 0


def withdrawn_component(text: str, where: str) -> str:
    """The component genome of a project that is gone: Build With one `Withdrawn:` line, every step and criterion withdrawn."""
    def section(name):
        start = text.index(f"\n## {name}\n") + 1
        end = text.find("\n## ", start)
        return start, end if end >= 0 else len(text)
    s, e = section("Build With")
    text = text[:s] + f"## Build With\n\nWithdrawn: {where}\n" + text[e:]
    for name in ("Workflow", "Acceptance Criteria"):
        s, e = section(name)
        kept = []
        for line in text[s:e].split("\n"):
            number = re.match(r"(\d+)\. ", line)
            if number:
                kept.append(f"{number.group(1)}. Withdrawn: now component 2, step {number.group(1)}.")
            elif not re.match(r"\s+\S|[-*] ", line):
                kept.append(line)
        text = text[:s] + "\n".join(kept) + text[e:]
    s, e = section("Business Rules")
    rules = []
    for line in text[s:e].split("\n"):
        if re.match(r"[-*] ", line):
            rule_id = re.search(r"\(([A-Z][A-Z0-9]*-[A-Z0-9]+)\)\s*$", line)
            rules.append("- Withdrawn: component 2 now decides it." + (f" ({rule_id.group(1)})" if rule_id else ""))
        elif not re.match(r"\s+\S", line):
            rules.append(line)
    return text[:s] + "\n".join(rules) + text[e:]


def test_withdrawn_component_keeps_its_numbers_and_passes_strict(tmp_path):
    text = withdrawn_component(COMPONENT_EXAMPLE.read_text(encoding="utf-8"), "its project is gone; component 2 does its work.")
    assert run(tmp_path, text, profile="strict") == 0


def test_withdrawn_component_with_a_live_step_fails_core(tmp_path):
    text = withdrawn_component(COMPONENT_EXAMPLE.read_text(encoding="utf-8"), "its project is gone; component 2 does its work.")
    text = text.replace("## Workflow\n", "## Workflow\n\n99. **Keep one step** (input: the row; output: none)\n", 1)
    assert run(tmp_path, text, profile="core") == 1


def test_withdrawn_component_with_a_live_rule_fails_core(tmp_path):
    text = withdrawn_component(COMPONENT_EXAMPLE.read_text(encoding="utf-8"), "its project is gone; component 2 does its work.")
    text = text.replace("## Business Rules\n", "## Business Rules\n\n- A rule still decided here. (BR-99)\n", 1)
    assert run(tmp_path, text, profile="core") == 1


def test_withdrawn_components_row_and_genome_agree(tmp_path):
    folder = PROCESS_EXAMPLE.with_suffix("")
    copy = tmp_path / folder.name
    copy.mkdir()
    for f in folder.glob("*-genome.md"):
        (copy / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    triage = copy / "exception-triage-agent-genome.md"
    triage.write_text(withdrawn_component(triage.read_text(encoding="utf-8"), "component 2 now classifies the match failures."), encoding="utf-8")
    text = PROCESS_EXAMPLE.read_text(encoding="utf-8")
    row = next(l for l in text.splitlines() if l.startswith("| 3 ") and "exception-triage-agent-genome.md)" in l)
    cells = row.split(" | ")
    withdrawn_row = " | ".join([*cells[:3], "—", cells[4], "Withdrawn: component 2 now classifies the match failures. |"])
    process = tmp_path / PROCESS_EXAMPLE.name
    process.write_text(text.replace(row, withdrawn_row, 1), encoding="utf-8")
    assert genome_check.main(["process", str(process), "--profile", "strict"]) == 0
    process.write_text(text, encoding="utf-8")
    assert genome_check.main(["process", str(process), "--profile", "core"]) == 0
    assert genome_check.main(["process", str(process), "--profile", "strict"]) == 1
    # One live component and one whose project is gone still make a process genome.
    second = next(l for l in text.splitlines() if l.startswith("| 2 ") and "-genome.md)" in l)
    process.write_text(text.replace(row, withdrawn_row, 1).replace(second + "\n", "", 1), encoding="utf-8")
    assert "fewer than 2 rows" not in subprocess.run(
        ["node", str(CHECKER), "process", str(process), "--profile", "core"], capture_output=True, text=True, encoding="utf-8"
    ).stdout
    # Its one live component shares no edge with the withdrawn one, so its Handoffs may hold no row.
    alone = process.read_text(encoding="utf-8")
    handoffs = alone.index("## Handoffs")
    rows_end = alone.index("\n## ", handoffs + 1)
    header = [l for l in alone[handoffs:rows_end].splitlines() if l.startswith("|")][:2]
    process.write_text(alone[:handoffs] + "## Handoffs\n\n" + "\n".join(header) + "\n" + alone[rows_end:], encoding="utf-8")
    assert "Handoffs table" not in subprocess.run(
        ["node", str(CHECKER), "process", str(process), "--profile", "core"], capture_output=True, text=True, encoding="utf-8"
    ).stdout


def test_change_genome_new_step_waits_for_its_row(tmp_path):
    n = example_steps()
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8").replace(
        STEP_4, f"\n{n + 1}. **Log the dispatch** (input: the row; output: a log line){STEP_4}", 1)
    change = extracted(n + 1, table_rows(range(1, n + 1)), text=text)
    assert run(tmp_path, change, profile="core") == 1
    change = change.replace("| Dead code | none | |", f"| Approved change | CR-3 (dispatch-sdd.md): new {n + 1} | |\n| Dead code | none | |", 1)
    assert run(tmp_path, change, profile="strict") == 0


def test_change_genome_writes_every_rule_its_row_names(tmp_path):
    n = example_steps()
    change = extracted(n, table_rows(range(1, n + 1)))
    row = "| Approved change | CR-3 (dispatch-sdd.md): changed 2; rules {rules} | |\n| Dead code | none | |"
    assert run(tmp_path, change.replace("| Dead code | none | |", row.format(rules="BR-02"), 1), profile="core") == 0
    assert run(tmp_path, change.replace("| Dead code | none | |", row.format(rules="BR-02, BR-90"), 1), profile="core") == 1
    assert run(tmp_path, change.replace("| Dead code | none | |", row.format(rules="BR-02 and BR-90"), 1), profile="core") == 1


def test_change_genome_row_names_its_design_then_what_it_changes(tmp_path):
    n = example_steps()
    change = extracted(n, table_rows(range(1, n + 1)))
    draft = "| Approved change | CR-3 draft target, zero amounts skipped | |\n| Dead code | none | |"
    assert run(tmp_path, change.replace("| Dead code | none | |", draft, 1), profile="core") == 0
    assert run(tmp_path, change.replace("| Dead code | none | |", draft, 1), profile="strict") == 1


def change_row(items: str) -> str:
    """The component example as a change genome whose `Approved change` row names these items."""
    n = example_steps()
    row = f"| Approved change | CR-3 (dispatch-sdd.md): {items} | |\n| Dead code | none | |"
    return extracted(n, table_rows(range(1, n + 1))).replace("| Dead code | none | |", row, 1)


def test_change_genome_steps_are_in_its_workflow(tmp_path):
    assert run(tmp_path, change_row("changed 2; new 3; criteria 1"), profile="strict") == 0
    for items in ("changed 99", "new 98", "withdrawn 99", "withdrawn 3"):   # absent, or a withdrawn step still runs
        assert run(tmp_path, change_row(items), profile="core") == 1, items
    withdrawn = change_row("withdrawn 4; changed 4")
    line = next(l for l in withdrawn.splitlines() if l.startswith(STEP_4.strip()))
    withdrawn = withdrawn.replace(line, "4. Withdrawn: step 3 now writes the timestamp.", 1)
    assert run(tmp_path, withdrawn, profile="core") == 1                    # a changed step that is withdrawn
    withdrawn = withdrawn.replace("; changed 4", "", 1)
    assert run(tmp_path, withdrawn, profile="strict") == 0                  # its row stays until the change is built
    without_row = withdrawn.replace(STEP_ROW.format(n=4, pid=104, data="none") + "\n", "", 1)
    assert run(tmp_path, without_row, profile="core") == 1                  # the build removes its workflow through it


def test_change_genome_reads_every_rule_and_criterion_it_names(tmp_path):
    assert run(tmp_path, change_row("rules BR-02 (changed), BR-90 (new)"), profile="core") == 1
    annotated = change_row("rules BR-02 (changed), BR-03 (new)")
    assert run(tmp_path, annotated, profile="core") == 0
    assert run(tmp_path, annotated, profile="strict") == 1                  # 'rules BR-02, BR-03' is the form
    assert run(tmp_path, change_row("criteria 1, 99"), profile="core") == 1


def test_component_change_genome_row_names_no_component(tmp_path):
    assert run(tmp_path, change_row("component 1: changed 2."), profile="strict") == 1


EXTRACTION = "invoice-extraction-genome.md"  # component 2 of the process example


def process_change(tmp_path, row: str) -> Path:
    """The process example as a change genome: every component extracted with a step table, component 2 given a new
    step 10 after its step 1 that has no row yet, and the process genome's Source Map holding the `Approved change` row."""
    folder = PROCESS_EXAMPLE.with_suffix("")
    copy = tmp_path / folder.name
    copy.mkdir()
    for f in folder.glob("*-genome.md"):
        text = f.read_text(encoding="utf-8")
        numbers = [int(k) for k in genome_check.workflow_steps(text)]
        if f.name == EXTRACTION:
            at = text.index("\n2. **", text.index("## Workflow"))
            text = text[:at] + f"\n{max(numbers) + 1}. **Log the batch** (input: the batch; output: a log line)" + text[at:]
        (copy / f.name).write_text(extracted(0, table_rows(numbers), text=text), encoding="utf-8")
    process = tmp_path / PROCESS_EXAMPLE.name
    source_map = ("\n\n## Source Map\n\n| Row | Source artifact | Notes |\n|---|---|---|\n"
                  "| Source framework | UiPath — Studio 26.0 | |\n" f"| Approved change | {row} | |\n")
    process.write_text(PROCESS_EXAMPLE.read_text(encoding="utf-8").rstrip() + source_map, encoding="utf-8")
    return process


def with_approved_change(process: Path, row: str) -> None:
    text = process.read_text(encoding="utf-8")
    process.write_text(re.sub(r"^\| Approved change \|.*$", lambda _: f"| Approved change | {row} | |", text, count=1, flags=re.M), encoding="utf-8")


def test_process_change_genome_groups_its_items_by_component(tmp_path):
    process = process_change(tmp_path, "CR-3 (change-sdd.md): rules BR-01; criteria 1. component 2: new 10; rules BR-02; criteria 3.")
    assert genome_check.main(["process", str(process), "--profile", "strict"]) == 0
    for row in ("CR-3 (change-sdd.md): new 10",                             # the process genome has no step 10
                "CR-3 (change-sdd.md): component 3: new 10.",               # component 3 has none either
                "CR-3 (change-sdd.md): component 9: changed 1.",            # no component 9
                "CR-3 (change-sdd.md): component 2: new 10; rules BR-09."):  # component 2 has no BR-09
        with_approved_change(process, row)
        assert genome_check.main(["process", str(process), "--profile", "core"]) == 1, row


def test_process_change_genome_row_form(tmp_path):
    process = process_change(tmp_path, "CR-3 (change-sdd.md): component 2: new 10.")
    for row in ("CR-3 (change-sdd.md): component 2: new 10",                  # a group ends with a period
                "CR-3 (change-sdd.md): component 2: new 10. component 2: criteria 1."):  # one group per component
        with_approved_change(process, row)
        assert genome_check.main(["process", str(process), "--profile", "core"]) == 0, row
        assert genome_check.main(["process", str(process), "--profile", "strict"]) == 1, row
    with_approved_change(process, "CR-3 (change-sdd.md): component 2: new 10.")
    component = process.with_suffix("") / EXTRACTION
    component.write_text(component.read_text(encoding="utf-8").replace(
        "| Dead code | none | |", "| Approved change | CR-3 (change-sdd.md): new 10 | |\n| Dead code | none | |", 1), encoding="utf-8")
    assert genome_check.main(["process", str(process), "--profile", "strict"]) == 1  # the row sits on the process genome


def test_rule_bullets_of_either_kind_end_with_a_rule_id(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8")
    line = next(l for l in text.splitlines() if l.endswith("(BR-01)"))
    assert run(tmp_path, text.replace(line, "*" + line[1:], 1), profile="strict") == 0
    assert run(tmp_path, text.replace(line, "*" + line[1:-len(" (BR-01)")], 1), profile="strict") == 1
    assert run(tmp_path, text.replace(line, line.replace("(BR-01)", "(ISO-8601)"), 1), profile="strict") == 1


DECISION_TABLE = ("\n#### DT1 — Supplier check\n**Hit policy:** UNIQUE\n"
                  "**Inputs:** `supplierStatus` (string: \"active\", \"inactive\", \"blocked\")\n**Output:** `accepted` (boolean)\n\n"
                  "| # | supplierStatus | → accepted | Rule |\n|---|---|---|---|\n"
                  "| 1 | \"active\" | true | BR-20: an active supplier is accepted |\n"
                  "| 2 | \"inactive\" | false | BR-21: an inactive or blocked supplier is rejected |\n"
                  "| 3 | \"blocked\" | false | BR-21: an inactive or blocked supplier is rejected |\n")


def test_decision_table_rule_cells_define_rules(tmp_path):
    n = example_steps()
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8").replace("\n## Error Handling", DECISION_TABLE + "\n## Error Handling", 1)
    assert run(tmp_path, text, profile="strict") == 0                       # a rule two rows share is defined once
    change = extracted(n, table_rows(range(1, n + 1)), text=text).replace(
        "| Dead code | none | |", "| Approved change | CR-3 (rules-sdd.md): changed 8; rules BR-21 | |\n| Dead code | none | |", 1)
    assert run(tmp_path, change, profile="strict") == 0
    assert run(tmp_path, text.replace("BR-20:", "BR-01:", 1), profile="strict") == 1  # BR-01 is a list rule's ID too


FORMULA = ("\n#### F1 — Late fee\n**Formula:** `amount * 0.02`\n**Inputs:** `amount` (number)\n**Output:** `fee` (number)\n"
           "**Rule:** BR-22: the late fee is 2% of the amount\n")


def test_formula_rule_line_defines_its_rule(tmp_path):
    n = example_steps()
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8").replace("\n## Error Handling", FORMULA + "\n## Error Handling", 1)
    assert run(tmp_path, text, profile="strict") == 0
    change = extracted(n, table_rows(range(1, n + 1)), text=text).replace(
        "| Dead code | none | |", "| Approved change | CR-3 (rules-sdd.md): changed 8; rules BR-22 | |\n| Dead code | none | |", 1)
    assert run(tmp_path, change, profile="strict") == 0
    assert run(tmp_path, text.replace("BR-22:", "BR-01:", 1), profile="strict") == 1  # BR-01 is a list rule's ID too


def test_duplicate_criterion_number_fails_strict_only(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8")
    body = text.split("## Acceptance Criteria", 1)[1]
    second = next(l for l in body.splitlines() if l.startswith("2. "))
    text = text.replace(second, "1. " + second[3:], 1)
    assert run(tmp_path, text, profile="core") == 0
    assert run(tmp_path, text, profile="strict") == 1


def test_export_check_resolves_every_reference(tmp_path):
    n = example_steps()
    procs = [{"id": 100 + k, "name": f"Step_{k}", "calls": []} for k in range(1, n + 1)]
    rsets = [{"id": 1207, "name": "Order_Rows"}, {"id": 1208, "name": "report.csv", "drives": False}]
    (tmp_path / "p.json").write_text(json.dumps(procs), encoding="utf-8")
    (tmp_path / "r.json").write_text(json.dumps(rsets), encoding="utf-8")
    inventory = ["--processes", str(tmp_path / "p.json"), "--recordsets", str(tmp_path / "r.json")]
    rows = [STEP_ROW.format(n=k, pid=100 + k, data="`Order_Rows` (1207)" if k == 1 else "none") for k in range(1, n + 1)]
    assert run(tmp_path, extracted(n, rows), extra=inventory) == 0
    for bad in ("`Order_Rows` (1207)",            # a data set cited as a source object
                "`Step_2` (101)",                 # id 101 is Step_1
                "`Step_1`"):                      # no id
        broken = [rows[0].replace("`Step_1` (101, lines 1–9)", bad)] + rows[1:]
        assert run(tmp_path, extracted(n, broken), extra=inventory) == 1, bad
    provenance = [rows[0].replace("`Order_Rows` (1207)", "`report.csv` (1208)")] + rows[1:]
    assert run(tmp_path, extracted(n, provenance), extra=inventory) == 1


def test_export_check_finds_the_wrong_copy(tmp_path):
    procs = [{"id": 1, "name": "Root", "calls": [{"calleeId": 2}]}, {"id": 2, "name": "Sign_in"}, {"id": 3, "name": "Sign_in"}]
    table = "### Steps\n\n| Step | Source objects | Data sets | Captures | Notes |\n|---|---|---|---|---|\n"
    root, lib = tmp_path / "root-genome.md", tmp_path / "lib-genome.md"
    root.write_text("## Source Map\n\n" + table + "| 1 | `Root` (1) | none | 0 | |\n", encoding="utf-8")
    lib.write_text("## Source Map\n\n" + table + "| 1 | `Sign_in` (3) | none | 0 | |\n", encoding="utf-8")
    errors, notes = genome_check.check_export([(root, False), (lib, True)], procs, [])
    assert len(errors) == 1 and "copy they run is 2" in errors[0]
    lib.write_text("## Source Map\n\n" + table + "| 1 | `Sign_in` (2) | none | 0 | |\n", encoding="utf-8")
    assert genome_check.check_export([(root, False), (lib, True)], procs, []) == ([], [])


def test_heading_case_and_wording_variants_pass_core(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8")
    text = text.replace("## Target Applications", "## Target Applications and Systems", 1)
    text = text.replace("## Error Handling", "## error handling", 1)
    text = text.replace("This is a UiPath automation blueprint", "this is a UiPath Automation Blueprint", 1)
    text = re.sub(r"`(uipath-rpa)`", r"\1", text)
    assert run(tmp_path, text, profile="core") == 0
    assert run(tmp_path, text, profile="strict") == 1


def test_preamble_naming_an_unshipped_builder_name_fails_strict(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8").replace("uipath-genome", "uipath-genome-builder")
    assert run(tmp_path, text, profile="strict") == 1


def test_source_map_without_framework_row_fails_strict_only(tmp_path):
    n = example_steps()
    assert run(tmp_path, extracted(n, framework=None), profile="core") == 0
    assert run(tmp_path, extracted(n, framework=None), profile="strict") == 1
    assert run(tmp_path, extracted(n), profile="strict") == 0


# command line

def test_flag_equals_value_is_accepted(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8")
    assert run(tmp_path, text, extra=["--shape=transactional", "--unit=requisition", "--flows=1"]) == 0
    target = tmp_path / "sample-genome.md"
    assert genome_check.main(["component", str(target), "--profile=strict"]) == 0


def test_help_prints_usage_and_exits_zero():
    for flag in ("-h", "--help"):
        r = node(flag)
        assert r.returncode == 0 and "usage:" in r.stdout


@pytest.mark.parametrize("bad", [["--flows", "1.5"], ["--flows=x"], ["--min-criteria", "3x"], ["--min", "abc"], ["--files", ""]])
def test_numbers_are_validated_strictly(bad):
    assert node("component", str(COMPONENT_EXAMPLE), *bad).returncode == 2


def test_missing_inventory_is_a_fail_line(tmp_path):
    r = node("component", str(COMPONENT_EXAMPLE), "--processes", str(tmp_path / "no.json"), "--recordsets", str(tmp_path / "no2.json"))
    assert r.returncode == 1 and r.stdout.startswith("FAIL:") and "Error" not in r.stderr


def test_invalid_utf8_is_a_fail_line(tmp_path):
    genome = tmp_path / "x-genome.md"
    genome.write_bytes(COMPONENT_EXAMPLE.read_bytes() + b"\n\xff\xfe broken\n")
    r = node("component", str(genome))
    assert r.returncode == 1 and "FAIL:" in r.stdout and "not valid UTF-8" in r.stdout and "Error" not in r.stderr


def test_unshipped_builder_name_is_an_unknown_skill(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8").replace("## Platform Dependencies", "Built through `uipath-genome-builder`.\n\n## Platform Dependencies", 1)
    target = tmp_path / "sample-genome.md"
    target.write_text(text, encoding="utf-8")
    assert "unknown skill name 'uipath-genome-builder'" in node("component", str(target)).stdout


def test_duplicate_heading_fails_strict_only(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8").rstrip() + "\n\n## Tags\n\nagain\n"
    assert run(tmp_path, text, profile="core") == 0
    assert run(tmp_path, text, profile="strict") == 1


def test_duplicate_component_link_fails_strict_only(tmp_path):
    folder = PROCESS_EXAMPLE.with_suffix("")
    copy = tmp_path / folder.name
    copy.mkdir()
    for f in folder.glob("*-genome.md"):
        (copy / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    text = PROCESS_EXAMPLE.read_text(encoding="utf-8")
    rows = [l for l in text.splitlines() if l.startswith("| 1 ") and "-genome.md)" in l]
    assert rows, "the process example's first component row"
    process = tmp_path / PROCESS_EXAMPLE.name
    process.write_text(text.replace(rows[0], rows[0] + "\n" + rows[0].replace("| 1 ", "| 9 ", 1), 1), encoding="utf-8")
    assert genome_check.main(["process", str(process), "--skills", "uipath-rpa"]) == 0
    assert genome_check.main(["process", str(process), "--profile", "strict"]) == 1


# the marker, unreadable parts and the Designed in: fingerprint

def test_marker_after_a_blank_line_passes_strict(tmp_path):
    genome = tmp_path / "x-genome.md"
    genome.write_text("\n" + COMPONENT_EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    assert genome_check.main(["component", str(genome), "--profile", "strict"]) == 0


def test_one_unreadable_component_is_one_fail_line(tmp_path):
    root = tmp_path / "invoice-processing-genome.md"
    root.write_text(PROCESS_EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    parts = tmp_path / "invoice-processing-genome"
    parts.mkdir()
    for src in (EXAMPLES / "invoice-processing-genome").glob("*-genome.md"):
        (parts / src.name).write_bytes(src.read_bytes())
    bad = sorted(parts.glob("*-genome.md"))[0]
    bad.write_bytes(b"\xff\xfe not utf-8")
    r = node("process", str(root), "--profile", "strict")
    assert r.returncode == 1 and "Error" not in r.stderr
    assert [l for l in r.stdout.splitlines() if "not valid UTF-8" in l] == [l for l in r.stdout.splitlines() if l.startswith("FAIL:")]


def designed(genome: Path, link: str, fingerprint: str) -> None:
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8")
    genome.write_text(text.replace("\n\n", f"\n\n> Designed in: [Design]({link}) · sdd-sha256 {fingerprint}\n\n", 1), encoding="utf-8")


def test_designed_in_resolves_against_the_genome_folder(tmp_path):
    (tmp_path / "sdd").mkdir()
    sdd = tmp_path / "sdd" / "x-sdd.md"
    sdd.write_text("# SDD\n\n| **Genome** | ../out/x-genome.md |\n", encoding="utf-8")
    (tmp_path / "out").mkdir()
    genome = tmp_path / "out" / "x-genome.md"
    designed(genome, "../sdd/x-sdd.md", sdd_fingerprint(sdd))
    assert genome_check.main(["component", str(genome), "--profile", "strict"]) == 0


def test_strict_fails_once_the_sdd_changes_since_its_fingerprint(tmp_path):
    sdd = tmp_path / "x-sdd.md"
    sdd.write_text("# SDD\r\n\r\n## Planner Handoff\r\n\r\n| **Status** | ready |\r\n| **Tasks file** | `x-tasks.md` (written by plan) |\r\n", encoding="utf-8", newline="")
    genome = tmp_path / "x-genome.md"
    designed(genome, "x-sdd.md", sdd_fingerprint(sdd))
    strict = ["component", str(genome), "--profile", "strict"]
    # strict wants the Genome row author writes once the genome is final
    assert "x-sdd.md has no '| **Genome** | x-genome.md |' row" in node(*strict).stdout
    # the rows plan and author write after the genome leave the fingerprint unchanged
    sdd.write_text(sdd.read_text(encoding="utf-8").replace(" (written by plan)", "") + "| **Genome** | `x-genome.md` |\n", encoding="utf-8")
    assert genome_check.main(strict) == 0
    sdd.write_text(sdd.read_text(encoding="utf-8").replace("ready", "draft"), encoding="utf-8")
    assert "sdd-sha256 does not match x-sdd.md" in node(*strict).stdout
    assert genome_check.main(["component", str(genome), "--profile", "core"]) == 0
    sdd.unlink()
    assert "Designed in: x-sdd.md or a child SDD it lists cannot be read" in node(*strict).stdout


def test_preamble_names_the_builder_as_a_whole_word(tmp_path):
    text = COMPONENT_EXAMPLE.read_text(encoding="utf-8").replace("uipath-genome", "uipath-genomes")
    assert run(tmp_path, text, profile="strict") == 1
