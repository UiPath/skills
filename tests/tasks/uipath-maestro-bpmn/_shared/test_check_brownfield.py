"""Scoring-step count (step 4) in patterns/ai_decision_review/check_brownfield."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parents[1] / "patterns" / "ai_decision_review"
_spec = importlib.util.spec_from_file_location("check_brownfield", _DIR / "check_brownfield.py")
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)

FIXTURE = (_DIR / "fixture" / "ClaimsIntake.bpmn").read_text(encoding="utf-8")
OLD_FLOW = '<bpmn:sequenceFlow id="Flow_ST" sourceRef="Task_Score" targetRef="Task_Settle" />'


def _task(name: str, outputs: list[tuple[str, str]], body: str = "", kind: str = "scriptTask") -> str:
    # An empty type leaves the type attribute out.
    outs = "".join(
        f'<uipath:output name="o{i}"' + (f' type="{t}"' if t else "") + f' var="{v}" source="=result.o{i}" />'
        for i, (v, t) in enumerate(outputs)
    )
    return f'<bpmn:{kind} id="Task_X" name="{name}"><bpmn:extensionElements><uipath:mapping>{outs}</uipath:mapping></bpmn:extensionElements>{body}</bpmn:{kind}>'


def _sdk_task(name: str, kind: str, type_value: str, outputs: list[tuple[str, str, str]]) -> str:
    # The shape maestro-builder-sdk serializes: a uipath:type, and (var, type, source) output rows.
    outs = "".join(f'<uipath:output name="o{i}" type="{t}" source="{src}" var="{v}" />' for i, (v, t, src) in enumerate(outputs))
    return (
        f'<bpmn:{kind} id="Task_X" name="{name}"><bpmn:extensionElements><uipath:activity version="v1">'
        f'<uipath:type value="{type_value}" version="v1" />{outs}</uipath:activity></bpmn:extensionElements></bpmn:{kind}>'
    )


_AGENT = ("serviceTask", "Orchestrator.StartAgentJob")
_RULE = ("businessRuleTask", "Orchestrator.BusinessRules")
_SCRIPT = ("scriptTask", "BPMN.Variables")
_AGENT_RESPONSE = ("x_processResponse", "Orchestrator.RunJob", "=result")
_RULE_RESPONSE = [("x_businessRuleResponse", "jsonSchema", "=result"), ("x_Error", "jsonSchema", "=Error")]
_SCRIPT_RESPONSE = [("x_response", "jsonSchema", "=result.response"), ("x_Error", "jsonSchema", "=Error")]


def _write(tmp_path: Path, task: str) -> None:
    # The fixture with `task` between Task_Score and a gate on the existing score that routes to review or settle.
    added = (
        f'{task}<bpmn:exclusiveGateway id="Gate" /><bpmn:userTask id="Review" />'
        '<bpmn:sequenceFlow id="Flow_ST" sourceRef="Task_Score" targetRef="Task_X" />'
        '<bpmn:sequenceFlow id="F1" sourceRef="Task_X" targetRef="Gate" />'
        '<bpmn:sequenceFlow id="F2" sourceRef="Gate" targetRef="Task_Settle">'
        "<bpmn:conditionExpression>=vars.Var_ConfidenceScore &gt;= 0.8</bpmn:conditionExpression></bpmn:sequenceFlow>"
        '<bpmn:sequenceFlow id="F3" sourceRef="Gate" targetRef="Review" />'
        '<bpmn:sequenceFlow id="F4" sourceRef="Review" targetRef="Task_Settle" />'
    )
    (tmp_path / "ClaimsIntake.bpmn").write_text(FIXTURE.replace(OLD_FLOW, added), encoding="utf-8")


@pytest.mark.parametrize(
    "task",
    [
        # Shape of a stored run: the guide's validation step before the gate, writing a flag and a reason.
        _task(
            "Validate Confidence Score",
            [("Task_V_response", "jsonSchema"), ("Var_ScoreValid", "boolean"), ("Var_ReviewReason", "string")],
            "<bpmn:script>const s = vars.Var_ConfidenceScore; return { o1: s >= 0 };</bpmn:script>",
        ),
        # The guide's businessRule form: no script, the score is never named in the node.
        _task("Validate Confidence", [("Var_ValidationPassed", "boolean")], kind="businessRuleTask"),
        _sdk_task("Validate confidence score", *_SCRIPT, [*_SCRIPT_RESPONSE, ("validationPassed", "boolean", "=result.response.ok")]),
    ],
)
def test_validation_step_is_not_a_scorer(tmp_path, monkeypatch, task) -> None:
    _write(tmp_path, task)
    monkeypatch.chdir(tmp_path)
    checker.main()


@pytest.mark.parametrize(
    "task",
    [
        # Rescores into the existing variable, also with padding in the attribute.
        _task("Score Claim Again", [("Var_ConfidenceScore", "number")]),
        _task("Validate Score", [(" Var_ConfidenceScore", "boolean"), ("Var_ScoreValid", "boolean")]),
        # Blends the existing score into a new number the gate can read.
        _task("Score Claim (AI)", [("Var_AiConfidence", "number")], "<bpmn:script>return { o0: (vars.Var_ConfidenceScore + 0.4) / 2 };</bpmn:script>"),
        # An analyzer passed the existing score, or a classifier with an integer output, or no outputs at all.
        _task("Confidence Analyzer", [("Var_AgentScore", "Double")], kind="serviceTask"),
        _task("Classify Claim", [("Var_ClaimClass", "integer")], kind="businessRuleTask"),
        _task("Score Claim Twice", []),
        # A rescorer into a new variable whose output has no type attribute.
        _task("Score Claim (AI)", [("Var_AiScore", "")]),
        # SDK nodes with only their whole-response rows, and an agent that maps only its decision.
        _sdk_task("Score claim", *_AGENT, [_AGENT_RESPONSE]),
        _sdk_task("Score claim rules", *_RULE, _RULE_RESPONSE),
        _sdk_task("Score claim again", *_SCRIPT, _SCRIPT_RESPONSE),
        _sdk_task("Score claim (AI)", *_AGENT, [_AGENT_RESPONSE, ("aiDecision", "string", "=Decision")]),
        # The other agent task types, each with only a non-numeric response row.
        _sdk_task("Score claim (agent)", "serviceTask", "Intsvc.SyncAgentExecution", [("x_response", "custom", ".")]),
        _sdk_task("Score claim (agent)", "serviceTask", "Intsvc.AsyncAgentExecution", [("x_response", "custom", ".")]),
        _sdk_task("Score claim (A2A)", "serviceTask", "A2A.AgentExecution", [("x_response", "custom", ".")]),
        _sdk_task("Score claim process", "serviceTask", "Orchestrator.StartAgenticProcess", [_AGENT_RESPONSE]),
    ],
)
def test_second_scoring_step_is_still_counted(tmp_path, monkeypatch, task) -> None:
    _write(tmp_path, task)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as excinfo:
        checker.main()
    assert "more than one scoring step" in str(excinfo.value)
