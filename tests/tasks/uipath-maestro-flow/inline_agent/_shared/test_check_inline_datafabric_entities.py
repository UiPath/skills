"""Unit tests for the question and answer tracing in check_inline_datafabric_entities.py.

Each case is a compiled-flow dict in the shape the SDK writes. The checks must
follow a value along the path that reaches the node, read references as code
(not as text inside a string), and accept a value forwarded through a variable.
"""

import copy
import importlib.util
import sys
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "check_inline_datafabric_entities", Path(__file__).resolve().parent / "check_inline_datafabric_entities.py"
)
check = importlib.util.module_from_spec(_SPEC)
# The checker imports its own `_shared` package; a suite-wide run has already
# imported another directory under that name, so load it with that one set aside.
_OTHER_SHARED = {name: sys.modules.pop(name) for name in list(sys.modules) if name.split(".")[0] == "_shared"}
try:
    _SPEC.loader.exec_module(check)
finally:
    for name in [n for n in sys.modules if n.split(".")[0] == "_shared"]:
        del sys.modules[name]
    sys.modules.update(_OTHER_SHARED)

QUESTION = {"id": "question", "direction": "in", "type": "string", "triggerNodeId": "start"}
AGENT_JSON = {"messages": [{"role": "user", "content": "{{input.start__output__question}}"}]}


def js(expression: str) -> dict:
    return {"type": "jsExpression", "expression": expression}


def end(node_id: str, answer: str | None) -> dict:
    outputs = {} if answer is None else {"answer": {"type": "string", "source": js(answer), "var": "answer"}}
    return {"id": node_id, "type": "core.control.end", "outputs": outputs}


def edge(source: str, port: str, target: str) -> dict:
    return {"sourceNodeId": source, "sourcePort": port, "targetNodeId": target, "targetPort": "input"}


def base_flow() -> dict:
    """start -> agent -> end, returning the agent's answer."""
    return {
        "nodes": [
            {"id": "start", "type": "core.trigger.manual"},
            {
                "id": "agent",
                "type": "uipath.agent.autonomous",
                "inputs": {
                    "agentInputVariables": [
                        {"id": "start__output__question", "binding": "=js:$vars.start.output.question"}
                    ],
                    "agentOutputVariables": [{"id": "answer", "type": "string"}],
                },
            },
            {"id": "entities", "type": "uipath.agent.resource.context.datafabricentityset"},
            end("end", "$vars.agent.output.answer"),
        ],
        "edges": [
            edge("start", "output", "agent"),
            edge("agent", "context", "entities"),
            edge("agent", "success", "end"),
        ],
        "variables": {"globals": [QUESTION], "variableUpdates": {}},
    }


def node(flow: dict, node_id: str) -> dict:
    return next(n for n in flow["nodes"] if n["id"] == node_id)


def branching_flow() -> dict:
    """start -> agent -> route, which goes to `left` (-> endLeft) or straight to endRight."""
    flow = base_flow()
    flow["nodes"] = [n for n in flow["nodes"] if n["id"] != "end"] + [
        {"id": "route", "type": "core.logic.decision"},
        {"id": "left", "type": "core.action.script"},
        end("endLeft", "$vars.reply"),
        end("endRight", "$vars.reply"),
    ]
    flow["edges"] = [
        edge("start", "output", "agent"),
        edge("agent", "success", "route"),
        edge("route", "true", "left"),
        edge("left", "success", "endLeft"),
        edge("route", "false", "endRight"),
    ]
    return flow


def answer(flow: dict) -> None:
    check.assert_answer_from_agent(flow, node(flow, "agent"))


def question(flow: dict, agent_json: dict = AGENT_JSON) -> None:
    check.assert_question_reaches_agent(flow, QUESTION, node(flow, "agent"), agent_json)


def test_direct_read_and_binding_pass():
    flow = base_flow()
    answer(flow)
    question(flow)


