#!/usr/bin/env python3
"""OpenMeteoWeatherHttp: run the process once and assert `temperature` came
from the live Open-Meteo call.

Asserted before the run: the one HTTP send task is a manual GET to
https://api.open-meteo.com/v1/forecast at Bellevue's coordinates, and the
finishing end event's `temperature` mapping reads that task's output (directly
or through variables computed from it). Asserted after: the run completed with
no incidents, the send task completed, and the end event returned a number equal
to the current air temperature in the task's recorded response
(`current.temperature_2m`, or `current_weather.temperature`; variables-all reads
them back as `Current.Temperature2m` / `CurrentWeather.Temperature`)."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from _shared.bpmn_check import BodyShapeError, body_object, query_values  # noqa: E402
from _shared.bpmn_live import (  # noqa: E402
    BPMN_NS, UIPATH_NS, CheckFailure, DebugRetry, element_output_records, normalized_identifier, q,
    require_clean_run, run_debug,
)
from _shared.single_node_live import (  # noqa: E402
    VARIABLES_ONLY, end_output, evidence, finished_end, lookup, prepare, report, require_completed_type,
    tenant_calls,
)

NAME = "OpenMeteoWeatherHttp"
LIVE_RUN_DIR = Path("open-meteo-weather-live")
NODES = {"startEvent", "sendTask", "scriptTask", "task", "endEvent"}
TYPES = VARIABLES_ONLY | {"Intsvc.UnifiedHttpRequest"}
HOST, PATH = "api.open-meteo.com", "/v1/forecast"
BELLEVUE = {"latitude": 47.61, "longitude": -122.20}
COORDINATE_SLACK = 0.15
CURRENT_TEMPERATURE = (("current", "temperature_2m"), ("current_weather", "temperature"))


def is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def http_task(process):
    """The one send task, once its request is the Bellevue Open-Meteo GET."""
    tasks = list(process.iter(q(BPMN_NS, "sendTask")))
    if len(tasks) != 1:
        raise CheckFailure(f"not run: expected one HTTP send task, found {len(tasks)}")
    task = tasks[0]
    try:
        body = body_object(task)
    except BodyShapeError as exc:
        raise CheckFailure(f"not run: the HTTP request body is not one JSON object: {exc}") from None
    method, mode = str(body.get("method", "")).upper(), str(body.get("authentication", "")).lower()
    url = urlparse(str(body.get("url", "")))
    if mode != "manual" or method != "GET" or url.scheme != "https" or url.hostname != HOST or url.path.rstrip("/") != PATH:
        raise CheckFailure(
            f"not run: the HTTP task must be a manual GET to https://{HOST}{PATH}; "
            f"found authentication={mode!r} method={method!r} url={body.get('url')!r}"
        )
    query = parse_qs(url.query)
    for name, expected in BELLEVUE.items():
        values = query.get(name) or query_values(task, name)
        try:
            near = values and abs(float(values[0]) - expected) <= COORDINATE_SLACK
        except ValueError:
            near = False
        if not near:
            raise CheckFailure(f"not run: {name} should be Bellevue's ({expected}); found {values}")
    return task


def written(element) -> set[str]:
    return {o.attrib.get("var") or o.attrib.get("target") or "" for o in element.iter(q(UIPATH_NS, "output"))} - {""}


def reads(text: str, names: set[str]) -> bool:
    return any(re.search(rf"(?<!\w){re.escape(n)}(?!\w)", text) for n in names)


def code_of(element) -> str:
    parts = [s.text or "" for s in element.iter(q(BPMN_NS, "script"))]
    for row in element.iter():
        if row.tag in (q(UIPATH_NS, "input"), q(UIPATH_NS, "output")):
            parts += [row.attrib.get("value", ""), row.attrib.get("source", ""), row.text or ""]
    return "\n".join(parts)


def require_provenance(process, task, end_id: str) -> None:
    """The end event's `temperature` mapping reads the HTTP task's output, directly
    or through variables other elements compute from it."""
    derived = written(task)
    steps = [*process.iter(q(BPMN_NS, "scriptTask")), *process.iter(q(BPMN_NS, "task"))]
    grew = True
    while grew:
        grew = False
        for step in steps:
            if written(step) - derived and reads(code_of(step), derived):
                derived |= written(step)
                grew = True
    end = next(e for e in process.iter(q(BPMN_NS, "endEvent")) if e.attrib.get("id") == end_id)
    sources = [
        row.attrib.get("source", "") for row in end.iter(q(UIPATH_NS, "output"))
        if normalized_identifier(row.attrib.get("name", "")) == "temperature"
    ]
    if not any(reads(source, derived) for source in sources):
        raise CheckFailure(
            f"end event {end_id!r} maps temperature from {sources or 'nothing'}, which does not read the HTTP "
            f"task's output {sorted(written(task))}"
        )


def current_temperature(variables, http_ids) -> float:
    records = element_output_records(variables, tuple(http_ids))
    for record in records:
        _, response = lookup(record, "Response")
        _, body = lookup(response, "Body")
        for block, field in CURRENT_TEMPERATURE:
            _, section = lookup(body, block)
            found, value = lookup(section, field)
            if found and is_number(value):
                return float(value)
    raise CheckFailure(
        f"the HTTP task {http_ids} recorded no current air temperature (current.temperature_2m or "
        f"current_weather.temperature): {str(records)[:600]}"
    )


def main() -> None:
    _bpmn, process, project = prepare(NAME, LIVE_RUN_DIR, NODES, TYPES)
    task = http_task(process)
    with tenant_calls():
        # A public GET, so a transient CLI failure may be retried.
        debug_data, instance_id = run_debug(
            project, {}, LIVE_RUN_DIR / "debug.log", timeout=240, retry=DebugRetry.TRANSIENT
        )
        found = evidence(instance_id)
    require_clean_run(debug_data, found)
    http_ids = require_completed_type(debug_data, "SendTask")
    require_provenance(process, task, finished_end(process, debug_data))

    live = current_temperature(found.variables, http_ids)
    end, value = end_output(process, debug_data, found.variables, "temperature")
    if not is_number(value) or abs(value - live) > 1e-9:
        raise CheckFailure(report(f"temperature should be the response's current air temperature {live}", {}, value))
    print(f"OK: temperature = {value} from the HTTP response of {http_ids}, returned at {end} (instance {instance_id})")


if __name__ == "__main__":
    try:
        main()
    except CheckFailure as error:
        raise SystemExit(f"FAIL: {error}") from error
