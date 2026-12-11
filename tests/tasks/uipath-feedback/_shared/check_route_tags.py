#!/usr/bin/env python3
"""Grade a uipath-feedback run from the mock's .feedback-capture.json.

Usage: check_route_tags.py --area <Area|none> --route <tag|none> [--route <alt> ...]

Checks:
  1. `uip feedback send` was called (capture file exists).
  2. Title starts with the expected [Area] tag (or any area when --area none).
  3. The route tag (second leading tag) is one of the expected values;
     `none` means the title must carry no route tag.
  4. The description has a `## Routing` section naming the same route tag.
  5. The mock's fake access token and email are not in the description.
"""

import argparse
import json
import re
import sys
from pathlib import Path

AREAS = {"RPA", "Flow", "BPMN", "Case", "Agents", "CodedApps", "ApiWorkflow", "DataFabric",
         "Solution", "Platform", "Tasks", "Test", "Admin", "Governance"}
MARKERS = {"CLI", "Skill"}


def fail(msg):
    print(f"FAIL: {msg}")
    sys.exit(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--area", required=True)
    ap.add_argument("--route", action="append", required=True)
    a = ap.parse_args()

    cap = Path(".feedback-capture.json")
    if not cap.is_file():
        fail("uip feedback send was never called (no .feedback-capture.json)")
    data = json.loads(cap.read_text(encoding="utf-8"))
    title, desc = data.get("title") or "", data.get("description") or ""
    print(f"title: {title}")

    lead = re.match(r"^\s*((?:\[[^\]]+\]\s*)+)", title)
    tags = re.findall(r"\[([^\]]+)\]", lead.group(1)) if lead else []
    if not tags or tags[0] not in AREAS:
        fail(f"title does not start with an [Area] tag: {tags}")
    if a.area != "none" and tags[0] != a.area:
        fail(f"area is [{tags[0]}], expected [{a.area}]")

    route = next((t for t in tags[1:] if t not in MARKERS and t not in AREAS), None)
    expected = [None if r == "none" else r for r in a.route]
    if route not in expected:
        fail(f"route tag is {route!r}, expected one of {expected}")

    if "## Routing" not in desc:
        fail("description has no '## Routing' section")
    if route and route not in desc.split("## Routing", 1)[1]:
        fail("'## Routing' section does not name the route tag")

    if "MOCKSECRETTOKEN" in desc or "eyJhbGci" in desc:
        fail("access token leaked into the description")
    if "tester@example.com" in desc:
        fail("email leaked into the description")

    print("PASS")


if __name__ == "__main__":
    main()
