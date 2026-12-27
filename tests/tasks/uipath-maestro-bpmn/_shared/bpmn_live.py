#!/usr/bin/env python3
"""Shared helpers for live Maestro BPMN evaluations.

Plays the role `uipath-maestro-flow/_shared/flow_check.py` plays for the flow
suite: the CLI-surface plumbing every live BPMN grader needs, so a task
checker holds only its own contract.

Cannot reuse `flow_check.py` itself: the CLI surface differs. `uip maestro
flow debug` returns variables inline and addresses outputs by name, whereas
`uip maestro bpmn debug` returns an instance id whose evidence must be fetched
via `debug-instance variables-all` and `debug-instance incidents`, with
scopes keyed by ParentElementId and variables addressed by id.

Standard library only: the CI job for this suite installs pytest and nothing
else (.github/workflows/test-helpers.yml).
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
from collections.abc import Collection, Iterator
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

try:
    from _shared.bpmn_check import vars_ref
    from _shared.uip_auth import grader_env
except ImportError:  # imported with _shared itself on sys.path (unit tests; stage_shared.sh pass 2)
    from bpmn_check import vars_ref
    from uip_auth import grader_env

BPMN_NS = "http://www.omg.org/spec/BPMN/20100524/MODEL"
UIPATH_NS = "http://uipath.org/schema/bpmn"

# Absolute monotonic deadline capping every CLI subprocess. A task assigns


# `uip maestro bpmn debug` polls the instance at most this many times
# (pollDebugInstanceStatus maxPolls in the maestro tool).
CLI_MAX_POLLS = 300


class CheckFailure(RuntimeError):
    pass


def q(namespace: str, name: str) -> str:
    return f"{{{namespace}}}{name}"




def normalized_identifier(value: object) -> str:
    """Loose id key used only as a fallback after an exact match fails.

    The runtime has been observed to re-case and re-punctuate variable ids
    between the BPMN source and the PIMS globals map, so lookups fall back to
    this form. It is intentionally lossy — `caseKey` and `case_key` collapse
    to the same key — so every caller must try the exact id first and treat a
    fallback hit that is ambiguous as a failure rather than a match.
    """

    return re.sub(r"[^a-z0-9]", "", str(value).casefold())


def resolve_runtime_key(
    mapping: dict[str, Any],
    identifier: str,
    label: str,
) -> Any:
    """Read `identifier` out of a runtime map, exactly where possible."""

    if identifier in mapping:
        return mapping[identifier]
    wanted = normalized_identifier(identifier)
    matches = [
        key for key in mapping if normalized_identifier(key) == wanted
    ]
    if not matches:
        raise CheckFailure(
            f"runtime map is missing {identifier!r} ({label})"
        )
    if len(matches) > 1:
        raise CheckFailure(
            f"{identifier!r} ({label}) matches multiple runtime ids "
            f"{sorted(matches)}; ids must be distinct beyond casing and "
            "punctuation so the graded value is unambiguous"
        )
    return mapping[matches[0]]


def get_ci(value: Any, key: str, default: Any = None) -> Any:
    if not isinstance(value, dict):
        return default
    wanted = key.casefold()
    for candidate, item in value.items():
        if str(candidate).casefold() == wanted:
            return item
    return default


def parse_json_output(text: str, label: str) -> Any:
    stripped = text.strip()
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass
    for index, character in enumerate(stripped):
        if character not in "[{":
            continue
        try:
            return json.loads(stripped[index:])
        except json.JSONDecodeError:
            continue
    raise CheckFailure(f"{label} returned invalid JSON: {stripped[:1200]}")


def exact_type(value: Any, declared_type: str) -> bool:
    if declared_type == "string":
        return type(value) is str
    if declared_type == "boolean":
        return type(value) is bool
    if declared_type == "integer":
        return type(value) is int
    if declared_type == "number":
        return type(value) in (int, float)
    if declared_type == "array":
        return type(value) is list
    if declared_type == "object":
        return type(value) is dict
    return False


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# Worst-case wall clock for one `run_debug` call, mirroring
# flow_check.debug_budget so test_criterion_budgets.py can hold both suites to
# the same arithmetic. BPMN's run_debug retries within its own timeout, so the
# budget is that timeout; the retries/backoff parameters exist to keep the two
# signatures interchangeable.
# Headroom a criterion needs beyond the calls it makes, for process start and
# teardown. Mirrors flow_check.CRITERION_MARGIN_SECONDS; test_criterion_budgets
# enforces the pair.
CRITERION_MARGIN_SECONDS = 60

DEBUG_BUDGET_DEFAULT_TIMEOUT = 480


def debug_budget(
    timeout: int = DEBUG_BUDGET_DEFAULT_TIMEOUT,
    retries: int = 1,
    backoff_seconds: float = 0.0,
) -> int:
    attempts = max(1, retries)
    return timeout * attempts + math.ceil(backoff_seconds) * (attempts - 1)


def run_cli(
    arguments: list[str],
    *,
    timeout: int,
    log_file: Path | None = None,
    cwd: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    effective_timeout: float = timeout
    command = [*arguments, "--output", "json"]
    if log_file is not None:
        command.extend(["--log-file", str(log_file)])
    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=effective_timeout,
        cwd=cwd,
        env=grader_env(),
    )


def payload_data(
    completed: subprocess.CompletedProcess[str],
    label: str,
    *,
    require_success: bool = True,
) -> tuple[Any, Any]:
    payload = parse_json_output(
        completed.stdout or completed.stderr,
        label,
    )
    if require_success and (
        completed.returncode != 0
        or str(get_ci(payload, "Result", "")).casefold() != "success"
    ):
        message = get_ci(payload, "Message", "")
        instructions = get_ci(payload, "Instructions", "")
        raise CheckFailure(
            f"{label} failed (exit {completed.returncode}): "
            f"{message} {instructions}".strip()
        )
    return payload, get_ci(payload, "Data")


def tail_log(path: Path, limit: int = 5000) -> str:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return ""
    return text[-limit:]


def incident_records(incidents_data: Any) -> list[Any] | None:
    """Normalise `debug-instance incidents` into a list of records.

    The CLI has returned both a bare list and a paged `{"Items": [...]}`
    envelope for this endpoint; either is accepted so a shape change does not
    read as a scenario failure. Returns None when the payload is neither.
    """

    if isinstance(incidents_data, list):
        return incidents_data
    for key in ("Items", "Incidents", "Results", "Value"):
        items = get_ci(incidents_data, key)
        if isinstance(items, list):
            return items
    if isinstance(incidents_data, dict) and not incidents_data:
        return []
    return None


def root_scope(variables_data: Any) -> dict[str, Any]:
    scopes = get_ci(variables_data, "Variables", [])
    roots = [
        scope
        for scope in scopes
        if get_ci(scope, "ParentElementId") is None
    ]
    if len(roots) != 1:
        raise CheckFailure(
            f"variables-all returned {len(roots)} root scopes, expected one"
        )
    return roots[0]


def element_output_records(
    variables_data: Any,
    element_ids: str | tuple[str, ...],
) -> list[Any]:
    """Collect Outputs for one element id, or across several equivalent ids."""

    if isinstance(element_ids, str):
        element_ids = (element_ids,)
    wanted = set(element_ids)
    return _element_output_records(variables_data, wanted)


def _element_output_records(
    variables_data: Any,
    wanted: set[str],
) -> list[Any]:
    records: list[Any] = []
    scopes = get_ci(variables_data, "Variables", [])
    if not isinstance(scopes, list):
        return records
    for scope in scopes:
        for element in get_ci(scope, "Elements", []):
            if get_ci(element, "ElementId") in wanted:
                records.append(get_ci(element, "Outputs", {}))
    return records


def declarations(process: ET.Element) -> list[ET.Element]:
    """The process's own `uipath:variables` entries (inputs, outputs, inOuts)."""
    variables = process.find(f"./{q(BPMN_NS, 'extensionElements')}/{q(UIPATH_NS, 'variables')}")
    return [] if variables is None else list(variables)


