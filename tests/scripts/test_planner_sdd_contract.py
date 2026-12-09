"""Guard the uipath-planner SDD signals a calling skill's host reads.

A caller (a business-analysis skill in another repository) hands `design` a
request and registers the SDD it gets back. It reads only the signals listed in
caller-request-guide.md § SDD Signals a Caller's Host May Read, so a template
that drops or moves one breaks that host without any error here. These checks
hold every template to that list, and to the shared chapters of
sdd-writing-guide.md § SDD Skeleton.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PLANNER = ROOT / "skills" / "uipath-planner"
TEMPLATES = sorted((PLANNER / "assets" / "templates").glob("*-sdd-template.md"))
CALLER_GUIDE = PLANNER / "references" / "design" / "caller-request-guide.md"

HANDOFF_MARKER = "<!-- planner-handoff:v1 -->"
HANDOFF_HEADING = "## Planner Handoff"
BODY_MARKER = "<!-- planner-sdd-body:v1 -->"
STATUS_ROW = re.compile(r"^\|\s*\*\*Status\*\*\s*\|", re.M)
VALIDATION_ROW = re.compile(r"^\|\s*\*\*Template validation\*\*\s*\|", re.M)
NUMBERED_H2 = re.compile(r"^##\s+(?:Section\s+)?\d", re.I)
WRITING_GUIDE = PLANNER / "references" / "design" / "sdd-writing-guide.md"
ACTION_REQUIRED = "## Action Required — SME Review Items"
# sdd-writing-guide.md § SDD Skeleton: the subsections every template carries, by chapter index, and §11's order
SHARED_H3 = {
    0: ["### In Scope", "### Out of Scope", "### Assumptions"],
    1: ["### Decisions Made", "### Recommended Scope"],
    8: ["### Non-Functional Requirements"],
}
BUILD_ORDER = [
    "### Build Assumptions", "### Project Structure", "### Solution / Project Breakdown",
    "### Reusable Components", "### Environments (DEV / UAT / PROD)",
]


def _lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines()


def test_every_sdd_template_is_covered() -> None:
    assert len(TEMPLATES) >= 7, [t.name for t in TEMPLATES]


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda p: p.name)
def test_template_carries_the_handoff_signals(template: Path) -> None:
    text = template.read_text(encoding="utf-8")
    assert text.count(HANDOFF_MARKER) == 1
    assert sum(line.strip() == HANDOFF_HEADING for line in text.splitlines()) == 1
    assert len(STATUS_ROW.findall(text)) == 1
    assert len(VALIDATION_ROW.findall(text)) == 1


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda p: p.name)
def test_body_marker_separates_front_matter_from_the_body(template: Path) -> None:
    lines = _lines(template)
    marker_lines = [i for i, line in enumerate(lines) if BODY_MARKER in line]
    assert len(marker_lines) == 1, "exactly one body marker"
    marker = marker_lines[0]
    assert lines[marker].strip() == BODY_MARKER, "the marker sits on a line of its own"

    above = [line for line in lines[:marker] if line.startswith("## ")]
    assert "## Table of Contents" in above, "the table of contents is front matter"
    assert HANDOFF_HEADING in above, "the handoff header is front matter"
    assert not [h for h in above if NUMBERED_H2.match(h)], "no numbered body section above the marker"

    following = next(line for line in lines[marker + 1 :] if line.strip())
    assert NUMBERED_H2.match(following), f"the first body section follows the marker, got {following!r}"


def _skeleton_chapters() -> list[str]:
    """The chapter headings of sdd-writing-guide.md § SDD Skeleton, in order."""
    text = WRITING_GUIDE.read_text(encoding="utf-8")
    section = text.split("## SDD Skeleton", 1)[1].split("\n## ", 1)[0]
    return re.findall(r"^\| `(## \d+\. [^`]+)` \|", section, re.M)


def _h2s(lines: list[str]) -> list[str]:
    return [line.rstrip() for line in lines if line.startswith("## ")]


def _chapter(lines: list[str], heading: str) -> list[str]:
    start = lines.index(heading)
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return lines[start + 1 : end]


def test_the_skeleton_has_twelve_chapters_in_order() -> None:
    chapters = _skeleton_chapters()
    assert [int(re.match(r"## (\d+)\.", c).group(1)) for c in chapters] == list(range(1, 13)), chapters


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda p: p.name)
def test_template_front_matter_follows_the_skeleton(template: Path) -> None:
    lines = _lines(template)
    marker = next(i for i, line in enumerate(lines) if BODY_MARKER in line)
    title = next(i for i, line in enumerate(lines) if line.startswith("# "))
    assert _h2s(lines[:marker]) == ["## Document History", HANDOFF_HEADING, "## Table of Contents"]
    assert title < lines.index("## Document History"), "the title opens the document"


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda p: p.name)
def test_template_body_is_the_skeleton(template: Path) -> None:
    lines = _lines(template)
    marker = next(i for i, line in enumerate(lines) if BODY_MARKER in line)
    assert _h2s(lines[marker:]) == _skeleton_chapters() + [ACTION_REQUIRED]


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda p: p.name)
def test_table_of_contents_lists_every_chapter(template: Path) -> None:
    lines = _lines(template)
    toc = _chapter(lines, "## Table of Contents")
    entries = [re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", m.group(1)).split(" — ")[0].strip()
               for m in (re.match(r"^(\d+\.\s+.*)$", line) for line in toc) if m]
    assert ["## " + e for e in entries] == _skeleton_chapters()


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda p: p.name)
def test_template_carries_the_shared_subsections(template: Path) -> None:
    lines = _lines(template)
    chapters = _skeleton_chapters()
    for index, required in SHARED_H3.items():
        h3s = [line.rstrip() for line in _chapter(lines, chapters[index]) if line.startswith("### ")]
        missing = [h for h in required if h not in h3s]
        assert not missing, (chapters[index], missing)
    build = [line.rstrip() for line in _chapter(lines, chapters[10]) if line.rstrip() in BUILD_ORDER]
    assert build == [h for h in BUILD_ORDER if h in build], f"§11 subsections out of order: {build}"


def test_caller_guide_declares_every_signal_the_templates_carry() -> None:
    guide = CALLER_GUIDE.read_text(encoding="utf-8")
    for signal in ("planner-design-request: v1", "planner-design-result: v1", HANDOFF_MARKER, BODY_MARKER):
        assert signal in guide, signal
    assert "**Template validation**" in guide and "**Status**" in guide


def test_caller_guide_documents_every_request_key_it_shows() -> None:
    guide = CALLER_GUIDE.read_text(encoding="utf-8")
    block = re.search(r"```text\nplanner-design-request: v1\n(.*?)```", guide, re.S)
    assert block, "the request example block"
    keys = {line.split(":", 1)[0] for line in block.group(1).splitlines() if line.strip()}
    documented = set(re.findall(r"^\| `([a-z-]+)`(?:, `([a-z-]+)`)? \|", guide, re.M))
    table_keys = {k for pair in documented for k in pair if k}
    assert keys == table_keys, (keys - table_keys, table_keys - keys)
