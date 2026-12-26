"""Outcome-branch marking in patterns/queue_distribution/check_greenfield."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_CHECKER = Path(__file__).resolve().parents[1] / "patterns" / "queue_distribution" / "check_greenfield.py"

NODES = (
    '<bpmn:startEvent id="Start" /><bpmn:sendTask id="Work" />'
    '<bpmn:boundaryEvent id="Err" attachedToRef="Work" /><bpmn:task id="Record" />'
    '<bpmn:exclusiveGateway id="Gate" /><bpmn:exclusiveGateway id="FailJoin" />'
    '<bpmn:serviceTask id="SetOk" /><bpmn:serviceTask id="Postpone" /><bpmn:serviceTask id="SetFailed" />'
    '<bpmn:endEvent id="EndOk" /><bpmn:endEvent id="EndLater" /><bpmn:endEvent id="EndFailed" />'
)
TRUNK = [
    ("Start", "Work"), ("Work", "Gate"),
    ("Gate", "SetOk"), ("SetOk", "EndOk"),
    ("Gate", "Postpone"), ("Postpone", "EndLater"),
]
DIRECT = TRUNK + [("Gate", "SetFailed"), ("SetFailed", "EndFailed")]
# The failed arm and the error handler share one marking step behind a named join.
NAMED_JOIN = TRUNK + [
    ("Err", "Record"), ("Record", "FailJoin"),
    ("Gate", "FailJoin"), ("FailJoin", "SetFailed"), ("SetFailed", "EndFailed"),
]
# A plain task (recording the failure reason) sits before the marking step on the arm.
TASK_FIRST = TRUNK + [("Gate", "Record"), ("Record", "SetFailed"), ("SetFailed", "EndFailed")]
# "Succeeded or not", then "failed or later".
IN_A_ROW = [
    ("Start", "Work"), ("Work", "Gate"), ("Gate", "SetOk"), ("SetOk", "EndOk"), ("Gate", "FailJoin"),
    ("FailJoin", "SetFailed"), ("SetFailed", "EndFailed"), ("FailJoin", "Postpone"), ("Postpone", "EndLater"),
]
# The work step that fails takes the way of its error; the decision tells the other two apart.
FAILS_ON_ERROR = TRUNK + [("Err", "SetFailed"), ("SetFailed", "EndFailed")]


def _load():
    spec = importlib.util.spec_from_file_location("queue_distribution_check", _CHECKER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


checker = _load()


def _write(tmp_path: Path, flows: list[tuple[str, str]]) -> None:
    flow_xml = "".join(
        f'<bpmn:sequenceFlow id="F{i}" sourceRef="{s}" targetRef="{t}" />' for i, (s, t) in enumerate(flows)
    )
    (tmp_path / "ClaimWorker").mkdir()
    (tmp_path / "ClaimWorker" / "ClaimWorker.bpmn").write_text(
        '<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" '
        'xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI">'
        f'<bpmn:process id="P">{NODES}{flow_xml}</bpmn:process>'
        '<bpmndi:BPMNDiagram id="D"><bpmndi:BPMNPlane id="Pl" bpmnElement="P" /></bpmndi:BPMNDiagram>'
        "</bpmn:definitions>",
        encoding="utf-8",
    )


@pytest.mark.parametrize("flows", [DIRECT, NAMED_JOIN, TASK_FIRST, IN_A_ROW, FAILS_ON_ERROR],
                         ids=["direct-heads", "named-failure-join", "task-before-marking", "decisions-in-a-row", "failed-on-error"])
def test_marked_branches_accepted(tmp_path, monkeypatch, flows) -> None:
    _write(tmp_path, flows)
    monkeypatch.chdir(tmp_path)
    checker.main()


@pytest.mark.parametrize(
    "flows",
    [
        # The join leads straight to the end: the failed item is never marked.
        TRUNK + [("Gate", "FailJoin"), ("FailJoin", "EndFailed")],
        # The join leads to a bare task, not an activity that marks the transaction.
        TRUNK + [("Err", "Record"), ("Gate", "FailJoin"), ("FailJoin", "Record"), ("Record", "EndFailed")],
        # A plain task straight to the end: the failed item is never marked.
        TRUNK + [("Gate", "Record"), ("Record", "EndFailed")],
        # The marking step hangs off the end event, after the branch has ended.
        TRUNK + [("Gate", "EndFailed"), ("EndFailed", "SetFailed")],
        # A second split is not a join: its arms are not followed.
        TRUNK + [("Gate", "FailJoin"), ("FailJoin", "SetFailed"), ("FailJoin", "EndFailed"),
                 ("SetFailed", "EndFailed")],
        # Retry-later loops back through a join to the work step instead of postponing.
        [("Start", "FailJoin"), ("FailJoin", "Work"), ("Work", "Gate"), ("Gate", "SetOk"), ("SetOk", "EndOk"),
         ("Gate", "SetFailed"), ("SetFailed", "EndFailed"), ("Gate", "FailJoin")],
        # Retry-later loops back through a plain task to the work step.
        [("Start", "Work"), ("Work", "Gate"), ("Gate", "SetOk"), ("SetOk", "EndOk"),
         ("Gate", "SetFailed"), ("SetFailed", "EndFailed"), ("Gate", "Record"), ("Record", "Work")],
        # Decisions in a row, and the item to try again later is never marked.
        [f for f in IN_A_ROW if "Postpone" not in f] + [("FailJoin", "EndLater")],
        # The error is caught, and the queue isn't told.
        TRUNK + [("Err", "EndFailed")],
    ],
    ids=["join-to-end", "join-to-bare-task", "task-to-end", "marking-after-end", "split-not-join",
         "loop-via-join", "loop-via-task", "in-a-row-unmarked", "error-unmarked"],
)
def test_unmarked_branch_rejected(tmp_path, monkeypatch, flows) -> None:
    _write(tmp_path, flows)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exc:
        checker.main()
    assert "outcome branches start with an activity" in str(exc.value)


@pytest.mark.parametrize("inside, code", [("<bpmn:subProcess id=\"Group\">{}</bpmn:subProcess>", 0), ("{}", 1)], ids=["in-a-group", "beside-the-first"])
def test_only_the_process_starts_count(tmp_path, monkeypatch, inside, code) -> None:
    """A group around the work has a start of its own; a second start of the process handles the item twice."""
    _write(tmp_path, DIRECT)
    path = tmp_path / "ClaimWorker" / "ClaimWorker.bpmn"
    second = inside.format('<bpmn:startEvent id="In" /><bpmn:endEvent id="Out" />')
    path.write_text(path.read_text(encoding="utf-8").replace("</bpmn:process>", second + "</bpmn:process>"), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    if not code:
        return checker.main()
    with pytest.raises(SystemExit) as exc:
        checker.main()
    assert "exactly one start event" in str(exc.value)
