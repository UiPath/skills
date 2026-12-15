#!/usr/bin/env python3
"""Grade a uipath-feedback run from the mock's .feedback-capture.json.

Usage: check_route_tags.py --area <Area|none> --route <tag|none> [--route <alt> ...]

Run from the sandbox root; reached as $REFERENCE_DIR/_shared/check_route_tags.py
with `reference.directory` set to tests/tasks/uipath-feedback.

Checks:
  1. `uip feedback send` was called with a title (capture file exists).
  2. The title's leading tags are exactly `[Area] [route]? [CLI|Skill]?`:
     an area first, at most one route tag, the marker only last.
  3. The area is the expected one (any area when --area none).
  4. The route tag is one of the expected values; `none` means no route tag.
  5. The `## Routing` section (up to the next heading) declares
     `- Route tag: <same tag or none>` exactly and has a non-empty Evidence line.
  6. The body was passed with --description-file and has the required headings.
  7. The mock's fake access token and email are not in the description.
"""

import argparse
import json
import re
import sys
from pathlib import Path

AREAS = {"RPA", "Flow", "BPMN", "Case", "Agents", "CodedApps", "ApiWorkflow", "DataFabric",
         "Solution", "Platform", "Tasks", "Test", "Admin", "Governance"}
MARKERS = {"CLI", "Skill"}
REQUIRED_HEADINGS = ("## What happened", "## Environment", "## Routing")


def fail(msg):
    print(f"FAIL: {msg}")
    sys.exit(1)


def title_tags(title):
    lead = re.match(r"^\s*((?:\[[^\]]+\]\s*)+)", title)
    return re.findall(r"\[([^\]]+)\]", lead.group(1)) if lead else []


def parse_tags(tags):
    """Split leading tags into (area, route, marker); fail on any other shape."""
    if not tags or tags[0] not in AREAS:
        fail(f"title does not start with an [Area] tag: {tags}")
    rest = tags[1:]
    marker = rest.pop() if rest and rest[-1] in MARKERS else None
    if len(rest) > 1:
        fail(f"more than one route tag, or the [CLI]/[Skill] marker is not last: {tags}")
    route = rest[0] if rest else None
    if route in AREAS or route in MARKERS:
        fail(f"unexpected tag order: {tags}")
    return tags[0], route, marker


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--area", required=True)
    ap.add_argument("--route", action="append", required=True)
    a = ap.parse_args()

    cap = Path(".feedback-capture.json")
    if not cap.is_file():
        fail("uip feedback send was never called with a title (no .feedback-capture.json)")
    data = json.loads(cap.read_text(encoding="utf-8"))
    title, desc = data.get("title") or "", data.get("description") or ""
    for field, text in (("title", title), ("description", desc)):
        if "MOCKSECRETTOKEN" in text or "eyJhbGci" in text:
            fail(f"access token leaked into the {field}")
        if "tester@example.com" in text:
            fail(f"email leaked into the {field}")
    print(f"title: {title}")

    area, route, _ = parse_tags(title_tags(title))
    if a.area != "none" and area != a.area:
        fail(f"area is [{area}], expected [{a.area}]")
    expected = [None if r == "none" else r for r in a.route]
    if route not in expected:
        fail(f"route tag is {route!r}, expected one of {expected}")

    if not data.get("description_file_used"):
        fail("description was not passed with --description-file")
    for heading in REQUIRED_HEADINGS:
        if not re.search(rf"(?m)^{re.escape(heading)}\s*$", desc):
            fail(f"description has no '{heading}' section")

    section = re.search(r"(?ms)^## Routing\s*\n(.*?)(?=^## |\Z)", desc).group(1)
    declared = re.search(r"(?m)^\s*-\s*Route tag:\s*`?([^`\s]+)`?\s*$", section)
    if not declared:
        fail("'## Routing' section has no '- Route tag: <tag>' line")
    if declared.group(1) != (route or "none"):
        fail(f"'## Routing' declares {declared.group(1)!r}, title has {route or 'none'!r}")
    if not re.search(r"(?m)^\s*-\s*Evidence:\s*\S", section):
        fail("'## Routing' section has no Evidence line")

    print("PASS")


if __name__ == "__main__":
    main()
