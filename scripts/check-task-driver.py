#!/usr/bin/env python3
"""Six static gates over the coder-eval task and experiment corpus.

Gate 1: no task YAML pins ``sandbox.driver: tempdir``
-----------------------------------------------------

The sandbox driver is decided by the run environment, NOT by the task:

  - The Linux nightly slice runs every non-windows task under ``driver: docker``
    (the ``skills-image`` bakes the full ``uip`` CLI + all tool plugins). The
    experiment config (``tests/experiments/nightly.yaml``) sets that default.
  - The Windows slice selects tasks by the ``windows`` tag and forces
    ``--driver tempdir`` on the CLI (which wins over any YAML). Windows tasks
    therefore do NOT need — and must not rely on — a YAML driver override.

A task that pins ``driver: tempdir`` opts out of the docker image and runs on
the bare host, where the tool plugins are NOT installed. Any task that then
calls a tool-backed command (e.g. ``uip maestro flow validate`` needs
``@uipath/maestro-tool``) fails with "No compatible version found", scoring
zero on an otherwise-correct run. This gate blocks that footgun.

If a task genuinely needs the Windows toolchain, tag it ``windows`` — do not
pin the driver.

Gate 2: experiment hook commands must be a single line
------------------------------------------------------

On Windows coder_eval runs hooks through ``create_subprocess_shell``, i.e.
cmd.exe, which parses only the FIRST line it is handed. A ``|-`` block scalar
therefore drops the rest, and ``PreRunCommand.fail_on_error`` defaults to
``True``, so an unparseable ``pre_run`` ERRORs every task in the split (skills
#2756, fixed by #3116). Just the newline rule: no false positives, no config.
It does not detect one-line POSIX sh; see the known-gap test for that cost.

Scope is what cmd.exe can reach: every experiment hook (they run for all tasks,
including the Windows split) plus the hooks of ``windows``-tagged tasks. A task
without that tag never runs on Windows, so its hooks are left alone.

Gate 3: no task stages a skill directory into the agent's sandbox
-----------------------------------------------------------------

``sandbox.template_sources`` is for pre_run/post_run tooling and fixtures. A
skill arrives through the plugin catalog (``agent.plugins``), which is what
selects the GENERATION under test — so a copy of ``skills/<name>/`` in the
agent's working directory hands a preview-arm run the shipped v1 guidance and
quietly destroys the comparison. Every uipath-maestro-bpmn task did this until
2026-09-23; agents read the cwd copy and authored against the wrong generation.
No other skill family ever did.

The README invariant alone did not hold: the porting brief kept telling authors
to add the line. This gate makes it fail instead.

Gate 4: no command_pattern backtracks catastrophically
-------------------------------------------------------

coder-eval 0.12 and 0.20 both ``re.search`` every Bash call of a run with each
``command_executed`` / ``command_not_executed`` pattern, compiled with
``re.DOTALL``. A repeat whose alternatives can consume the same text (e.g.
``(?:\x27[^\x27\n]*\x27|[^\n;&])*?``, where ``'`` is in both) is exponential in
the input on a failing search; skills #4574 shipped one that took 0.8s at 14
quoted words and did not finish in 120s at 20. Grading then hangs on one long
agent command.

The gate builds a witness of each pattern's literal lead (``uip tm testcases
clone``), pumps a repeated word after it (``'a' ``, ``\\<newline>``, ...) that
the pattern cannot complete on, and runs the searches in worker processes. A
pattern whose probes exceed ``PROBE_BUDGET_SECONDS`` fails. A non-exponential
pattern finishes them in microseconds, so the budget has wide margin.

``SLOW_PATTERN_ALLOWLIST`` holds pre-existing offenders so the gate ratchets
instead of blocking every open PR. An entry whose pattern now passes fails the
gate as stale: remove it.

Gate 5: no task YAML carries a stale top-level key
---------------------------------------------------

``environment_notes``, ``llm_reviewer`` and ``max_iterations`` are not fields of
any coder-eval ``TaskDefinition``. A task that carries one asks for something no
engine does, and the author reads a warning that means nothing changed:

  - 0.12.18 calls them "a long tail of stale top-level fields … that used to be
    silently dropped" and warns per key, then drops the key and exits 0.
  - 0.20 refuses the file outright for ``environment_notes`` (``TaskDefinition``
    has ``extra="forbid"``) and under ``--strict`` for the other two.

So the text in an ``environment_notes`` block has never reached an agent, and a
``max_iterations`` of 1 has never capped anything. For a turn or time budget use
``run_limits``; for agent-facing instructions use ``initial_prompt``.

``STALE_TOP_LEVEL_KEYS`` is a LOCAL COPY of an upstream fact. coder-eval 0.20
declares the legacy list once, in ``coder_eval.resolve.load.LEGACY_TASK_KEYS``
(``("max_iterations", "llm_reviewer")``), and handles ``environment_notes``
through ``extra="forbid"`` instead. This repository cannot import coder-eval, so
when that upstream list grows, add the key here too.

The gate reads the PARSED document's top-level keys, never the raw text: an
``agent.max_iterations`` is a different field, and a key named in a comment is
not a key. The ``task_id`` guard keeps it off the experiment YAMLs this script is
also handed — an experiment may legitimately own a field with one of these names.

Gate 6: no task carries a construct a coder-eval engine refuses at load
------------------------------------------------------------------------

Some constructs pass 0.12's ``coder-eval plan`` yet fail when an engine LOADS the
task, so neither the author nor ``validate-task-schema`` (which runs ``plan``) sees them:

  - ``agent.system_prompt_file``, on a task or on an experiment's ``defaults`` or
    ``variants``. 0.12 inlines the file; 0.20 removed the field and refuses the
    file outright ("paste the file's text into system_prompt").
  - A ``dataset`` row whose id is missing, malformed or repeated, across the
    task's inline ``rows`` or every file in its ``paths``. Both engines reject
    it at load. 0.20 refuses the file at ``plan``; 0.12 ``run`` SKIPS the whole
    task with a warning and exits 0, so every row of a suite silently never runs.

Both landed on main within a week once nothing checked them: 19 interview tasks
with ``system_prompt_file``, and two activation rows reusing ids 066 and 067.

``ROW_ID_PATTERN`` is a LOCAL COPY of the row-id rule both engines declare
(``coder_eval.resolve.dataset._ROW_ID_PATTERN`` in 0.20,
``coder_eval.orchestration.task_loader._ROW_ID_PATTERN`` in 0.12); re-sync if
either changes. Rows are checked as the engines check them, with ``id_field``
(default ``id``) naming the identifier, but every bad row is reported, not only
the first.

Scope of Gates 5 and 6
----------------------

``--changed-since <ref>`` makes Gates 5 and 6 block only on files changed since
``<ref>`` (the PR's own task YAMLs and dataset files); a finding elsewhere is
printed as a pre-existing note. The required check runs this way on a pull
request, against its merge commit's first parent. Merges do not need an
up-to-date base, so a whole-tree scan would let one older PR that lands a stale
key turn every open PR red. Without the flag both gates scan everything, as
Gates 1-4 always do.

Gate 5 is a stopgap: the engines already flag unknown top-level keys but only
warn. Delete Gate 5 once the pinned engine refuses unknown top-level keys.

Usage:
    python3 scripts/check-task-driver.py                              # tests/tasks
    python3 scripts/check-task-driver.py tests/tasks tests/experiments  # all gates
    python3 scripts/check-task-driver.py --changed-since HEAD^1 tests/tasks tests/experiments

Exit codes:
    0 — every gate passes
    1 — one or more violations (paths printed, with GitHub annotations)
"""