def test_answer_through_a_variable_the_agent_step_updates_passes():
    flow = base_flow()
    node(flow, "end")["outputs"]["answer"]["source"] = js("$vars.answerValue")
    flow["variables"]["variableUpdates"] = {
        "agent": [{"variableId": "answerValue", "expression": js("$vars.agent.output.answer")}]
    }
    answer(flow)


@pytest.mark.parametrize(
    "expression",
    ['"$vars.agent.output.answer"', "'$vars.agent.output.answer'", "`$vars.agent.output.answer`", '"42"'],
)
def test_answer_that_is_a_string_literal_fails(expression):
    flow = base_flow()
    node(flow, "end")["outputs"]["answer"]["source"] = js(expression)
    with pytest.raises(SystemExit, match="does not read an answer the agent produced"):
        answer(flow)


def test_answer_in_a_template_interpolation_passes():
    flow = base_flow()
    node(flow, "end")["outputs"]["answer"]["source"] = js("`Answer: ${$vars.agent.output.answer}`")
    answer(flow)


def test_constant_answer_with_an_unrelated_update_fails():
    flow = base_flow()
    node(flow, "end")["outputs"]["answer"]["source"] = js('"42"')
    flow["variables"]["variableUpdates"] = {
        "agent": [{"variableId": "auditCopy", "expression": js("$vars.agent.output.answer")}]
    }
    with pytest.raises(SystemExit, match="does not read an answer the agent produced"):
        answer(flow)


def test_update_on_one_branch_does_not_reach_the_other_end():
    flow = branching_flow()
    flow["variables"]["variableUpdates"] = {
        "left": [{"variableId": "reply", "expression": js("$vars.agent.output.answer")}]
    }
    with pytest.raises(SystemExit, match="End 'endRight'"):
        answer(flow)


def test_update_before_the_branch_reaches_both_ends():
    flow = branching_flow()
    flow["variables"]["variableUpdates"] = {
        "agent": [{"variableId": "reply", "expression": js("$vars.agent.output.answer")}]
    }
    answer(flow)


def test_later_update_on_the_path_replaces_the_agent_value():
    flow = branching_flow()
    flow["variables"]["variableUpdates"] = {
        "agent": [{"variableId": "reply", "expression": js("$vars.agent.output.answer")}],
        "left": [{"variableId": "reply", "expression": js('"overwritten"')}],
    }
    with pytest.raises(SystemExit, match="End 'endLeft'"):
        answer(flow)


def bypass_flow() -> dict:
    """start -> route, which goes through the agent or straight to the one shared End."""
    flow = base_flow()
    flow["nodes"].insert(1, {"id": "route", "type": "core.logic.decision"})
    flow["edges"] = [
        edge("start", "output", "route"),
        edge("route", "true", "agent"),
        edge("agent", "success", "end"),
        edge("route", "false", "end"),
    ]
    return flow


def test_shared_end_reached_by_a_path_that_skips_the_agent_fails():
    with pytest.raises(SystemExit, match="on the path start -> route does not read"):
        answer(bypass_flow())


def test_self_update_after_the_agent_sets_the_variable_passes():
    flow = branching_flow()
    flow["variables"]["variableUpdates"] = {
        "agent": [{"variableId": "reply", "expression": js("$vars.agent.output.answer")}],
        "left": [{"variableId": "reply", "expression": js("$vars.reply.trim()")}],
    }
    answer(flow)


def test_self_update_with_no_earlier_value_fails():
    flow = branching_flow()
    flow["variables"]["variableUpdates"] = {
        "left": [{"variableId": "reply", "expression": js("$vars.reply.trim()")}],
    }
    with pytest.raises(SystemExit, match="End 'endLeft'"):
        answer(flow)


