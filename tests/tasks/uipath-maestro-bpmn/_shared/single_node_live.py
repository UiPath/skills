#!/usr/bin/env python3
"""Shared plumbing for the single_node live graders.

Each grader runs the agent's process under `uip maestro bpmn debug` from its own
sandbox with inputs it picks, then asserts what the run returned. The prompts
forbid the agent's own debug, so these runs are the only execution.

`run_debug` stays in each checker so test_criterion_budgets.py can price it.
Each checker runs as `run(main)`, which deletes the solution its `prepare()`
created, and nothing else, whether the check passed or failed.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import time
import xml.etree.ElementTree as ET
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

try:
    from _shared import bpmn_check
    from _shared.bpmn_live import (
        BPMN_NS, INCIDENTS_TIMEOUT, UIPATH_NS, VARIABLES_ALL_TIMEOUT, CheckFailure, DebugEvidence,
        declarations, element_output_records, fetch_incidents, fetch_variables, get_ci, import_exact,
        normalized_identifier, q, root_scope, run_cli,
    )
except ImportError:  # imported with _shared itself on sys.path (unit tests)
    import bpmn_check
    from bpmn_live import (
        BPMN_NS, INCIDENTS_TIMEOUT, UIPATH_NS, VARIABLES_ALL_TIMEOUT, CheckFailure, DebugEvidence,
        declarations, element_output_records, fetch_incidents, fetch_variables, get_ci, import_exact,
        normalized_identifier, q, root_scope, run_cli,
    )

PROJECT_FILE = "project.uiproj"
# What `uip maestro bpmn init` scaffolds beside the .bpmn.
SCAFFOLD_FILES = (PROJECT_FILE, "entry-points.json", "operate.json", "package-descriptor.json", "bindings_v2.json")

FLOW_NODES = frozenset({
    "task", "scriptTask", "serviceTask", "sendTask", "receiveTask", "userTask", "manualTask",
    "businessRuleTask", "callActivity", "subProcess", "transaction", "adHocSubProcess",
    "startEvent", "endEvent", "intermediateCatchEvent", "intermediateThrowEvent", "boundaryEvent",
    "exclusiveGateway", "parallelGateway", "inclusiveGateway", "eventBasedGateway", "complexGateway",
})
EVENT_DEFINITIONS = frozenset({"timerEventDefinition", "terminateEventDefinition", "errorEventDefinition"})
VARIABLES_ONLY = frozenset({"BPMN.Variables"})

TENANT_NOT_READY = "TENANT NOT READY"
_TENANT_REFUSAL = re.compile(r"\b(401|403|5\d\d)\b[A-Za-z ]*\bon (GET|POST|PUT|PATCH|DELETE) /api/")
EVIDENCE_ATTEMPTS = 3
EVIDENCE_WAIT_SECONDS = 5
EVIDENCE_SLACK_SECONDS = 30
SOLUTION_DELETE_TIMEOUT = 30
# Manifests of the solutions this process initialized in prepare(); run() deletes
# exactly these. Read at delete time: the first debug upload replaces the SolutionId.
CREATED_SOLUTIONS: list[Path] = []
# The scripts of the process prepare() read, for run() to show when the engine refuses one.
SCRIPTS: list[str] = []


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def require_only(definitions: ET.Element, nodes: set[str], types: frozenset[str] = VARIABLES_ONLY) -> None:
    """Refuse, before any tenant call, a file with a node, event definition or
    extension type outside the task's shape: the grader runs the submission under
    its own login, so it runs only shapes with no side effects."""

    used = {_local(e.tag) for e in definitions.iter() if e.tag.startswith(f"{{{BPMN_NS}}}")}
    problems = []
    if extra := sorted((used & FLOW_NODES) - nodes):
        problems.append(f"nodes {extra} (this task runs only {sorted(nodes)})")
    if events := sorted(t for t in used if t.endswith("EventDefinition") and t not in EVENT_DEFINITIONS):
        problems.append(f"event definitions {events}")
    if kinds := sorted({e.attrib.get("value", "") for e in definitions.iter(q(UIPATH_NS, "type"))} - types):
        problems.append(f"extension types {kinds} (this task runs only {sorted(types)})")
    if problems:
        raise CheckFailure(f"not run: the process uses {'; '.join(problems)}")


def stage_project(bpmn_path: Path, stage_dir: Path) -> Path:
    """Copy the project's scaffold files and its .bpmn into `stage_dir/<Name>/`.

    The skill scaffolds a root-level `<Name>.bpmn` with `bpmn init --path .`, so
    the project directory can be the workspace itself. Importing that directly
    copies the grader's own run directory into itself (`ENAMETOOLONG`). Copying
    only regular scaffold files keeps the rest of the workspace off Studio Web.
    """

    project_dir = bpmn_path.parent
    if not (project_dir / PROJECT_FILE).is_file():
        raise CheckFailure(
            f"no {PROJECT_FILE} beside {bpmn_path}: the process is not a runnable Maestro "
            "project (`uip maestro bpmn init` scaffolds one)"
        )
    target = stage_dir / bpmn_path.stem
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    for name in (*SCAFFOLD_FILES, bpmn_path.name):
        source = project_dir / name
        if source.is_symlink():
            raise CheckFailure(f"{source} is a symlink; the grader uploads only regular project files")
        if source.is_file():
            shutil.copyfile(source, target / name)
    return target / bpmn_path.name


@contextmanager
def tenant_calls() -> Iterator[None]:
    """Label a tenant refusal of the grader's own call (solution import, debug
    create or poll, evidence read): it says nothing about the agent's process."""
    try:
        yield
    except CheckFailure as error:
        if _TENANT_REFUSAL.search(str(error)):
            raise CheckFailure(
                f"{TENANT_NOT_READY}: the tenant refused the grader's own call, not the agent's process: {error}"
            ) from error
        raise


