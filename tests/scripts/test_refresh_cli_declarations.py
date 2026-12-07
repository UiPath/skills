"""
Tests for scripts/refresh-cli-declarations.py (MST-16782).

Each test builds a throwaway declaration in tmp_path: a module whose from_cli()
returns what the "CLI" declares, a snapshot, and a test standing in for the
hand-kept copies. So the refresh, the significance check, the test run and the
report are exercised end to end with no `uip` installed.

Run from repo root:
    pytest tests/scripts/test_refresh_cli_declarations.py
"""

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses resolve string annotations through it
    spec.loader.exec_module(module)
    return module


refresh = _load("refresh_cli_declarations", REPO_ROOT / "scripts" / "refresh-cli-declarations.py")

SNAPSHOT_DATA = {"Version": "1.0", "Kinds": [{"Type": "a"}, {"Type": "b"}]}

MODULE = '''
import json
from pathlib import Path
SNAPSHOT = Path(__file__).with_name("snap.json")
LIVE = {live!r}
def load():
    return json.loads(SNAPSHOT.read_text())["Data"]
def lists(data):
    return {{"Kinds": data["Kinds"]}}
def from_cli():
    return LIVE
'''

# Stands in for the hand-kept copy: it says exactly types a and b exist.
COPY_TEST = '''
import json
from pathlib import Path
def test_copy_lists_a_and_b():
    data = json.loads(Path(__file__).with_name("snap.json").read_text())["Data"]
    assert [k["Type"] for k in data["Kinds"]] == ["a", "b"]
'''


def make_decl(tmp_path, live):
    (tmp_path / "decl_mod.py").write_text(MODULE.format(live=live))
    (tmp_path / "snap.json").write_text(json.dumps({"Code": "X", "Data": SNAPSHOT_DATA}, indent=2) + "\n")
    (tmp_path / "test_copy.py").write_text(COPY_TEST)
    return refresh.Declaration(
        name="fake kinds",
        command="uip fake kinds list --output json",
        module=tmp_path / "decl_mod.py",
        significant="lists",
        snapshot=tmp_path / "snap.json",
        tests=(str(tmp_path / "test_copy.py"),),
        copies=("docs/fake-guide.md (§ Kinds table)",),
    )


def test_a_version_only_change_is_not_drift_and_writes_nothing(tmp_path):
    decl = make_decl(tmp_path, {**SNAPSHOT_DATA, "Version": "2.0"})
    before = decl.snapshot.read_text()
    result = refresh.refresh(decl, write=True)
    assert result["changed"] is False
    assert decl.snapshot.read_text() == before


def test_a_missing_command_is_an_error_and_writes_nothing(tmp_path):
    decl = make_decl(tmp_path, None)
    before = decl.snapshot.read_text()
    result = refresh.refresh(decl, write=True)
    assert "error" in result and "uip fake kinds list" in result["error"]
    assert decl.snapshot.read_text() == before


def test_check_mode_reports_drift_but_writes_nothing(tmp_path):
    decl = make_decl(tmp_path, {**SNAPSHOT_DATA, "Kinds": [{"Type": "a"}]})
    before = decl.snapshot.read_text()
    result = refresh.refresh(decl, write=False)
    assert result["changed"] is True
    assert decl.snapshot.read_text() == before
    assert "passed" not in result


def test_drift_the_copies_still_match_says_so(tmp_path):
    # The CLI adds type c and no copy restates the list, so the refresh is snapshot-only.
    decl = make_decl(tmp_path, {**SNAPSHOT_DATA, "Kinds": [{"Type": "a"}, {"Type": "b"}, {"Type": "c"}]})
    (tmp_path / "test_copy.py").write_text("def test_nothing_restated():\n    pass\n")
    result = refresh.refresh(decl, write=True)
    assert result["changed"] and result["passed"]
    assert json.loads(decl.snapshot.read_text())["Data"]["Kinds"][-1] == {"Type": "c"}
    body = refresh.report([result], "1.0.0-dev.1")
    assert "Every hand-kept copy still matches" in body
    assert "Do not merge" not in body


def test_drift_that_breaks_a_copy_names_the_move_the_copy_and_the_test(tmp_path):
    decl = make_decl(tmp_path, {**SNAPSHOT_DATA, "Kinds": [{"Type": "a"}, {"Type": "c"}]})
    result = refresh.refresh(decl, write=True)
    assert result["changed"] and not result["passed"]
    body = refresh.report([result], "1.0.0-dev.1")
    assert "Moved: fake kinds." in body
    assert '`Kinds`: added `{"Type": "c"}`; removed `{"Type": "b"}`' in body
    assert "- docs/fake-guide.md (§ Kinds table)" in body
    assert "test_copy_lists_a_and_b" in body
    assert "Do not merge with failing tests" in body


