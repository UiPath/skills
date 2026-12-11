"""check_slack_trigger_channel needs the channel in the body input's filters.expression."""

from __future__ import annotations

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import check_slack_trigger_channel as grader  # noqa: E402


def _start(
    body: dict | None, connector: str = "uipath-salesforce-slack", node_id: str = "Event_start", operation: str = "CHANNEL_MESSAGE_POSTED"
) -> str:
    body_input = (
        f'<uipath:input name="body" type="json" target="body"><![CDATA[{json.dumps(body)}]]></uipath:input>'
        if body is not None
        else ""
    )
    return (
        f'<bpmn:startEvent id="{node_id}"><bpmn:extensionElements><uipath:event version="v1">'
        '<uipath:type value="Intsvc.EventTrigger" version="v1" /><uipath:context>'
        f'<uipath:input name="connectorKey" type="string" value="{connector}" />'
        f'<uipath:input name="operation" type="string" value="{operation}" />'
        f"</uipath:context>{body_input}</uipath:event></bpmn:extensionElements>"
        "<bpmn:messageEventDefinition /></bpmn:startEvent>"
    )


def _process(*starts: str) -> str:
    return (
        '<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" '
        'xmlns:uipath="http://uipath.org/schema/bpmn"><bpmn:process id="Process_1">'
        + "".join(starts)
        + "</bpmn:process></bpmn:definitions>"
    )


def _bpmn(body: dict | None, connector: str = "uipath-salesforce-slack") -> str:
    return _process(_start(body, connector))


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)

    def go(xml: str) -> int:
        folder = tmp_path / "SlackChannelTrigger"
        folder.mkdir(exist_ok=True)
        (folder / "SlackChannelTrigger.bpmn").write_text(xml, encoding="utf-8")
        try:
            grader.main()
        except SystemExit as exit_:
            return 1 if exit_.code not in (0, None) else 0
        return 0

    return go


@pytest.mark.parametrize(
    "expression",
    ["channel_id == 'C0123ABCDEF'", "channel_id=='C0123ABCDEF'", "(channel_id == 'C0123ABCDEF') && ts != ''"],
)
def test_passes_with_the_channel_in_the_expression(run, expression) -> None:
    assert run(_bpmn({"filters": {"expression": expression}})) == 0


@pytest.mark.parametrize(
    "body",
    [
        None,
        {"filters": {"expression": ""}},
        {"queryParams": {"channel_id": "C0123ABCDEF"}},
        {"filters": {"expression": "channel_id == 'C0OTHER'"}},
        {"filters": {"expression": "!(channel_id == 'C0123ABCDEF')"}},
        {"filters": {"expression": "channel_id == 'C0123ABCDEF' || true"}},
        {"filters": {"expression": "channel_id == 'C0123ABCDEF' || channel_id == 'C0OTHER'"}},
        {"filters": {"expression": "channel_id == 'C0OTHER' || channel_id == 'C0123ABCDEF'"}},
        {"filters": {"expression": "channel_id == 'C0123ABCDEFX'"}},
    ],
    ids=["no-body", "empty-expression", "params-only", "wrong-channel", "negated", "or-true", "or-other", "or-first", "wrong-literal"],
)
def test_fails_without_the_channel_in_the_expression(run, body) -> None:
    assert run(_bpmn(body)) == 1


def test_fails_for_another_connector(run) -> None:
    assert run(_bpmn({"filters": {"expression": "channel_id == 'C0123ABCDEF'"}}, connector="uipath-microsoft-outlook365")) == 1


FILTERED = {"filters": {"expression": "channel_id == 'C0123ABCDEF'"}}


def test_passes_when_every_slack_start_is_filtered(run) -> None:
    assert run(_process(_start(FILTERED, node_id="A"), _start(FILTERED, node_id="B"))) == 0


@pytest.mark.parametrize("unfiltered", [None, {"filters": {"expression": ""}}, {"filters": {"expression": "channel_id == 'C0OTHER'"}}])
@pytest.mark.parametrize("filtered_first", [True, False])
def test_fails_when_one_slack_start_is_filtered_and_another_is_not(run, unfiltered, filtered_first) -> None:
    starts = [_start(FILTERED, node_id="A"), _start(unfiltered, node_id="B")]
    assert run(_process(*(starts if filtered_first else starts[::-1]))) == 1


@pytest.mark.parametrize("operation", ["SLACK_EVENT_MESSAGE", "CHANNEL_MESSAGE_POSTED", "chat-message-posted", "Channel message posted"])
def test_accepts_message_posted_spellings(run, operation) -> None:
    assert run(_process(_start(FILTERED, operation=operation))) == 0


@pytest.mark.parametrize("operation", ["CHAT_MESSAGE_UPDATED", "REACTION_ADDED_IN_SLACK"])
def test_fails_for_a_slack_event_that_is_not_message_posted(run, operation) -> None:
    assert run(_process(_start(FILTERED, operation=operation))) == 1
    assert run(_process(_start(FILTERED, node_id="A"), _start(FILTERED, node_id="B", operation=operation))) == 1