from __future__ import annotations

import json
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Iterator
from pathlib import Path

try:
    import re._constants as _sre_c
    import re._parser as _sre_p
except ImportError:  # Python < 3.11
    import sre_constants as _sre_c  # type: ignore[no-redef]
    import sre_parse as _sre_p  # type: ignore[no-redef]

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("PyYAML is required. Install with: pip install pyyaml")

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ROOT = REPO_ROOT / "tests" / "tasks"

_DRIVER_LINE = re.compile(r"^\s*driver:\s*tempdir\s*$")

# --- Gate 5: stale top-level task keys -------------------------------------

STALE_TOP_LEVEL_KEYS = ("environment_notes", "llm_reviewer", "max_iterations")
"""Top-level task keys no coder-eval TaskDefinition declares; see Gate 5 above.

A local copy of ``coder_eval.resolve.load.LEGACY_TASK_KEYS`` plus the keys
``TaskDefinition``'s ``extra="forbid"`` rejects; re-sync when that list grows.
"""

# --- Gate 6: constructs an engine refuses at load ---------------------------

ROW_ID_PATTERN = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.\-]*$")
"""Dataset row-id rule; a local copy of both engines' ``_ROW_ID_PATTERN`` (Gate 6)."""

_SYSTEM_PROMPT_FILE_LINE = re.compile(r"^\s*system_prompt_file\s*:")

