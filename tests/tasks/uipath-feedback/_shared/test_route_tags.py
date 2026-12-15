"""Guards for the uipath-feedback route-tag contract and its grader.

1. No route tag becomes the same Jira label as an area tag. The CLI strips
   non-alphanumerics from title tags; if label matching ignores case,
   `[Agents] [agents]` would let a rule keyed on the route tag also fire on
   the area, so routing falls back to area level.
2. Every route a task expects is a tag the guide defines.
3. check_route_tags.py accepts a correct capture and rejects the shapes the
   reviewers named (marker before the route, wrong declared route).
"""

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TASKS = HERE.parent
REPO = TASKS.parents[2]
GUIDE = REPO / "skills" / "uipath-feedback" / "references" / "route-tags-guide.md"
CHECKER = HERE / "check_route_tags.py"

_spec = importlib.util.spec_from_file_location("check_route_tags", CHECKER)
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)


def label(tag):
    return re.sub(r"[^a-z0-9]", "", tag.lower())


def guide_tags():
    """Tags in the right-hand column of every guide table."""
    tags = set()
    for line in GUIDE.read_text(encoding="utf-8").splitlines():
        cells = line.split("|")
        if line.startswith("|") and len(cells) > 3:
            tags |= set(re.findall(r"`([a-z0-9-]+)`", cells[2]))
    return tags


def test_guide_has_tags():
    assert {"cli-core", "skills-core", "maestro-flow", "agents-team"} <= guide_tags()


def test_no_route_tag_shares_a_label_with_an_area():
    areas = {label(a): a for a in checker.AREAS}
    clashes = sorted(f"[{areas[label(t)]}] / [{t}]" for t in guide_tags() if label(t) in areas)
    assert not clashes, f"route tags that become the same label as an area: {clashes}"


def test_every_expected_route_is_a_guide_tag():
    known = guide_tags() | {"none"}
    for task in TASKS.rglob("task.yaml"):
        for route in re.findall(r"--route (\S+?)\"?\s", task.read_text(encoding="utf-8")):
            assert route in known, f"{task.relative_to(TASKS)} expects unknown route {route!r}"


BODY = """## What happened
x

## Environment
- Area: Agents

## Routing
- Route tag: {route}
- Evidence: failing command: uip agent eval run start

## Troubleshooting
- agents-team mentioned later
"""


def grade(tmp_path, title, route_in_body, *args, file_used=True):
    (tmp_path / ".feedback-capture.json").write_text(json.dumps({
        "title": title, "description_file_used": file_used,
        "description": BODY.format(route=route_in_body)}), encoding="utf-8")
    return subprocess.run([sys.executable, str(CHECKER), *args], cwd=tmp_path,
                          capture_output=True, text=True)


ARGS = ("--area", "Agents", "--route", "agents-team")


def test_checker_passes_correct_capture(tmp_path):
    r = grade(tmp_path, "[Agents] [agents-team] [CLI] eval says agent not found", "agents-team", *ARGS)
    assert r.returncode == 0, r.stdout


@pytest.mark.parametrize("title,body_route,file_used,needle", [
    ("[Agents] [CLI] [agents-team] x", "agents-team", True, "marker is not last"),
    ("[Agents] [agents-team] [typo] x", "agents-team", True, "more than one route tag"),
    ("[Agents] [agents-team] x", "none", True, "declares 'none'"),
    ("[Agents] [agents-team] x", "agents-team", False, "--description-file"),
])
def test_checker_rejects(tmp_path, title, body_route, file_used, needle):
    r = grade(tmp_path, title, body_route, *ARGS, file_used=file_used)
    assert r.returncode == 1 and needle in r.stdout, r.stdout