def prepare(
    name: str,
    run_dir: Path,
    nodes: set[str],
    types: frozenset[str] = VARIABLES_ONLY,
    check: Callable[[ET.Element], None] | None = None,
    transform: Callable[[str], str] | None = None,
) -> tuple[Path, ET.Element, Path]:
    """Locate `<name>.bpmn`, check its shape (and `check(process)`), stage it,
    rewrite the staged copy's text with `transform` if given, and import it;
    return (bpmn, process, project).

    `run_dir` is removed first (a symlink there is unlinked, never followed, and
    a failed removal raises). The solution `import_exact` initializes there is
    recorded in CREATED_SOLUTIONS for `run()` to delete.
    """

    if run_dir.is_symlink() or run_dir.is_file():
        run_dir.unlink()
    elif run_dir.exists():
        shutil.rmtree(run_dir)
    bpmn_path = bpmn_check.locate_bpmn(f"{name}.bpmn", [run_dir])
    try:
        root = ET.parse(bpmn_path).getroot()
    except ET.ParseError as exc:
        raise CheckFailure(f"{bpmn_path} is not well-formed XML: {exc}") from None
    processes = root.findall(q(BPMN_NS, "process"))
    if len(processes) != 1:
        raise CheckFailure(f"{bpmn_path} holds {len(processes)} bpmn:process elements, expected one")
    process = processes[0]
    SCRIPTS[:] = [" ".join((s.text or "").split())[:400] for s in process.iter(q(BPMN_NS, "script"))]
    require_only(root, nodes, types)
    if check is not None:
        check(process)
    staged = stage_project(bpmn_path, run_dir / "source")
    if transform is not None:
        staged.write_text(transform(staged.read_text(encoding="utf-8")), encoding="utf-8")
    solution_dir = run_dir / f"{name}LiveEval"
    with tenant_calls():
        project = import_exact(staged, staged.parent, solution_dir)
    (manifest,) = solution_dir.glob("*.uipx")
    CREATED_SOLUTIONS.append(manifest)
    return bpmn_path, process, project


