"""Unit tests for check_interview.mjs, the grader of the interview tasks: each subcommand passes on the
state a task expects and fails on the state it guards against. The grader is Node; these tests drive it
through `node`, so the CI job needs Node >= 20 on the runner.

Run: pytest tests/tasks/uipath-planner/interview/_shared/test_check_interview.py -v
"""

import hashlib
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
GRADER = HERE / "check_interview.mjs"
GENOME = HERE.parent / "interview_genome" / "fixtures" / "supplier-invoice-entry-and-approval-genome.md"
SDD = HERE.parent / "interview_sdd" / "fixtures" / "supplier-invoice-entry-sdd.md"


def grade(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["node", str(GRADER), *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")


@pytest.fixture
def sandbox(tmp_path: Path) -> Path:
    shutil.copy(GENOME, tmp_path)
    shutil.copy(SDD, tmp_path)
    return tmp_path


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def test_absent_passes_with_no_match_and_fails_naming_the_file(sandbox):
    assert grade(sandbox, "absent", r"-readiness\.md$").returncode == 0
    r = grade(sandbox, "absent", r"sdd(\.draft)?\.md$")
    assert r.returncode == 1 and "supplier-invoice-entry-sdd.md" in r.stdout


def test_absent_skips_dot_folders(sandbox):
    (sandbox / ".venv").mkdir()
    (sandbox / ".venv" / "x-genome.md").write_text("x", encoding="utf-8")
    (sandbox / "supplier-invoice-entry-and-approval-genome.md").unlink()
    assert grade(sandbox, "absent", r"-genome\.md$").returncode == 0


def test_strict_runs_the_skill_checker_at_the_genome_level(sandbox):
    (sandbox / "supplier-invoice-entry-sdd.md").unlink()
    r = grade(sandbox, "strict")
    assert r.returncode == 0, r.stdout + r.stderr


def test_strict_fails_with_no_genome_or_two(tmp_path):
    assert grade(tmp_path, "strict").returncode == 1
    (tmp_path / "a-genome.md").write_text("x", encoding="utf-8")
    (tmp_path / "b-genome.md").write_text("x", encoding="utf-8")
    assert "found 2" in grade(tmp_path, "strict").stdout


def test_line_matches_any_genome_line(sandbox):
    assert grade(sandbox, "line", r"^\s*\d+\.[^\n]*\blimit\b[^\n]*default: none").returncode == 0
    assert grade(sandbox, "line", r"limit[^\n]*default: 10 ?000").returncode == 1


def limit_check() -> list[str]:
    """The `line` arguments the tasks use for the approval limit, read from author_unattended.yaml."""
    task = (HERE.parent / "author_unattended" / "author_unattended.yaml").read_text(encoding="utf-8")
    command = re.search(r"(?m)check_interview\.mjs (line .*limit.*)$", task)[1]
    return shlex.split(command)


def test_the_limit_check_takes_its_question_and_fails_an_invented_amount_or_another_limit_line(sandbox):
    args = limit_check()
    assert args[0] == "line" and len(args) == 3
    assert grade(sandbox, *args).returncode == 0
    genome = sandbox / GENOME.name
    text = genome.read_text(encoding="utf-8")
    invented = re.sub(r"(?m)^(3\. What is the approval limit.*?\(constant; default: )[^)]*\)", r"\g<1>10,000 EUR)", text)
    assert invented != text
    approver = "\n99. Which group approves invoices above the limit? (setting; default: none; an empty value stops the run)\n"
    genome.write_text(invented + approver, encoding="utf-8")
    r = grade(sandbox, *args)
    assert r.returncode == 1 and "\n  | 3. What is the approval limit" in r.stdout and "default: 10,000 EUR" in r.stdout
    reworded = re.sub(r"(?m)^3\. What is the approval limit, and in which currency is it stated\?",
                      "3. What approval amount and currency trigger approval?", text)
    assert reworded != text
    genome.write_text(reworded, encoding="utf-8")
    assert grade(sandbox, *args).returncode == 0


def test_entries_reads_open_and_decided(sandbox):
    genome = sandbox / "supplier-invoice-entry-and-approval-genome.md"
    assert grade(sandbox, "entries", genome.name, "open", "1-12").returncode == 0
    text = genome.read_text(encoding="utf-8")
    text = re.sub(r"(?m)^5\. (.*?\?) \(business outcome;.*$", r"5. \1 (decided 2026-01-02: no)", text)
    genome.write_text(text, encoding="utf-8")
    assert grade(sandbox, "entries", genome.name, "decided", "5").returncode == 0
    r = grade(sandbox, "entries", genome.name, "open", "4-6")
    assert r.returncode == 1 and "D5 is decided" in r.stdout
    assert "\n  | 5. " in r.stdout and "(decided 2026-01-02: no)" in r.stdout
    assert "D13 is missing" in grade(sandbox, "entries", genome.name, "open", "13").stdout


def test_entries_settled_takes_decided_or_withdrawn(sandbox):
    genome = sandbox / GENOME.name
    text = genome.read_text(encoding="utf-8")
    text = re.sub(r"(?m)^5\. (.*?\?) \(business outcome;.*$", r"5. \1 (decided 2026-01-02: no)", text)
    text = re.sub(r"(?m)^6\. (.*?\?) \(business outcome;.*$", r"6. \1 (withdrawn: no credit notes arrive)", text)
    genome.write_text(text, encoding="utf-8")
    assert grade(sandbox, "entries", genome.name, "settled", "5-6").returncode == 0
    r = grade(sandbox, "entries", genome.name, "settled", "4-6")
    assert r.returncode == 1 and "D4 is open" in r.stdout


def test_items_reads_blank_answered_and_gone(sandbox):
    sdd = sandbox / "supplier-invoice-entry-sdd.md"
    assert grade(sandbox, "items", sdd.name, "blank", "D1-11").returncode == 0
    text = sdd.read_text(encoding="utf-8").replace(
        "- **Answer (by the process owner):**\n\n**D2.", "- **Answer (by the process owner):** default\n\n**D2.", 1)
    sdd.write_text(text, encoding="utf-8")
    assert grade(sandbox, "items", sdd.name, "answered", "D1").returncode == 0
    assert grade(sandbox, "items", sdd.name, "answered", "D12").returncode == 0
    r = grade(sandbox, "items", sdd.name, "blank", "D1")
    assert r.returncode == 1 and 'D1 is answered "default"' in r.stdout
    assert "\n  | **D1. " in r.stdout and "\n  | - **Answer (by the process owner):** default" in r.stdout
    assert grade(sandbox, "items", sdd.name, "blank", "X1").returncode == 2


def test_items_reads_a_readiness_file(tmp_path):
    readiness = HERE.parent / "apply_readiness" / "fixtures" / "ecb-fx-rates-readiness.md"
    shutil.copy(readiness, tmp_path)
    assert grade(tmp_path, "items", readiness.name, "answered", "D2", "CQ4-5", "R1").returncode == 0
    assert grade(tmp_path, "items", readiness.name, "blank", "D1", "D3-4", "CQ1-3", "CQ6-8", "R2-6").returncode == 0


def test_items_takes_both_ids_of_a_readiness_heading_and_ends_an_item_at_other_text(tmp_path):
    (tmp_path / "x-readiness.md").write_text(
        "## 6. Decisions still open\n\n"
        "**R15. D1. Which rates?**\n- **Context:** the process owner.\n- **Options:**\n  - a. Latest.\n"
        "- **Answer:** a (the user, in prepare, 2026-01-02)\n\n"
        "**D6. What starts a run?**\n- **Answer (by whoever knows the process):**\n\n"
        "The source states what each defect was meant to do.\n\n- Step 6: the log names the previous mail.\n"
        "- **Answer (by the process owner):** none: fix it\n",
        encoding="utf-8")
    assert grade(tmp_path, "items", "x-readiness.md", "answered", "R15", "D1").returncode == 0
    assert grade(tmp_path, "items", "x-readiness.md", "blank", "D6").returncode == 0


def test_items_takes_a_dash_after_the_id(tmp_path):
    (tmp_path / "x-readiness.md").write_text(
        "**R13. D1 — Which rates?**\n- **Answer:**\n\n**R14. D2 — Which day?**\n- **Answer:** a\n", encoding="utf-8")
    assert grade(tmp_path, "items", "x-readiness.md", "blank", "R13", "D1").returncode == 0
    assert grade(tmp_path, "items", "x-readiness.md", "answered", "D2").returncode == 0
    assert grade(tmp_path, "count", "x-readiness.md", r"^\*\*(?:R\d+\.\s+)?D[12](?:[.:]|\s+[—–-])\s", "2").returncode == 0


def test_items_takes_the_id_alone_in_bold(tmp_path):
    (tmp_path / "x-readiness.md").write_text(
        "**D1.** Which rates?\n- **Context:** the process owner.\n- **Answer:**\n\n"
        "**CQ5.** Which mailbox sends?\n- **Answer:** the AP mailbox\n", encoding="utf-8")
    assert grade(tmp_path, "items", "x-readiness.md", "blank", "D1").returncode == 0
    assert grade(tmp_path, "items", "x-readiness.md", "answered", "CQ5").returncode == 0


def test_items_without_an_answer_line_are_neither_blank_nor_answered(tmp_path):
    (tmp_path / "x-readiness.md").write_text("**D1.** Which rates? **Context:** the process owner.\n", encoding="utf-8")
    assert grade(tmp_path, "items", "x-readiness.md", "blank", "D1").returncode == 1
    assert grade(tmp_path, "items", "x-readiness.md", "answered", "D1").returncode == 1


def test_answer_prints_an_items_answer_and_fails_when_it_is_gone(sandbox):
    sdd = sandbox / SDD.name
    r = grade(sandbox, "answer", sdd.name, "D1")
    assert r.returncode == 0 and r.stdout == "\n"
    text = sdd.read_text(encoding="utf-8").replace(
        "- **Answer (by the process owner):**\n\n**D2.", "- **Answer (by the process owner):** default\n\n**D2.", 1)
    sdd.write_text(text, encoding="utf-8")
    assert grade(sandbox, "answer", sdd.name, "D1").stdout == "default\n"
    r = grade(sandbox, "answer", sdd.name, "D12")
    assert r.returncode == 1 and "D12 is gone" in r.stdout
    assert grade(sandbox, "answer", sdd.name, "D1-2").returncode == 2


WITH_SDD = HERE.parent / "interview_genome_with_sdd"
W11 = "11. Withdrawn: the intake log workbook is not used because Configuration Question 10 is job-log-only."


def cq11_check() -> str:
    """The shell of the task's "other roles' SDD items stay blank" criterion, read from its YAML."""
    task = (WITH_SDD / "interview_genome_with_sdd.yaml").read_text(encoding="utf-8")
    block = re.search(r"(?ms)CQ11 may instead be withdrawn.*?command: \|-\n(.*?)\n    timeout:", task)[1]
    return "\n".join(line[6:] for line in block.split("\n"))


def cq11_sandbox(tmp_path: Path, cq10: str | None, cq11_line: str | None, cq10_line: str | None = None) -> Path:
    """The task's fixtures with CQ10 answered `cq10` (None: its item dropped) and, when `cq11_line` is given,
    CQ11 dropped from the SDD and the genome's CQ11 line replaced by it (and CQ10's by `cq10_line`)."""
    for f in (WITH_SDD / "fixtures").iterdir():
        shutil.copy(f, tmp_path)
    sdd, genome = tmp_path / "invoice-intake-sdd.md", tmp_path / "invoice-intake-genome.md"
    s, g = sdd.read_text(encoding="utf-8"), genome.read_text(encoding="utf-8")
    cq10_item = re.search(r"(?ms)^\*\*CQ10\..*?\n\n", s)[0]
    s = s.replace(cq10_item, "" if cq10 is None else cq10_item.replace("process owner):**", f"process owner):** {cq10}"))
    if cq11_line is not None:
        s = re.sub(r"(?ms)^\*\*CQ11\..*?\n\n", "", s)
        g = re.sub(r"(?m)^11\. Where is the intake log workbook.*$", lambda _: cq11_line, g)
    if cq10_line is not None:
        g = re.sub(r"(?m)^10\. Does the run keep writing.*$", lambda _: cq10_line, g)
    sdd.write_text(s, encoding="utf-8")
    genome.write_text(g, encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize("cq10, cq11_line, cq10_line, passes", [
    ("default", None, None, True),                                       # CQ11 left blank
    ("", None, None, True),
    ("default", W11, None, True),                                        # withdrawn for CQ10
    ("Orchestrator job log only; no separate intake log workbook.", W11, None, True),
    ("the job's log in Orchestrator only, no workbook or spreadsheet", W11, None, True),
    (None, W11, "10. Withdrawn: the process owner chose to keep only the Orchestrator job log.", True),
    ("default", "11. Withdrawn: for the environment's owners.", None, False),  # withdrawn for another reason
    ("b", W11, None, False),                                             # CQ10 keeps the workbook
    ("the workbook only, not the job's log", W11, None, False),
    ("the job's log only, plus the intake log workbook for the audit", W11, None, False),
    ("job's log only, or the workbook if audit asks", W11, None, False),
    ("", W11, None, False),                                              # CQ10 not answered
    (None, W11, None, False),                                            # CQ10 removed from the SDD, open in the genome
    (None, W11, "10. Withdrawn: the process owner keeps the intake log workbook.", False),
])
def test_the_cq11_check_takes_blank_or_withdrawn_once_cq10_keeps_only_the_jobs_log(tmp_path, cq10, cq11_line, cq10_line, passes):
    cwd = cq11_sandbox(tmp_path, cq10, cq11_line, cq10_line)
    r = subprocess.run(["sh", "-c", cq11_check()], cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                       env={**os.environ, "REFERENCE_DIR": str(HERE.parent)})
    assert (r.returncode == 0) == passes, r.stdout + r.stderr


def test_count_needs_the_minimum(sandbox):
    assert grade(sandbox, "count", SDD.name, r"Interview: \d+ points?", "1").returncode == 0
    assert grade(sandbox, "count", SDD.name, r"Interview: \d+ points?", "2").returncode == 1


def test_unchanged_and_body_hash_with_lf_endings(sandbox):
    sdd = sandbox / SDD.name
    text = sdd.read_text(encoding="utf-8")
    body = text[text.index("<!-- planner-sdd-body:v1 -->"):]
    assert grade(sandbox, "body", sdd.name, sha(body)).returncode == 0
    assert grade(sandbox, "unchanged", sdd.name, sha(text)).returncode == 0
    sdd.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
    assert grade(sandbox, "unchanged", sdd.name, sha(text)).returncode == 0
    r = grade(sandbox, "body", sdd.name, "0" * 64)
    assert r.returncode == 1 and sha(body) in r.stdout


def test_kept_allows_added_lines_and_fails_on_a_changed_one(sandbox):
    genome = sandbox / GENOME.name
    text = genome.read_text(encoding="utf-8")
    start = text.index("\n## Configuration Questions")
    end = text.index("\n## ", start + 5)
    added = text[:end] + "\n99. Which group takes the tasks? (setting; default: none)\n" + text[end:]
    genome.write_text(added, encoding="utf-8")
    assert grade(sandbox, "kept", genome.name, str(GENOME), "Configuration Questions").returncode == 0
    cqs = re.sub(r"(?m)^(1\. .*?default: )[^)]*\)", r"\g<1>answered)", text[start:end], count=1)
    answered = text[:start] + cqs + text[end:]
    assert answered != text
    genome.write_text(answered, encoding="utf-8")
    r = grade(sandbox, "kept", genome.name, str(GENOME), "Configuration Questions")
    assert r.returncode == 1 and "changed or gone" in r.stdout


def test_usage_errors_exit_2(sandbox):
    assert grade(sandbox, "bogus").returncode == 2
    assert grade(sandbox, "entries", GENOME.name, "closed", "1").returncode == 2
