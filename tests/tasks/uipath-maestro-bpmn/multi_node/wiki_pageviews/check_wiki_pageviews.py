#!/usr/bin/env python3
"""Two articles are run through the real decisions, with the page views answered by this check.

The views come from outside, so the step that gets them is answered here: a good
article, one with only quiet days, and one that Wikipedia doesn't know.
"""

from __future__ import annotations

import json
import os
import re
import sys

_d = os.path.dirname(os.path.abspath(__file__))
while _d != os.path.dirname(_d) and not os.path.isdir(os.path.join(_d, "_shared")):
    _d = os.path.dirname(_d)
sys.path.insert(0, _d)

from _shared.bpmn_assertions import assert_openable_package  # noqa: E402
from _shared.bpmn_check import (  # noqa: E402
    fail,
    parse_bpmn,
    require_di_for_visible_elements,
    require_no_private_connector_values,
    require_sequence_integrity,
)
from _shared.process_run import finished, process_run  # noqa: E402

FETCH = r"wiki|page ?view|views"
CASES = (
    ("busy and quiet days", [("20260901", 900), ("20260902", 500), ("20260903", 501), ("20260904", 20)], 1401),
    ("only quiet days", [("20260901", 12)], 0),
)


def answer(days: list) -> str:
    return reply(200, [{"timestamp": day + "00", "views": views} for day, views in days])


def reply(code: int, items: list) -> str:
    """What the HTTP step hands over, by every name a step reads it."""
    answered = {"code": code, "statusCode": code, "headers": {}, "body": {"items": items}}
    return f"({json.dumps({**answered, 'response': answered})})"


def main() -> None:
    path, root = parse_bpmn("WikiPageviews")
    inputs = {"article": "Alan_Turing", "date1": "20260901", "date2": "20260904"}
    ends = set()
    for case, days, wanted in CASES:
        run = finished(process_run(root, inputs, steps={FETCH: answer(days)}), case)
        if run["outputs"].get("total") != wanted:
            fail(f"{case}: expected a total of {wanted}, the process returns {run['outputs']}")
        ends |= set(run["ends"])

    # The request fails, or comes back saying 404: which of the two the step reports is up to how it is set up.
    unknown = []
    for given in ("fail('404')", reply(404, [])):
        run = process_run(root, inputs, steps={FETCH: given})
        told = " ".join([*map(str, (run.get("outputs") or {}).values()), *run["ends"]])
        if not run.get("failed") and re.search("article not found", told, re.IGNORECASE):
            break
        unknown.append(run.get("failed") or f"it returns {run['outputs']} and ends at {run['ends']}")
    else:
        fail(f"an unknown article: expected 'Article not found', but {' / '.join(unknown)}")
    if set(run["ends"]) & ends:
        fail(f"a known and an unknown article both end at {run['ends']}")

    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    require_no_private_connector_values(root)
    assert_openable_package(path, root)
    print(f"OK: {path} totals the busy days, and says so when the article does not exist")


if __name__ == "__main__":
    main()