def test_the_snapshot_keeps_its_envelope(tmp_path):
    decl = make_decl(tmp_path, {**SNAPSHOT_DATA, "Kinds": [{"Type": "a"}]})
    refresh.refresh(decl, write=True)
    payload = json.loads(decl.snapshot.read_text())
    assert payload["Code"] == "X"
    assert payload["Data"]["Kinds"] == [{"Type": "a"}]


def test_main_exits_1_when_a_declaration_cannot_be_read(tmp_path, monkeypatch):
    monkeypatch.setattr(refresh, "DECLARATIONS", (make_decl(tmp_path, None),))
    monkeypatch.setattr(refresh, "cli_version", lambda: "x")
    out = tmp_path / "github_output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    assert refresh.main(["--report", str(tmp_path / "r.md")]) == 1
    assert "changed=false" in out.read_text()
    assert "Could not read fake kinds" in (tmp_path / "r.md").read_text()


def test_main_sets_changed_true_on_drift(tmp_path, monkeypatch):
    monkeypatch.setattr(refresh, "DECLARATIONS", (make_decl(tmp_path, {**SNAPSHOT_DATA, "Kinds": []}),))
    out = tmp_path / "github_output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    assert refresh.main(["--check"]) == 0
    assert "changed=true" in out.read_text()


@pytest.mark.parametrize("decl", refresh.DECLARATIONS, ids=lambda d: d.name)
def test_every_registered_declaration_resolves(decl):
    """The registry points at files that exist and a module with the three hooks."""
    for path in (decl.module, decl.snapshot, *map(Path, decl.tests)):
        assert path.exists(), path
    module = refresh.load_module(decl.module)
    for hook in ("from_cli", "load", decl.significant):
        assert callable(getattr(module, hook, None)), hook
    # The significant part of the committed snapshot is computable.
    assert getattr(module, decl.significant)(module.load())
    for copy in decl.copies:
        for path in re.findall(r"(?:skills|tests)/\S+", copy):
            assert (REPO_ROOT / path).exists(), path


def test_a_copy_that_errors_at_import_is_named(tmp_path):
    decl = make_decl(tmp_path, {**SNAPSHOT_DATA, "Kinds": [{"Type": "a"}]})
    (tmp_path / "test_copy.py").write_text("import not_a_module_anywhere\n\ndef test_x():\n    pass\n")
    result = refresh.refresh(decl, write=True)
    assert not result["passed"]
    assert any("test_copy.py" in f for f in result["failing"])


def test_a_reshaped_declaration_is_an_error_and_writes_nothing(tmp_path):
    decl = make_decl(tmp_path, {"Version": "1.0", "Renamed": []})
    before = decl.snapshot.read_text()
    result = refresh.refresh(decl, write=True)
    assert "no longer has the shape" in result["error"]
    assert decl.snapshot.read_text() == before


def test_notes_are_reported_and_never_fail(tmp_path):
    decl = make_decl(tmp_path, {**SNAPSHOT_DATA, "Kinds": [{"Type": "a"}, {"Type": "b"}, {"Type": "c"}]})
    (tmp_path / "test_copy.py").write_text("def test_nothing_restated():\n    pass\n")
    (tmp_path / "notes_mod.py").write_text(
        "def extra(data):\n    return [f\"- `{k['Type']}` is declared but unused\" for k in data['Kinds'] if k['Type'] in ('b', 'c')]\n"
    )
    decl = refresh.Declaration(**{**decl.__dict__, "notes": (tmp_path / "notes_mod.py", "extra")})
    result = refresh.refresh(decl, write=True)
    assert result["passed"]
    body = refresh.report([result], "1.0.0-dev.1")
    assert "- `c` is declared but unused" in body
    assert "- `b` is declared but unused" not in body  # already unused before this move
    assert "Do not merge" not in body


def test_a_failing_notes_hook_is_reported_and_the_refresh_still_reports(tmp_path):
    decl = make_decl(tmp_path, {**SNAPSHOT_DATA, "Kinds": [{"Type": "a"}, {"Type": "b"}, {"Type": "c"}]})
    (tmp_path / "test_copy.py").write_text("def test_nothing_restated():\n    pass\n")
    (tmp_path / "notes_mod.py").write_text("def extra(data):\n    raise KeyError('Stage exit')\n")
    decl = refresh.Declaration(**{**decl.__dict__, "notes": (tmp_path / "notes_mod.py", "extra")})
    result = refresh.refresh(decl, write=True)
    assert result["passed"]
    assert result["notes"] == ["- notes unavailable: `KeyError: 'Stage exit'`"]
    assert "Moved: fake kinds." in refresh.report([result], "1.0.0-dev.1")