# --- Gate 4: catastrophic backtracking -------------------------------------

PROBE_REPEATS = 20
PROBE_BUDGET_SECONDS = 0.5
PROBE_WORKERS = max(1, min(4, os.cpu_count() or 1))
# Words pumped after each pattern's witness. Each targets an overlap seen in a
# real offender: quotes (#4574 clone loop), line continuations (`\\\r?\n|\\.`).
PROBE_WORDS = ("'a' ", '"a" ', "\\\n", "a ", "\\a", "a'", " ", "-a ", "a\n", "a=", "--a ")
_GRADED_COMMAND_TYPES = ("command_executed", "command_not_executed")

# Pre-existing offenders: (repo-relative task path, criterion description).
# Ratchet: fix the pattern, then delete its entry (a passing entry fails as stale).
SLOW_PATTERN_ALLOWLIST: frozenset[tuple[str, str]] = frozenset({
    # `(?:[^&;|\r\n\\]|\\\r?\n|\\.)*` lookaheads: `\\.` also matches `\\\n` under DOTALL.
    ("tests/tasks/uipath-test/customfield_population_integration.yaml",
     "Created the free-text field definition `Eval Reviewer` scoped TestCase"),
    ("tests/tasks/uipath-test/customfield_population_integration.yaml",
     "Created the tag/label field definition `Eval Risk` scoped TestCase"),
    ("tests/tasks/uipath-test/link_automation_and_run.yaml",
     "Agent discovered folder key with `folders list -n|--name <folder-name> --all`"),
    ("tests/tasks/uipath-test/link_automation_and_run.yaml",
     "Agent ran the testcase with --test-case-id (UUID), --execution-type automated, "
     "and the requested execution name"),
    ("tests/tasks/uipath-test/perf_scenario_cleanup_smoke.yaml",
     "Agent deleted with `perf-scenario delete --scenario-key … --yes`"),
    ("tests/tasks/uipath-test/prompts_create_smoke.yaml",
     "Agent created the prompt with `uip tm prompts create … --mode-of-use …`"),
})

# Runs in a fresh interpreter: reads one JSON job per line, prints `s <i>` before
# and `d <i>` after each pattern's probes. The parent kills it on a slow pattern.
_PROBE_WORKER = r"""
import json, re, sys
for line in sys.stdin:
    idx, pattern, probes = json.loads(line)
    print("s", idx, flush=True)
    rx = re.compile(pattern, re.DOTALL)
    for probe in probes:
        rx.search(probe)
    print("d", idx, flush=True)
"""

_CATEGORY_RE = {
    _sre_c.CATEGORY_SPACE: r"\s", _sre_c.CATEGORY_NOT_SPACE: r"\S",
    _sre_c.CATEGORY_DIGIT: r"\d", _sre_c.CATEGORY_NOT_DIGIT: r"\D",
    _sre_c.CATEGORY_WORD: r"\w", _sre_c.CATEGORY_NOT_WORD: r"\W",
}


def _in_class(items, ch: str) -> bool:
    negate, hit = False, False
    for op, av in items:
        if op is _sre_c.NEGATE:
            negate = True
        elif op is _sre_c.LITERAL:
            hit |= ord(ch) == av
        elif op is _sre_c.RANGE:
            hit |= av[0] <= ord(ch) <= av[1]
        elif op is _sre_c.CATEGORY:
            hit |= bool(re.match(_CATEGORY_RE.get(av, r"(?!)"), ch))
    return hit != negate


def _witness(items, out: list[str]) -> bool:
    """Append text matching the pattern's fixed lead; False where it turns variable.

    Lookarounds are skipped; a repeat of one character class contributes its
    minimum and continues (`\\s+`); any other optional repeat ends the lead.
    """
    single = (_sre_c.IN, _sre_c.LITERAL, _sre_c.NOT_LITERAL, _sre_c.ANY)
    for op, av in items:
        if op is _sre_c.LITERAL:
            out.append(chr(av))
        elif op is _sre_c.NOT_LITERAL:
            out.append("b" if av == ord("a") else "a")
        elif op is _sre_c.ANY:
            out.append("a")
        elif op is _sre_c.IN:
            ch = next((c for c in " a-/=0" if _in_class(av, c)), None)
            if ch is None:
                return False
            out.append(ch)
        elif op in (_sre_c.AT, _sre_c.ASSERT, _sre_c.ASSERT_NOT):
            continue
        elif op is _sre_c.SUBPATTERN:
            if not _witness(av[-1], out):
                return False
        elif op is _sre_c.BRANCH:
            if not _witness(av[1][0], out):
                return False
        elif op in (_sre_c.MAX_REPEAT, _sre_c.MIN_REPEAT):
            low, high, body = av
            for _ in range(low):
                if not _witness(body, out):
                    return False
            if low == 0 or (high != low and not (len(body) == 1 and body[0][0] in single)):
                return False
        else:
            return False
    return True


