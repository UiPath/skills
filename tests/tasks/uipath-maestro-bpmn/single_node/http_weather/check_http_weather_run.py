#!/usr/bin/env python3
"""OpenMeteoWeatherHttp: run the process once and assert `temperature` came
from the live Open-Meteo call.

Asserted: the run completed with no incidents, an HTTP send task completed in
it, and the `temperature` output is a plausible number equal to a
temperature-named field in that task's recorded response. The last check is
what stops a hardcoded value from passing. variables-all re-cases response keys
and drops underscores (`temperature_2m` reads back `Temperature2m`)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from _shared.bpmn_live import (  # noqa: E402
    CheckFailure,
    DebugRetry,
    debug_evidence,
    element_output_records,
    require_clean_run,
    run_debug,
)
from _shared.single_node_live import output_values, prepare, report, require_completed_type  # noqa: E402

NAME = "OpenMeteoWeatherHttp"
LIVE_RUN_DIR = Path("open-meteo-weather-live")
# Spans both units, so Celsius and Fahrenheit both pass.
PLAUSIBLE = (-60.0, 140.0)


def is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def temperature_fields(value) -> list[float]:
    """Numbers under any key whose name contains `temperature`, at any depth."""
    found: list[float] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if "temperature" in str(key).casefold() and is_number(item):
                found.append(float(item))
            found.extend(temperature_fields(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(temperature_fields(item))
    return found


def main() -> None:
    _bpmn, process, project = prepare(NAME, LIVE_RUN_DIR)
    # A public GET, so a transient CLI failure may be retried.
    debug_data, instance_id = run_debug(
        project, {}, LIVE_RUN_DIR / "debug.log", timeout=240, retry=DebugRetry.TRANSIENT
    )
    evidence = debug_evidence(instance_id)
    require_clean_run(debug_data, evidence)
    http_ids = require_completed_type(debug_data, "SendTask")

    response = temperature_fields(element_output_records(evidence.variables, tuple(http_ids)))
    if not response:
        raise CheckFailure(f"the HTTP task {http_ids} recorded no temperature in its response")
    values = output_values(process, evidence.variables, "temperature")
    numbers = [float(v) for v in values if is_number(v) and PLAUSIBLE[0] <= v <= PLAUSIBLE[1]]
    if not numbers:
        raise CheckFailure(report(f"temperature should be a number in {PLAUSIBLE}", {}, values))
    if not any(abs(n - r) < 1e-9 for n in numbers for r in response):
        raise CheckFailure(
            f"temperature {numbers} is not a value the HTTP task returned (response temperatures {response})"
        )
    print(f"OK: temperature = {numbers[0]} from the HTTP response of {http_ids} (instance {instance_id})")


if __name__ == "__main__":
    try:
        main()
    except CheckFailure as error:
        raise SystemExit(f"FAIL: {error}") from error
