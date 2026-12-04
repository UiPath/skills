"""Regression tests for the gates in scripts/check-task-driver.py.

Gate 1 (no `sandbox.driver: tempdir`) predates these tests and was unguarded.
Gate 2 (single-line experiment hooks) exists because of the 2026-09-04 outage:
a multi-line POSIX pre_run in nightly.yaml (skills #2756, 80c757e03) left the
Windows split at 7/7 status=ERROR. #3116 fixed it; nothing caught it.
Gate 4 (no catastrophic backtracking) exists because #4574 shipped a clone
pattern that did not finish a failing search in 120s at 20 quoted words.
Gate 5 (no stale top-level key) exists because the coder-eval engine move
refused 86 task files on this corpus: 4 outright on `environment_notes` and 82
under `--strict` on `max_iterations` or `llm_reviewer`. None of the three is a
field of any `TaskDefinition`, so every one had been silently dropped.
"""

import importlib.util
import subprocess
import textwrap
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "check-task-driver.py"

# As it stood on main between #2756 and #3116. Pinned to git history below.
BROKEN_HOOK = (
    'if [ "${MAESTRO_FLOW_SDK_SETUP:-0}" = "1" ]; then\n'
    '  bash "$SKILLS_REPO_PATH/tests/scripts/stage-preview-sdk-workspace.sh"\n'
    "fi"
)

# What #3116 replaced it with, live in nightly.yaml today.
FIXED_HOOK = (
    ':; if [ "${MAESTRO_FLOW_SDK_SETUP:-0}" = "1" ]; then '
    'bash "$SKILLS_REPO_PATH/tests/scripts/stage-preview-sdk-workspace.sh"; fi'
)


def _run(*paths: Path) -> tuple[int, str]:
    """Run the gate as the workflow does: (exit code, combined output)."""
    proc = subprocess.run(
        ["python3", str(SCRIPT), *map(str, paths)], capture_output=True, text=True, check=False
    )
    return proc.returncode, proc.stdout + proc.stderr


def _write_experiment(tmp_path: Path, hook: str, command: str) -> Path:
    path = tmp_path / "nightly.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "experiment_id": "test-experiment",
                "defaults": {hook: [{"command": command, "timeout": 30}]},
                "variants": [{"variant_id": "default"}],
            },
            sort_keys=False,
        )
    )
    return path


def _write_task(tmp_path: Path, tags: list[str], hook: str, command: str) -> Path:
    path = tmp_path / "task.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "task_id": "fixture-task",
                "description": "fixture",
                "initial_prompt": "do a thing",
                "tags": tags,
                hook: [{"command": command, "timeout": 30}],
            },
            sort_keys=False,
        )
    )
    return path


