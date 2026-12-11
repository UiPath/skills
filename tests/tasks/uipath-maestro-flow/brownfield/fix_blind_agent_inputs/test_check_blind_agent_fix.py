"""check_blind_agent_fix passes the valid fix shapes and fails the states that run blind or fail input validation."""

from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixture" / "DeliveryTriage" / "Flow"
AGENT = "ba3f642a-5b09-48ea-8048-5ea220077a22"
SIX = {
    "normalize__output": {"x-uipath-type": "object"},
    "location__output": {"x-uipath-type": "object"},
    "weather__output__body": {"x-uipath-type": "object"},
    "normalize__output__promisedDate": {"type": "string"},
    "today__output": {"type": "string"},
    "manualTrigger1__output__customerEmail": {"type": "string"},
}


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = _load("check_blind_agent_fix", HERE / "check_blind_agent_fix.py")
preserved = _load("check_brownfield_preserved", HERE.parents[1] / "_shared" / "check_brownfield_preserved.py")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    dst = tmp_path / "Flow"
    shutil.copytree(FIXTURE, dst)
    return dst


def _flow(project: Path) -> dict:
    return json.loads((project / "new.flow").read_text(encoding="utf-8"))


def _save_flow(project: Path, flow: dict) -> None:
    (project / "new.flow").write_text(json.dumps(flow, indent=2), encoding="utf-8")


def _assess(flow: dict) -> dict:
    return next(n for n in flow["nodes"] if n["id"] == "assess")


def _set_schema(project: Path, props: dict) -> None:
    path = project / AGENT / "agent.json"
    agent = json.loads(path.read_text(encoding="utf-8"))
    agent["inputSchema"]["properties"] = props
    path.write_text(json.dumps(agent, indent=2), encoding="utf-8")


def _insert_weather_text(project: Path) -> None:
    """A working fix shape: stringify the weather in a script step between weather and today."""
    flow = _flow(project)
    flow["nodes"].append({
        "id": "weatherText", "type": "core.action.script", "typeVersion": "1.1",
        "display": {"label": "weatherText", "icon": "code"},
        "inputs": {"script": "return JSON.stringify($vars.weather.output.body);"},
        "outputs": {"output": {"type": "string", "source": "=result.response", "var": "output"}},
    })
    flow["edges"] = [e for e in flow["edges"] if (e["sourceNodeId"], e["targetNodeId"]) != ("weather", "today")]
    flow["edges"] += [
        {"id": "edge_wt1", "sourceNodeId": "weather", "sourcePort": "default", "targetNodeId": "weatherText", "targetPort": "input"},
        {"id": "edge_wt2", "sourceNodeId": "weatherText", "sourcePort": "success", "targetNodeId": "today", "targetPort": "input"},
    ]
    assess = _assess(flow)
    assess["inputs"]["userPrompt"] = assess["inputs"]["userPrompt"].replace(
        "{{input.weather__output__body}}", "{{input.weatherText__output}}")
    for v in assess["inputs"]["agentInputVariables"]:
        if v["id"] == "weather__output__body":
            v.update(id="weatherText__output", binding="=js:$vars.weatherText.output")
    _save_flow(project, flow)
    props = {k: v for k, v in SIX.items() if k != "weather__output__body"}
    _set_schema(project, {**props, "weatherText__output": {"type": "string"}})


def _preserved(project: Path, *extra: str) -> int:
    return preserved.main([
        "--original", str(FIXTURE), "--project", str(project),
        "--changed-node", "assess", "--changed-agent", AGENT, *extra,
    ])


def test_fixture_runs_blind(project: Path) -> None:
    failures = check.check_inputs(project)
    assert any("reaches the model as literal text" in f for f in failures)
    assert check.check_input_types(project)


def test_declaring_the_inputs_fixes_it(project: Path) -> None:
    _set_schema(project, SIX)
    assert check.check_inputs(project) == []
    assert check.check_input_types(project) == []
    assert _preserved(project) == 0


def test_weather_declared_string_fails_input_validation(project: Path) -> None:
    """What `uip agent refresh` derives for a field-inside-output reference."""
    _set_schema(project, {**SIX, "weather__output__body": {"type": "string"}})
    assert check.check_inputs(project) == []
    assert any("weather__output__body" in f and "receives object" in f for f in check.check_input_types(project))


def test_untyped_declarations_from_sdk_compile_pass(project: Path) -> None:
    """Byte-for-byte what `uip maestro flow compile` writes for this flow: untyped object/field inputs."""
    _set_schema(project, {
        "normalize__output": {}, "location__output": {}, "weather__output__body": {},
        "normalize__output__promisedDate": {}, "today__output": {"type": "string"},
        "manualTrigger1__output__customerEmail": {"type": "string"},
    })
    assert check.check_inputs(project) == []
    assert check.check_input_types(project) == []


def test_everything_typed_string_fails_on_each_object_input(project: Path) -> None:
    """All six inputs declared `string`: only the three object inputs fail."""
    _set_schema(project, {k: {"type": "string"} for k in SIX})
    assert check.check_inputs(project) == []
    failures = check.check_input_types(project)
    for pid in ("normalize__output", "location__output", "weather__output__body"):
        assert any(f"input {pid!r} receives object" in f for f in failures), failures
    assert not any("today__output" in f or "promisedDate" in f or "customerEmail" in f for f in failures)


def test_deleting_the_placeholders_validates_but_fails(project: Path) -> None:
    flow = _flow(project)
    assess = _assess(flow)
    assess["inputs"]["userPrompt"] = "Assess the delay risk of this shipment."
    assess["inputs"]["agentInputVariables"] = []
    _save_flow(project, flow)
    failures = check.check_inputs(project)
    assert any("today" in f for f in failures)
    assert any("weather" in f for f in failures)
    # Graded once, by `inputs`: input-types has nothing bound to judge.
    assert check.check_input_types(project) == []


def test_flow_syntax_prompt_fix(project: Path) -> None:
    """The canvas-save fix: the node prompt in {{ $vars... }} form."""
    flow = _flow(project)
    assess = _assess(flow)
    for pid in SIX:
        path = "$vars." + pid.replace("__", ".")
        assess["inputs"]["userPrompt"] = assess["inputs"]["userPrompt"].replace(
            "{{input." + pid + "}}", "{{ " + path + " }}")
    _save_flow(project, flow)
    _set_schema(project, SIX)
    assert check.check_inputs(project) == []


def test_shellified_node_reads_the_sidecar_prompt(project: Path) -> None:
    """After `uip agent refresh --inline-in-flow` the node keeps no prompt."""
    flow = _flow(project)
    assess = _assess(flow)
    assess["inputs"] = {k: assess["inputs"][k] for k in ("agentInputVariables", "agentOutputVariables", "source")}
    _save_flow(project, flow)
    assert any("literal text" in f for f in check.check_inputs(project))
    _set_schema(project, SIX)
    assert check.check_inputs(project) == []


def test_stringify_step_fix_passes_and_needs_the_removed_edge_variant(project: Path) -> None:
    _insert_weather_text(project)
    assert check.check_inputs(project) == []
    assert check.check_input_types(project) == []
    assert _preserved(project) != 0
    assert _preserved(project, "--removed-edge", "weather:default>today:input") == 0


def test_unrelated_change_is_caught(project: Path) -> None:
    _set_schema(project, SIX)
    flow = _flow(project)
    review = next(n for n in flow["nodes"] if n["id"] == "review")
    review["display"]["label"] = "Approve"
    _save_flow(project, flow)
    assert _preserved(project) != 0
