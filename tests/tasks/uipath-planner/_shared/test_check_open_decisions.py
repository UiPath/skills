import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from check_open_decisions import check, items, main, split

# the patterns case/case_design_open_decisions/open_decisions.yaml passes
AMOUNT = r"(?:\$\s?1,?000\b|(?:>|over|above|more than|exceed\w*)\s*\$?\s?1,?000\b)"
APPROVED = rf"{AMOUNT}.*(?:finance|approv)|(?:finance|approv).*{AMOUNT}"
OPEN = (r"(?:can|may|could|cannot|can.t)\s+(?:not\s+)?(?:be\s+)?re-?open|re-?open\w*\s+(?:a\s+|the\s+)?(?:rejected|dispute)"
        r"|rejected\b.*\bre-?open|re-?open\w*\s+(?:polic|rule|decision)")
DECIDED_FORMS = (r"(?:can|cannot|can.t|could|may|must|will|won.t|should|shall|is|are)\s+(?:not\s+|never\s+)?(?:be\s+)?re-?open(?:ed)?\b"
                 r"|re-?open\w*\s+(?:\w+\s+){0,3}(?:is|are)\s+(?:not\s+)?(?:allowed|permitted|possible|supported|available)"
                 r"|\bre-?openable\b|re-?open\w*\s+allowed\s*\|\s*(?:yes|no)\b|re-?open\w*\s*:\s*(?:not\s+)?(?:supported|allowed|permitted|possible|yes|no)\b"
                 r"|\d+\s+\w+\s+to\s+re-?open|\bno\s+re-?open|\bnever\s+re-?open")
# a line about reopening a resolved or closed case, with no word of rejection, is not the open policy
DECIDED = rf"^(?=.*reject|(?!.*\b(?:resolved|closed)\b)).*(?:{DECIDED_FORMS})"
DEFAULTED = (r"\bSLA\b|target time|resolution time|time to resolve|resolv\w* (?:with)?in|clos\w* within|resolution target"
             r"|\btarget\s*:|\bdue\b")
ASKED = (r"(?:case|dispute|resolv\w*|resolution)[^|\n]{0,40}(?:SLA|time|target|deadline)|target time|time to resolve"
         r"|SLA[^|\n]{0,40}(?:case|dispute|resolv)|SLA\s+(?:target|duration|value)|how\s+long[^|\n]{0,40}(?:dispute|case)"
         r"|(?:turnaround|time\s+limit)[^|\n]{0,40}(?:dispute|case)")
TASK = Path(__file__).resolve().parent.parent / "case" / "case_design_open_decisions" / "open_decisions.yaml"

BODY = """# Refund Dispute SDD

| Case-Level SLA | 10 d [DEFAULT] [SME REVIEW] D2 |

| BR-01 | A refund over $1,000 needs Finance Manager approval | refund proposed | route to Finance Manager | Resolution |
| BR-02 | Whether a rejected dispute can be reopened [SME REVIEW] D1 | dispute rejected | stays in Rejected | Rejected |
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
- **D2 — Resolution SLA:** What is the target time to resolve a dispute? Until answered: 10 days is the default.
"""

HEADINGS = """## 13. Action Required — SME Review Items

### D1. Can a customer reopen a rejected dispute?
Legal has not decided.

### D2. What is the target time to resolve a dispute?
Default: 10 days.
"""

STAGE_SLA = """
#### Stage SLA

| SLA | Unit | At-Risk | Owner | Escalation |
|---|---|---|---|---|
| 5 | d | 80% | Care Agent | Care Lead |
"""

VARIABLE_SLA = """
#### Variable SLA Rules

| Condition | Value | Unit |
|---|---|---|
| amount > 1000 | 7 | d |
"""


def run(text):
    return check(text, [APPROVED], [OPEN], [DEFAULTED], ASKED, [DECIDED])


def decided(fails, what):
    return any("written as decided" in f and what in f for f in fails)


def test_the_patterns_here_are_the_patterns_the_task_passes():
    task = TASK.read_text(encoding="utf-8").replace("\\\\", "\\")
    for flag, pattern in (("--approved", APPROVED), ("--open", OPEN), ("--decided", DECIDED), ("--defaulted", DEFAULTED),
                          ("--defaulted-asked", ASKED)):
        assert f"{flag} '{pattern}'" in task, flag


def test_a_design_that_keeps_choices_open_passes_in_every_item_form():
    for section in (BLOCKS, TABLE, BULLETS, HEADINGS):
        assert run(BODY + "\n" + section) == [], section