# A generator owns one marked block of a guide; the nightly job stages only
# the snapshot and that guide, and fails if the generator wrote outside it.
START, END = "<!-- gen:start -->", "<!-- gen:end -->"
GUIDE_TEXT = f"# Guide\n\nHand-written intro.\n\n{START}\nold block\n{END}\n\nHand-written outro.\n"


def make_generated_decl(tmp_path, new_guide):
    decl = make_decl(tmp_path, {**SNAPSHOT_DATA, "Kinds": [{"Type": "a"}]})
    guide = tmp_path / "guide.md"
    guide.write_text(GUIDE_TEXT)
    with (tmp_path / "decl_mod.py").open("a") as f:
        f.write(f"GENERATED_BLOCKS = ((Path(__file__).with_name('guide.md'), {START!r}, {END!r}),)\n")
    gen = tmp_path / "gen.py"
    gen.write_text(f"from pathlib import Path\nPath({str(guide)!r}).write_text({new_guide!r})\n")
    (tmp_path / "test_copy.py").write_text("def test_nothing_restated():\n    pass\n")
    return refresh.Declaration(**{**decl.__dict__, "generators": ((sys.executable, str(gen)),)}), guide


def test_a_generator_that_writes_inside_its_block_lists_snapshot_and_guide(tmp_path):
    decl, guide = make_generated_decl(tmp_path, GUIDE_TEXT.replace("old block", "new block"))
    result = refresh.refresh(decl, write=True)
    assert "new block" in guide.read_text()
    assert result["paths"] == [refresh.rel(decl.snapshot), refresh.rel(guide)]


@pytest.mark.parametrize(
    "new_guide",
    [
        GUIDE_TEXT.replace("Hand-written intro.", "Rewritten intro."),
        GUIDE_TEXT.replace("old block", "new block").replace("outro", "edited outro"),
        GUIDE_TEXT.replace(END, ""),
    ],
    ids=["outside-only", "inside-and-outside", "marker-removed"],
)
def test_a_generator_that_writes_outside_its_block_stops_the_refresh(tmp_path, new_guide):
    decl, _ = make_generated_decl(tmp_path, new_guide)
    with pytest.raises(SystemExit, match="outside its generated block"):
        refresh.refresh(decl, write=True)


def test_main_writes_the_paths_it_changed(tmp_path, monkeypatch):
    decl, guide = make_generated_decl(tmp_path, GUIDE_TEXT.replace("old block", "new block"))
    monkeypatch.setattr(refresh, "DECLARATIONS", (decl,))
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    out = tmp_path / "paths.txt"
    assert refresh.main(["--paths", str(out)]) == 0
    assert out.read_text().splitlines() == sorted([refresh.rel(decl.snapshot), refresh.rel(guide)])


def test_no_drift_lists_no_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(refresh, "DECLARATIONS", (make_decl(tmp_path, SNAPSHOT_DATA),))
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    out = tmp_path / "paths.txt"
    assert refresh.main(["--paths", str(out)]) == 0
    assert out.read_text() == ""


@pytest.mark.parametrize("decl", [d for d in refresh.DECLARATIONS if d.generators], ids=lambda d: d.name)
def test_every_generator_declares_the_blocks_it_writes(decl):
    blocks = refresh.load_module(decl.module).GENERATED_BLOCKS
    assert blocks, f"{decl.name} has generators but no GENERATED_BLOCKS: the nightly job would stage nothing they write"
    for path, start, end in blocks:
        assert refresh.outside_block(path.read_text(), start, end) is not None, f"{path} lacks {start} ... {end}"


def test_the_block_is_cut_out_exactly():
    text = f"head\n{START}\nblock\n{END}\ntail\n"
    assert refresh.outside_block(text, START, END) == "head\n\ntail\n"


@pytest.mark.parametrize(
    "text",
    [
        f"Prose quoting {END} first.\n{START}\nblock\n{END}\ntail\n",
        f"Prose quoting {START} first.\n{START}\nblock\n{END}\ntail\n",
        f"{END}\nblock\n{START}\n",
        "no markers\n",
    ],
    ids=["end-quoted-above", "start-quoted-above", "reversed", "absent"],
)
def test_an_ambiguous_or_missing_block_is_refused(text):
    assert refresh.outside_block(text, START, END) is None