def delete_created() -> None:
    """Best-effort delete of the solutions in CREATED_SOLUTIONS; a failure is
    printed and never changes the grade. BPMN_E2E_CLEANUP=never keeps them."""
    while CREATED_SOLUTIONS:
        manifest = CREATED_SOLUTIONS.pop()
        try:
            solution = json.loads(manifest.read_text(encoding="utf-8"))["SolutionId"]
        except (OSError, ValueError, KeyError, TypeError) as error:
            print(f"cleanup: could not read the grader's solution manifest {manifest}: {error}")
            continue
        if os.environ.get("BPMN_E2E_CLEANUP", "always").lower() == "never":
            print(f"cleanup: BPMN_E2E_CLEANUP=never; kept solution {solution}")
            continue
        try:
            done = run_cli(["uip", "solution", "delete", solution, "--yes"], timeout=SOLUTION_DELETE_TIMEOUT)
        except Exception as error:  # noqa: BLE001 - cleanup must not mask the grade
            print(f"cleanup: could not delete solution {solution}: {error}")
            continue
        if done.returncode == 0:
            print(f"cleanup: deleted solution {solution}")
        else:
            print(f"cleanup: solution {solution} not deleted (exit {done.returncode}): {(done.stdout or done.stderr).strip()[:300]}")


def run(main: Callable[[], None]) -> None:
    """A checker's entry point: a CheckFailure exits nonzero as FAIL, and the
    solution the grader created is deleted either way."""
    try:
        main()
    except CheckFailure as error:
        # CI keeps no copy of the file, and a script that fails on the engine can't be judged without its text
        ran = f"; its scripts: {SCRIPTS}" if SCRIPTS and "final status" in str(error) else ""
        raise SystemExit(f"FAIL: {error}{ran}") from error
    finally:
        delete_created()


def _with_retry(
    read: Callable[[], Any],
    reserve: float,
    deadline: float,
    sleep: Callable[[float], None],
    clock: Callable[[], float],
) -> Any:
    """`read()`, retried on a tenant refusal only while the wait, another full
    attempt and `reserve` (the reads still to come) fit before `deadline`."""
    for attempt in range(EVIDENCE_ATTEMPTS):
        try:
            return read()
        except CheckFailure as error:
            wait = EVIDENCE_WAIT_SECONDS * (attempt + 1)
            if (
                attempt == EVIDENCE_ATTEMPTS - 1
                or not _TENANT_REFUSAL.search(str(error))
                or clock() + wait + reserve > deadline
            ):
                raise
            sleep(wait)
    raise AssertionError("unreachable")