def _probe_inputs(pattern: str, repeats: int = PROBE_REPEATS) -> list[str]:
    """Pumped inputs for ``pattern``: witness lead (per top-level alternative) + word * repeats."""
    leads = {"uip "}
    try:
        items = list(_sre_p.parse(pattern, re.DOTALL))
    except re.error:
        return []
    alternatives = [items]
    if len(items) == 1 and items[0][0] is _sre_c.BRANCH:
        alternatives = items[0][1][1]
    for alternative in alternatives:
        lead: list[str] = []
        _witness(list(alternative), lead)
        leads.add("".join(lead))
    return [lead + word * repeats + "\x00" for lead in sorted(leads) for word in PROBE_WORDS]


def _iter_graded_patterns(doc: dict) -> Iterator[tuple[int, str, str]]:
    """Yield ``(index, description, pattern)`` per command-grading criterion."""
    criteria = doc.get("success_criteria")
    if not isinstance(criteria, list):
        return
    for index, criterion in enumerate(criteria):
        if (
            isinstance(criterion, dict)
            and criterion.get("type") in _GRADED_COMMAND_TYPES
            and isinstance(criterion.get("command_pattern"), str)
        ):
            yield index, str(criterion.get("description") or ""), criterion["command_pattern"]


def _slow_patterns(patterns: list[str], budget: float = PROBE_BUDGET_SECONDS) -> set[int]:
    """Indexes of ``patterns`` whose probes do not finish within ``budget`` seconds each."""
    jobs = []
    for idx, pattern in enumerate(patterns):
        try:
            re.compile(pattern, re.DOTALL)
        except re.error:
            continue  # an invalid pattern is coder-eval's error to report, not this gate's
        jobs.append((idx, pattern, _probe_inputs(pattern)))
    lanes = [jobs[i::PROBE_WORKERS] for i in range(PROBE_WORKERS)]
    events: queue.Queue = queue.Queue()
    slow: set[int] = set()

    def start(lane_id: int, lane: list) -> subprocess.Popen:
        # Jobs go in through a file, not a pipe: killing a worker mid-pipe-write
        # raises BrokenPipeError in the writer.
        with tempfile.TemporaryFile("w+", encoding="utf-8") as jobs_file:
            jobs_file.writelines(json.dumps(job) + "\n" for job in lane)
            jobs_file.seek(0)
            proc = subprocess.Popen(
                [sys.executable, "-c", _PROBE_WORKER], stdin=jobs_file, stdout=subprocess.PIPE, text=True
            )

        def read() -> None:
            for line in proc.stdout:
                kind, idx = line.split()
                events.put((lane_id, proc, kind, int(idx)))
            events.put((lane_id, proc, "eof", -1))

        threading.Thread(target=read, daemon=True).start()
        return proc

    procs = {i: start(i, lane) for i, lane in enumerate(lanes) if lane}
    running: dict[int, tuple[int, float]] = {}  # lane -> (job idx, started at)
    done: dict[int, int] = {i: 0 for i in procs}  # lane -> jobs finished or skipped
    while procs:
        now = time.monotonic()
        deadline = min((t + budget for _, t in running.values()), default=now + budget)
        try:
            lane_id, proc, kind, idx = events.get(timeout=max(0.0, deadline - now))
        except queue.Empty:
            for lane_id, (idx, started) in list(running.items()):
                if time.monotonic() - started >= budget:
                    slow.add(idx)
                    procs[lane_id].kill()
                    del running[lane_id]
                    done[lane_id] += 1
                    rest = lanes[lane_id][done[lane_id]:]
                    lanes[lane_id] = rest
                    done[lane_id] = 0
                    if rest:
                        procs[lane_id] = start(lane_id, rest)
                    else:
                        del procs[lane_id]
            continue
        if procs.get(lane_id) is not proc:
            continue  # event from a worker already killed and replaced
        if kind == "s":
            running[lane_id] = (idx, time.monotonic())
        elif kind == "d":
            running.pop(lane_id, None)
            done[lane_id] += 1
        else:
            proc.wait()
            del procs[lane_id]
    return slow