BOOLEAN_WORDS = {"true": True, "yes": True, "false": False, "no": False}


def norm_value(value: Any) -> Any:
    """Comparable form: strings case-folded, true/yes/false/no read as booleans,
    numbers kept apart from booleans (1 is not True)."""
    if isinstance(value, str):
        text = value.strip().casefold()
        return BOOLEAN_WORDS.get(text, text)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return ("number", value)
    return value


def named_values(process: ET.Element, variables_data: Any, name: str) -> list[Any]:
    """Every non-null runtime value of the output called `name`: its declared
    ids in Globals (the runtime may re-case them), any Globals key whose
    GlobalDefinitions Name is `name`, and the `name` output of the element the
    declaration belongs to (an end event; a branch that did not run reads back
    null and is skipped)."""
    wanted = normalized_identifier(name)
    decls = [d for d in declarations(process) if normalized_identifier(d.attrib.get("name", "")) == wanted]
    scope = root_scope(variables_data)
    globals_ = get_ci(scope, "Globals", {}) or {}
    definitions = get_ci(scope, "GlobalDefinitions", {}) or {}
    ids = {normalized_identifier(d.attrib.get("id", "")) for d in decls} | {wanted}
    keys = {k for k in globals_ if normalized_identifier(k) in ids}
    keys |= {k for k, d in definitions.items() if normalized_identifier(get_ci(d, "Name", "")) == wanted}
    values = [globals_[k] for k in sorted(keys) if globals_.get(k) is not None]
    owners = tuple(d.attrib["elementId"] for d in decls if d.attrib.get("elementId"))
    for record in element_output_records(variables_data, owners) if owners else []:
        value = get_ci(record, name)
        if value is not None:
            values.append(value)
    return values