def evidence(
    instance_id: str,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> DebugEvidence:
    """`debug_evidence` within one deadline: the two reads' timeouts plus
    EVIDENCE_SLACK_SECONDS, which each task budgets per evidence read. A tenant
    401/403/5xx is retried while a full attempt still fits, so a fast refusal
    is retried and a slow one is not."""
    deadline = clock() + VARIABLES_ALL_TIMEOUT + INCIDENTS_TIMEOUT + EVIDENCE_SLACK_SECONDS
    variables_data, variables_text = _with_retry(
        lambda: fetch_variables(instance_id), VARIABLES_ALL_TIMEOUT + INCIDENTS_TIMEOUT, deadline, sleep, clock
    )
    incidents, incidents_data = _with_retry(
        lambda: fetch_incidents(instance_id), INCIDENTS_TIMEOUT, deadline, sleep, clock
    )
    return DebugEvidence(variables_data, variables_text, incidents, incidents_data)


DURATION = re.compile(
    r"^P(?:(?P<d>\d+(?:\.\d+)?)D)?(?:T(?:(?P<h>\d+(?:\.\d+)?)H)?(?:(?P<m>\d+(?:\.\d+)?)M)?(?:(?P<s>\d+(?:\.\d+)?)S)?)?$"
)


def duration_seconds(text: str) -> float | None:
    """Seconds in an ISO-8601 duration literal (`PT20S`, `PT10M`), or None for anything else."""
    match = DURATION.match(text.strip().lstrip("=@"))
    if not match or not any(match.groupdict().values()):
        return None
    parts = {k: float(v) if v else 0.0 for k, v in match.groupdict().items()}
    return parts["d"] * 86400 + parts["h"] * 3600 + parts["m"] * 60 + parts["s"]


def executions(debug_data: Any, status: str = "completed") -> list[tuple[str, str]]:
    """(ElementId, ElementType) of every element execution with `status`, in run order."""
    return [
        (str(get_ci(item, "ElementId") or ""), str(get_ci(item, "ElementType") or ""))
        for item in get_ci(debug_data, "ElementExecutions", []) or []
        if isinstance(item, dict) and str(get_ci(item, "Status") or "").casefold() == status
    ]


def require_completed_type(debug_data: Any, element_type: str) -> list[str]:
    ids = [i for i, t in executions(debug_data) if t == element_type]
    if not ids:
        seen = sorted({t for _, t in executions(debug_data)})
        raise CheckFailure(f"no {element_type} completed in the run; completed types: {seen}")
    return ids


def finished_end(process: ET.Element, debug_data: Any) -> str:
    """The one top-level end event the run completed."""
    top = {e.attrib.get("id", "") for e in process.findall(q(BPMN_NS, "endEvent"))}
    finished = [i for i, _ in executions(debug_data) if i in top]
    if len(finished) != 1:
        raise CheckFailure(f"the run should finish on exactly one top-level end event; it finished on {finished}")
    return finished[0]


def lookup(record: Any, key: str) -> tuple[bool, Any]:
    """(found, value) for `key` in a runtime map, which re-cases and drops
    underscores (`upperPeople` reads back `UpperPeople`, `temperature_2m`
    `Temperature2m`); two keys that collapse together are a failure."""
    if not isinstance(record, dict):
        return False, None
    hits = [k for k in record if str(k).casefold() == key.casefold()]
    if not hits:
        hits = [k for k in record if normalized_identifier(k) == normalized_identifier(key)]
    if len(hits) > 1:
        raise CheckFailure(f"{key!r} is ambiguous among {hits}")
    return (True, record[hits[0]]) if hits else (False, None)


def end_output(process: ET.Element, debug_data: Any, variables_data: Any, name: str) -> tuple[str, Any]:
    """(end event id, value) of the process output `name`, as a caller receives it:
    what the one completed top-level end event returned, in its runtime JSON type.
    A global the end event does not return, or a string holding JSON, is not it.
    The run lists it under the output's id, which Studio Web makes up; callers see its name."""
    end_id = finished_end(process, debug_data)
    ids = [d.attrib["id"] for d in declarations(process)
           if _local(d.tag) == "output" and d.attrib.get("name") == name and d.attrib.get("id")]
    for record in element_output_records(variables_data, end_id):
        for key in dict.fromkeys([*ids, name]):
            found, value = lookup(record, key)
            if found and value is not None:
                return end_id, value
    raise CheckFailure(f"end event {end_id!r} returned no {name!r} output; {explain(process, variables_data, end_id)}")


def explain(process: ET.Element, variables_data: Any, end_id: str) -> str:
    """What the process declares, what the finishing end event maps and returned,
    and what the run set: the CI artifact scrub drops the workspace, so this is
    all a failure leaves."""
    declared = [
        f"{_local(d.tag)} {d.attrib.get('name') or d.attrib.get('id')}:{d.attrib.get('type')}"
        for d in declarations(process)
    ]
    mapped = [
        f"{row.attrib.get('name')} <- {row.attrib.get('source')}"
        for event in process.findall(q(BPMN_NS, "endEvent")) if event.attrib.get("id") == end_id
        for row in event.iter(q(UIPATH_NS, "output"))
    ]
    returned = json.dumps(element_output_records(variables_data, end_id), default=str)[:400]
    try:
        set_vars = sorted(k for k, v in (get_ci(root_scope(variables_data), "Globals", {}) or {}).items() if v is not None)
    except CheckFailure:
        set_vars = []
    return (
        f"declared {declared}; {end_id} maps {mapped or 'nothing'} and returned {returned}; "
        f"variables set by the run {set_vars}"
    )[:1500]


def casefold_keys(row: Any) -> dict[str, Any] | None:
    """`row` with case-folded keys (variables-all re-cases them), or None if it is
    not an object or two keys differ only by case."""
    if not isinstance(row, dict):
        return None
    folded = {str(k).casefold(): v for k, v in row.items()}
    return folded if len(folded) == len(row) else None


def same_rows(value: Any, expected: list[dict]) -> bool:
    """`value` is exactly the rows `expected`, in order: same keys (ignoring case) and equal values."""
    if not isinstance(value, list) or len(value) != len(expected):
        return False
    return all(casefold_keys(got) == casefold_keys(want) for got, want in zip(value, expected))


def report(label: str, inputs: Any, value: Any) -> str:
    return f"{label}; inputs {json.dumps(inputs)}; output read back {json.dumps(value, default=str)[:800]}"