def _iter_task_yamls(args: list[str]) -> list[Path]:
    roots = [Path(a) for a in args] if args else [DEFAULT_ROOT]
    files: list[Path] = []
    for root in roots:
        if root.is_file():
            files.append(root)
        else:
            files.extend(sorted(root.rglob("*.yaml")))
            files.extend(sorted(root.rglob("*.yml")))
    return files


def _rel(path: Path) -> str:
    """Repo-relative path string, robust to relative/absolute inputs and cwd."""
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _driver_line_number(path: Path) -> int:
    """1-indexed line of the offending `driver: tempdir` (0 if not found textually)."""
    for n, line in enumerate(path.read_text(errors="ignore").splitlines(), start=1):
        if _DRIVER_LINE.match(line):
            return n
    return 0


def _stale_key_line_number(path: Path, key: str) -> int:
    """1-indexed line of the offending top-level `<key>:` (0 if not found textually)."""
    pattern = re.compile(rf"^{re.escape(key)}:")
    for n, line in enumerate(path.read_text(errors="ignore").splitlines(), start=1):
        if pattern.match(line):
            return n
    return 0


def _iter_agent_blocks(doc: dict) -> Iterator[tuple[str, dict]]:
    """Yield ``(yaml_path, agent)`` for a task's agent and an experiment's default/variant agents."""
    if isinstance(doc.get("agent"), dict):
        yield "agent", doc["agent"]
    defaults = doc.get("defaults")
    if isinstance(defaults, dict) and isinstance(defaults.get("agent"), dict):
        yield "defaults.agent", defaults["agent"]
    variants = doc.get("variants")
    for i, variant in enumerate(variants if isinstance(variants, list) else []):
        if isinstance(variant, dict) and isinstance(variant.get("agent"), dict):
            yield f"variants[{i}].agent", variant["agent"]


def _system_prompt_file_refusals(path: Path, doc: dict) -> list[tuple[Path, int, str]]:
    """Gate 6. Every ``system_prompt_file`` on an agent block, each on its own line."""
    found = [yp for yp, agent in _iter_agent_blocks(doc) if "system_prompt_file" in agent]
    if not found:
        return []
    lines = [n for n, line in enumerate(path.read_text(errors="ignore").splitlines(), start=1)
             if _SYSTEM_PROMPT_FILE_LINE.match(line)]
    return [
        (path, lines[i] if i < len(lines) else 0,
         f"{yp}.system_prompt_file: coder-eval 0.20 removed the field — paste the file's text into system_prompt")
        for i, yp in enumerate(found)
    ]