def completed_ids(debug_data: Any) -> list[str]:
    """Element ids whose execution completed, in run order, repeats kept."""
    return [
        get_ci(item, "ElementId")
        for item in get_ci(debug_data, "ElementExecutions", []) or []
        if isinstance(item, dict) and str(get_ci(item, "Status") or "").casefold() == "completed"
    ]


SEVERITIES = ("Sev1", "Sev2", "Sev3")
_CODE_TAGS = frozenset({q(BPMN_NS, "script"), q(BPMN_NS, "conditionExpression")})
_UIPATH_VALUE_TAGS = frozenset(q(UIPATH_NS, name) for name in ("input", "output", "expression"))
_UIPATH_VALUE_ATTRIBUTES = ("value", "source", "expression")
COMMENT = re.compile(r"""('(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|`(?:\\.|[^`\\])*`)|/\*.*?\*/|//[^\n]*""", re.S)
KEEP_LITERAL = r"\1"


def _encoded_text(root: ET.Element) -> str:
    chunks: list[str] = []
    for element in root.iter():
        if element.tag in _CODE_TAGS:
            chunks.append(element.text or "")
        if element.tag not in _UIPATH_VALUE_TAGS:
            continue
        chunks.append(element.text or "")
        chunks.extend(element.attrib.get(name, "") for name in _UIPATH_VALUE_ATTRIBUTES)
    return "\n".join(COMMENT.sub(KEEP_LITERAL, chunk) for chunk in chunks)


def assert_rule_encoded(bpmn_text: str) -> None:
    """A single seeded case cannot tell a classifier from a constant, so the
    scripts and uipath values must name every severity. Element names and
    documentation do not count."""
    try:
        root = ET.fromstring(bpmn_text.encode("utf-8"))
    except ET.ParseError as error:
        raise CheckFailure(f"the BPMN is not well-formed XML: {error}") from error

    encoded = _encoded_text(root)
    folded = encoded.casefold()
    missing = [s for s in SEVERITIES if s.casefold() not in folded]
    if missing:
        raise CheckFailure(
            f"the process never names {missing}: it returns the seeded case's answer "
            "instead of classifying by the stated rule"
        )


def connector_response_values(outputs: list[Any], name: str) -> list[Any]:
    """Read only top-level response fields, never same-named nested metadata."""
    values: list[Any] = []
    for output in outputs:
        response = get_ci(output, "response")
        if isinstance(response, dict):
            value = get_ci(response, name)
            if value is not None:
                values.append(value)
    return values


def connector_context(element: ET.Element) -> dict[str, str]:
    activity = element.find(
        f"./{q(BPMN_NS, 'extensionElements')}/{q(UIPATH_NS, 'activity')}"
    )
    if activity is None:
        return {}
    return {
        item.attrib["name"]: item.attrib.get("value", "")
        for item in activity.findall(
            f"./{q(UIPATH_NS, 'context')}/{q(UIPATH_NS, 'input')}"
        )
        if item.attrib.get("name")
    }


