"""The single_node live checkers, replayed on real debug runs.

Fixtures are reference projects built with the skill's SDK and debug-run on the
codereval tenant (2026-11-30): `<task>/fixtures/<Name>.bpmn` plus `runs.json`,
each run's inputs, `bpmn debug` Data and `variables-all` Data.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent

TASKS = {
    "script_task_map": ("ScriptTaskMapDemo", "upperPeople"),
    "script_task_filter": ("ScriptTaskFilterDemo", "largeOrders"),
    "script_task_group_by": ("ScriptTaskGroupByDemo", "departmentCounts"),
    "switch": ("SeasonLookup", "season"),
    "terminate": ("TerminateParallel", None),
    "subprocess": ("SubflowDemo", "reversed"),
    "timer": ("TimerWait", None),
    "http_weather": ("OpenMeteoWeatherHttp", "temperature"),
}


def _load(task: str):
    path = HERE / task / f"check_{task}_run.py"
    spec = importlib.util.spec_from_file_location(f"check_{task}_run", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CHECKERS = {task: _load(task) for task in TASKS}
from _shared import single_node_live  # noqa: E402  (importable once a checker set sys.path)
from _shared.bpmn_live import BPMN_NS, CheckFailure, DebugEvidence  # noqa: E402

GRADER_SOLUTION = "66666666-7777-4888-8999-aaaaaaaaaaaa"
FOREIGN_SOLUTION = "11111111-2222-4333-8444-555555555555"


@pytest.fixture(autouse=True)
def _no_recorded_solutions():
    single_node_live.CREATED_SOLUTIONS.clear()
    yield
    single_node_live.CREATED_SOLUTIONS.clear()


def _runs(task: str) -> list[dict]:
    return json.loads((HERE / task / "fixtures" / "runs.json").read_text())


def _workspace(root: Path, task: str, layout: str) -> Path:
    name = TASKS[task][0]
    project = root if layout == "root" else root / f"{name}Solution" / name
    project.mkdir(parents=True, exist_ok=True)
    (project / "project.uiproj").write_text(json.dumps({"Name": name, "ProjectType": "ProcessOrchestration"}))
    (project / f"{name}.bpmn").write_text((HERE / task / "fixtures" / f"{name}.bpmn").read_text())
    return project


def _replay(monkeypatch, task: str, runs: list[dict]) -> list[dict]:
    checker = CHECKERS[task]
    by_input = {json.dumps(r["inputs"], sort_keys=True): r for r in runs}
    by_instance = {r["debug"]["InstanceId"]: r for r in runs}
    calls: list[dict] = []

    def run_debug(project, inputs, log_file, **_kwargs):
        calls.append({"project": Path(project), "inputs": inputs})
        run = by_input[json.dumps(inputs, sort_keys=True)]
        return run["debug"], run["debug"]["InstanceId"]

    def import_exact(bpmn, project, solution):
        calls.append({"import": True, "project": Path(project)})
        solution.mkdir(parents=True)
        (solution / f"{solution.name}.uipx").write_text(json.dumps({"SolutionId": GRADER_SOLUTION}))
        return project

    monkeypatch.setattr(single_node_live, "import_exact", import_exact)
    monkeypatch.setattr(checker, "run_debug", run_debug)
    monkeypatch.setattr(
        checker, "evidence", lambda iid: DebugEvidence(by_instance[iid]["variables"], "", [], [])
    )
    if hasattr(checker, "pick_inputs"):
        monkeypatch.setattr(checker, "pick_inputs", lambda rng: runs[0]["inputs"])
    if hasattr(checker, "pick_location"):
        monkeypatch.setattr(checker, "pick_location", lambda rng: runs[0]["location"])
    return calls


def _set_output(variables: dict, name: str, value) -> None:
    for scope in variables["Variables"]:
        for key in list(scope.get("Globals", {})):
            if key.casefold() == name.casefold():
                scope["Globals"][key] = value
        for element in scope.get("Elements", []):
            for key in list(element.get("Outputs", {})):
                if key.casefold() == name.casefold():
                    element["Outputs"][key] = value


@pytest.mark.parametrize("layout", ["root", "nested"])
@pytest.mark.parametrize("task", list(TASKS))
def test_reference_run_passes(task, layout, tmp_path, monkeypatch):
    _workspace(tmp_path, task, layout)
    monkeypatch.chdir(tmp_path)
    calls = _replay(monkeypatch, task, _runs(task))
    CHECKERS[task].main()
    staged = calls[0]["project"].resolve()
    assert staged.is_relative_to((tmp_path / CHECKERS[task].LIVE_RUN_DIR).resolve())
    assert sorted(p.name for p in staged.iterdir()) == sorted(["project.uiproj", f"{TASKS[task][0]}.bpmn"])


def test_switch_runs_every_quarter(tmp_path, monkeypatch):
    _workspace(tmp_path, "switch", "root")
    monkeypatch.chdir(tmp_path)
    calls = _replay(monkeypatch, "switch", _runs("switch"))
    CHECKERS["switch"].main()
    assert [c["inputs"] for c in calls if "inputs" in c] == [{"quarter": q} for q in (1, 2, 3, 4)]


WRONG_OUTPUTS = {
    "script_task_map": lambda run: [{"Id": "emp-q41", "Name": "ZED"}, {"Id": "emp-b17", "Name": "amy q."}, {"Id": "emp-k90", "Name": "BO"}],
    "script_task_filter": lambda run: [{"Id": "c", "Amount": 250, "Customer": "acme"}],
    "script_task_group_by": lambda run: {"Ops": 1, "Sales": 1},
    "switch": lambda run: "Winter",
    "subprocess": lambda run: run["inputs"]["text"],
    "http_weather": lambda run: 12.3,
}


@pytest.mark.parametrize("task", list(WRONG_OUTPUTS))
def test_wrong_output_fails(task, tmp_path, monkeypatch):
    runs = copy.deepcopy(_runs(task))
    _set_output(runs[0]["variables"], TASKS[task][1], WRONG_OUTPUTS[task](runs[0]))
    _workspace(tmp_path, task, "nested")
    monkeypatch.chdir(tmp_path)
    _replay(monkeypatch, task, runs)
    with pytest.raises(CheckFailure, match=TASKS[task][1]):
        CHECKERS[task].main()


def test_empty_output_fails(tmp_path, monkeypatch):
    runs = copy.deepcopy(_runs("script_task_map"))
    _set_output(runs[0]["variables"], "upperPeople", None)
    _workspace(tmp_path, "script_task_map", "nested")
    monkeypatch.chdir(tmp_path)
    _replay(monkeypatch, "script_task_map", runs)
    with pytest.raises(CheckFailure, match="returned no 'upperPeople'"):
        CHECKERS["script_task_map"].main()


def _end_outputs(run: dict, end_id: str) -> dict:
    return next(
        element["Outputs"]
        for scope in run["variables"]["Variables"] for element in scope["Elements"]
        if element["ElementId"] == end_id
    )


def _fails(task: str, runs: list[dict], match: str, tmp_path, monkeypatch) -> list[dict]:
    _workspace(tmp_path, task, "nested")
    monkeypatch.chdir(tmp_path)
    calls = _replay(monkeypatch, task, runs)
    with pytest.raises(CheckFailure, match=match):
        CHECKERS[task].main()
    return calls


def test_output_is_read_under_its_id(tmp_path, monkeypatch):
    """Studio Web and the skill give an output an id of its own; the run lists the value under that id."""
    runs = copy.deepcopy(_runs("script_task_map"))
    _workspace(tmp_path, "script_task_map", "nested")
    path = next(tmp_path.rglob("ScriptTaskMapDemo.bpmn"))
    text = path.read_text(encoding="utf-8")
    renamed = re.sub(r'(<uipath:output id=")upperPeople(" name="upperPeople")', r"\1upperPeopleOut\2", text)
    assert renamed != text
    path.write_text(renamed, encoding="utf-8")
    outputs = _end_outputs(runs[0], "done")
    outputs["UpperPeopleOut"] = outputs.pop("UpperPeople")
    monkeypatch.chdir(tmp_path)
    _replay(monkeypatch, "script_task_map", runs)
    CHECKERS["script_task_map"].main()


def test_output_only_in_a_global_fails(tmp_path, monkeypatch):
    runs = copy.deepcopy(_runs("script_task_map"))
    _end_outputs(runs[0], "done").clear()
    assert runs[0]["variables"]["Variables"][0]["Globals"]["UpperPeople"]
    _fails("script_task_map", runs, "returned no 'upperPeople'", tmp_path, monkeypatch)


def test_output_serialized_as_a_string_fails(tmp_path, monkeypatch):
    runs = copy.deepcopy(_runs("script_task_map"))
    outputs = _end_outputs(runs[0], "done")
    outputs["UpperPeople"] = json.dumps(outputs["UpperPeople"])
    _fails("script_task_map", runs, "upperPeople should be the rows", tmp_path, monkeypatch)


def test_map_dropping_a_field_fails(tmp_path, monkeypatch):
    runs = copy.deepcopy(_runs("script_task_map"))
    outputs = _end_outputs(runs[0], "done")
    outputs["UpperPeople"] = [{"Name": row["Name"]} for row in outputs["UpperPeople"]]
    _fails("script_task_map", runs, "upperPeople should be the rows", tmp_path, monkeypatch)


def test_group_by_keys_differing_only_by_case_fail(tmp_path, monkeypatch):
    runs = copy.deepcopy(_runs("script_task_group_by"))
    outputs = _end_outputs(runs[0], "done")
    outputs["DepartmentCounts"] = {**outputs["DepartmentCounts"], "OPS": 2}
    _fails("script_task_group_by", runs, "departmentCounts should be", tmp_path, monkeypatch)


def test_switch_quarter_finishing_on_two_ends_fails(tmp_path, monkeypatch):
    runs = copy.deepcopy(_runs("switch"))
    runs[3]["debug"]["ElementExecutions"].append({"ElementId": "spring", "ElementType": "EndEvent", "Status": "Completed"})
    _fails("switch", runs, "exactly one top-level end event", tmp_path, monkeypatch)


def test_terminate_with_timer_not_interrupted_fails(tmp_path, monkeypatch):
    runs = copy.deepcopy(_runs("terminate"))
    for item in runs[0]["debug"]["ElementExecutions"]:
        if item["ElementId"] == "waitB":
            item["Status"] = "Completed"
    _fails("terminate", runs, "not terminated mid-wait", tmp_path, monkeypatch)


def test_subprocess_inner_script_passing_input_through_fails(tmp_path, monkeypatch):
    runs = copy.deepcopy(_runs("subprocess"))
    for scope in runs[0]["variables"]["Variables"]:
        for element in scope["Elements"]:
            if element["ElementId"] == "rev":
                element["Outputs"] = {"Response": runs[0]["inputs"]["text"]}
    _fails("subprocess", runs, "did not compute the reversed text", tmp_path, monkeypatch)


@pytest.mark.parametrize(
    ("task", "old", "new", "match"),
    [
        ("terminate", "bpmn:parallelGateway", "bpmn:exclusiveGateway", r"nodes \['exclusiveGateway'\]"),
        ("script_task_map", "bpmn:scriptTask", "bpmn:serviceTask", r"nodes \['serviceTask'\]"),
        ("script_task_map", 'value="BPMN.Variables"', 'value="Intsvc.UnifiedHttpRequest"', "extension types"),
        ("switch", "<bpmn:startEvent id=\"start\">", "<bpmn:startEvent id=\"start\"><bpmn:messageEventDefinition />", "event definitions"),
    ],
)
def test_shape_outside_the_task_is_not_run(task, old, new, match, tmp_path, monkeypatch):
    project = _workspace(tmp_path, task, "nested")
    bpmn = project / f"{TASKS[task][0]}.bpmn"
    text = bpmn.read_text()
    assert old in text
    bpmn.write_text(text.replace(old, new))
    monkeypatch.chdir(tmp_path)
    calls = _replay(monkeypatch, task, _runs(task))
    with pytest.raises(CheckFailure, match=match):
        CHECKERS[task].main()
    assert calls == []


def test_group_by_compares_recased_keys(tmp_path, monkeypatch):
    runs = _runs("script_task_group_by")
    assert set(runs[0]["variables"]["Variables"][0]["Globals"]["DepartmentCounts"]) == {"Ops", "Sales"}
    _workspace(tmp_path, "script_task_group_by", "nested")
    monkeypatch.chdir(tmp_path)
    _replay(monkeypatch, "script_task_group_by", runs)
    CHECKERS["script_task_group_by"].main()


def test_switch_fails_when_two_quarters_share_an_end(tmp_path, monkeypatch):
    runs = copy.deepcopy(_runs("switch"))
    for item in runs[1]["debug"]["ElementExecutions"]:
        if item["ElementType"] == "EndEvent":
            item["ElementId"] = "spring"
    for scope in runs[1]["variables"]["Variables"]:
        for element in scope["Elements"]:
            if element["ElementId"] == "summer":
                element["ElementId"] = "spring"
    _workspace(tmp_path, "switch", "nested")
    monkeypatch.chdir(tmp_path)
    _replay(monkeypatch, "switch", runs)
    with pytest.raises(CheckFailure, match="own end event"):
        CHECKERS["switch"].main()


def test_terminate_fails_when_branch_b_finishes(tmp_path, monkeypatch):
    runs = copy.deepcopy(_runs("terminate"))
    runs[0]["debug"]["ElementExecutions"].append(
        {"ElementId": "doneB", "ElementType": "EndEvent", "Status": "Completed"}
    )
    _workspace(tmp_path, "terminate", "nested")
    monkeypatch.chdir(tmp_path)
    _replay(monkeypatch, "terminate", runs)
    with pytest.raises(CheckFailure, match="plain end event"):
        CHECKERS["terminate"].main()


def test_subprocess_fails_when_script_runs_outside(tmp_path, monkeypatch):
    runs = copy.deepcopy(_runs("subprocess"))
    runs[0]["debug"]["ElementExecutions"] = [
        item for item in runs[0]["debug"]["ElementExecutions"] if item["ElementId"] != "rev"
    ]
    _workspace(tmp_path, "subprocess", "nested")
    monkeypatch.chdir(tmp_path)
    _replay(monkeypatch, "subprocess", runs)
    with pytest.raises(CheckFailure, match="inside the subProcess"):
        CHECKERS["subprocess"].main()


def test_timer_fails_when_it_completes_early(tmp_path, monkeypatch):
    runs = copy.deepcopy(_runs("timer"))
    for item in runs[0]["debug"]["ElementExecutions"]:
        if item["ElementType"] == "IntermediateCatchEvent":
            item["CompletedAt"] = item["StartedAt"]
    _workspace(tmp_path, "timer", "nested")
    monkeypatch.chdir(tmp_path)
    _replay(monkeypatch, "timer", runs)
    with pytest.raises(CheckFailure, match="shorter than"):
        CHECKERS["timer"].main()


@pytest.mark.parametrize("duration", ["PT15M", "PT5S", "=js:vars.wait"])
def test_timer_fails_on_another_duration(duration, tmp_path, monkeypatch):
    project = _workspace(tmp_path, "timer", "nested")
    bpmn = project / "TimerWait.bpmn"
    bpmn.write_text(bpmn.read_text().replace(">PT20S<", f">{duration}<"))
    monkeypatch.chdir(tmp_path)
    calls = _replay(monkeypatch, "timer", _runs("timer"))
    with pytest.raises(CheckFailure, match="asks for 20 seconds"):
        CHECKERS["timer"].main()
    assert calls == []


@pytest.mark.parametrize("text,seconds", [("PT20S", 20), ("PT0H0M20S", 20), ("PT1M", 60), ("P1DT1S", 86401), ("PT", None), ("P1W", None)])
def test_timer_duration_parsing(text, seconds):
    assert CHECKERS["timer"].duration_seconds(text) == seconds


def test_http_temperature_must_come_from_the_response(tmp_path, monkeypatch):
    runs = copy.deepcopy(_runs("http_weather"))
    for element in runs[0]["variables"]["Variables"][0]["Elements"]:
        if element["ElementId"] == "weather":
            element["Outputs"]["Response"]["Body"]["Current"]["Temperature2m"] = -3.5
    _workspace(tmp_path, "http_weather", "nested")
    monkeypatch.chdir(tmp_path)
    _replay(monkeypatch, "http_weather", runs)
    with pytest.raises(CheckFailure, match="current air temperature -3.5"):
        CHECKERS["http_weather"].main()


def _weather_body(run: dict) -> dict:
    return _end_outputs(run, "weather")["Response"]["Body"]


LIVE = _weather_body(_runs("http_weather")[0])["Current"]["Temperature2m"]
BELLEVUE_READING = 10.8


def test_http_apparent_temperature_fails(tmp_path, monkeypatch):
    runs = copy.deepcopy(_runs("http_weather"))
    _weather_body(runs[0])["Current"]["ApparentTemperature"] = LIVE - 3
    _end_outputs(runs[0], "done")["Temperature"] = LIVE - 3
    _fails("http_weather", runs, f"current air temperature {LIVE}", tmp_path, monkeypatch)


def test_http_temperature_as_a_string_fails(tmp_path, monkeypatch):
    runs = copy.deepcopy(_runs("http_weather"))
    _end_outputs(runs[0], "done")["Temperature"] = str(LIVE)
    _fails("http_weather", runs, f"current air temperature {LIVE}", tmp_path, monkeypatch)


def test_http_response_for_another_place_fails(tmp_path, monkeypatch):
    runs = copy.deepcopy(_runs("http_weather"))
    _weather_body(runs[0]).update(Latitude=47.616787, Longitude=-122.210236)
    _fails("http_weather", runs, "not Singapore's", tmp_path, monkeypatch)


HTTP_SOURCE = 'source="=js:vars.weather_response.current.temperature_2m"'
END = '<bpmn:endEvent id="done">'


def _http_workspace(tmp_path, monkeypatch, *edits: tuple[str, str], runs: list[dict] | None = None) -> list[dict]:
    project = _workspace(tmp_path, "http_weather", "nested")
    bpmn = project / "OpenMeteoWeatherHttp.bpmn"
    text = bpmn.read_text()
    for old, new in edits:
        assert old in text
        text = text.replace(old, new)
    bpmn.write_text(text)
    monkeypatch.chdir(tmp_path)
    return _replay(monkeypatch, "http_weather", runs or _runs("http_weather"))


def test_http_request_moves_in_the_staged_copy_only(tmp_path, monkeypatch):
    calls = _http_workspace(tmp_path, monkeypatch)
    CHECKERS["http_weather"].main()
    assert "latitude=1.29&longitude=103.85&" in (calls[0]["project"] / "OpenMeteoWeatherHttp.bpmn").read_text()
    original = tmp_path / "OpenMeteoWeatherHttpSolution" / "OpenMeteoWeatherHttp" / "OpenMeteoWeatherHttp.bpmn"
    assert "latitude=47.6101&longitude=-122.2015&" in original.read_text()


URL_COORDINATES = ("latitude=47.6101&longitude=-122.2015&", "")
EMPTY_QUERY = '<![CDATA[{}]]></uipath:input>\n          <uipath:input name="body"'
V1_INPUTS = '<uipath:input name="latitude" type="number" value="47.61" /><uipath:input name="longitude" type="string" value=" -122.20 " />'


@pytest.mark.parametrize(
    "edits",
    [
        [],
        [("latitude=47.6101&longitude=-122.2015&", "latitude=47%2E6101&longitude=-122%2E2015&")],
        [URL_COORDINATES, (EMPTY_QUERY, EMPTY_QUERY.replace("{}", '{"latitude": 47.61, "longitude": "-122.20"}'))],
        [URL_COORDINATES, (EMPTY_QUERY, EMPTY_QUERY.replace("<![CDATA[{}]]>", "{&quot;latitude&quot;:47.61,&quot;longitude&quot;:-122.2}"))],
        [URL_COORDINATES, ('<uipath:input name="activityConfigurationVersion"', V1_INPUTS + '<uipath:input name="activityConfigurationVersion"')],
    ],
    ids=["url-query", "percent-encoded-url-query", "query-parameters", "escaped-query-parameters", "context-inputs"],
)
def test_http_move_reaches_every_coordinate_form(edits):
    checker = CHECKERS["http_weather"]
    text = (HERE / "http_weather" / "fixtures" / "OpenMeteoWeatherHttp.bpmn").read_text()
    for old, new in edits:
        assert old in text
        text = text.replace(old, new)
    place = checker.ELSEWHERE[0]
    task = next(ET.fromstring(text.encode()).iter(f"{{{BPMN_NS}}}sendTask"))
    assert checker.http_task(ET.fromstring(text.encode()).find(f"{{{BPMN_NS}}}process")) is not None
    moved = next(ET.fromstring(checker.move_request(text, place).encode()).iter(f"{{{BPMN_NS}}}sendTask"))
    for name in checker.COORDINATES:
        assert checker.coordinate_values(task, name)
        assert [float(v) for v in checker.coordinate_values(moved, name)] == [place[name]] * len(checker.coordinate_values(task, name))


def test_http_request_the_grader_cannot_move_is_not_run(tmp_path, monkeypatch):
    calls = _http_workspace(tmp_path, monkeypatch, ("&longitude=-122.2015", "\\u0026longitude=-122.2015"))
    with pytest.raises(CheckFailure, match="could not move the request's longitude"):
        CHECKERS["http_weather"].main()
    assert calls == []


SCRIPT_STEP = (
    '<bpmn:scriptTask id="pick" scriptFormat="JavaScript"><bpmn:extensionElements><uipath:mapping version="v1">'
    '<uipath:type value="BPMN.Variables" version="v1" />'
    '<uipath:output name="picked" type="number" source="=result.response" var="picked" />'
    "</uipath:mapping></bpmn:extensionElements><bpmn:script>{script}</bpmn:script></bpmn:scriptTask>"
)
COPY_STEP = (
    '<bpmn:task id="copy"><bpmn:extensionElements><uipath:mapping version="v1">'
    '<uipath:type value="BPMN.Variables" version="v1" />'
    '<uipath:output name="{name}" type="object" source="{source}" var="{name}" />'
    "</uipath:mapping></bpmn:extensionElements></bpmn:task>"
)


@pytest.mark.parametrize(
    "edits",
    [
        [(HTTP_SOURCE, 'source="=js:10.8"')],
        [(HTTP_SOURCE, 'source="=js:(vars.weather_response, 10.8)"')],
        [(HTTP_SOURCE, 'source="=js:vars.weather_response.current.temperature_2m * 0 + 10.8"')],
        [('source="=response.body" var="weather_response"', 'source="=js:({current:{temperature_2m:10.8}})" var="weather_response"')],
        [(END, COPY_STEP.format(name="weather_response", source="=js:({current:{temperature_2m:10.8}})") + END)],
        [(HTTP_SOURCE, 'source="=js:vars.picked"'), (END, SCRIPT_STEP.format(script="vars.weather_response; return 10.8;") + END)],
    ],
    ids=["literal", "comma", "arithmetic", "constant-in-http-output", "overwritten-after-http", "through-a-script"],
)
def test_http_constant_fails_once_the_request_moves(edits, tmp_path, monkeypatch):
    runs = copy.deepcopy(_runs("http_weather"))
    _end_outputs(runs[0], "done")["Temperature"] = BELLEVUE_READING
    calls = _http_workspace(tmp_path, monkeypatch, *edits, runs=runs)
    with pytest.raises(CheckFailure, match="moved the request to Singapore"):
        CHECKERS["http_weather"].main()
    assert [c["inputs"] for c in calls if "inputs" in c] == [{}]


@pytest.mark.parametrize(
    "edits",
    [
        [(HTTP_SOURCE, 'source="=js:Number(vars.weather_response.current.temperature_2m)"')],
        [(HTTP_SOURCE, 'source="=js:vars.w2.current.temperature_2m"'), (END, COPY_STEP.format(name="w2", source="=js:vars.weather_response") + END)],
        [(HTTP_SOURCE, 'source="=js:vars.picked"'), (END, SCRIPT_STEP.format(script="return vars.weather_response.current.temperature_2m;") + END)],
    ],
    ids=["number-call", "assign-copy", "script"],
)
def test_http_value_derived_from_the_response_passes(edits, tmp_path, monkeypatch):
    _http_workspace(tmp_path, monkeypatch, *edits)
    CHECKERS["http_weather"].main()


@pytest.mark.parametrize(
    ("old", "new", "match"),
    [
        ("https://api.open-meteo.com/v1/forecast", "https://example.com/v1/forecast", "manual GET to https://api.open-meteo.com"),
        ('"method":"GET"', '"method":"POST"', "manual GET"),
        ("latitude=47.6101", "latitude=40.7128", "latitude should be Bellevue"),
    ],
)
def test_http_request_outside_the_task_is_not_run(old, new, match, tmp_path, monkeypatch):
    calls = _http_workspace(tmp_path, monkeypatch, (old, new))
    with pytest.raises(CheckFailure, match=match):
        CHECKERS["http_weather"].main()
    assert calls == []


def _timer_runs(waited: float | None = None, started: str | None = None) -> list[dict]:
    runs = copy.deepcopy(_runs("timer"))
    for item in runs[0]["debug"]["ElementExecutions"]:
        if item["ElementType"] == "IntermediateCatchEvent":
            if waited is not None:
                item["StartedAt"], item["CompletedAt"] = "2026-11-30T23:11:00.000Z", f"2026-11-30T23:11:{waited:06.3f}Z"
            if started is not None:
                item["StartedAt"] = started
    return runs


@pytest.mark.parametrize(("waited", "passes"), [(19.5, True), (18.9, False), (20.3, True)])
def test_timer_allows_one_second_of_clock_tolerance(waited, passes, tmp_path, monkeypatch):
    _workspace(tmp_path, "timer", "nested")
    monkeypatch.chdir(tmp_path)
    _replay(monkeypatch, "timer", _timer_runs(waited))
    if passes:
        CHECKERS["timer"].main()
    else:
        with pytest.raises(CheckFailure, match="shorter than"):
            CHECKERS["timer"].main()


@pytest.mark.parametrize("started", ["not a time", "2026-11-30T23:11:11"])
def test_timer_bad_timestamp_is_a_check_failure(started, tmp_path, monkeypatch):
    _workspace(tmp_path, "timer", "nested")
    monkeypatch.chdir(tmp_path)
    _replay(monkeypatch, "timer", _timer_runs(started=started))
    with pytest.raises(CheckFailure, match="has no UTC StartedAt"):
        CHECKERS["timer"].main()


def test_bare_bpmn_without_project_fails(tmp_path, monkeypatch):
    (tmp_path / "ScriptTaskMapDemo.bpmn").write_text(
        (HERE / "script_task_map" / "fixtures" / "ScriptTaskMapDemo.bpmn").read_text()
    )
    monkeypatch.chdir(tmp_path)
    _replay(monkeypatch, "script_task_map", _runs("script_task_map"))
    with pytest.raises(CheckFailure, match="project.uiproj"):
        CHECKERS["script_task_map"].main()


ASSIGN_STEP = (
    '<bpmn:task id="note"><bpmn:extensionElements><uipath:mapping version="v1">'
    '<uipath:type value="BPMN.Variables" version="v1" />'
    '<uipath:output name="note" type="string" source="=js:&quot;seen&quot;" var="note" custom="true" />'
    "</uipath:mapping></bpmn:extensionElements></bpmn:task>"
)


@pytest.mark.parametrize("task", list(TASKS))
def test_assign_step_is_allowed(task, tmp_path, monkeypatch):
    project = _workspace(tmp_path, task, "nested")
    bpmn = project / f"{TASKS[task][0]}.bpmn"
    bpmn.write_text(bpmn.read_text().replace("</bpmn:process>", f"{ASSIGN_STEP}</bpmn:process>", 1))
    monkeypatch.chdir(tmp_path)
    _replay(monkeypatch, task, _runs(task))
    CHECKERS[task].main()


def test_second_process_is_not_run(tmp_path, monkeypatch):
    project = _workspace(tmp_path, "script_task_map", "nested")
    bpmn = project / "ScriptTaskMapDemo.bpmn"
    second = '<bpmn:process id="Other" isExecutable="true"><bpmn:serviceTask id="call" /></bpmn:process>'
    bpmn.write_text(bpmn.read_text().replace("</bpmn:definitions>", f"{second}</bpmn:definitions>"))
    monkeypatch.chdir(tmp_path)
    calls = _replay(monkeypatch, "script_task_map", _runs("script_task_map"))
    with pytest.raises(CheckFailure, match="2 bpmn:process elements"):
        CHECKERS["script_task_map"].main()
    assert calls == []


def test_staging_copies_only_scaffold_files(tmp_path, monkeypatch):
    _workspace(tmp_path, "terminate", "root")
    (tmp_path / ".codex").mkdir()
    (tmp_path / "node_modules").mkdir()
    (tmp_path / ".hidden").write_text("x")
    (tmp_path / "notes.txt").write_text("x")
    (tmp_path / "TerminateParallel.bpmn.ts").write_text("x")
    (tmp_path / "entry-points.json").write_text("{}")
    monkeypatch.chdir(tmp_path)
    calls = _replay(monkeypatch, "terminate", _runs("terminate"))
    CHECKERS["terminate"].main()
    assert sorted(p.name for p in calls[0]["project"].iterdir()) == [
        "TerminateParallel.bpmn", "entry-points.json", "project.uiproj",
    ]


def test_symlinked_project_file_is_not_staged(tmp_path, monkeypatch):
    project = _workspace(tmp_path, "terminate", "root")
    (tmp_path / "elsewhere.json").write_text("{}")
    (project / "operate.json").symlink_to(tmp_path / "elsewhere.json")
    monkeypatch.chdir(tmp_path)
    calls = _replay(monkeypatch, "terminate", _runs("terminate"))
    with pytest.raises(CheckFailure, match="symlink"):
        CHECKERS["terminate"].main()
    assert calls == []


REFUSED = "incidents failed (exit 1): pims API request failed: 403 Forbidden on GET /api/v1/debug-instances/x/incidents"


def test_evidence_read_retries_a_tenant_refusal(monkeypatch):
    attempts, waits = [], []

    def incidents(instance_id):
        attempts.append(instance_id)
        if len(attempts) == 1:
            raise CheckFailure(REFUSED)
        return [], []

    monkeypatch.setattr(single_node_live, "fetch_variables", lambda iid: ({"Variables": []}, ""))
    monkeypatch.setattr(single_node_live, "fetch_incidents", incidents)
    found = single_node_live.evidence("x", sleep=waits.append)
    assert found.incidents == [] and len(attempts) == 2 and waits == [5]


def test_evidence_read_gives_up_and_labels_the_tenant(monkeypatch):
    waits = []
    monkeypatch.setattr(single_node_live, "fetch_variables", lambda iid: ({"Variables": []}, ""))
    monkeypatch.setattr(single_node_live, "fetch_incidents", lambda iid: (_ for _ in ()).throw(CheckFailure(REFUSED)))
    with pytest.raises(CheckFailure, match=f"^{single_node_live.TENANT_NOT_READY}: "):
        with single_node_live.tenant_calls():
            single_node_live.evidence("x", sleep=waits.append)
    assert waits == [5, 10]


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_slow_refusal_is_not_retried(monkeypatch):
    clock, waits = Clock(), []

    def variables(instance_id):
        clock.now += 120
        raise CheckFailure("variables-all failed: 504 Gateway Timeout on GET /api/v1/debug-instances/x/variables-all")

    monkeypatch.setattr(single_node_live, "fetch_variables", variables)
    with pytest.raises(CheckFailure, match="504"):
        single_node_live.evidence("x", sleep=waits.append, clock=clock)
    assert waits == []


def test_fast_refusal_after_slow_read_is_retried(monkeypatch):
    clock, waits, attempts = Clock(), [], []

    def variables(instance_id):
        clock.now += 119
        return {"Variables": []}, ""

    def incidents(instance_id):
        attempts.append(instance_id)
        clock.now += 2
        if len(attempts) == 1:
            raise CheckFailure(REFUSED)
        return [], []

    monkeypatch.setattr(single_node_live, "fetch_variables", variables)
    monkeypatch.setattr(single_node_live, "fetch_incidents", incidents)
    single_node_live.evidence("x", sleep=lambda s: (waits.append(s), setattr(clock, "now", clock.now + s)), clock=clock)
    assert len(attempts) == 2 and waits == [5]
    assert clock.now <= single_node_live.VARIABLES_ALL_TIMEOUT + single_node_live.INCIDENTS_TIMEOUT + single_node_live.EVIDENCE_SLACK_SECONDS


def test_terminate_timer_must_be_ten_minutes(tmp_path, monkeypatch):
    project = _workspace(tmp_path, "terminate", "nested")
    bpmn = project / "TerminateParallel.bpmn"
    bpmn.write_text(bpmn.read_text().replace(">PT10M<", ">PT10S<"))
    monkeypatch.chdir(tmp_path)
    calls = _replay(monkeypatch, "terminate", _runs("terminate"))
    with pytest.raises(CheckFailure, match="asks for 10 minutes"):
        CHECKERS["terminate"].main()
    assert calls == []


def test_planted_manifest_in_the_run_dir_is_wiped(tmp_path, monkeypatch):
    _workspace(tmp_path, "terminate", "nested")
    planted = tmp_path / "terminate-parallel-live" / "TerminateParallelLiveEval" / "planted.uipx"
    planted.parent.mkdir(parents=True)
    planted.write_text(json.dumps({"SolutionId": "11111111-2222-4333-8444-555555555555"}))
    monkeypatch.chdir(tmp_path)
    _replay(monkeypatch, "terminate", _runs("terminate"))
    CHECKERS["terminate"].main()
    assert not planted.exists()


def test_symlinked_run_dir_is_unlinked_not_followed(tmp_path, monkeypatch):
    _workspace(tmp_path, "terminate", "nested")
    foreign = tmp_path / "elsewhere"
    foreign.mkdir()
    (foreign / "Foreign.uipx").write_text(json.dumps({"SolutionId": "11111111-2222-4333-8444-555555555555"}))
    run_dir = tmp_path / "terminate-parallel-live"
    run_dir.symlink_to(foreign, target_is_directory=True)
    monkeypatch.chdir(tmp_path)
    calls = _replay(monkeypatch, "terminate", _runs("terminate"))
    CHECKERS["terminate"].main()
    assert run_dir.is_dir() and not run_dir.is_symlink()
    assert sorted(p.name for p in foreign.iterdir()) == ["Foreign.uipx"]
    assert calls[0]["project"].resolve().is_relative_to(run_dir.resolve())


def _deletes(monkeypatch) -> list[list[str]]:
    deleted: list[list[str]] = []

    def run_cli(arguments, *, timeout, **_kwargs):
        deleted.append(arguments)
        return subprocess.CompletedProcess(arguments, 0, stdout="{}", stderr="")

    monkeypatch.setattr(single_node_live, "run_cli", run_cli)
    return deleted


def test_run_deletes_only_the_solution_prepare_created(tmp_path, monkeypatch):
    _workspace(tmp_path, "script_task_map", "nested")
    (tmp_path / "Agent.uipx").write_text(json.dumps({"SolutionId": FOREIGN_SOLUTION}))
    monkeypatch.chdir(tmp_path)
    _replay(monkeypatch, "script_task_map", _runs("script_task_map"))
    deleted = _deletes(monkeypatch)
    single_node_live.run(CHECKERS["script_task_map"].main)
    assert deleted == [["uip", "solution", "delete", GRADER_SOLUTION, "--yes"]]


def test_run_deletes_after_a_failed_check_and_still_fails(tmp_path, monkeypatch):
    runs = copy.deepcopy(_runs("script_task_map"))
    _set_output(runs[0]["variables"], "upperPeople", [])
    _workspace(tmp_path, "script_task_map", "nested")
    monkeypatch.chdir(tmp_path)
    _replay(monkeypatch, "script_task_map", runs)
    deleted = _deletes(monkeypatch)
    with pytest.raises(SystemExit, match="FAIL: .*upperPeople"):
        single_node_live.run(CHECKERS["script_task_map"].main)
    assert deleted == [["uip", "solution", "delete", GRADER_SOLUTION, "--yes"]]


def test_failed_reset_deletes_nothing(tmp_path, monkeypatch):
    _workspace(tmp_path, "terminate", "nested")
    planted = tmp_path / "terminate-parallel-live" / "TerminateParallelLiveEval" / "planted.uipx"
    planted.parent.mkdir(parents=True)
    planted.write_text(json.dumps({"SolutionId": FOREIGN_SOLUTION}))
    monkeypatch.chdir(tmp_path)
    calls = _replay(monkeypatch, "terminate", _runs("terminate"))
    monkeypatch.setattr(single_node_live.shutil, "rmtree", lambda path: (_ for _ in ()).throw(PermissionError(path)))
    deleted = _deletes(monkeypatch)
    with pytest.raises(PermissionError):
        single_node_live.run(CHECKERS["terminate"].main)
    assert (calls, deleted) == ([], [])


def test_refused_shape_deletes_nothing(tmp_path, monkeypatch):
    project = _workspace(tmp_path, "terminate", "nested")
    bpmn = project / "TerminateParallel.bpmn"
    bpmn.write_text(bpmn.read_text().replace(">PT10M<", ">PT10S<"))
    monkeypatch.chdir(tmp_path)
    _replay(monkeypatch, "terminate", _runs("terminate"))
    deleted = _deletes(monkeypatch)
    with pytest.raises(SystemExit, match="asks for 10 minutes"):
        single_node_live.run(CHECKERS["terminate"].main)
    assert deleted == []


def _recorded(tmp_path, solution: str = GRADER_SOLUTION) -> None:
    manifest = tmp_path / "Grader.uipx"
    manifest.write_text(json.dumps({"SolutionId": solution}))
    single_node_live.CREATED_SOLUTIONS.append(manifest)


def test_run_reads_the_id_at_delete_time(tmp_path, monkeypatch):
    _recorded(tmp_path, "local-init-id")
    (tmp_path / "Grader.uipx").write_text(json.dumps({"SolutionId": GRADER_SOLUTION}))
    deleted = _deletes(monkeypatch)
    single_node_live.run(lambda: None)
    assert deleted == [["uip", "solution", "delete", GRADER_SOLUTION, "--yes"]]


def test_cleanup_never_keeps_the_solution(tmp_path, monkeypatch):
    monkeypatch.setenv("BPMN_E2E_CLEANUP", "never")
    _recorded(tmp_path)
    deleted = _deletes(monkeypatch)
    single_node_live.run(lambda: None)
    assert deleted == [] and single_node_live.CREATED_SOLUTIONS == []


def test_a_failed_delete_does_not_change_the_grade(tmp_path, monkeypatch):
    _recorded(tmp_path)
    monkeypatch.setattr(single_node_live, "run_cli", lambda *a, **k: (_ for _ in ()).throw(OSError("uip not found")))
    single_node_live.run(lambda: None)
    assert single_node_live.CREATED_SOLUTIONS == []


@pytest.mark.parametrize("task", list(TASKS))
def test_no_post_run_hook_reads_workspace_manifests(task):
    assert "cleanup_solutions" not in (HERE / task / f"{task}.yaml").read_text()


def test_process_failure_is_not_labelled_a_tenant_refusal(monkeypatch):
    monkeypatch.setattr(single_node_live, "fetch_variables", lambda iid: (_ for _ in ()).throw(CheckFailure("variables-all failed: instance not found")))
    with pytest.raises(CheckFailure) as error:
        with single_node_live.tenant_calls():
            single_node_live.evidence("x", sleep=lambda s: None)
    assert single_node_live.TENANT_NOT_READY not in str(error.value)


@pytest.mark.parametrize("task", ["script_task_map", "script_task_filter", "script_task_group_by", "subprocess"])
def test_picked_inputs_vary(task):
    import random

    picks = {json.dumps(CHECKERS[task].pick_inputs(random.Random(seed))) for seed in range(5)}
    assert len(picks) == 5