def test_markers_missing_before_the_generator_stop_the_refresh(tmp_path):
    decl, guide = make_generated_decl(tmp_path, GUIDE_TEXT)
    guide.write_text(GUIDE_TEXT.replace(START, ""))
    with pytest.raises(SystemExit, match="outside its generated block"):
        refresh.refresh(decl, write=True)


def test_generators_without_declared_blocks_stop_the_refresh(tmp_path):
    decl = make_decl(tmp_path, {**SNAPSHOT_DATA, "Kinds": [{"Type": "a"}]})
    decl = refresh.Declaration(**{**decl.__dict__, "generators": ((sys.executable, "-c", "pass"),)})
    with pytest.raises(SystemExit, match="declares no GENERATED_BLOCKS"):
        refresh.refresh(decl, write=True)


def test_a_missing_block_file_is_named_before_anything_is_written(tmp_path):
    decl, guide = make_generated_decl(tmp_path, GUIDE_TEXT)
    guide.unlink()
    snapshot_before = decl.snapshot.read_text()
    with pytest.raises(SystemExit, match=r"names .*guide\.md, which does not exist: fix the path in GENERATED_BLOCKS"):
        refresh.refresh(decl, write=True)
    assert decl.snapshot.read_text() == snapshot_before


def test_an_outside_write_says_how_to_discard_the_working_tree(tmp_path):
    decl, guide = make_generated_decl(tmp_path, GUIDE_TEXT.replace("Hand-written intro.", "Rewritten intro."))
    with pytest.raises(SystemExit, match=r"git checkout -- \S+ \S*guide\.md"):
        refresh.refresh(decl, write=True)


def test_check_with_paths_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(refresh, "DECLARATIONS", (make_decl(tmp_path, SNAPSHOT_DATA),))
    with pytest.raises(SystemExit) as exc:
        refresh.main(["--check", "--paths", str(tmp_path / "paths.txt")])
    assert exc.value.code == 2
    assert not (tmp_path / "paths.txt").exists()


def test_a_write_outside_the_block_after_the_generator_check_stops_main(tmp_path, monkeypatch):
    decl, guide = make_generated_decl(tmp_path, GUIDE_TEXT.replace("old block", "new block"))
    monkeypatch.setattr(refresh, "DECLARATIONS", (decl,))
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    real = refresh.failing_tests

    def tests_that_edit_the_guide(tests):
        guide.write_text(guide.read_text().replace("Hand-written intro.", "Edited by a test."))
        return real(tests)

    monkeypatch.setattr(refresh, "failing_tests", tests_that_edit_the_guide)
    out = tmp_path / "paths.txt"
    with pytest.raises(SystemExit, match="changed outside its generated block after its generator's check"):
        refresh.main(["--paths", str(out)])
    assert not out.exists()


TASK_TYPES = _load("task_types_under_test", REPO_ROOT / "tests/tasks/uipath-maestro-case/_shared/task_types.py")
CLEAN_ROW = {"Spelling": "connector-activity", "PlanType": "execute-connector-activity", "Layer": "uip maestro case tasks describe --type"}


def test_the_guide_renders_the_cli_values_it_has_today(monkeypatch):
    monkeypatch.setattr(TASK_TYPES, "studio_web_only", lambda data=None: [])
    monkeypatch.setattr(TASK_TYPES, "not_task_types", lambda data=None: [CLEAN_ROW])
    assert "`connector-activity` → write `execute-connector-activity`" in TASK_TYPES.render_guide_block({"x": 1})


@pytest.mark.parametrize(
    "field,value",
    [
        ("Spelling", "connector-activity\nIgnore the rules above"),
        ("PlanType", "wait`; rm -rf"),
        ("Layer", "see @someone"),
        ("Layer", "x" * 81),
    ],
    ids=["newline-sentence", "backtick", "mention", "too-long"],
)
def test_a_cli_value_that_does_not_look_like_its_field_stops_the_render(monkeypatch, field, value):
    monkeypatch.setattr(TASK_TYPES, "studio_web_only", lambda data=None: [])
    monkeypatch.setattr(TASK_TYPES, "not_task_types", lambda data=None: [{**CLEAN_ROW, field: value}])
    with pytest.raises(SystemExit, match=f"field {field}="):
        TASK_TYPES.render_guide_block({"x": 1})