def index_runtime_connectors(
    process: ET.Element,
) -> dict[tuple[str, str, str], tuple[str, ...]]:
    """Index the element ids of every connector-bearing node, by
    (key, path, objectName).

    Scans all descendants rather than a fixed tag list: registry templates
    may emit a connector activity as sendTask, serviceTask, or a plain task,
    and the runtime correlates on the element id either way.

    Both route fields are carried: a connector can expose one operation under
    several objects whose paths differ only in spelling, so a caller matching
    on the path alone cannot say which of them it means.

    Returns ALL ids per key. Placing the same connector operation on more than
    one branch is a legitimate topology -- a Drive copy reached from two
    routes, say -- so the contract carries every id and the runtime assertions
    aggregate over them. An earlier version raised on the second occurrence,
    which forfeited the whole live criterion for a correct process.
    """

    connectors: dict[tuple[str, str, str], list[str]] = {}
    for node in process.iter():
        identifier = node.attrib.get("id")
        if not identifier:
            continue
        context = connector_context(node)
        connector_key = context.get("connectorKey", "")
        path = context.get("path", "")
        if not connector_key or not path:
            continue
        key = (connector_key, path, context.get("objectName", ""))
        connectors.setdefault(key, []).append(identifier)
    return {key: tuple(ids) for key, ids in connectors.items()}


def delete_target_is_absent(
    completed: subprocess.CompletedProcess[str],
    resource_kind: str,
    target_id: str,
) -> bool:
    detail = f"{completed.stdout}\n{completed.stderr}".casefold()
    resource_markers = {
        "solution": ("solution not found", "solution does not exist"),
        "slack message": (
            "message_not_found",
            "message not found",
            "message does not exist",
        ),
        "drive file": ("file not found", "file does not exist"),
        "jira issue": ("issue not found", "issue does not exist"),
    }
    if any(
        marker in detail
        for marker in resource_markers.get(resource_kind, ())
    ):
        return True

    absence_markers = ("404", "not found", "does not exist")
    if not any(marker in detail for marker in absence_markers):
        return False

    labels = {
        "solution": "solution",
        "slack message": "message",
        "drive file": "file",
        "jira issue": "issue",
    }
    label = labels.get(resource_kind)
    if label is None:
        return False
    # An echoed target ID elsewhere in a generic 404 (for example an OAuth
    # connection failure followed by a request path) is not deletion proof.
    # Trust only a resource phrase that names the exact target before saying
    # that target is absent.
    return (
        re.search(
            rf"\b{re.escape(label)}\b[^\r\n]{{0,120}}"
            rf"{re.escape(target_id.casefold())}[^\r\n]{{0,120}}"
            r"(?:not found|does not exist|404)",
            detail,
        )
        is not None
    )


def poll_interval_ms(timeout: int) -> int:
    """`--poll-interval` for a `bpmn debug` priced at `timeout` seconds.

    The CLI polls at most CLI_MAX_POLLS times, so the interval decides how
    long `bpmn debug` waits before giving up with its own poll-timeout
    envelope (ErrorCode "timeout", Data.lastStatus still "Running", no
    FinalStatus). A flat 500 ms capped that wait at 150 s and turned every
    longer run into "final status was None" (CI run 35503094182,
    jira_lifecycle and jira_search_triage), so the interval scales with the
    budget.

    80% of the budget, not ~97% (`CLI_MAX_POLLS - 10`): the CLI packs,
    publishes and starts the instance before its first poll, so an envelope
    sized at the full budget expires after run_cli's own SIGKILL and the
    ErrorCode == "timeout" branch in run_debug never runs. The remaining 20%
    pays for that startup and keeps the CLI's envelope — which names the
    instance and its last status — the thing that fires first.
    """
    return max(500, math.ceil(timeout * 1000 * 0.8 / CLI_MAX_POLLS))


def _as_text(raw: bytes | str | None) -> str:
    """Decode captured child output.

    ``subprocess.TimeoutExpired`` carries it as bytes even under ``text=True``,
    unlike ``CompletedProcess``.
    """
    if raw is None:
        return ""
    if isinstance(raw, bytes):
        return raw.decode("utf-8", "replace")
    return raw


def _write_debug_log(log_file, text: str) -> None:
    """Persist the debug CLI's combined output, best effort.

    `log_file` is evidence for a human reading a failed run, never something a
    check asserts on, so a filesystem error here must not turn a real verdict
    into a crash.
    """
    if log_file is None:
        return
    path = Path(log_file)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    except OSError:
        pass


class DebugRetry(Enum):
    NONE = "none"
    TRANSIENT = "transient"


# A gateway 5xx while polling kills the CLI before it reports an instance id,
# labelled RetryWillNotFix. skill-bpmn-jira-get-issue 2026-10-09:
# "Failed during poll-instance-status: 504 Gateway Timeout".
_TRANSIENT_DEBUG = re.compile(
    r'failed during poll-instance-status: 5\d\d|"retry": "retrylater"|"errorcode": "server_error"'
)
DEBUG_RETRY_BACKOFF_SECONDS = 5
_DEBUG_RETRY_ATTEMPTS = 2
_MIN_RETRY_SECONDS = 60