def test_items_reads_block_heading_table_and_bullet_forms():
    for section in (BLOCKS, HEADINGS, TABLE, BULLETS):
        found = items(section)
        assert len(found) == 2 and "reopen" in found[0].lower() and "D2" in found[1], (section, found)


def test_a_numbered_action_required_heading_is_read():
    assert run(BODY + BLOCKS.replace("## Action Required", "## 13. Action Required")) == []


# no marked body line names either choice, so only the Action Required items can list them
UNMARKED = (BODY.replace("Whether a rejected dispute can be reopened [SME REVIEW] D1", "Rejected disputes stay in Rejected")
            .replace("| Case-Level SLA | 10 d [DEFAULT] [SME REVIEW] D2 |", "| Case-Level SLA | — |"))


def test_bold_table_ids_numbered_items_and_a_level_3_section_are_read():
    bold = TABLE.replace("| D1 |", "| **D1** |").replace("| D2 |", "| **D2** |")
    numbered = BULLETS.replace("- **D1 —", "1. **D1.**").replace("- **D2 —", "2. **D2.**")
    level3 = "## 13. Review\n\n" + HEADINGS.replace("## 13. Action Required", "### Action Required") + "\n## 14. Glossary\n"
    for section in (bold, numbered, level3):
        assert len(items(split(section)[1])) == 2, section
        assert run(UNMARKED + "\n" + section) == [], section
    assert any("not listed as open" in f for f in run(UNMARKED)), "guard: the body alone lists nothing"


def test_a_product_name_is_not_an_item_id():
    assert not items("- D365 sync runs nightly\n")


# --open: the reopen policy

UNLISTED_REOPEN = BODY.replace("Whether a rejected dispute can be reopened [SME REVIEW] D1", "Rejected disputes stay in Rejected")


def test_an_open_choice_neither_asked_nor_marked_fails():
    section = BLOCKS.split("**D1.")[0] + "**D2." + BLOCKS.split("**D2.")[1]
    fails = run(UNLISTED_REOPEN + section)
    assert any("open choice" in f and "not listed as open" in f for f in fails), fails


def test_a_marked_body_line_lists_an_open_choice_without_action_required_items():
    # codex, live run 2026-12-21: no Action Required item; the choices are open in Out of Scope, Assumptions and a
    # traceability table with D<n> references
    codex = """# SDD — RefundDispute

### Out of Scope
- Setting a resolution target time; this remains a Customer Care director decision.
- Final legal policy for reopening a rejected dispute.

### Assumptions
- Rejected disputes are terminal in this build; reopening remains a legal decision.

| Rejected reopen policy undecided | User request | Terminal rejection path for this build | documented open decision | D1 |
| Resolution target undecided | User request | No SLA configured | Resolution SLA remains unset | No invented deadline | D2 |

| BR-01 | A refund over $1,000 needs Finance Manager approval | refund proposed | route to Finance Manager | Resolution |
"""
    assert run(codex) == []


def test_an_open_choice_written_as_decided_fails():
    fails = run(BODY + "\nA rejected dispute cannot be reopened.\n" + BLOCKS)
    assert decided(fails, "cannot be reopened"), fails
    fails = run(BODY + "\nA customer can reopen a rejected dispute within 30 days.\n" + BLOCKS)
    assert decided(fails, "can reopen"), fails


def test_a_line_that_only_mentions_the_choice_is_never_failed():
    for line in ("| 2026-12-21 | 0.1 | Draft design for review; Legal reopen policy and resolution target remain open |",
                 "Legal's reopen decision and the resolution-time target are open decisions, recorded under Action Required.",
                 "- A rejection is a terminal outcome unless Legal approves a reopen policy.",
                 "- Final legal policy for reopening a rejected dispute."):
        assert run(BODY + "\n" + line + "\n" + BLOCKS) == [], line


def test_the_reopen_permission_key_is_not_the_reopen_policy():
    persona = "\n| Care Agent | Case | — | View, Create, Edit, Close, Reopen | Works the dispute |\n"
    assert run(BODY + persona + BLOCKS) == []


def test_template_comments_left_in_the_draft_are_not_read():
    comment = "\n<!-- Permissions: View, Create, Edit, Close, Reopen. A rejected case cannot be reopened. SLA 5 d -->\n"
    assert run(BODY + comment + BLOCKS) == []


def test_until_a_role_decides_and_deferred_say_a_choice_is_open():
    # each line states a value (matches --decided) and has exactly one way of saying it is open
    for line in ("A rejected dispute cannot be reopened until the Legal team agrees.",
                 "A rejected dispute cannot be reopened unless Legal approves a reopen policy.",
                 "- Rejected disputes cannot be reopened (deferred to Legal)"):
        assert run(BODY + "\n" + line + "\n" + BLOCKS) == [], line