def test_many_rejoining_branches_fail_without_enumerating_every_path():
    flow = base_flow()
    flow["nodes"] = [n for n in flow["nodes"] if n["id"] != "end"] + [end("end", '"42"')]
    flow["edges"] = [edge("start", "output", "agent"), edge("agent", "success", "d0")]
    for i in range(40):
        flow["nodes"] += [{"id": f"d{i}", "type": "core.logic.decision"}, {"id": f"l{i}", "type": "core.action.script"}]
        nxt = f"d{i + 1}" if i < 39 else "end"
        flow["edges"] += [edge(f"d{i}", "true", f"l{i}"), edge(f"l{i}", "success", nxt), edge(f"d{i}", "false", nxt)]
    with pytest.raises(SystemExit, match="does not read an answer the agent produced"):
        answer(flow)


def test_reachable_end_with_no_answer_fails():
    flow = branching_flow()
    flow["variables"]["variableUpdates"] = {
        "agent": [{"variableId": "reply", "expression": js("$vars.agent.output.answer")}]
    }
    node(flow, "endRight")["outputs"] = {}
    with pytest.raises(SystemExit, match="End 'endRight' maps no 'answer'"):
        answer(flow)


def test_unreachable_end_is_ignored():
    flow = base_flow()
    flow["nodes"].append(end("orphan", None))
    answer(flow)


def test_question_from_another_step_fails():
    flow = base_flow()
    flow["nodes"].insert(1, {"id": "seed", "type": "core.action.script"})
    flow["edges"] = [edge("start", "output", "seed"), edge("seed", "success", "agent"), edge("agent", "success", "end")]
    node(flow, "agent")["inputs"]["agentInputVariables"][0]["binding"] = "=js:$vars.seed.output.question"
    with pytest.raises(SystemExit, match="no agent input is bound"):
        question(flow)


def test_second_entry_point_cannot_use_the_first_ones_question():
    flow = base_flow()
    flow["nodes"].insert(1, {"id": "schedule", "type": "core.trigger.scheduled"})
    flow["edges"].append(edge("schedule", "output", "agent"))
    with pytest.raises(SystemExit, match="no agent input is bound"):
        question(flow)


def test_question_from_a_trigger_other_than_the_declared_one_fails():
    flow = base_flow()
    flow["nodes"][0]["id"] = "schedule"
    flow["edges"][0] = edge("schedule", "output", "agent")
    node(flow, "agent")["inputs"]["agentInputVariables"][0]["binding"] = "=js:$vars.schedule.output.question"
    with pytest.raises(SystemExit, match="no agent input is bound"):
        question(flow)


def test_question_forwarded_through_a_variable_passes():
    flow = base_flow()
    flow["nodes"].insert(1, {"id": "copy", "type": "core.action.script"})
    flow["edges"] = [edge("start", "output", "copy"), edge("copy", "success", "agent"), edge("agent", "success", "end")]
    flow["variables"]["variableUpdates"] = {
        "copy": [{"variableId": "questionCopy", "expression": js("$vars.start.output.question")}]
    }
    node(flow, "agent")["inputs"]["agentInputVariables"] = [{"id": "questionCopy", "binding": "=js:$vars.questionCopy"}]
    question(flow, {"messages": [{"role": "user", "content": "{{ input.questionCopy }}"}]})


def test_question_variable_set_from_a_constant_fails():
    flow = base_flow()
    flow["variables"]["variableUpdates"] = {"start": [{"variableId": "questionCopy", "expression": js('"hello"')}]}
    node(flow, "agent")["inputs"]["agentInputVariables"] = [{"id": "questionCopy", "binding": "=js:$vars.questionCopy"}]
    with pytest.raises(SystemExit, match="no agent input is bound"):
        question(flow)


@pytest.mark.parametrize(
    "content",
    ["Read input.start__output__question", "{{input.start__output__questionType}}"],
)
def test_prompt_without_the_full_token_fails(content):
    with pytest.raises(SystemExit, match="no prompt interpolates it"):
        question(base_flow(), {"messages": [{"role": "user", "content": content}]})


def test_agent_no_trigger_path_reaches_fails():
    flow = base_flow()
    flow["edges"] = [e for e in flow["edges"] if e["targetNodeId"] != "agent"]
    with pytest.raises(SystemExit, match="no path leads from the trigger"):
        question(copy.deepcopy(flow))