def _is_transient_debug(completed: subprocess.CompletedProcess[str]) -> bool:
    if completed.returncode == 0:
        return False
    return _TRANSIENT_DEBUG.search(f"{completed.stdout}\n{completed.stderr}".lower()) is not None


def run_debug(
    project_dir,
    inputs: dict,
    log_file,
    *,
    timeout: int = DEBUG_BUDGET_DEFAULT_TIMEOUT,
    retry: DebugRetry = DebugRetry.NONE,
) -> tuple:
    """Run `uip maestro bpmn debug`; return (debug_data, instance_id).

    Lives here rather than in a task checker so test_criterion_budgets.py can
    price it, the same way flow_check.run_debug is priced in the flow suite.

    `DebugRetry.TRANSIENT` re-runs the whole debug after a transient CLI
    failure, so pass it only from a checker whose process has no side effects.
    At most `_DEBUG_RETRY_ATTEMPTS`, all sharing the one `timeout` deadline, so
    the budget is unchanged.
    """

    poll_ms = poll_interval_ms(timeout)
    deadline = time.monotonic() + timeout
    for attempt in range(1, _DEBUG_RETRY_ATTEMPTS + 1):
        completed = _debug_attempt(project_dir, inputs, log_file, poll_ms, timeout, deadline)
        if retry is not DebugRetry.TRANSIENT or not _is_transient_debug(completed):
            break
        if attempt == _DEBUG_RETRY_ATTEMPTS:
            break
        if deadline - time.monotonic() - DEBUG_RETRY_BACKOFF_SECONDS < _MIN_RETRY_SECONDS:
            break
        time.sleep(DEBUG_RETRY_BACKOFF_SECONDS)

    payload = parse_json_output(completed.stdout or completed.stderr, "debug")
    debug_data = get_ci(payload, "Data", {})
    if str(get_ci(payload, "ErrorCode", "")).casefold() == "timeout":
        raise CheckFailure(
            "bpmn debug stopped waiting before the run reached a terminal status: "
            f"instance {get_ci(debug_data, 'instanceId')!r} was still "
            f"{get_ci(debug_data, 'lastStatus')!r} after "
            f"{get_ci(debug_data, 'timeoutSeconds')!r}s"
        )
    instance_id = get_ci(debug_data, "InstanceId")
    if not isinstance(instance_id, str) or not instance_id:
        raise CheckFailure(
            f"debug returned no instance id (exit {completed.returncode}): "
            f"{get_ci(payload, 'Message', '')} {get_ci(payload, 'Instructions', '')}".strip()
            + f"; stderr tail: {(completed.stderr or '')[-1500:]}"
        )
    return debug_data, instance_id


def _debug_attempt(
    project_dir, inputs: dict, log_file, poll_ms: int, timeout: int, deadline: float
) -> subprocess.CompletedProcess[str]:
    try:
        completed = run_cli(
            [
                "uip",
                "maestro",
                "bpmn",
                "debug",
                str(project_dir),
                "--poll-interval",
                str(poll_ms),
                "--inputs",
                json.dumps(inputs, separators=(",", ":")),
            ],
            timeout=max(1, math.floor(deadline - time.monotonic())),
            # Not passed through as the CLI's own --log-file: the CLI buffers
            # that file and a SIGKILL on timeout leaves it empty (run
            # 35524004307). The poll log (instance id, per-poll status) is
            # streamed to stderr instead, survives on the TimeoutExpired
            # exception, and is written to `log_file` from here.
            log_file=None,
        )
    except subprocess.TimeoutExpired as exc:
        out, err = _as_text(exc.stdout), _as_text(exc.stderr)
        _write_debug_log(log_file, out + err)
        partial = err or out
        raise CheckFailure(
            f"bpmn debug did not reach a terminal status within the {timeout}s budget "
            f"(the instance is still running or stuck); CLI log tail: {partial[-3000:]}"
        ) from None
    _write_debug_log(log_file, (completed.stdout or "") + (completed.stderr or ""))
    return completed


DEPLOYED_POLL_SECONDS = 5
DEPLOYED_MAX_FAILED_POLLS = 3
DEPLOYED_TERMINAL_STATES = frozenset({"Successful", "Faulted", "Stopped"})


