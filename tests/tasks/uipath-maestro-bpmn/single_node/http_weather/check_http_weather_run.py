#!/usr/bin/env python3
"""OpenMeteoWeatherHttp: run the process once and assert `temperature` came
from the live Open-Meteo call.

Asserted before the project is imported: the one HTTP send task is a manual GET
to https://api.open-meteo.com/v1/forecast at Bellevue's coordinates. The grader
then moves that request to another city in its staged copy, so a value that
does not come from the response (a constant, or a variable overwritten with
one) cannot match. Asserted after the run: it completed with no incidents, the
send task completed with a response for the grader's city, and the end event
returned a number equal to that response's current air temperature
(`current.temperature_2m`, or `current_weather.temperature`; variables-all reads
them back as `Current.Temperature2m` / `CurrentWeather.Temperature`)."""

from __future__ import annotations

import os
import random
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from _shared.bpmn_check import BodyShapeError, body_object, query_values  # noqa: E402
from _shared.bpmn_live import (  # noqa: E402
    BPMN_NS, CheckFailure, DebugRetry, element_output_records, q, require_clean_run, run_debug,
)
from _shared.single_node_live import (  # noqa: E402
    VARIABLES_ONLY, end_output, evidence, lookup, prepare, report, require_completed_type, run,
    tenant_calls,
)

NAME = "OpenMeteoWeatherHttp"
LIVE_RUN_DIR = Path("open-meteo-weather-live")
NODES = {"startEvent", "sendTask", "scriptTask", "task", "endEvent"}
TYPES = VARIABLES_ONLY | {"Intsvc.UnifiedHttpRequest"}
HOST, PATH = "api.open-meteo.com", "/v1/forecast"
BELLEVUE = {"latitude": 47.61, "longitude": -122.20}
COORDINATE_SLACK = 0.15
ECHO_SLACK = 0.25
COORDINATES = ("latitude", "longitude")
CURRENT_TEMPERATURE = (("current", "temperature_2m"), ("current_weather", "temperature"))
# Warm all year, so a Bellevue reading hardcoded at authoring time is unlikely to match.
ELSEWHERE = (
    {"name": "Singapore", "latitude": 1.29, "longitude": 103.85},
    {"name": "Darwin", "latitude": -12.46, "longitude": 130.84},
    {"name": "Manaus", "latitude": -3.12, "longitude": -60.02},
    {"name": "Lagos", "latitude": 6.52, "longitude": 3.38},
    {"name": "Jakarta", "latitude": -6.21, "longitude": 106.85},
    {"name": "Bangkok", "latitude": 13.75, "longitude": 100.5},
)
SEND_TASK = re.compile(r"<(?:[\w.-]+:)?sendTask\b.*?</(?:[\w.-]+:)?sendTask>", re.S)
INPUT_TAG = re.compile(r"<(?:[\w.-]+:)?input\b[^>]*>")


def is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def pick_location(rng: random.Random) -> dict:
    return rng.choice(ELSEWHERE)


def coordinate_values(task, name: str) -> list[str]:
    """`name`'s values in the request URL's query, then in the query parameter inputs."""
    url = urlparse(str(body_object(task).get("url", "")))
    return parse_qs(url.query).get(name, []) + query_values(task, name)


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
    for name, expected in BELLEVUE.items():
        values = coordinate_values(task, name)
        try:
            near = values and abs(float(values[0]) - expected) <= COORDINATE_SLACK
        except ValueError:
            near = False
        if not near:
            raise CheckFailure(f"not run: {name} should be Bellevue's ({expected}); found {values}")
    return task


