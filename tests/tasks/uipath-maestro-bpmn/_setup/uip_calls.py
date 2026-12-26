"""The few `uip` helpers a pre_run or post_run script needs, copied from the suite's live helpers.

This folder is mounted into the agent's own, so nothing in it may name the checks
package in an import: `tests/scripts/stage_shared.sh` would then copy every check in
here, where an agent can read and run them. `test_setup_stays_without_checks.py`
keeps this copy equal to the original.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

from uip_auth import grader_env


class CheckFailure(RuntimeError):
    pass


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