def _dataset_rows(path: Path, dataset: dict) -> Iterator[tuple[Path, int, object]]:
    """Yield ``(file, line, row)`` per row, in the order the engines concatenate them.

    Inline rows report the task file with line 0. A missing or unparseable file is
    yielded as a ``str`` problem in place of a row.
    """
    for row in dataset.get("rows") or []:
        yield path, 0, row
    for rel in dataset.get("paths") or []:
        data_file = path.parent / str(rel)
        if not data_file.is_file():
            yield path, 0, f"dataset path {rel} does not exist"
            continue
        for n, line in enumerate(data_file.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
            if not line.strip():
                continue
            try:
                yield data_file, n, json.loads(line)
            except json.JSONDecodeError as exc:
                yield data_file, n, f"not valid JSON ({exc.msg})"


def _dataset_refusals(path: Path, doc: dict) -> list[tuple[Path, int, str]]:
    """Gate 6. Every dataset row whose id is missing, malformed or repeated."""
    dataset = doc.get("dataset")
    if not isinstance(dataset, dict):
        return []
    id_field = str(dataset.get("id_field") or "id")
    refusals: list[tuple[Path, int, str]] = []
    first_seen: dict[str, str] = {}
    for where, line, row in _dataset_rows(path, dataset):
        if isinstance(row, str):
            refusals.append((where, line, row))
        elif not isinstance(row, dict) or id_field not in row:
            refusals.append((where, line, f"dataset row has no id_field {id_field!r}"))
        elif not ROW_ID_PATTERN.match(row_id := str(row[id_field])):
            refusals.append((where, line, f"dataset row id {row_id!r} must match {ROW_ID_PATTERN.pattern}"))
        elif row_id in first_seen:
            refusals.append((where, line, f"duplicate dataset row id {row_id!r} (first at {first_seen[row_id]})"))
        else:
            first_seen[row_id] = f"{_rel(where)}:{line}" if line else _rel(where)
    return refusals


def _changed_files(ref: str) -> set[Path]:
    """Resolved paths of files changed between ``ref`` and HEAD (``--changed-since``)."""
    def git(*args: str) -> str:
        return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout
    try:  # the repository the gate runs in (CI runs it from the checkout root)
        top = Path(git("rev-parse", "--show-toplevel").strip())
        out = git("diff", "--name-only", ref, "HEAD")
    except (OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"--changed-since {ref!r}: git failed: {getattr(exc, 'stderr', exc)}")
    return {(top / line).resolve() for line in out.splitlines() if line}


def _note_pre_existing(what: str, items: list[tuple[Path, int, str]]) -> None:
    """Print findings in files the change does not touch, as a non-blocking note."""
    if not items:
        return
    print(f"note: {len(items)} pre-existing {what} in files this change does not touch (not blocked):")
    for where, line, message in items:
        print(f"  {_rel(where)}:{line}  {message}" if line else f"  {_rel(where)}  {message}")
    print()


def _report_stale_keys(stale: list[tuple[Path, int, str]], pre_existing: list[tuple[Path, int, str]]) -> int:
    """Gate 5. Print the result; return 1 on a stale key in scope."""
    _note_pre_existing("stale top-level key(s)", [(p, n, f"({k})") for p, n, k in pre_existing])
    if not stale:
        print("OK — no task carries a stale top-level key.")
        return 0
    files = len({path for path, _, _ in stale})
    print(f"FAIL — {len(stale)} stale top-level key(s) in {files} task file(s):\n")
    for path, line, key in stale:
        rel = _rel(path)
        print(f"::error file={rel},line={line}::Task carries the stale top-level key {key}")
        print(f"  {rel}:{line}  ({key})" if line else f"  {rel}  ({key})")
    print()
    print(
        "None of these is a field of any coder-eval TaskDefinition, so the key has\n"
        "never had an effect: 0.12 warns and drops it, and 0.20 refuses the file\n"
        "outright (environment_notes) or under --strict (max_iterations,\n"
        "llm_reviewer). Delete the key. For a turn or time budget use `run_limits`\n"
        "(task_timeout, max_turns, turn_timeout); for agent-facing instructions use\n"
        "`initial_prompt`. See Gate 5 in scripts/check-task-driver.py."
    )
    print()
    return 1


def _report_load_refusals(refusals: list[tuple[Path, int, str]], pre_existing: list[tuple[Path, int, str]]) -> int:
    """Gate 6. Print the result; return 1 on any refusal in scope."""
    _note_pre_existing("load refusal(s)", pre_existing)
    if not refusals:
        print("OK — no task carries a construct a coder-eval engine refuses at load.")
        return 0
    files = len({where for where, _, _ in refusals})
    print(f"FAIL — {len(refusals)} load refusal(s) in {files} file(s):\n")
    for where, line, message in refusals:
        rel = _rel(where)
        print(f"::error file={rel},line={line}::{message}")
        print(f"  {rel}:{line}  {message}" if line else f"  {rel}  {message}")
    print()
    print(
        "These pass 0.12's `coder-eval plan` but fail when an engine loads the task:\n"
        "0.20 refuses the file, and 0.12 `run` skips a task whose dataset has a bad row id\n"
        "(exit 0, every row silently unrun). Paste a system_prompt_file's text into\n"
        "`system_prompt`; give every dataset row a unique id matching the pattern.\n"
        "See Gate 6 in scripts/check-task-driver.py."
    )
    print()
    return 1


def _iter_hook_commands(doc: dict) -> Iterator[tuple[str, str]]:
    """Yield ``(yaml_path, command)`` for every pre_run/post_run command."""
    scopes: list[tuple[str, dict]] = [("", doc)]
    for key, value in doc.items():
        if isinstance(value, dict):
            scopes.append((key, value))
        elif isinstance(value, list):  # variants[] holds per-variant overrides
            scopes.extend(
                (f"{key}[{i}]", v) for i, v in enumerate(value) if isinstance(v, dict)
            )
    for scope_name, scope in scopes:
        for hook in ("pre_run", "post_run"):
            steps = scope.get(hook)
            if not isinstance(steps, list):
                continue
            prefix = f"{scope_name}.{hook}" if scope_name else hook
            for index, step in enumerate(steps):
                if isinstance(step, dict) and isinstance(step.get("command"), str):
                    yield f"{prefix}[{index}].command", step["command"]


def _hook_line_number(path: Path, command: str) -> int:
    """1-indexed line where ``command`` starts in the raw file (0 if not found)."""
    needle = command.strip().splitlines()[0].strip()
    if len(needle) < 8:
        return 0
    for n, line in enumerate(path.read_text(errors="ignore").splitlines(), start=1):
        if needle in line:
            return n
    return 0


def _report_slow_patterns(graded: list[tuple[Path, int, str, str]]) -> int:
    """Gate 4. Print the result; return 1 on a new offender or a stale allowlist entry."""
    if not graded:
        return 0
    slow = _slow_patterns([pattern for _, _, _, pattern in graded])
    new_offenders, stale = [], []
    for idx, (path, index, desc, _) in enumerate(graded):
        allowed = (_rel(path), desc) in SLOW_PATTERN_ALLOWLIST
        if idx in slow and not allowed:
            new_offenders.append((path, index, desc))
        elif allowed and idx not in slow:
            stale.append((path, desc))
    if not new_offenders and not stale:
        print(
            f"OK — {len(graded)} command_pattern(s) finish pumped probes within "
            f"{PROBE_BUDGET_SECONDS}s ({len(SLOW_PATTERN_ALLOWLIST)} allowlisted)."
        )
        return 0
    if new_offenders:
        print(f"FAIL — {len(new_offenders)} command_pattern(s) backtrack catastrophically:\n")
        for path, index, desc in new_offenders:
            rel = _rel(path)
            print(f"::error file={rel}::success_criteria[{index}] command_pattern backtracks catastrophically")
            print(f"  {rel}  success_criteria[{index}]  ({desc})")
        print()
        print(
            "A failing search took over the probe budget: a repeat's alternatives can\n"
            "consume the same text, so the search is exponential in the command length.\n"
            "Make the alternatives disjoint, e.g. keep `'` out of the catch-all class:\n"
            "`(?:\\x27[^\\x27\\n]*\\x27|[^\\n;&\\x27])*?`. See Gate 4 in scripts/check-task-driver.py."
        )
        print()
    if stale:
        print(f"FAIL — {len(stale)} SLOW_PATTERN_ALLOWLIST entr(y/ies) now pass; remove them:\n")
        for path, desc in stale:
            print(f"  {_rel(path)}  ({desc})")
        print()
    return 1


def main(argv: list[str]) -> int:
    changed: set[Path] | None = None
    if argv[:1] == ["--changed-since"]:
        if len(argv) < 2:
            sys.exit("--changed-since needs a git ref")
        changed, argv = _changed_files(argv[1]), argv[2:]
    offenders: list[tuple[Path, int]] = []
    docker_pins: list[Path] = []
    multi_line: list[tuple[Path, int, str]] = []
    staged_skills: list[tuple[Path, str]] = []
    stale_keys: list[tuple[Path, int, str]] = []  # (path, line, key)
    load_refusals: list[tuple[Path, Path, int, str]] = []  # (task, file, line, message)
    hooks_checked = 0
    graded: list[tuple[Path, int, str, str]] = []  # (path, index, description, pattern)

    for path in _iter_task_yamls(argv):
        try:
            doc = yaml.safe_load(path.read_text())
        except yaml.YAMLError:
            # Malformed YAML is another gate's problem; don't mask it as a pass
            # but don't crash this check either.
            continue
        if not isinstance(doc, dict):
            continue

        graded.extend((path, i, desc, pat) for i, desc, pat in _iter_graded_patterns(doc))

        load_refusals.extend((path, *r) for r in _system_prompt_file_refusals(path, doc))
        if "task_id" in doc:
            load_refusals.extend((path, *r) for r in _dataset_refusals(path, doc))

        # Only a task document's own top level; an experiment may legitimately
        # own a field with one of these names.
        if "task_id" in doc:
            stale_keys.extend(
                (path, _stale_key_line_number(path, key), key)
                for key in STALE_TOP_LEVEL_KEYS
                if key in doc
            )

        tags = doc.get("tags")
        if (
            "experiment_id" in doc
            or "variants" in doc
            or (isinstance(tags, list) and "windows" in tags)
        ):
            for yaml_path, command in _iter_hook_commands(doc):
                hooks_checked += 1
                if len(command.strip().splitlines()) > 1:
                    multi_line.append((path, _hook_line_number(path, command), yaml_path))

        sandbox = doc.get("sandbox")
        if not isinstance(sandbox, dict):
            continue
        # The bug is GUIDANCE in the agent's cwd: the skill root, or its
        # references/. A data directory that merely lives inside a skill
        # folder is legitimate staging — uipath-coded-apps stages
        # skills/uipath-coded-apps/assets/fixtures and should keep working.
        for src in sandbox.get("template_sources") or []:
            if not isinstance(src, dict):
                continue
            src_path = str(src.get("path") or "")
            if re.search(r"(^|/)skills/[^/]+(/references(/|$)|/?$)", src_path):
                staged_skills.append((path, src_path))
        driver = sandbox.get("driver")
        if driver == "tempdir":
            offenders.append((path, _driver_line_number(path)))
        elif driver == "docker":
            docker_pins.append(path)

    if docker_pins:
        print(
            f"note: {len(docker_pins)} task(s) pin `sandbox.driver: docker` (redundant with "
            "the Linux default, harmless — not blocked):"
        )
        for p in docker_pins:
            print(f"  {_rel(p)}")
        print()

    rc = 0

    if multi_line:
        rc = 1
        print(f"FAIL — {len(multi_line)} Windows-reachable hook command(s) span multiple lines:\n")
        for path, line, yaml_path in multi_line:
            rel = _rel(path)
            loc = f"{rel}:{line}" if line else rel
            print(f"::error file={rel},line={line}::{yaml_path} spans multiple lines")
            print(f"  {loc}  ({yaml_path})")
        print()
        print(
            "cmd.exe on the Windows split parses only the first line, so the rest is\n"
            "dropped and an unparseable pre_run ERRORs every task (skills #2756/#3116).\n"
            "Collapse it to one line; if it is POSIX sh that must not run on Windows,\n"
            "prefix it with `:; ` too. See tests/experiments/nightly.yaml."
        )
        print()
    elif hooks_checked:
        print(f"OK — {hooks_checked} Windows-reachable hook command(s) are single-line.")

    if staged_skills:
        rc = 1
        print(f"FAIL — {len(staged_skills)} task(s) stage a skill directory into the sandbox:\n")
        for path, src_path in staged_skills:
            rel = _rel(path)
            print(f"::error file={rel}::Task stages a skill directory ({src_path}) via template_sources")
            print(f"  {rel}  ->  {src_path}")
        print()
        print(
            "template_sources is for pre_run/post_run tooling and fixtures. The skill\n"
            "arrives through agent.plugins, which is what selects the generation under\n"
            "test — a copy in the working directory feeds a preview-arm run the shipped\n"
            "v1 guidance. Drop the entry (delete the `sandbox:` block if it becomes\n"
            "empty). See \"Rules for prompts\" in tests/tasks/uipath-maestro-bpmn/README.md."
        )
        print()

    if not staged_skills:
        print("OK — no task stages a skill directory via template_sources.")

    def in_scope(*files: Path) -> bool:
        return changed is None or any(f.resolve() in changed for f in files)

    rc |= _report_stale_keys(
        [s for s in stale_keys if in_scope(s[0])], [s for s in stale_keys if not in_scope(s[0])]
    )
    rc |= _report_load_refusals(
        [(w, n, m) for task, w, n, m in load_refusals if in_scope(task, w)],
        [(w, n, m) for task, w, n, m in load_refusals if not in_scope(task, w)],
    )
    rc |= _report_slow_patterns(graded)

    if not offenders:
        print("OK — no task pins `sandbox.driver: tempdir`.")
        return rc

    print(f"FAIL — {len(offenders)} task(s) pin `sandbox.driver: tempdir`:\n")
    for path, line in offenders:
        rel = _rel(path)
        loc = f"{rel}:{line}" if line else rel
        # GitHub Actions annotation (rendered inline on the PR when run in CI).
        print(f"::error file={rel},line={line}::Task pins sandbox.driver: tempdir")
        print(f"  {loc}")
    print()
    print(
        "The sandbox driver is decided by the run environment, not the task.\n"
        "Remove the `driver: tempdir` line (delete the `sandbox:` block if it becomes empty).\n"
        "If the task needs the Windows toolchain, tag it `windows` instead — see the\n"
        "docstring in scripts/check-task-driver.py for the full rationale."
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