def move_request(text: str, place: dict) -> str:
    """`text` with the HTTP task's latitude and longitude values (URL query and
    query parameter inputs) set to `place`'s. Each value is replaced whole,
    percent-encoded or quoted, and the result must read back as `place`."""
    span = SEND_TASK.search(text)
    if not span:
        raise CheckFailure("not run: the grader found no HTTP send task to move")
    task = span.group(0)
    for name in COORDINATES:
        value = place[name]
        task = re.sub(rf"([?&;]{name}=)[^&#\"'\s<\]]*", lambda m: f"{m.group(1)}{value}", task)
        task = re.sub(
            rf"((?:\"|&quot;){name}(?:\"|&quot;)\s*:\s*)(\"[^\"]*\"|&quot;.*?&quot;|[-+0-9.eE]+)",
            lambda m: m.group(1) + (
                f'"{value}"' if m.group(2).startswith('"')
                else f"&quot;{value}&quot;" if m.group(2).startswith("&quot;") else f"{value}"
            ),
            task,
        )
        task = INPUT_TAG.sub(
            lambda m: re.sub(r'(\bvalue=")[^"]*', lambda v: f"{v.group(1)}{value}", m.group(0))
            if re.search(rf'\bname="{name}"', m.group(0)) else m.group(0),
            task,
        )
    moved = text[:span.start()] + task + text[span.end():]
    process = ET.fromstring(moved.encode("utf-8")).find(q(BPMN_NS, "process"))
    sent = next(process.iter(q(BPMN_NS, "sendTask")))
    for name in COORDINATES:
        values = coordinate_values(sent, name)
        try:
            moved_all = bool(values) and all(float(v) == place[name] for v in values)
        except ValueError:
            moved_all = False
        if not moved_all:
            raise CheckFailure(f"the grader could not move the request's {name} to {place['name']}; found {values}")
    return moved


def response_body(variables, http_ids) -> dict:
    records = element_output_records(variables, tuple(http_ids))
    for record in records:
        _, response = lookup(record, "Response")
        found, body = lookup(response, "Body")
        if found and isinstance(body, dict):
            return body
    raise CheckFailure(f"the HTTP task {http_ids} recorded no response body: {str(records)[:600]}")


def require_place(body: dict, place: dict) -> None:
    for name in COORDINATES:
        _, value = lookup(body, name)
        if not is_number(value) or abs(value - place[name]) > ECHO_SLACK:
            raise CheckFailure(
                f"the HTTP response is for {name} {value}, not {place['name']}'s {place[name]}, "
                f"where the grader moved the request"
            )


def current_temperature(body: dict) -> float:
    for block, field in CURRENT_TEMPERATURE:
        _, section = lookup(body, block)
        found, value = lookup(section, field)
        if found and is_number(value):
            return float(value)
    raise CheckFailure(
        f"the HTTP response holds no current air temperature (current.temperature_2m or "
        f"current_weather.temperature): {str(body)[:600]}"
    )


def main() -> None:
    place = pick_location(random.SystemRandom())
    _bpmn, process, project = prepare(
        NAME, LIVE_RUN_DIR, NODES, TYPES, check=http_task, transform=lambda text: move_request(text, place)
    )
    with tenant_calls():
        # A public GET, so a transient CLI failure may be retried.
        debug_data, instance_id = run_debug(
            project, {}, LIVE_RUN_DIR / "debug.log", timeout=240, retry=DebugRetry.TRANSIENT
        )
        found = evidence(instance_id)
    require_clean_run(debug_data, found)
    http_ids = require_completed_type(debug_data, "SendTask")

    body = response_body(found.variables, http_ids)
    require_place(body, place)
    live = current_temperature(body)
    end, value = end_output(process, debug_data, found.variables, "temperature")
    if not is_number(value) or abs(value - live) > 1e-9:
        raise CheckFailure(report(
            f"temperature should be the response's current air temperature {live} "
            f"(the grader moved the request to {place['name']})", {}, value,
        ))
    print(
        f"OK: temperature = {value} from the HTTP response of {http_ids} for {place['name']}, "
        f"returned at {end} (instance {instance_id})"
    )


if __name__ == "__main__":
    run(main)