class TestWouldHaveCaughtTheOutage:
    def test_would_have_caught_the_2026_09_04_outage(self, tmp_path):
        rc, out = _run(_write_experiment(tmp_path, "pre_run", BROKEN_HOOK))
        assert rc == 1, out
        assert "span multiple lines" in out
        assert "defaults.pre_run[0].command" in out

    def test_the_shipped_fix_passes(self, tmp_path):
        rc, out = _run(_write_experiment(tmp_path, "pre_run", FIXED_HOOK))
        assert rc == 0, out

    def test_post_run_is_covered_too(self, tmp_path):
        """post_run only warn-logs at runtime, so nothing else catches it."""
        rc, out = _run(_write_experiment(tmp_path, "post_run", "echo one\necho two"))
        assert rc == 1, out
        assert "defaults.post_run[0].command" in out

    def test_known_gap_single_line_posix_passes(self, tmp_path):
        """One-line POSIX still breaks cmd and is deliberately not caught.

        Catching it needs a construct table, quote-awareness (every
        windows-tagged run_command is a cmd-safe `python -c "..."`), a
        Windows-reachability list, and an exemption for the overlay-translated
        cleanup. Built, then cut: too much machinery for a failure mode that
        has not happened.
        """
        one_line = " ".join(line.strip() for line in BROKEN_HOOK.splitlines())
        rc, _ = _run(_write_experiment(tmp_path, "pre_run", one_line))
        assert rc == 0

    @pytest.mark.skipif(
        subprocess.run(
            ["git", "cat-file", "-e", "80c757e03^{commit}"],
            cwd=REPO_ROOT,
            capture_output=True,
            check=False,
        ).returncode
        != 0,
        reason="commit 80c757e03 not in this clone (shallow checkout)",
    )
    def test_broken_hook_fixture_matches_git_history(self):
        """BROKEN_HOOK is the real string, not a retyped approximation."""
        blob = subprocess.run(
            ["git", "show", "80c757e03:tests/experiments/nightly.yaml"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        assert yaml.safe_load(blob)["defaults"]["pre_run"][0]["command"] == BROKEN_HOOK



class TestHookScope:
    """The gate scans what cmd.exe can reach, and nothing else."""

    def test_windows_tagged_task_hook_is_caught(self, tmp_path):
        path = _write_task(tmp_path, ["uipath-rpa", "windows"], "pre_run", BROKEN_HOOK)
        rc, out = _run(path)
        assert rc == 1, out
        assert "pre_run[0].command" in out

    def test_untagged_task_hook_is_left_alone(self, tmp_path):
        """24 multi-line task hooks exist and none runs on Windows; don't flag them."""
        rc, out = _run(_write_task(tmp_path, ["uipath-rpa"], "pre_run", BROKEN_HOOK))
        assert rc == 0, out

    def test_variant_level_hook_is_caught(self, tmp_path):
        """`variants` is a list, so the scope walk has to descend into it."""
        path = tmp_path / "experiment.yaml"
        path.write_text(
            yaml.safe_dump(
                {
                    "experiment_id": "test-experiment",
                    "variants": [
                        {"variant_id": "a", "pre_run": [{"command": BROKEN_HOOK}]}
                    ],
                },
                sort_keys=False,
            )
        )
        rc, out = _run(path)
        assert rc == 1, out
        assert "variants[0].pre_run[0].command" in out


class TestDriverGate:
    def _write(self, tmp_path: Path, driver: str) -> Path:
        path = tmp_path / "task.yaml"
        path.write_text(
            textwrap.dedent(
                f"""\
                task_id: fixture-task
                description: "fixture"
                initial_prompt: "do a thing"
                sandbox:
                  driver: {driver}
                success_criteria:
                  - type: file_exists
                    description: "exists"
                    path: out.txt
                    weight: 1.0
                """
            )
        )
        return path

    def test_tempdir_pin_fails(self, tmp_path):
        rc, out = _run(self._write(tmp_path, "tempdir"))
        assert rc == 1, out
        assert "sandbox.driver: tempdir" in out
        assert ",line=5" in out

    def test_docker_pin_is_a_note_not_a_failure(self, tmp_path):
        rc, out = _run(self._write(tmp_path, "docker"))
        assert rc == 0, out
        assert "redundant with the Linux default" in out


class TestStagedSkillGate:
    """Gate 3 — a skill directory in template_sources feeds the preview arm the
    shipped v1 guidance and destroys the v1-vs-v2 comparison. Every
    uipath-maestro-bpmn task did it until 2026-09-23; the README said not to and
    the porting brief said to, so it needs a gate rather than a convention."""

    def _write(self, tmp_path: Path, src_path: str) -> Path:
        path = tmp_path / "task.yaml"
        path.write_text(
            textwrap.dedent(
                f"""\
                task_id: fixture-task
                description: "fixture"
                initial_prompt: "do a thing"
                sandbox:
                  template_sources:
                    - type: template_dir
                      path: {src_path}
                success_criteria:
                  - type: file_exists
                    description: "exists"
                    path: out.txt
                    weight: 1.0
                """
            )
        )
        return path

    def test_staged_skill_dir_fails(self, tmp_path):
        rc, out = _run(self._write(tmp_path, "../../../../../skills/uipath-maestro-bpmn"))
        assert rc == 1, out
        assert "stage a skill directory" in out

    def test_deeper_relative_path_is_caught_too(self, tmp_path):
        # The porting brief told authors to "adjust the .. count to depth", so the
        # gate must not key on one spelling.
        rc, out = _run(self._write(tmp_path, "../../../../../../skills/uipath-maestro-flow"))
        assert rc == 1, out
        assert "stage a skill directory" in out

    def test_a_skill_subdirectory_is_caught(self, tmp_path):
        # Staging skills/<name>/references puts the same v1 guidance in cwd as
        # staging the skill root does. The first version of this gate anchored on
        # end-of-string and let it through.
        rc, out = _run(self._write(tmp_path, "../../../../../skills/uipath-maestro-bpmn/references"))
        assert rc == 1, out
        assert "stage a skill directory" in out

    def test_a_data_dir_inside_a_skill_is_left_alone(self, tmp_path):
        # The bug is guidance in cwd, not the `skills/` prefix. uipath-coded-apps
        # legitimately stages fixture data that lives inside its skill folder, and
        # the first widening of this gate broke it.
        rc, out = _run(self._write(tmp_path, "../../../../../skills/uipath-coded-apps/assets/fixtures"))
        assert rc == 0, out
        assert "stage a skill directory" not in out

    def test_setup_and_fixture_entries_are_left_alone(self, tmp_path):
        rc, out = _run(self._write(tmp_path, "../_setup"))
        assert rc == 0, out
        assert "stage a skill directory" not in out

    def test_a_fixture_dir_named_skills_something_is_not_a_skill(self, tmp_path):
        # `skills/<name>` is the shape; a fixture that merely contains the word is not.
        rc, out = _run(self._write(tmp_path, "fixtures/skills-inventory"))
        assert rc == 0, out
        assert "stage a skill directory" not in out


# The testcase_clone_smoke criterion as #4574 shipped it: `'` is in both the
# quoted-word branch and the catch-all, so each quoted word parses two ways.
PR_4574_CLONE = (
    r"(uip|\$UIP)\s+tm\s+testcases\s+clone\b(?:\x27[^\x27\n]*\x27|\\\n|(?!\s\||\s(?:uip|\$UIP)\s)"
    r"[^\n;&])*?--include(?:[\s\\=]+[\"\x27]?[a-z]+[\"\x27]?)*?[\s\\=]+[\"\x27]?labels\b"
)
# The fix: `'` only opens a quoted word at a word start and is out of the catch-all.
FIXED_CLONE = (
    r"(uip|\$UIP)\s+tm\s+testcases\s+clone\b(?:(?<=[\s=($\x22])\x27[^\x27\n]*\x27|\\\n|"
    r"(?!\s\||\s(?:uip|\$UIP)\s)[^\n;&\x27])*?--include(?:[\s\\=]+[\"\x27]?[a-z]+[\"\x27]?)*?"
    r"[\s\\=]+[\"\x27]?labels\b"
)


def _load_gate():
    spec = importlib.util.spec_from_file_location("check_task_driver", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestBacktrackingGate:
    """Gate 4 — a command_pattern exponential on a failing search hangs grading."""

    def _write(self, tmp_path: Path, pattern: str, description: str = "graded command") -> Path:
        path = tmp_path / "task.yaml"
        path.write_text(
            yaml.safe_dump(
                {
                    "task_id": "fixture-task",
                    "description": "fixture",
                    "initial_prompt": "do a thing",
                    "success_criteria": [
                        {"type": "command_executed", "description": description,
                         "tool_name": "Bash", "command_pattern": pattern, "weight": 1.0}
                    ],
                },
                sort_keys=False,
            )
        )
        return path

    def test_would_have_caught_the_4574_clone_pattern(self, tmp_path):
        rc, out = _run(self._write(tmp_path, PR_4574_CLONE))
        assert rc == 1, out
        assert "backtrack catastrophically" in out
        assert "success_criteria[0]" in out

    def test_the_shipped_fix_passes(self, tmp_path):
        rc, out = _run(self._write(tmp_path, FIXED_CLONE))
        assert rc == 0, out
        assert "finish pumped probes" in out

    def test_line_continuation_overlap_is_caught(self, tmp_path):
        """`\\\\.` also matches `\\\\\\n` under DOTALL: the shape of every allowlisted entry."""
        pattern = r"(?=(?:[^&;|\r\n\\]|\\\r?\n|\\.)*--name\s+\S)uip\s+or\s+folders\s+list\b"
        rc, out = _run(self._write(tmp_path, pattern))
        assert rc == 1, out
        assert "backtrack catastrophically" in out

    def test_command_not_executed_is_probed_too(self, tmp_path):
        path = self._write(tmp_path, PR_4574_CLONE)
        path.write_text(path.read_text().replace("type: command_executed", "type: command_not_executed"))
        rc, out = _run(path)
        assert rc == 1, out

    def test_invalid_pattern_is_left_to_coder_eval(self, tmp_path):
        rc, out = _run(self._write(tmp_path, "uip (unclosed"))
        assert rc == 0, out

    def test_witness_reaches_the_pumped_loop(self):
        """The probe pumps right after the literal lead, where the clone loop starts."""
        leads = {probe.split("'a' ")[0] for probe in _load_gate()._probe_inputs(PR_4574_CLONE) if "'a' " in probe}
        assert "uip tm testcases clone" in leads

    def test_stale_allowlist_entry_fails(self, tmp_path, capsys):
        gate = _load_gate()
        path = self._write(tmp_path, FIXED_CLONE, description="now fixed")
        gate.SLOW_PATTERN_ALLOWLIST = frozenset({(gate._rel(path), "now fixed")})
        rc = gate.main([str(path)])
        out = capsys.readouterr().out
        assert rc == 1, out
        assert "now pass; remove them" in out

    def test_allowlisted_offender_passes(self, tmp_path, capsys):
        gate = _load_gate()
        path = self._write(tmp_path, PR_4574_CLONE, description="known slow")
        gate.SLOW_PATTERN_ALLOWLIST = frozenset({(gate._rel(path), "known slow")})
        rc = gate.main([str(path)])
        assert rc == 0, capsys.readouterr().out

    def test_every_allowlist_entry_names_a_live_criterion(self):
        """A renamed description or moved task must not leave a dead entry behind."""
        gate = _load_gate()
        for rel, description in gate.SLOW_PATTERN_ALLOWLIST:
            doc = yaml.safe_load((REPO_ROOT / rel).read_text())
            descriptions = [c.get("description") for c in doc.get("success_criteria", [])]
            assert descriptions.count(description) == 1, (rel, description)


class TestStaleKeyGate:
    """Gate 5 — a stale top-level key is not a field of any coder-eval
    TaskDefinition. 0.12.18 warns per key and drops it; 0.20 refuses the file
    outright (`environment_notes`, via `extra="forbid"`) or under `--strict`
    (`max_iterations`, `llm_reviewer`). An author reads a warning that means
    nothing changed, which is how 86 files on this corpus accumulated one."""

    HEADER = textwrap.dedent(
        """\
        task_id: fixture-task
        description: "fixture"
        initial_prompt: "do a thing"
        tags: [uipath-rpa]
        """
    )
    FOOTER = textwrap.dedent(
        """\
        success_criteria:
          - type: file_exists
            description: "exists"
            path: out.txt
            weight: 1.0
        """
    )

    def _write(self, tmp_path: Path, body: str = "") -> Path:
        """A task YAML whose HEADER is 4 lines, so ``body`` starts on line 5."""
        path = tmp_path / "task.yaml"
        path.write_text(self.HEADER + body + self.FOOTER)
        return path

    @pytest.mark.parametrize("key", _load_gate().STALE_TOP_LEVEL_KEYS)
    def test_each_stale_key_fails(self, tmp_path, key):
        rc, out = _run(self._write(tmp_path, f"{key}: 1\n"))
        assert rc == 1, out
        assert key in out
        assert "task.yaml" in out
        assert "::error file=" in out

    def test_all_three_keys_in_one_file_count_as_three(self, tmp_path):
        keys = _load_gate().STALE_TOP_LEVEL_KEYS
        rc, out = _run(self._write(tmp_path, "".join(f"{k}: 1\n" for k in keys)))
        assert rc == 1, out
        # Keys, not files: one file carrying all three is three offences.
        assert f"{len(keys)} stale top-level key(s) in 1 task file(s)" in out

    def test_each_key_annotation_carries_its_own_line(self, tmp_path):
        """A key-agnostic line regex would put both annotations on line 5."""
        rc, out = _run(self._write(tmp_path, "max_iterations: 1\nllm_reviewer:\n  enabled: false\n"))
        assert rc == 1, out
        assert ",line=5" in out, out
        assert ",line=6" in out, out

    def test_nested_key_is_not_top_level(self, tmp_path):
        """The false-positive guard for a required check: agent.max_iterations is a
        different field and must not fire."""
        rc, out = _run(self._write(tmp_path, "agent:\n  max_iterations: 2\n"))
        assert rc == 0, out
        assert "no task carries a stale top-level key" in out

    def test_an_experiment_yaml_is_never_a_task(self, tmp_path):
        path = tmp_path / "experiment.yaml"
        path.write_text(
            yaml.safe_dump(
                {
                    "experiment_id": "test-experiment",
                    "defaults": {"max_iterations": 1},
                    "variants": [{"variant_id": "default"}],
                },
                sort_keys=False,
            )
        )
        rc, out = _run(path)
        assert rc == 0, out

    def test_a_top_level_key_in_an_experiment_is_not_a_task_key(self, tmp_path):
        """What the `task_id` guard buys: the same name at an experiment's top level
        is an experiment field, and `task-driver-gate.yml` passes experiments in."""
        path = tmp_path / "experiment.yaml"
        path.write_text(
            yaml.safe_dump(
                {
                    "experiment_id": "test-experiment",
                    "max_iterations": 1,
                    "variants": [{"variant_id": "default"}],
                },
                sort_keys=False,
            )
        )
        rc, out = _run(path)
        assert rc == 0, out

    def test_a_comment_is_not_a_key(self, tmp_path):
        """A task may explain a budget in prose that names the key; prose is not config."""
        rc, out = _run(self._write(tmp_path, "  # With max_iterations: 1 the turn budget wraps\n"))
        assert rc == 0, out


class TestLoadRefusalGate:
    """Gate 6 — constructs a coder-eval engine refuses when it LOADS the task, which
    0.12's `plan` does not report. Two landed on main within a week of the engine-move
    plan: 19 tasks carrying `agent.system_prompt_file` (#5101; 0.20 refuses the file
    outright) and two activation rows reusing ids 066 and 067 (0.12's `run` skips the
    whole file with a warning and exits 0; 0.20 refuses it)."""

    def _task(self, tmp_path: Path, body: str) -> Path:
        path = tmp_path / "task.yaml"
        path.write_text(
            'task_id: fixture-task\ndescription: "fixture"\ntags: [uipath-rpa]\n' + body
            + "success_criteria:\n  - type: file_exists\n    description: x\n    path: out.txt\n    weight: 1.0\n"
        )
        return path

    def _rows(self, tmp_path: Path, name: str, *rows: str) -> None:
        (tmp_path / name).write_text("\n".join(rows) + "\n")

    # --- agent.system_prompt_file ---

    def test_system_prompt_file_on_a_task_fails(self, tmp_path):
        rc, out = _run(self._task(tmp_path, "agent:\n  system_prompt_file: ../_shared/p.md\n"))
        assert rc == 1, out
        assert "system_prompt_file" in out
        assert ",line=5::" in out, out  # line 4 is `agent:`, the key is on line 5

    def test_the_5101_shape_is_caught(self, tmp_path):
        """The 19 tasks #5101 shipped: a comment, then the key, in a task's agent block."""
        body = (
            "agent:\n  # The simulated user answers between turns.\n"
            "  system_prompt_file: ../../../uipath-planner/interview/_shared/attended-session.md\n"
        )
        rc, out = _run(self._task(tmp_path, body))
        assert rc == 1, out
        assert "paste the file's text into system_prompt" in out

    @pytest.mark.parametrize(
        "doc",
        [
            {"experiment_id": "x", "defaults": {"agent": {"system_prompt_file": "p.md"}}, "variants": [{"variant_id": "a"}]},
            {"experiment_id": "x", "variants": [{"variant_id": "a", "agent": {"system_prompt_file": "p.md"}}]},
        ],
        ids=["experiment-defaults", "experiment-variant"],
    )
    def test_system_prompt_file_on_an_experiment_fails(self, tmp_path, doc):
        """0.20 refuses it on every agent block, not only a task's."""
        path = tmp_path / "experiment.yaml"
        path.write_text(yaml.safe_dump(doc, sort_keys=False))
        rc, out = _run(path)
        assert rc == 1, out
        assert "system_prompt_file" in out

    def test_an_inline_system_prompt_passes(self, tmp_path):
        rc, out = _run(self._task(tmp_path, "agent:\n  system_prompt: |-\n    Be attended.\n"))
        assert rc == 0, out
        assert "no task carries a construct a coder-eval engine refuses at load" in out

    def test_a_comment_naming_the_key_passes(self, tmp_path):
        rc, out = _run(self._task(tmp_path, "agent:\n  # was system_prompt_file: p.md\n  system_prompt: x\n"))
        assert rc == 0, out

    # --- dataset row ids ---

    def test_duplicate_inline_row_id_fails(self, tmp_path):
        rc, out = _run(self._task(tmp_path, "dataset:\n  rows:\n    - {id: a, p: x}\n    - {id: a, p: y}\n"))
        assert rc == 1, out
        assert "'a'" in out and "duplicate" in out.lower()

    def test_the_066_067_shape_counts_each_duplicate(self, tmp_path):
        """Two ids reused, across two dataset files: both reported, each on its JSONL line."""
        self._rows(tmp_path, "one.jsonl", '{"id": "p-066", "prompt": "x"}', '{"id": "p-067", "prompt": "x"}')
        self._rows(tmp_path, "two.jsonl", "", '{"id": "p-066", "prompt": "y"}', '{"id": "p-067", "prompt": "y"}')
        rc, out = _run(self._task(tmp_path, "dataset:\n  paths: [one.jsonl, two.jsonl]\n"))
        assert rc == 1, out
        assert "2 load refusal(s)" in out, out
        assert "two.jsonl,line=2::" in out and "two.jsonl,line=3::" in out, out

    def test_unique_ids_across_files_pass_and_blank_lines_are_skipped(self, tmp_path):
        self._rows(tmp_path, "one.jsonl", '{"id": "a"}', "", '{"id": "b"}')
        self._rows(tmp_path, "two.jsonl", '{"id": "c"}')
        rc, out = _run(self._task(tmp_path, "dataset:\n  paths: [one.jsonl, two.jsonl]\n"))
        assert rc == 0, out

    def test_id_field_is_honored(self, tmp_path):
        ok = self._task(tmp_path, "dataset:\n  id_field: name\n  rows:\n    - {name: a, id: same}\n    - {name: b, id: same}\n")
        rc, out = _run(ok)
        assert rc == 0, out  # `id` repeats, but `name` is the row identifier
        bad = self._task(tmp_path, "dataset:\n  id_field: name\n  rows:\n    - {name: a}\n    - {name: a}\n")
        rc, out = _run(bad)
        assert rc == 1, out

    @pytest.mark.parametrize("row", ["{id: 'a b'}", "{id: -lead}", "{p: no-id}"], ids=["space", "leading-hyphen", "missing"])
    def test_malformed_or_missing_row_id_fails(self, tmp_path, row):
        rc, out = _run(self._task(tmp_path, f"dataset:\n  rows:\n    - {row}\n"))
        assert rc == 1, out

    def test_a_missing_dataset_file_fails(self, tmp_path):
        rc, out = _run(self._task(tmp_path, "dataset:\n  paths: [gone.jsonl]\n"))
        assert rc == 1, out
        assert "gone.jsonl" in out

    def test_row_id_rule_matches_the_engines(self):
        """A local copy of the engines' pattern; this pins it to what both declare today."""
        assert _load_gate().ROW_ID_PATTERN.pattern == r"^[A-Za-z0-9_][A-Za-z0-9_.\-]*$"


class TestChangedSinceScope:
    """`--changed-since` — Gates 5 and 6 block only on what a PR changes. Merges need no
    up-to-date base, so with a whole-tree scan one older PR landing a stale key turns
    every open PR red; this PR's first CI run was red for exactly that reason (two
    `max_iterations` from main, in files it did not touch)."""

    TASK = 'task_id: t-{n}\ndescription: "x"\ntags: [uipath-rpa]\n{extra}success_criteria:\n  - type: file_exists\n    description: x\n    path: out.txt\n    weight: 1.0\n'

    def _git(self, repo: Path, *args: str) -> None:
        subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                       check=True, capture_output=True)

    def _repo(self, tmp_path: Path, base: dict[str, str], change: dict[str, str]) -> Path:
        """A repo whose HEAD^1 holds ``base`` and whose HEAD adds ``change`` on top."""
        repo = tmp_path / "repo"
        self._git(tmp_path, "init", "--quiet", str(repo))
        for files in (base, change):
            for rel, text in files.items():
                (repo / rel).parent.mkdir(parents=True, exist_ok=True)
                (repo / rel).write_text(text)
            self._git(repo, "add", "-A")
            self._git(repo, "commit", "--quiet", "--allow-empty", "-m", "c")
        return repo

    def _gate(self, repo: Path, *flag: str) -> tuple[int, str]:
        proc = subprocess.run(["python3", str(SCRIPT), *flag, str(repo / "tasks")],
                              cwd=repo, capture_output=True, text=True, check=False)
        return proc.returncode, proc.stdout + proc.stderr

    STALE = TASK.format(n="old", extra="max_iterations: 1\n")

    def test_a_pre_existing_stale_key_is_a_note_not_a_failure(self, tmp_path):
        repo = self._repo(tmp_path, {"tasks/old.yaml": self.STALE}, {"tasks/new.yaml": self.TASK.format(n="new", extra="")})
        rc, out = self._gate(repo, "--changed-since", "HEAD^1")
        assert rc == 0, out
        assert "pre-existing stale top-level key(s)" in out and "old.yaml" in out

    def test_a_stale_key_the_change_adds_still_fails(self, tmp_path):
        repo = self._repo(tmp_path, {"tasks/old.yaml": self.STALE},
                          {"tasks/new.yaml": self.TASK.format(n="new", extra="llm_reviewer: {enabled: false}\n")})
        rc, out = self._gate(repo, "--changed-since", "HEAD^1")
        assert rc == 1, out
        assert "::error file=" in out and "new.yaml" in out.split("FAIL —", 1)[1]
        assert "old.yaml" not in out.split("FAIL —", 1)[1]  # the old one stays a note

    def test_a_duplicate_added_only_in_a_dataset_file_fails(self, tmp_path):
        """The task YAML is untouched; the PR only edits its JSONL. That is still the PR's change."""
        task = self.TASK.format(n="ds", extra="dataset:\n  paths: [rows.jsonl]\n")
        repo = self._repo(tmp_path, {"tasks/ds.yaml": task, "tasks/rows.jsonl": '{"id": "a"}\n'},
                          {"tasks/rows.jsonl": '{"id": "a"}\n{"id": "a"}\n'})
        rc, out = self._gate(repo, "--changed-since", "HEAD^1")
        assert rc == 1, out
        assert "duplicate dataset row id 'a'" in out

    def test_without_the_flag_the_whole_tree_still_blocks(self, tmp_path):
        repo = self._repo(tmp_path, {"tasks/old.yaml": self.STALE}, {"tasks/new.yaml": self.TASK.format(n="new", extra="")})
        rc, out = self._gate(repo)
        assert rc == 1, out
        assert "old.yaml" in out

    def test_the_flag_needs_a_ref(self):
        rc, out = _run_raw("--changed-since")
        assert rc != 0 and "needs a git ref" in out


def _run_raw(*args: str) -> tuple[int, str]:
    proc = subprocess.run(["python3", str(SCRIPT), *args], capture_output=True, text=True, check=False)
    return proc.returncode, proc.stdout + proc.stderr


def test_live_corpus_passes_every_gate():
    rc, out = _run(REPO_ROOT / "tests" / "tasks", REPO_ROOT / "tests" / "experiments")
    assert rc == 0, out
    assert "no task pins `sandbox.driver: tempdir`" in out
    assert "Windows-reachable hook command(s) are single-line" in out
    assert "stage a skill directory" not in out
    assert "finish pumped probes" in out
    assert "no task carries a stale top-level key" in out
    assert "no task carries a construct a coder-eval engine refuses at load" in out
