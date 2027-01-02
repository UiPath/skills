#!/usr/bin/env python3
"""The bounds of a shard, for a few shards: run the process and compare the numbers it returns."""

from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")))
from _shared.bpmn_check import (  # noqa: E402
    fail,
    parse_bpmn,
    require_di_for_visible_elements,
    require_no_private_connector_values,
    require_sequence_integrity,
)
from _shared.process_run import finished, process_run  # noqa: E402


def main() -> None:
    path, root = parse_bpmn("ComputedJsBpmn")
    for offset, rows in ((3, 100), (0, 50), (7, 12)):
        case = f"shard {offset} of {rows} rows"
        out = finished(process_run(root, {"offset": offset, "rowsPerShard": rows}), case)["outputs"]
        wanted = {"startRow": offset * rows, "endRow": (offset + 1) * rows - 1}
        got = {name: out.get(name) for name in wanted}
        # a number returned as text joins instead of adding in the next calculation
        if got != wanted:
            code = [" ".join((s.text or "").split())[:300] for s in root.iter() if s.tag.endswith("}script")]
            fail(f"{case}: expected {wanted}, the process returns {out}; its scripts: {code}")

    # The engine reads the prefix as written: any other spelling is a plain string to it.
    for element in root.iter():
        for text in (*element.attrib.values(), element.text or ""):
            if re.search(r"^\s*=(js\s+:|JS:|Js:|jS:)", text):
                fail(f"malformed expression prefix, it must be exactly '=js:': {text.strip()[:80]!r}")

    require_sequence_integrity(root)
    require_di_for_visible_elements(root)
    require_no_private_connector_values(root)
    print(f"OK: {path} returns the right first and last row for every shard tried")


if __name__ == "__main__":
    main()