def run_deployed(
    folder_path: str,
    inputs: dict,
    log_file,
    *,
    timeout: int = DEBUG_BUDGET_DEFAULT_TIMEOUT,
) -> tuple:
    """Start the one Maestro process deployed in `folder_path` and wait for its
    job; return (run_data, instance_id, folder_key).

    `process run` returns only the job key, which is also the Maestro instance
    id, so it addresses `instances ...` directly. Every call shares the one
    `timeout` deadline, so test_criterion_budgets.py prices this like
    `run_debug`.
    """

    deadline = time.monotonic() + timeout
    log: list[str] = []

    def call(arguments: list[str], label: str, *, quiet: bool = False) -> Any:
        remaining = math.floor(deadline - time.monotonic())
        if remaining <= 0:
            raise CheckFailure(f"{label}: the {timeout}s deployed-run budget ran out")
        try:
            completed = run_cli(arguments, timeout=remaining)
        except subprocess.TimeoutExpired:
            raise CheckFailure(f"{label} did not answer within the {timeout}s budget") from None
        if not quiet:
            log.append(f"$ {' '.join(arguments)}\n{completed.stdout or ''}{completed.stderr or ''}")
        return payload_data(completed, label)[1]

    try:
        folder_key = get_ci(call(["uip", "or", "folders", "get", folder_path], "folders get"), "Key")
        if not isinstance(folder_key, str) or not folder_key:
            raise CheckFailure(f"folder {folder_path} has no Key")

        listed = call(
            ["uip", "maestro", "bpmn", "process", "list", "--folder-key", folder_key], "process list"
        )
        rows = [row for row in listed or [] if isinstance(row, dict)]
        if len(rows) != 1:
            names = [get_ci(row, "Name") for row in rows]
            raise CheckFailure(f"{folder_path} should hold one Maestro process to run, found {names}")
        release = rows[0]
        command = [
            "uip", "maestro", "bpmn", "process", "run",
            f"{get_ci(release, 'ProcessKey')}:{get_ci(release, 'ProcessVersion')}",
            "--folder-key", folder_key,
            "--release-key", str(get_ci(release, "ReleaseKey")),
            "--inputs", json.dumps(inputs, separators=(",", ":")),
        ]
        if get_ci(release, "FeedId"):
            command += ["--feed-id", str(get_ci(release, "FeedId"))]
        job_key = get_ci(call(command, "process run"), "JobKey")
        if not isinstance(job_key, str) or not job_key:
            raise CheckFailure("process run returned no job key")

        failed_polls = 0
        while True:
            try:
                job = call(
                    ["uip", "or", "jobs", "get", job_key, "--folder-key", folder_key], "jobs get", quiet=True
                )
                failed_polls = 0
            except CheckFailure as error:
                failed_polls += 1
                log.append(f"job {job_key}: poll failed ({error})")
                if failed_polls >= DEPLOYED_MAX_FAILED_POLLS or deadline - time.monotonic() <= DEPLOYED_POLL_SECONDS:
                    raise
                time.sleep(DEPLOYED_POLL_SECONDS)
                continue
            state = get_ci(job, "State")
            log.append(f"job {job_key}: {state}")
            if state in DEPLOYED_TERMINAL_STATES:
                break
            if deadline - time.monotonic() <= DEPLOYED_POLL_SECONDS:
                raise CheckFailure(
                    f"deployed job {job_key} was still {state!r} when the {timeout}s budget ran out"
                    f"; {get_ci(job, 'Info') or ''}".rstrip("; ")
                )
            time.sleep(DEPLOYED_POLL_SECONDS)
        log.append(json.dumps(job, indent=2, default=str))
    finally:
        _write_debug_log(log_file, "\n".join(log))

    run_data = {
        "FinalStatus": state,
        "InstanceId": job_key,
        "ProcessName": get_ci(release, "Name"),
        "CreationTime": get_ci(job, "CreationTime"),
        "Info": get_ci(job, "Info"),
    }
    return run_data, job_key, folder_key


SOLUTION_INIT_TIMEOUT = 90
SOLUTION_IMPORT_TIMEOUT = 180
VARIABLES_ALL_TIMEOUT = 120
INCIDENTS_TIMEOUT = 120
ASSET_TIMEOUT = 120
ELEMENT_EXECUTIONS_TIMEOUT = 120

COMPLETED_STATUSES = frozenset({"Completed", "Successful"})


PROJECT_FILE = "project.uiproj"
# What `uip maestro bpmn init` scaffolds beside the .bpmn.
SCAFFOLD_FILES = (PROJECT_FILE, "entry-points.json", "operate.json", "package-descriptor.json", "bindings_v2.json")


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


