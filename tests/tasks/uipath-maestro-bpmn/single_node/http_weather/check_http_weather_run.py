#!/usr/bin/env python3
"""OpenMeteoWeatherHttp: run the process once and assert `temperature` came
from the live Open-Meteo call.

Asserted before the project is imported: the one HTTP send task is a manual GET
to https://api.open-meteo.com/v1/forecast at Bellevue's coordinates, and each end
event's `temperature` mapping is a plain path into that task's response output
(directly or through Assign copies). Asserted after the run: it completed with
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
    VARIABLES_ONLY, end_output, evidence, lookup, prepare, report, require_completed_type,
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


MEMBER = r"(?:\s*\??\.\s*[A-Za-z_$][\w$]*|\s*(?:\?\.)?\[\s*(?:\d+|\"[^\"]*\"|'[^']*')\s*\])*"
RESPONSE_PATH = re.compile(rf"=(?:js:)?\s*response{MEMBER}\s*")
VARS_PATH = re.compile(rf"=(?:js:)?\s*vars\s*\.\s*(?P<var>[A-Za-z_$][\w$]*){MEMBER}\s*")


def path_var(source: str) -> str | None:
    """The variable a plain `vars.<name>.<member>...` path reads; None for a
    literal, an operator, a call or anything else."""
    match = VARS_PATH.fullmatch((source or "").strip())
    return match.group("var") if match else None


def require_provenance(process, task) -> None:
    """Every top-level end event that maps `temperature` maps it as a plain path
    into a variable the HTTP task filled from `response`, or one an Assign step
    copied from such a variable by a plain path. A literal, an expression or a
    script in between fails: none of those can be shown to carry the response."""
    outputs = list(task.iter(q(UIPATH_NS, "output")))
    derived = {
        o.attrib["var"] for o in outputs
        if o.attrib.get("var") and RESPONSE_PATH.fullmatch((o.attrib.get("source") or "").strip())
    }
    copies = [o for step in process.iter(q(BPMN_NS, "task")) for o in step.iter(q(UIPATH_NS, "output"))]
    grew = True
    while grew:
        grew = False
        for row in copies:
            var = row.attrib.get("var")
            if var and var not in derived and path_var(row.attrib.get("source", "")) in derived:
                derived.add(var)
                grew = True
    rows = [
        (event.attrib.get("id"), row.attrib.get("source", ""))
        for event in process.findall(q(BPMN_NS, "endEvent"))
        for row in event.iter(q(UIPATH_NS, "output"))
        if normalized_identifier(row.attrib.get("name", "")) == "temperature"
    ]
    if not rows:
        raise CheckFailure("not run: no top-level end event maps the temperature output")
    for end_id, source in rows:
        if path_var(source) not in derived:
            raise CheckFailure(
                f"not run: end event {end_id!r} maps temperature from {source!r}; map it as a plain path "
                f"(vars.<name>.current.temperature_2m) into the HTTP task's response output {sorted(derived)}"
            )


def require_request(process) -> None:
    require_provenance(process, http_task(process))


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
    _bpmn, process, project = prepare(NAME, LIVE_RUN_DIR, NODES, TYPES, check=require_request)
    with tenant_calls():
        # A public GET, so a transient CLI failure may be retried.
        debug_data, instance_id = run_debug(
            project, {}, LIVE_RUN_DIR / "debug.log", timeout=240, retry=DebugRetry.TRANSIENT
        )
        found = evidence(instance_id)
    require_clean_run(debug_data, found)
    http_ids = require_completed_type(debug_data, "SendTask")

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
