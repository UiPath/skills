#!/usr/bin/env python3
"""The catalogue from the request, and two others, come back as the right short list, in separate steps."""

from __future__ import annotations

import os
import sys

_d = os.path.dirname(os.path.abspath(__file__))
while _d != os.path.dirname(_d) and not os.path.isdir(os.path.join(_d, "_shared")):
    _d = os.path.dirname(_d)
sys.path.insert(0, _d)

from _shared.bpmn_check import (  # noqa: E402
    fail,
    parse_bpmn,
    require_di_for_visible_elements,
    require_no_private_connector_values,
    require_sequence_integrity,
)
from _shared.process_run import finished, process_run  # noqa: E402

BOOKS = [
    {"title": "Deep Learning", "author": "Goodfellow", "difficulty": 9, "pages": 800},
    {"title": "Statistical Learning", "author": "James", "difficulty": 4, "pages": 440},
    {"title": "Bayesian Data Analysis", "author": "Gelman", "difficulty": 8, "pages": 580},
    {"title": "Information Theory", "author": "MacKay", "difficulty": 7, "pages": 540},
]
# at the limits: difficulty 5 is not over 5, and 600 pages is not under 600
LIMITS = [
    {"title": "Edge one", "author": "A", "difficulty": 5, "pages": 100},
    {"title": "Edge two", "author": "B", "difficulty": 6, "pages": 600},
    {"title": "Edge three", "author": "C", "difficulty": 6, "pages": 599},
]


def main() -> None:
    path, root = parse_bpmn("ReadingListBpmn")
    for catalog in (BOOKS, LIMITS, []):
        case = f"a catalogue of {len(catalog)}"
        run = finished(process_run(root, {"catalog": catalog}), case)
        wanted = [
            {"title": b["title"].upper(), "author": b["author"]}
            for b in catalog
            if b["difficulty"] > 5 and b["pages"] < 600
        ]
        got = run["outputs"].get("readingList")
        if got != wanted:
            fail(f"{case}: expected {wanted}, the process returns {got}")
        if len(run["did"]) < 2:
            fail(f"picking the books and writing the list are to be two steps; the run did {run['did']}")

    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    require_no_private_connector_values(root)
    print(f"OK: {path} returns the right books, picked and written out in separate steps")


if __name__ == "__main__":
    main()
