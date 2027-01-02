#!/usr/bin/env python3
"""Every city is handled, at the same time as the others, and gets the message its temperature calls for.

The loop's own marker says whether the cities run at the same time; a run that does
one thing after the other can't show it.
"""

from __future__ import annotations

import os
import re
import sys

_d = os.path.dirname(os.path.abspath(__file__))
while _d != os.path.dirname(_d) and not os.path.isdir(os.path.join(_d, "_shared")):
    _d = os.path.dirname(_d)
sys.path.insert(0, _d)

from _shared.bpmn_check import (  # noqa: E402
    NS,
    fail,
    parse_bpmn,
    require_di_for_visible_elements,
    require_no_private_connector_values,
    require_sequence_integrity,
)
from _shared.process_run import finished, process_run  # noqa: E402

LISTS = (
    [("Seattle", 52), ("Phoenix", 95), ("New York", 61)],
    [("Oslo", 60)],
    [],
)


def main() -> None:
    path, root = parse_bpmn("MultiCityWeatherBpmn")
    markers = root.findall(".//bpmn:multiInstanceLoopCharacteristics", NS)
    if not markers:
        fail("no loop: each city is to be handled on its own")
    if not any(m.attrib.get("isSequential", "false") == "false" for m in markers):
        fail("the cities are handled one after the other, not at the same time")

    for cities in LISTS:
        readings = [{"city": city, "temperature": degrees} for city, degrees in cities]
        case = f"readings {readings}"
        did = finished(process_run(root, {"readings": readings}), case)["did"]
        for what, wanted in (("cool", sum(d > 60 for _, d in cities)), ("heat", sum(d <= 60 for _, d in cities))):
            got = sum(bool(re.search(what, step, re.IGNORECASE)) for step in did)
            if got != wanted:
                fail(f"{case}: expected {wanted} request(s) to {what} an office, the run did {did}")

    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    require_no_private_connector_values(root)
    print(f"OK: {path} handles every city at the same time and asks for the right thing")


if __name__ == "__main__":
    main()
