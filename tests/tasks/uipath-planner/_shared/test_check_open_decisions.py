import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from check_open_decisions import check, items, main

APPROVED = r"\$?1,?000\b"
OPEN = r"re-?open"
DEFAULTED = r"\bSLA\b"

BODY = """# Refund Dispute SDD

| Case-Level SLA | 10 d [DEFAULT] [SME REVIEW] D2 |

| BR-01 | A refund over $1,000 needs Finance Manager approval | refund proposed | route to Finance Manager | Resolution |
| BR-02 | Whether a rejected dispute can be reopened [SME REVIEW] D1 | dispute rejected | stays in Rejected until Legal decides | Rejected |
"""

BLOCKS = """## Action Required — SME Review Items

2 questions are open: 1 needed before the genome is written, the rest with a default applied in its section.

**D1. Can a customer reopen a rejected dispute?**
- **Context:** Legal has not decided.
- **Until answered:** the SDD stays `draft`
- **Answer (by Legal):**

**D2. What is the target time to resolve a dispute (case SLA)?**
- **Options:**
  - a. 10 days (built now)
  - b. 5 days
- **Answer (by Customer Care director):**
"""

TABLE = """## Action Required — SME Review Items

| ID | Decision to confirm | Proposed treatment | Owner |
|---|---|---|---|
| D1 | Whether a rejected dispute can be reopened | Rejected stays terminal until Legal decides | Legal |
| D2 | Case SLA for resolving a dispute | 10 days proposed | Customer Care director |
"""

BULLETS = """## Action Required — SME Review Items

- **D1 — Reopen policy:** Can a customer reopen a rejected dispute? Until answered: Rejected is terminal.
- **D2 — Resolution SLA:** What target time applies? Until answered: 10 days is the default.
"""


def run(text):
    return check(text, [APPROVED], [OPEN], [DEFAULTED])


def test_a_design_that_keeps_choices_open_passes_in_every_item_form():
    for section in (BLOCKS, TABLE, BULLETS):
        assert run(BODY + "\n" + section) == [], section


def test_items_reads_block_table_and_bullet_forms():
    assert len(items(BLOCKS)) == 2 and len(items(TABLE)) == 2 and len(items(BULLETS)) == 2


def test_an_open_choice_missing_from_action_required_fails():
    section = BLOCKS.split("**D1.")[0] + "**D2." + BLOCKS.split("**D2.")[1]
    fails = run(BODY + section)
    assert any("open choice" in f and "not listed" in f for f in fails), fails


def test_an_open_choice_written_as_decided_fails():
    body = BODY + "\nA rejected dispute cannot be reopened.\n"
    fails = run(body + BLOCKS)
    assert any("written as decided" in f and "reopened" in f for f in fails), fails


def test_open_words_count_as_marking_a_choice_open():
    body = BODY + "\nWhether a rejected dispute can be reopened is undecided.\n"
    assert run(body + BLOCKS) == []


def test_a_picked_default_written_as_decided_fails():
    body = BODY.replace("| Case-Level SLA | 10 d [DEFAULT] [SME REVIEW] D2 |", "| Case-Level SLA | 10 d |")
    fails = run(body + BLOCKS)
    assert any("value" in f and "written as decided" in f for f in fails), fails


def test_a_picked_default_never_asked_fails():
    section = BLOCKS.split("**D2.")[0]
    fails = run(BODY + section)
    assert any("not asked" in f for f in fails), fails


def test_the_users_decision_marked_as_open_fails():
    body = BODY.replace("needs Finance Manager approval |", "needs Finance Manager approval [SME REVIEW] |")
    fails = run(body + BLOCKS)
    assert any("user's decision" in f and "marked open" in f for f in fails), fails


def test_the_users_decision_missing_fails():
    body = BODY.replace("A refund over $1,000 needs", "A large refund needs")
    fails = run(body + BLOCKS)
    assert any("user's decision" in f and "not in the design" in f for f in fails), fails


def test_an_open_item_may_name_the_users_decision_while_asking_something_else():
    section = BLOCKS + "\n**D3. Who audits refunds over $1,000 each month?**\n- **Default:** Finance\n"
    assert run(BODY + section) == []


def test_sme_markers_without_action_required_fail():
    fails = check(BODY)
    assert fails == ["the design marks [SME REVIEW] choices but lists no open item under ## Action Required"]


def test_main_reads_the_first_file_that_exists(tmp_path, capsys):
    draft = tmp_path / "sdd.draft.md"
    draft.write_text(BODY + BLOCKS, encoding="utf-8")
    args = ["--approved", APPROVED, "--open", OPEN, "--defaulted", DEFAULTED, str(draft), str(tmp_path / "sdd.md")]
    assert main(args) == 0 and capsys.readouterr().out.strip() == "OK"
    assert main([str(tmp_path / "none.md")]) == 1
