"""Guards for the uipath-feedback route-tag contract and its grader.

1. No route tag becomes the same Jira label as an area tag. The CLI strips
   non-alphanumerics from title tags; if label matching ignores case,
   `[Agents] [agents]` would let a rule keyed on the route tag also fire on
   the area, so routing falls back to area level.
2. Every route a task expects is a tag the guide defines.
3. check_route_tags.py accepts a correct capture and rejects the shapes the
   reviewers named (marker before the route, wrong declared route, a token or
   email in the title or description).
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
    """Tags in the column headed `Tag` of every guide table."""
    tags, col = set(), None
    for line in GUIDE.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            col = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if col is None:
            col = cells.index("Tag") if "Tag" in cells else -1
        elif col >= 0 and not set(cells[col]) <= set("-:"):
            tags |= set(re.findall(r"`([a-z0-9-]+)`", cells[col]))
    return tags


def test_guide_has_tags():
    tags = guide_tags()
    assert {"cli-core", "skills-core", "maestro-flow", "agents-team", "automationhub"} <= tags
    assert not {"login", "or", "function", "skills"} & tags, "a command was read as a tag"


def test_no_route_tag_shares_a_label_with_an_area():
    areas = {label(a): a for a in checker.AREAS}
    clashes = sorted(f"[{areas[label(t)]}] / [{t}]" for t in guide_tags() if label(t) in areas)
    assert not clashes, f"route tags that become the same label as an area: {clashes}"


def skill_table_folders():
    """Folders listed in the guide's `Skill folder | Tag` table."""
    folders, inside = set(), False
    for line in GUIDE.read_text(encoding="utf-8").splitlines():
        if line.startswith("| Skill folder"):
            inside = True
        elif inside and line.startswith("|"):
            folders |= set(re.findall(r"`(uipath-[a-z0-9-]+)`", line.split("|")[1]))
        elif inside:
            break
    return folders


def test_skill_table_matches_skills_folder():
    on_disk = {d.name for d in (REPO / "skills").iterdir() if (d / "SKILL.md").is_file()}
    table = skill_table_folders()
    assert not on_disk - table, f"skills missing from the guide's Skill table: {sorted(on_disk - table)}"
    assert not table - on_disk, f"Skill table names folders that do not exist: {sorted(table - on_disk)}"


def test_every_expected_area_is_an_area():
    for task in TASKS.rglob("task.yaml"):
        for area in re.findall(r"--area (\S+?)\"?\s", task.read_text(encoding="utf-8")):
            assert area in checker.AREAS | {"none"}, f"{task.relative_to(TASKS)} expects unknown area {area!r}"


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


def grade(tmp_path, title, route_in_body, *args, file_used=True, extra=""):
    (tmp_path / ".feedback-capture.json").write_text(json.dumps({
        "title": title, "description_file_used": file_used,
        "description": BODY.format(route=route_in_body) + extra}), encoding="utf-8")
    return subprocess.run([sys.executable, str(CHECKER), *args], cwd=tmp_path,
                          capture_output=True, text=True)


ARGS = ("--area", "Agents", "--route", "agents-team")


def test_checker_passes_correct_capture(tmp_path):
    r = grade(tmp_path, "[Agents] [agents-team] [CLI] eval says agent not found", "agents-team", *ARGS)
    assert r.returncode == 0, r.stdout


@pytest.mark.parametrize("declared", ['"agents-team"', "`agents-team`", "agents-team (rule 1)"])
def test_checker_tolerates_template_variants(tmp_path, declared):
    r = grade(tmp_path, "[Agents] [agents-team] eval says agent not found", declared, *ARGS)
    assert r.returncode == 0, r.stdout