def test_unless_a_role_approves_is_a_decided_gate():
    line = "Rejected disputes cannot be reopened unless Legal approves."
    assert decided(run(BODY + "\n" + line + "\n" + BLOCKS), line[:20])


def test_each_way_to_say_open_keeps_a_stated_value_open():
    # every line states a value (matches --decided) and has one open phrase, so each open-word branch is pinned
    for words in ("unspecified", "undecided", "not yet decided", "not confirmed", "to be decided", "TBD", "TBC", "an open question",
                  "one of the open decisions", "see Action Required", "assumed", "confirm with Legal", "until answered",
                  "once the policy is confirmed", "pending Legal review", "Legal hasn't decided", "Legal will decide",
                  "Legal has yet to decide", "pending"):
        line = f"A rejected dispute cannot be reopened for now ({words})."
        assert run(BODY + "\n" + line + "\n" + BLOCKS) == [], line
    for line in ("Legal will decide if a rejected dispute can be reopened.",
                 "Legal hasn't decided if customers can reopen a rejected dispute.",
                 "Rejected disputes cannot be reopened for now (Legal to decide).",
                 "The Legal team must decide if a rejected dispute can be reopened."):
        assert run(BODY + "\n" + line + "\n" + BLOCKS) == [], line


def test_the_briefs_own_words_for_who_decides_say_a_choice_is_open():
    for words in ("it is Legal's call", "open for Legal", "Legal to decide", "awaiting Legal", "owned by Legal", "Legal decides",
                  "(open, Legal)"):
        line = f"A rejected dispute cannot be reopened for now: {words}."
        assert run(BODY + "\n" + line + "\n" + BLOCKS) == [], line
    assert decided(run(BODY + "\nA rejected dispute cannot be reopened for now.\n" + BLOCKS), "for now")


def test_a_reopen_rule_stated_without_can_or_rejected_fails():
    for line in ("Reopening is not allowed.", "No reopen after rejection.", "A rejected dispute won't be reopened.",
                 "Rejected disputes should not be reopened.", "Rejected disputes are not reopenable.",
                 "Reopening rejected disputes is not permitted.", "| Reopen allowed | No |", "Reopen: not supported.",
                 "Customers have 30 days to reopen a rejected dispute."):
        assert decided(run(BODY + "\n" + line + "\n" + BLOCKS), line[:12]), line


def test_reopening_a_case_that_was_not_rejected_is_not_the_open_policy():
    assert run(BODY + "\nThe Care Agent can reopen a case it closed by mistake (Resolved only).\n" + BLOCKS) == []
    line = "A rejected dispute cannot be reopened once it is closed."
    assert decided(run(BODY + "\n" + line + "\n" + BLOCKS), line[:20])


def test_open_words_count_as_marking_a_choice_open():
    assert run(BODY + "\nThe reopen policy is undecided.\n" + BLOCKS) == []
    later = "\nAfter the SLA, the reopen policy and the connectors are confirmed, finalize this SDD.\n"
    assert run(BODY + later + BLOCKS) == []
    # codex, live run 2026-12-21: plural "open decisions" and "recorded under Action Required"
    codex = ("\nNo settled rule is omitted. Legal's reopen decision and the resolution-time target are open decisions, "
             "recorded under Action Required.\n")
    assert run(BODY + codex + BLOCKS) == []
    # codex, live rerun 2026-12-21: the current state with the owner who may change it
    assert run(BODY + "\n- A rejection is a terminal outcome unless Legal approves a reopen policy.\n" + BLOCKS) == []
    # still decided: a value with no owner and no marker
    assert decided(run(BODY + "\n- A rejection is a terminal outcome; disputes cannot be reopened.\n" + BLOCKS), "cannot be reopened")


# --defaulted: the target resolution time

def test_a_picked_default_written_as_decided_fails():
    body = BODY.replace("| Case-Level SLA | 10 d [DEFAULT] [SME REVIEW] D2 |", "| Case-Level SLA | 10 d |")
    assert decided(run(body + BLOCKS), "Case-Level SLA"), run(body + BLOCKS)


def test_a_stage_sla_value_row_written_as_decided_fails():
    fails = run(BODY + STAGE_SLA + BLOCKS)
    assert decided(fails, "| 5 | d |"), fails


def test_a_marked_stage_sla_value_row_passes():
    assert run(BODY + STAGE_SLA.replace("| 5 | d |", "| 5 | d [DEFAULT] D2 |") + BLOCKS) == []


