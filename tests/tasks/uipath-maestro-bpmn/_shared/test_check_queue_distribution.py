"""Outcome-branch marking in patterns/queue_distribution/check_greenfield."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_CHECKER = Path(__file__).resolve().parents[1] / "patterns" / "queue_distribution" / "check_greenfield.py"

QUEUE_START = (
    '<bpmn:startEvent id="Start"><bpmn:extensionElements><uipath:event>'
    '<uipath:type value="Orchestrator.QueueItemAdded" version="v2" /><uipath:context>'
    '<uipath:input name="queueName" type="string" value="=bindings.claimsQueue" />'
    '<uipath:input name="_label" type="string" value="ClaimsQueue" /></uipath:context>'
    "</uipath:event></bpmn:extensionElements></bpmn:startEvent>"
)
QUEUE_BINDING = (
    '<bpmn:extensionElements><uipath:bindings><uipath:binding id="claimsQueue" name="name" type="string" '
    'default="ClaimsQueue" resource="queue" resourceKey="ClaimsQueue" propertyAttribute="name" />'
    "</uipath:bindings></bpmn:extensionElements>"
)
NODES = (
    '<bpmn:sendTask id="Work" />'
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


def _load():
    spec = importlib.util.spec_from_file_location("queue_distribution_check", _CHECKER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


checker = _load()


def _write(
    tmp_path: Path, flows: list[tuple[str, str]], start: str = QUEUE_START, binding: str = QUEUE_BINDING
) -> None:
    flow_xml = "".join(
        f'<bpmn:sequenceFlow id="F{i}" sourceRef="{s}" targetRef="{t}" />' for i, (s, t) in enumerate(flows)
    )
    (tmp_path / "ClaimWorker").mkdir()
    (tmp_path / "ClaimWorker" / "ClaimWorker.bpmn").write_text(
        '<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" '
        'xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI" xmlns:uipath="http://uipath.org/schema/bpmn">'
        f'<bpmn:process id="P">{binding}{start}{NODES}{flow_xml}</bpmn:process>'
        '<bpmndi:BPMNDiagram id="D"><bpmndi:BPMNPlane id="Pl" bpmnElement="P" /></bpmndi:BPMNDiagram>'
        "</bpmn:definitions>",
        encoding="utf-8",
    )


@pytest.mark.parametrize("flows", [DIRECT, NAMED_JOIN, TASK_FIRST], ids=["direct-heads", "named-failure-join", "task-before-marking"])
def test_marked_branches_accepted(tmp_path, monkeypatch, flows) -> None:
    _write(tmp_path, flows)
    monkeypatch.chdir(tmp_path)
    checker.main()


@pytest.mark.parametrize(
    "start",
    [
        '<bpmn:startEvent id="Start" />',
        # A plain start that only maps a process input: nothing connects it to the queue.
        QUEUE_START.replace("Orchestrator.QueueItemAdded", "BPMN.Variables"),
    ],
    ids=["untyped-start", "input-mapping-start"],
)
def test_start_without_queue_type_rejected(tmp_path, monkeypatch, start) -> None:
    _write(tmp_path, DIRECT, start)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exc:
        checker.main()
    assert "is not Orchestrator.QueueItemAdded" in str(exc.value)


_READ = "=bindings.claimsQueue"


@pytest.mark.parametrize(
    "start",
    [
        QUEUE_START.replace(_READ, "ClaimsQueue"),
        QUEUE_START.replace(_READ, "=js:bindings.claimsQueue"),
        # The run reads `name` when `queueName` is absent.
        QUEUE_START.replace('name="queueName"', 'name="name"'),
    ],
    ids=["literal", "js-binding", "name-key"],
)
def test_queue_name_forms_accepted(tmp_path, monkeypatch, start) -> None:
    _write(tmp_path, DIRECT, start)
    monkeypatch.chdir(tmp_path)
    checker.main()


@pytest.mark.parametrize(
    ("start", "binding"),
    [
        # Only the label names the queue; no run reads it.
        (QUEUE_START.replace('name="queueName"', 'name="other"'), QUEUE_BINDING),
        (QUEUE_START.replace(_READ, ""), QUEUE_BINDING),
        (QUEUE_START, ""),
        (QUEUE_START.replace(_READ, "OrdersQueue"), QUEUE_BINDING),
        # The key still says ClaimsQueue, but the run reads the binding's value.
        (QUEUE_START, QUEUE_BINDING.replace('default="ClaimsQueue"', 'default="OrdersQueue"')),
        # `queueName` wins over a correct `name`.
        (
            QUEUE_START.replace(_READ, "OrdersQueue").replace(
                "</uipath:context>", '<uipath:input name="name" value="ClaimsQueue" /></uipath:context>'
            ),
            QUEUE_BINDING,
        ),
    ],
    ids=["missing", "empty", "undeclared-binding", "wrong-literal", "wrong-binding-value", "wrong-queueName-right-name"],
)
def test_start_on_no_or_wrong_queue_rejected(tmp_path, monkeypatch, start, binding) -> None:
    _write(tmp_path, DIRECT, start, binding)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exc:
        checker.main()
    assert "the start event reads queue" in str(exc.value)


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
    ],
    ids=["join-to-end", "join-to-bare-task", "task-to-end", "marking-after-end", "split-not-join",
         "loop-via-join", "loop-via-task"],
)
def test_unmarked_branch_rejected(tmp_path, monkeypatch, flows) -> None:
    _write(tmp_path, flows)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exc:
        checker.main()
    assert "outcome branches start with an activity" in str(exc.value)