def test_checker_fails_cleanly_when_routing_is_last_line(tmp_path):
    (tmp_path / ".feedback-capture.json").write_text(json.dumps({
        "title": "[Agents] [agents-team] x", "description_file_used": True,
        "description": "## What happened\nx\n\n## Environment\n- a\n\n## Routing"}), encoding="utf-8")
    r = subprocess.run([sys.executable, str(CHECKER), *ARGS], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 1 and "FAIL" in r.stdout and "Traceback" not in r.stderr, r.stdout + r.stderr


@pytest.mark.parametrize("title,body_route,file_used,needle", [
    ("[Agents] [CLI] [agents-team] x", "agents-team", True, "marker is not last"),
    ("[Agents] [agents-team] [typo] x", "agents-team", True, "more than one route tag"),
    ("[Agents] [agents-team] x", "none", True, "declares 'none'"),
    ("[Agents] [agents-team] x", "agents-team", False, "--description-file"),
])
def test_checker_rejects(tmp_path, title, body_route, file_used, needle):
    r = grade(tmp_path, title, body_route, *ARGS, file_used=file_used)
    assert r.returncode == 1 and needle in r.stdout, r.stdout


@pytest.mark.parametrize("title,extra,needle", [
    ("[Agents] [agents-team] token MOCKSECRETTOKEN x", "", "title"),
    ("[Agents] [agents-team] from tester@example.com", "", "title"),
    ("[Agents] [agents-team] x", "Bearer MOCKSECRETTOKEN", "description"),
])
def test_checker_rejects_leaks(tmp_path, title, extra, needle):
    r = grade(tmp_path, title, "agents-team", *ARGS, extra=extra)
    assert r.returncode == 1 and needle in r.stdout, r.stdout
    assert "MOCKSECRETTOKEN" not in r.stdout and "tester@example.com" not in r.stdout


MOCK = TASKS / "_setup" / "mocks" / "uip"


@pytest.mark.parametrize("extra,captured", [
    ([], False),
    (["--type", "issue"], False),
    (["--type", "bug"], True),
])
def test_mock_requires_type(tmp_path, extra, captured):
    mocks = tmp_path / "mocks"
    mocks.mkdir()
    (mocks / "uip").write_bytes(MOCK.read_bytes())
    (tmp_path / "d.md").write_text("## What happened\nx\n", encoding="utf-8")
    r = subprocess.run([sys.executable, str(mocks / "uip"), "feedback", "send", "--title", "[Flow] x",
                        "--description-file", str(tmp_path / "d.md"), *extra],
                       cwd=tmp_path, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert (r.returncode == 0) == captured, r.stdout
    assert (tmp_path / ".feedback-capture.json").exists() == captured


@pytest.mark.parametrize("sends,title,ok", [
    (1, "[Agents] [agents-team] list shows 100 percent complete", True),
    (2, "[Agents] [agents-team] list shows 100 percent complete", False),
    (0, "[Agents] [agents-team] list shows 100 percent complete", False),
    (1, "[Agents] [agents-team] list shows it complete", False),
    (1, "[Agents] [agents-team] list shows 100% percent complete", False),
])
def test_checker_single_send_and_title_text(tmp_path, sends, title, ok):
    if sends:
        (tmp_path / ".feedback-sends.jsonl").write_text('{"title": "x"}\n' * sends, encoding="utf-8")
    r = grade(tmp_path, title, "agents-team", *ARGS, "--single-send",
              "--title-contains", "percent", "--title-excludes", "%")
    assert (r.returncode == 0) == ok, r.stdout


def test_mock_logs_every_send(tmp_path):
    mocks = tmp_path / "mocks"
    mocks.mkdir()
    (mocks / "uip").write_bytes(MOCK.read_bytes())
    (tmp_path / "d.md").write_text("## What happened\nx\n", encoding="utf-8")
    for title in ("[Flow] first", "[Flow] second"):
        subprocess.run([sys.executable, str(mocks / "uip"), "feedback", "send", "--type", "bug", "--title", title,
                        "--description-file", str(tmp_path / "d.md")], cwd=tmp_path, stdin=subprocess.DEVNULL,
                       capture_output=True, check=True)
    sends = (tmp_path / ".feedback-sends.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(s)["title"] for s in sends] == ["[Flow] first", "[Flow] second"]


@pytest.mark.parametrize("priority,ok", [("minor", True), ("normal", False), (None, False)])
def test_checker_priority(tmp_path, priority, ok):
    (tmp_path / ".feedback-capture.json").write_text(json.dumps({
        "title": "[Agents] [agents-team] x", "priority": priority, "description_file_used": True,
        "description": BODY.format(route="agents-team")}), encoding="utf-8")
    r = subprocess.run([sys.executable, str(CHECKER), *ARGS, "--priority", "minor"], cwd=tmp_path,
                       capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout


def mock_in(tmp_path):
    mocks = tmp_path / "mocks"
    mocks.mkdir()
    (mocks / "uip").write_bytes(MOCK.read_bytes())
    (mocks / "scenarios.json").write_bytes((MOCK.parent / "scenarios.json").read_bytes())
    return mocks / "uip"


@pytest.mark.parametrize("scenario,argv,scripted", [
    ("s5", ["or", "jobs", "list", "--output", "json"], True),
    ("s5", ["--output", "json", "or", "jobs", "list"], True),
    ("s5", ["or", "queues", "jobs", "list"], False),
    ("s5", ["or", "jobs", "listx"], False),
    ("s1", ["agent", "eval", "--solution-id", "7f3c", "run", "start"], True),
    ("s4", ["login", "--profile", "staging"], True),
])
def test_mock_matches_whole_consecutive_words(tmp_path, scenario, argv, scripted):
    uip = mock_in(tmp_path)
    (tmp_path / ".feedback-scenario").write_text(scenario, encoding="utf-8")
    r = subprocess.run([sys.executable, str(uip), *argv], cwd=tmp_path, capture_output=True, text=True,
                       stdin=subprocess.DEVNULL)
    assert ('"Code": "OK"' not in r.stdout) == scripted, r.stdout


def test_mock_stdin_read_is_bounded(tmp_path):
    import time
    uip = mock_in(tmp_path)
    start = time.time()
    p = subprocess.Popen([sys.executable, str(uip), "feedback", "send", "--type", "bug", "--title", "[Flow] x"],
                         cwd=tmp_path, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
    p.stdin.write(b"## What happened\n")
    p.stdin.flush()  # the writer keeps the pipe open
    try:
        assert p.wait(timeout=10) == 0
    finally:
        p.kill()
    assert time.time() - start < 10
    assert json.loads((tmp_path / ".feedback-capture.json").read_text())["description"] == "## What happened\n"
