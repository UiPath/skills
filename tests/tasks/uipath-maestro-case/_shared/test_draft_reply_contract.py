"""Guard the Case draft-mode reply contract: skill templates, flavors and the evals that grade them.

Run with:
    pytest tests/tasks/uipath-maestro-case/_shared/test_draft_reply_contract.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rule14_guard_patterns import _hits  # noqa: E402  (the harness's haystacks and re.DOTALL)

ROOT = Path(__file__).resolve().parents[4]
SKILL = ROOT / "skills" / "uipath-maestro-case"
REFS = SKILL / "references"
SW_REFS = ROOT / "skill-flavors" / "studioweb" / "uipath-maestro-case" / "references"
TASKS = ROOT / "tests" / "tasks" / "uipath-maestro-case" / "draft"

GATE_TASKS = ("draft_skeleton", "draft_skeleton_timer", "draft_request_is_gate", "draft_build_after_gate")
REPORT_TASKS = ("auto_build_final_report", "draft_build_after_gate")
DRAFT_TASKS = (*GATE_TASKS[:3], *REPORT_TASKS, "draft_no_tenant_calls")

STATUSES = (
    "`<resource> in <folder>`",
    "`<A> in <folder> or <B> in <folder>, which one? Build it takes the first`",
    "`none yet, create it or name one`",
    "`not checked`",
    "`no resource needed`",
)
OPTIONS = (
    "Is this the case you want?",
    "1. **Build it**: make every task work.",
    "2. **Change it**: tell me what to add, remove, or move.",
    "3. **Keep it**: stop here with this outline.",
)


def _flat(text: str) -> str:
    """The text every flavor block resolves to, with the block markers dropped."""
    return re.sub(r"<!--skill-flavor:[a-z0-9-]+:(?:start|end)-->\n?", "", text)


def _outside_flavor_blocks(text: str) -> str:
    return re.sub(r"<!--skill-flavor:([a-z0-9-]+):start-->.*?<!--skill-flavor:\1:end-->", "", text, flags=re.S)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _task(name: str) -> str:
    return _read(TASKS / name / f"{name}.yaml")


def test_skill_routes_a_draft_request() -> None:
    text = _read(SKILL / "SKILL.md")
    assert "## Draft first" in text
    for ref in ("draft-skeleton.md", "gate-reply-template.md", "final-report-template.md"):
        assert f"references/{ref}" in text, ref
    assert "goes to [Draft first](#draft-first), not to this rule" in text
    # One owner: draft-skeleton.md states how a draft request meets the Stop rule.
    assert "applies only when the request says design-only" not in text
    assert "Unless the request forbids upload or tenant calls" in text
    assert "9. End the turn of every build or edit with the [final report](references/final-report-template.md)." in text
    assert "A [draft](#draft-first) skips this step." in text


def test_skeleton_is_blank_boxes_with_no_registry_and_no_sdd() -> None:
    text = _outside_flavor_blocks(_read(REFS / "draft-skeleton.md"))
    assert "`.task('<Action> [<Kind>]', (t) => t.unresolved('<kind>'))`" in text
    assert "**Make no registry calls.**" in text
    assert "Do not invoke the planner and write no `sdd.md`" in text
    assert "A draft request is not a Stop rule request: the gate is its review." in text
    assert "It forbids the upload, every lookup and every registry call" in text
    assert "The lookups still run for them: a lookup only reads the tenant." in text
    assert "say in the gate reply's one sentence that the tenant was not read" in text
    assert "The Stop rule applies only when the request says design-only or Phase 1 only" in text
    assert "An edit of a plan that already has stages is never draft mode" in text
    assert "Say in the gate reply's one sentence that this ending is not drawn yet." in text
    assert "Route on a case variable or an input, never on a box." in text
    assert "one `TASK_NOT_CONFIGURED` warning per box" in text


def test_every_unresolved_kind_in_the_table_is_one_the_sdk_accepts() -> None:
    kinds = set(re.findall(r"\| `'([a-z-]+)'` \|", _read(REFS / "draft-skeleton.md")))
    assert kinds, "Box kinds table not found"
    assert kinds <= {
        "process", "agent", "rpa", "api-workflow", "case-management", "function",
        "action", "connector", "wait-for-connector",
    }, kinds


def test_gate_reply_shape() -> None:
    text = _flat(_read(REFS / "gate-reply-template.md"))
    assert "<Name>: outline ready<, uploaded> (draft mode)." in text
    assert "<stage name> / <box label exactly as its .task() name spells it>: <status>" in text
    for line in OPTIONS:
        assert line in text, line
    for status in STATUSES:
        assert status in text, status
    assert "A reply with a `not checked` line carries the first line's one sentence" in text
    assert "Then read [After the answer](draft-skeleton.md#after-the-answer)" in text
    assert "A connection's name is its `Connector`, then its `Connection`" in text


def test_gate_reply_bans_links_and_questions() -> None:
    text = _outside_flavor_blocks(_read(REFS / "gate-reply-template.md"))
    assert "never a link or in backticks" in _flat(_read(REFS / "gate-reply-template.md"))
    assert "not with a pick-list or question tool" in text
    assert "Write nothing before that line" in text
    assert "When the request forbids upload, the one sentence never mentions the upload" in text
    assert "not the trigger, a stage on its own, a rule or the case's completion" in text


def test_studio_web_gate_reply() -> None:
    text = _flat(_read(SW_REFS / "gate-reply-template.md"))
    assert "<Name>: outline ready (draft mode)." in text
    assert ", uploaded" not in text
    assert '"The outline is on the canvas." when the target is the open plan' in text
    assert '"Open <Project> from the Explorer to see the outline."' in text


def test_final_report_shape() -> None:
    text = _flat(_read(REFS / "final-report-template.md"))
    assert "<Name>: built, validated<, uploaded><, run> (<draft|auto> mode)." in text
    assert "at most 5 lines" in text
    for label in ("Needs:", "Assumed:", "Unverified:"):
        assert label in text, label
    assert "`not runnable yet` in place of `validated`" in text
    assert "A change line never reports validation, a check or a command you ran" in text
    assert "owns this upload: it uploads its second download, not `<SolutionDir>`" in text
    assert "only after `validate --strict` passed on the plan as it is now" in text
    assert "but only when `validate --strict` passed and no resource is missing" in text
    assert "or every trigger is still a placeholder" in text


def test_final_report_mode_rules() -> None:
    text = _outside_flavor_blocks(_read(REFS / "final-report-template.md"))
    assert "Write `(draft mode)` for any run that stopped at a draft gate" in text
    assert "Write `(auto mode)` only in a run that never stopped at a gate." in text
    assert "at most 5 lines in all" in text
    assert "When there are more than five change lines, merge" in text


def test_studio_web_final_report() -> None:
    text = _flat(_read(SW_REFS / "final-report-template.md"))
    assert "<Name>: built, validated<, run> (<draft|auto> mode)." in text
    assert "/solution/<Project>/<Plan>" in text
    assert "never run `uip solution upload`" in text


def test_path_line_is_bare_and_relative() -> None:
    for path in (REFS / "final-report-template.md", SW_REFS / "final-report-template.md"):
        assert "never a link or in backticks" in _read(path), path
    assert "never an absolute path" in _read(REFS / "gate-reply-template.md")
    assert "never as an absolute path" in _read(REFS / "final-report-template.md")


def test_box_kinds_table_matches_the_skeleton_checker() -> None:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from draft_case import KIND_TYPES

    rows = re.findall(r"^\| [^|]+ \| ([^|`]+?) \| `'([a-z-]+)'` \|$", _read(REFS / "draft-skeleton.md"), re.M)
    table = {kind: ("execute-connector-activity" if arg == "connector" else arg) for kind, arg in rows}
    assert table == KIND_TYPES


def test_skeleton_states_the_validated_cli_facts() -> None:
    text = _read(REFS / "draft-skeleton.md")
    assert "`Data.Response.Name`" in text
    assert "keeps its whole label, suffix included" in text
    assert "uip rules list --all-folders --limit 10000 --output-filter" in text
    assert "matches the name and the folder path only" in text
    assert "run the lookups that printed no output in a second call" in text
    assert "name only a resource the lookup returned" in text
    assert "skip this check: the local plan is the newer one" in text
    assert "Only a row with `State: Enabled` fits." in text
    assert "When its `Pagination.HasMore` is `true`, read the next page" in text
    assert "`<SolutionDir>` is never uploaded again in this session" in text
    assert "delete nothing in `<SolutionDir>`" in text
    assert "the second download is the upload folder" in text
    assert "`<project>/<plan>` holds the result of this turn" in text
    assert "Compile the same source into it too" in text
    assert 'uip solution upload "<Data.ExtractedTo>" --output json' in text
    assert "cp -R" not in text
    assert "download once more with the same command, and compare that folder with the first download" in text
    assert "no solution this session can read" in text
    assert "A Document extraction box needs a deployment, not a project" in text
    assert "When the request forbids tenant calls, make none" in text
    assert "keep the rest of the name word for word: the user approved that name at the gate" in text


@pytest.mark.parametrize("name", DRAFT_TASKS)
def test_draft_task_exists_with_required_tags(name: str) -> None:
    text = _task(name)
    assert re.search(r"^tags: \[uipath-maestro-case, (smoke|e2e),", text, re.M)
    assert '"mode:build"' in text
    assert '"lifecycle:generate"' in text


@pytest.mark.parametrize("name", DRAFT_TASKS)
def test_task_judges_grade_the_final_message_alone(name: str) -> None:
    text = _task(name)
    joined = text.count("message can be joined to that line with no separator")
    assert joined
    assert text.count("A harness tag (`[ASSISTANT]`, `[RESULT - ...]`) is not text of the reply") == joined


@pytest.mark.parametrize("name", GATE_TASKS)
def test_gate_task_judges_pin_the_contract(name: str) -> None:
    text = _task(name)
    assert "Is this the case you want?" in text
    assert "outline ready" in text
    if name != "draft_request_is_gate":
        assert "status is `not checked`, the first line must hold that" in text


@pytest.mark.parametrize("name", REPORT_TASKS)
def test_final_report_task_judges_pin_the_contract(name: str) -> None:
    text = _task(name)
    assert ": built, validated" in text
    if name.startswith("auto"):
        assert "built, validated (auto mode)." in text
    else:
        assert re.search(r"then `\(draft\s+mode\)\.`", text)
        assert "The word `auto` never appears in the mode." in text
    assert "A sixth such line fails this item." in text


def test_task_judges_accept_both_studio_web_path_lines() -> None:
    for name in ("draft_skeleton", "draft_skeleton_timer", "draft_build_after_gate"):
        text = _task(name)
        assert "The outline is on the canvas." in text
        assert re.search(r"Open \w+ from the\s+Explorer to see the outline\.", text)


def test_skeleton_tasks_require_a_lookup_per_resource_kind() -> None:
    for name in ("draft_skeleton", "draft_skeleton_timer"):
        text = _task(name)
        for kind in ("processes", "Action Apps", "connections"):
            assert f'"Agent looked up {kind} in the tenant before the gate"' in text, (name, kind)
        assert "weight: 0\n" not in text, name
        for kind in ("process", "app"):
            pattern = next(c["command_pattern"] for c in yaml.safe_load(text)["success_criteria"]
                           if kind in c.get("command_pattern", "") and c["type"] == "command_executed")
            assert re.search(pattern, f"uip solution resources list --kind {kind.title()} --search claim --output json")
            assert not re.search(pattern, f"uip solution resources list --kind {kind.title()} --help")


def test_lookup_helper_and_loop() -> None:
    """A kind passed through a called shell function, a for-loop or a continued line counts; --help does not.

    Every row goes through the harness's haystacks (raw text and its shlex-normalized form) with re.DOTALL.
    """
    criteria = yaml.safe_load(_task("draft_skeleton"))["success_criteria"]
    for kind, other in (("Process", "App"), ("App", "Process")):
        p = next(c["command_pattern"] for c in criteria if c["type"] == "command_executed"
                 and f"(?i:{kind.lower()})" in c["command_pattern"])
        cont = "list \\\n  --kind"  # a backslash line continuation before --kind
        fn = 'q(){ uip solution resources list --kind "$1" --search "$2" --output json; }\n'
        assert _hits(p, f"{fn}for t in a b; do q {kind} \"$t\"; done")
        assert _hits(p, fn.replace("list --kind", cont) + f"q {kind} claim")
        assert _hits(p, fn.replace("uip", "$UIP").replace('"$1"', '"${1}"') + f"x=$(q {kind} claim)")
        assert _hits(p, fn.rstrip("\n") + f";q {kind} claim")
        assert not _hits(p, f"{fn}q {other} claim")
        assert not _hits(p, f"{fn}r {kind} claim")
        assert not _hits(p, fn.replace("--output json", "--help") + f"q {kind} claim")
        assert not _hits(p, fn.replace("--output json", "-h") + f"q {kind} claim")
        loop = 'do uip solution resources list --kind "$k" --search claim; done'
        assert _hits(p, f"for k in {kind} Queue; {loop}")
        assert _hits(p, f"for k in {kind}; {loop.replace('list --kind', cont)}")
        assert _hits(p, f"for k in {kind}; " + loop.replace("uip", "$UIP").replace('"$k"', '"${k}"'))
        assert not _hits(p, f"for k in {other} Queue; {loop}")
        assert not _hits(p, f"for k in {kind}; {loop.replace('claim', 'claim --help')}")
        assert not _hits(p, f"for k in {kind}; {loop.replace('claim', 'claim -h')}")
        assert _hits(p, f"uip solution resources {cont} {kind} --search claim")
        assert not _hits(p, f"uip solution resources {cont} {other} --search claim")
        assert not _hits(p, f"uip solution resources {cont} {kind} --help")


def test_gate_judges_read_the_plan_the_skeleton_grader_read() -> None:
    for name in ("draft_skeleton", "draft_skeleton_timer", "draft_no_tenant_calls"):
        criteria = yaml.safe_load(_task(name))["success_criteria"]
        grader = next(i for i, c in enumerate(criteria) if "check_draft_skeleton.py" in c.get("command", ""))
        judge = next(i for i, c in enumerate(criteria) if c["type"] == "llm_judge")
        assert criteria[grader]["command"].endswith("--export draft-gate-plan.json"), name
        assert grader < judge, name
        assert criteria[judge]["files"] == ["draft-gate-plan.json"], name
        assert "If the attached file is `<file not found>`,\n" in criteria[judge]["prompt"], name
        assert "judge this item on the lines alone" not in criteria[judge]["prompt"], name


def test_no_tenant_task_forbids_every_lookup() -> None:
    text = _task("draft_no_tenant_calls")
    assert "stop before tenant work" in text
    assert '"Agent ran no tenant resource lookup: the request forbids tenant work"' in text
    assert "The status is `not checked` for every box" in text
    assert "Agent looked up" not in text


def test_e2e_task_checks_the_plan_shown_at_the_gate() -> None:
    text = _task("draft_build_after_gate")
    task = yaml.safe_load(text)
    assert task["simulation"]["check_criteria"] == "both"
    assert task["simulation"]["stop_on_criteria_pass"] is False
    assert [s["command"] for s in task["pre_run"]] == ["python3 _setup/save_gate_plan.py --reset"]
    commands = [c.get("command", "") for c in task["success_criteria"]]
    save = commands.index("python3 _setup/save_gate_plan.py")
    grade = next(i for i, c in enumerate(commands) if "draft/check_gate_snapshot.py" in c)
    assert save < grade
    assert task["success_criteria"][save]["weight"] == 0
    # A command that runs between turns may not name the token: the reference is not staged there.
    assert not [c for c in commands if "$REFERENCE_DIR" in c]