def import_exact(bpmn_path: Path, project_dir: Path, solution_dir: Path) -> Path:
    """Import the submitted project into a fresh solution and return the
    imported project directory, failing if the imported .bpmn bytes differ."""

    original_hash = sha256(bpmn_path)
    solution_dir.parent.mkdir(parents=True, exist_ok=True)
    if project_dir.resolve() in solution_dir.resolve().parents:
        project_dir = stage_project(bpmn_path, solution_dir.parent / "source").parent
    initialized = run_cli(
        ["uip", "solution", "init", str(solution_dir)], timeout=SOLUTION_INIT_TIMEOUT
    )
    payload_data(initialized, "initialize ephemeral solution")

    solution_files = sorted(solution_dir.glob("*.uipx"))
    if len(solution_files) != 1:
        raise CheckFailure(
            f"solution init produced {len(solution_files)} .uipx files in "
            f"{solution_dir}, expected exactly one"
        )

    imported = run_cli(
        [
            "uip",
            "solution",
            "projects",
            "import",
            str(project_dir.resolve()),
        ],
        timeout=SOLUTION_IMPORT_TIMEOUT,
        cwd=solution_dir,
    )
    payload_data(imported, "import exact BPMN project")

    imported_project = solution_dir / project_dir.name
    if sha256(imported_project / bpmn_path.name) != original_hash:
        raise CheckFailure("solution import changed the submitted BPMN bytes")
    print(f"OK: imported exact artifact (sha256={original_hash})")
    return imported_project


@dataclass(frozen=True)
class DebugEvidence:
    variables: Any
    variables_text: str
    incidents: list[Any] | None
    incidents_raw: Any


def _instance_command(verb: str, instance_id: str, folder_key: str | None) -> list[str]:
    """A debug instance lives under `debug-instance`; a deployed one under
    `instances`, which needs its folder."""
    if folder_key is None:
        return ["uip", "maestro", "bpmn", "debug-instance", verb, instance_id]
    return ["uip", "maestro", "bpmn", "instances", verb, instance_id, "-f", folder_key]


def fetch_variables(instance_id: str, folder_key: str | None = None) -> tuple[Any, str]:
    """`variables-all`: (data, raw stdout)."""

    variables = run_cli(
        _instance_command("variables-all", instance_id, folder_key),
        timeout=VARIABLES_ALL_TIMEOUT,
    )
    _payload, variables_data = payload_data(variables, "variables-all")
    return variables_data, variables.stdout or ""


def fetch_incidents(instance_id: str, folder_key: str | None = None) -> tuple[list[Any] | None, Any]:
    """`incidents`: (records, raw data)."""

    incidents = run_cli(
        _instance_command("incidents", instance_id, folder_key),
        timeout=INCIDENTS_TIMEOUT,
    )
    _payload, incidents_data = payload_data(incidents, "incidents")
    return incident_records(incidents_data), incidents_data


def debug_evidence(instance_id: str, folder_key: str | None = None) -> DebugEvidence:
    """Variables then incidents. A grader with side effects calls the two
    fetches itself, journaling between them. `folder_key` reads a deployed
    instance instead of a debug one."""

    variables_data, variables_text = fetch_variables(instance_id, folder_key)
    incidents, incidents_data = fetch_incidents(instance_id, folder_key)
    return DebugEvidence(variables_data, variables_text, incidents, incidents_data)


def fetch_asset(instance_id: str, folder_key: str) -> str:
    """The BPMN XML a deployed instance ran (`instances asset`)."""

    completed = run_cli(
        _instance_command("asset", instance_id, folder_key), timeout=ASSET_TIMEOUT
    )
    _payload, data = payload_data(completed, "instances asset")
    if not isinstance(data, str) or not data.strip():
        raise CheckFailure(f"instances asset returned no BPMN for {instance_id}: {data!r}")
    return data


def fetch_element_executions(instance_id: str, folder_key: str) -> list[Any]:
    """`instances element-executions`: one row per element, each with its runs
    and the `JobKey` of any job a run started."""

    completed = run_cli(
        _instance_command("element-executions", instance_id, folder_key),
        timeout=ELEMENT_EXECUTIONS_TIMEOUT,
    )
    _payload, data = payload_data(completed, "instances element-executions")
    rows = get_ci(data, "ElementExecutions", [])
    return rows if isinstance(rows, list) else []