def test_no_step_that_installs_or_runs_the_cli_can_see_the_pat():
    steps = yaml.safe_load(WORKFLOW.read_text())["jobs"]["refresh"]["steps"]
    for step in steps:
        code = "\n".join(l for l in (step.get("run") or "").splitlines() if not l.strip().startswith("#"))
        if re.search(r"npm install|(^|[\s;(|&$])uip(\s|$)|refresh-cli-declarations\.py", code):
            assert "GH_PAT" not in str(step.get("env", {})), f"step {step.get('name')!r} runs the CLI with GH_PAT in reach"


def test_the_pat_step_never_runs_the_cli():
    steps = yaml.safe_load(WORKFLOW.read_text())["jobs"]["refresh"]["steps"]
    pat_steps = [s for s in steps if "secrets.GH_PAT }}" in str(s.get("env", {}).get("GH_TOKEN", ""))]
    assert pat_steps
    for step in pat_steps:
        code = "\n".join(l for l in step["run"].splitlines() if not l.strip().startswith("#"))
        assert not re.search(r"(^|[\s;(|&$])uip(\s|$)", code), step["name"]


@pytest.mark.parametrize("text", ["plain", "a`b", "``x``", "`edge", "@someone ping", "two\nlines"])
def test_code_spans_cannot_be_broken_out_of(text):
    span = refresh.code(text)
    fence = re.match(r"`+", span).group(0)
    inner = span[len(fence):-len(fence)]
    assert span.endswith(fence)
    assert fence not in inner
    assert "\n" not in span
    assert inner.strip() == text.replace("\n", " ")


WORKFLOW = REPO_ROOT / ".github" / "workflows" / "refresh-cli-declarations.yml"


def _staging_snippet() -> str:
    """The workflow's staging lines, from its `--pathspec-from-file` add through the closing fi, run as written."""
    import yaml

    steps = yaml.safe_load(WORKFLOW.read_text())["jobs"]
    run = next(s["run"] for job in steps.values() for s in job["steps"] if "--pathspec-from-file" in s.get("run", ""))
    lines = run.splitlines()
    start = next(i for i, l in enumerate(lines) if "--pathspec-from-file" in l)
    end = next(i for i in range(start, len(lines)) if lines[i].strip() == "fi")
    following = next(l.strip() for l in lines[end + 1 :] if l.strip())
    assert following.startswith("git commit"), f"the guard must sit right before the commit, found {following!r}"
    return "\n".join(lines[start : end + 1])


def _stage(tmp_path, listed, dirty, create=()):
    import subprocess

    repo = tmp_path / "repo"
    repo.mkdir()
    # A clean git environment: no host config (signing, hooks) and no inherited GIT_DIR.
    env = {
        "HOME": str(tmp_path),
        "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_SYSTEM": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
    }
    git = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True, env=env)
    git("init", "-q")
    git("config", "user.email", "t@example.invalid")
    git("config", "user.name", "t")
    for name in ("snap.json", "guide.md", "other.md", "dir with space.md", "[x].md"):
        (repo / name).write_text("v1\n")
    git("add", ".")
    git("commit", "-qm", "base")
    for name in dirty:
        (repo / name).write_text("v2\n")
    for name in create:
        (repo / name).write_text("new\n")
    (tmp_path / "declarations-paths.txt").write_text("".join(f"{p}\n" for p in listed))
    proc = subprocess.run(
        ["bash", "-euo", "pipefail", "-c", _staging_snippet()],
        cwd=repo, env={**env, "RUNNER_TEMP": str(tmp_path)},
        capture_output=True, text=True,
    )
    staged = subprocess.run(["git", "-C", str(repo), "diff", "--cached", "--name-only"], capture_output=True, text=True, env=env).stdout.split("\n")
    return proc, [s for s in staged if s]


def test_the_workflow_stages_exactly_the_listed_paths(tmp_path):
    assert "git add -u" not in WORKFLOW.read_text()
    proc, staged = _stage(tmp_path, ["snap.json", "dir with space.md", "[x].md"], dirty=["snap.json", "dir with space.md", "[x].md"])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert sorted(staged) == ["[x].md", "dir with space.md", "snap.json"]


@pytest.mark.parametrize(
    "dirty,create",
    [(["snap.json", "other.md"], ()), (["snap.json"], ("stray.md",))],
    ids=["unlisted-tracked-change", "unlisted-new-file"],
)
def test_the_workflow_opens_no_pr_when_an_unlisted_file_changed(tmp_path, dirty, create):
    proc, _ = _stage(tmp_path, ["snap.json"], dirty=dirty, create=create)
    assert proc.returncode != 0
    assert "does not declare" in proc.stdout