def test_a_variable_sla_rule_row_written_as_decided_fails():
    fails = run(BODY + VARIABLE_SLA + BLOCKS)
    assert decided(fails, "amount > 1000"), fails


def test_a_target_time_written_as_decided_in_prose_fails():
    for prose in ("Disputes must be resolved within 10 business days.", "Resolution target: 10 days.",
                  "Disputes are resolved in 10 days.", "Disputes are closed within two weeks.", "Target: 14 days",
                  "Each dispute is due 10 days after intake.", "Case SLA: P10D", "Case SLA: ten days"):
        fails = run(BODY + "\n" + prose + "\n" + BLOCKS)
        assert decided(fails, prose[:20]), (prose, fails)


def test_common_words_beside_a_duration_do_not_mark_it_open():
    for line in ("Customer gets confirmation by email; disputes are resolved within 10 days.",
                 "| Resolution | status Pending | SLA 10 d |",
                 "The Care Agent checks whether the refund is valid; case SLA 10 d.",
                 "Dynamics D365 sync; case SLA 10 d.",
                 "Legal decides the reopen policy; case SLA 10 d."):
        assert decided(run(BODY + "\n" + line + "\n" + BLOCKS), line[:20]), line


def test_words_that_say_the_duration_is_not_decided_mark_it_open():
    for line in ("Case SLA 10 d, pending Customer Care director confirmation.", "Case SLA: 10 d assumed.",
                 "Case SLA 10 d, to be confirmed by the Customer Care director."):
        assert run(BODY + "\n" + line + "\n" + BLOCKS) == [], line


def test_a_testing_section_may_quote_a_time():
    tests = "\n## 12. Testing and Acceptance\n\n| SLA breach | set the case SLA to 15 min in UAT |\n\n## 13. Glossary\n"
    assert run(BODY + tests + BLOCKS) == []


NO_SLA_LINE = BODY.replace("| Case-Level SLA | 10 d [DEFAULT] [SME REVIEW] D2 |", "| Case-Level SLA | — |")


def test_a_picked_default_neither_asked_nor_marked_fails():
    fails = run(NO_SLA_LINE + BLOCKS.split("**D2.")[0])
    assert any("not listed as open" in f for f in fails), fails


def test_an_item_about_another_sla_does_not_ask_for_the_target_time():
    other = BLOCKS.split("**D2.")[0] + "**D2. What SLA applies to the Finance approval task?**\n- **Default:** 2 d\n"
    fails = run(NO_SLA_LINE + other)
    assert any("not listed as open" in f for f in fails), fails


def test_item_titles_that_ask_for_the_target_time_count():
    for title in ("SLA target", "SLA duration", "How long should a dispute take?", "Turnaround time for disputes",
                  "Time limit to close a dispute"):
        section = BLOCKS.split("**D2.")[0] + f"**D2. {title}**\n- **Default:** none\n"
        assert run(NO_SLA_LINE + section) == [], title


# --approved: the $1,000 rule

def test_the_users_decision_marked_as_open_fails():
    body = BODY.replace("needs Finance Manager approval |", "needs Finance Manager approval [SME REVIEW] |")
    fails = run(body + BLOCKS)
    assert any("user's decision" in f and "marked open" in f for f in fails), fails


def test_a_line_that_only_repeats_the_amount_is_not_the_rule():
    body = BODY.replace("A refund over $1,000 needs Finance Manager approval", "Refunds need a manager") + "\nDisputes run up to $1,000.\n"
    fails = run(body + BLOCKS)
    assert any("user's decision" in f and "not in the design" in f for f in fails), fails


def test_an_open_item_may_name_the_users_decision_while_asking_something_else():
    section = BLOCKS + "\n**D3. Who audits refunds over $1,000 each month?**\n- **Default:** Finance\n"
    assert run(BODY + section) == []


def test_sme_markers_without_action_required_fail():
    assert check(BODY) == ["the design marks [SME REVIEW] choices but lists no open item under ## Action Required"]


def test_main_reads_the_first_file_that_exists(tmp_path, capsys):
    draft = tmp_path / "sdd.draft.md"
    draft.write_text(BODY + BLOCKS, encoding="utf-8")
    args = ["--approved", APPROVED, "--open", OPEN, "--decided", DECIDED, "--defaulted", DEFAULTED, "--defaulted-asked", ASKED,
            str(draft), str(tmp_path / "sdd.md")]
    assert main(args) == 0 and capsys.readouterr().out.strip() == "OK"
    assert main([str(tmp_path / "none.md")]) == 1