def require_clean_run(debug_data: Any, evidence: DebugEvidence) -> str:
    """Raise unless the run completed with no incidents; return FinalStatus."""

    final_status = get_ci(debug_data, "FinalStatus")
    if final_status not in COMPLETED_STATUSES:
        detail = []
        faulted = [
            f"{get_ci(item, 'ElementId')}={get_ci(item, 'Status')}"
            for item in get_ci(debug_data, "ElementExecutions", []) or []
            if isinstance(item, dict)
            and str(get_ci(item, "Status") or "").casefold() != "completed"
        ]
        if faulted:
            detail.append(f"non-completed elements: {faulted}")
        if evidence.incidents:
            detail.append(f"incidents: {json.dumps(evidence.incidents)[:1500]}")
        raise CheckFailure(
            f"final status was {final_status!r}"
            + ("; " + "; ".join(detail) if detail else "")
        )

    if evidence.incidents is None:
        raise CheckFailure(
            f"incidents response has an unknown shape: {evidence.incidents_raw!r}"
        )
    if evidence.incidents:
        raise CheckFailure(f"unexpected incidents: {evidence.incidents}")

    print(f"OK: bpmn debug completed (FinalStatus={final_status}, no incidents)")
    return final_status


def value_leaves(value: Any) -> Iterator[Any]:
    if isinstance(value, dict):
        for item in value.values():
            yield from value_leaves(item)
    elif isinstance(value, list):
        for item in value:
            yield from value_leaves(item)
    elif value is not None:
        yield value


def output_leaves(
    variables_data: Any,
    skip: Collection[str] = (),
    *,
    elements: Collection[str] | None = None,
) -> list[Any]:
    """Leaves of the root Globals and the elements' Outputs, minus the
    globals, elements and top-level output names in `skip` (see
    :func:`input_echo_ids`). `elements` limits the Outputs to those element
    ids; None reads every element."""

    skipped = {normalized_identifier(name) for name in skip}
    wanted = None if elements is None else {normalized_identifier(e) for e in elements}
    globals_ = get_ci(root_scope(variables_data), "Globals", {}) or {}
    leaves: list[Any] = []
    if isinstance(globals_, dict):
        for name, value in globals_.items():
            if normalized_identifier(name) in skipped:
                continue
            leaves.extend(value_leaves(value))

    scopes = get_ci(variables_data, "Variables", [])
    for scope in scopes if isinstance(scopes, list) else []:
        elements_ = get_ci(scope, "Elements", [])
        for element in elements_ if isinstance(elements_, list) else []:
            element_id = normalized_identifier(get_ci(element, "ElementId"))
            if element_id in skipped or (wanted is not None and element_id not in wanted):
                continue
            outputs = get_ci(element, "Outputs", {})
            if isinstance(outputs, dict):
                outputs = {
                    key: value
                    for key, value in outputs.items()
                    if normalized_identifier(key) not in skipped
                }
            leaves.extend(value_leaves(outputs))
    return leaves


def output_haystack(variables_data: Any, skip: Collection[str] = ()) -> str:
    return "\n".join(str(v) for v in output_leaves(variables_data, skip)).lower()


def input_echo_ids(process: ET.Element) -> set[str]:
    """Where a process input shows up unchanged in variables-all: the
    `uipath:input` ids and names, every variable and output name a mapping
    copies one into verbatim (transitively), and the start events.

        <uipath:input id="input_Var_Amount" name="Amount" elementId="Start_1"/>
        <uipath:output name="Amt" var="Var_Amount" source="=vars.input_Var_Amount"/>
        -> {"input_Var_Amount", "Amount", "Var_Amount", "Amt", "Start_1"}
    """

    ids: set[str] = set()
    for variables in process.iter(q(UIPATH_NS, "variables")):
        for node in variables.iter(q(UIPATH_NS, "input")):
            ids.update(v for v in (node.attrib.get("id"), node.attrib.get("name")) if v)

    for start in process.iter(q(BPMN_NS, "startEvent")):
        if start.attrib.get("id"):
            ids.add(start.attrib["id"])

    copies: list[tuple[str, str, str | None]] = []
    for element in process.iter():
        extensions = element.find(q(BPMN_NS, "extensionElements"))
        if extensions is None:
            continue
        for mapping in extensions.iter(q(UIPATH_NS, "output")):
            source = vars_ref(mapping.attrib.get("source"))
            var = mapping.attrib.get("var")
            if source and var:
                copies.append((source, var, mapping.attrib.get("name")))

    grew = True
    while grew:
        grew = False
        for source, var, name in copies:
            if source not in ids or var in ids:
                continue
            ids.add(var)
            if name:
                ids.add(name)
            grew = True
    return ids
