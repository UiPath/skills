"""Shared helpers for the live Automation Hub tasks' setup and grading scripts.

Everything goes through the `uip ah` CLI the task itself uses — the scripts never
build a token or call the Open API directly, so they run under whatever login the
harness provides (the CI ROPC `.auth`, or a developer's `uip login`). Kept
dependency-free: it is staged into the sandbox as a file.
"""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time

SEED_FILE = "seed.json"
BUSINESS_PROCESS_FLOW = "business process"
ARCHIVED_STATUS = "ARCHIVED"
PLACEHOLDERS = ("sample input", "first.last@example.com", "example.com")

_DECODER = json.JSONDecoder()


def parse_envelope(stdout: str) -> dict | None:
    """The CLI's JSON envelope, ignoring update-check chatter printed before or after it.

    Tries every `{` from the first one forwards and returns the first that decodes to an
    object: a brace inside leading chatter fails to decode and is skipped, and text after
    the envelope is ignored by `raw_decode`. (Scanning backwards would return the
    innermost nested object instead of the envelope.)
    """
    text = stdout or ""
    start = text.find("{")
    while start != -1:
        try:
            value, _ = _DECODER.raw_decode(text, start)
        except json.JSONDecodeError:
            value = None
        if isinstance(value, dict):
            return value
        start = text.find("{", start + 1)
    return None


# The smoke gate (.github/workflows/smoke-skills.yml) leaves a pre_run ERROR out of the
# pass rate only when its stderr carries this marker, as the maestro preflights do.
TENANT_NOT_READY = "TENANT NOT READY"


def precondition_failed(message: str) -> None:
    """Exit labelling the cause as environmental, so triage never blames the skill.

    coder_eval has no skip semantics: in `pre_run` a non-zero exit lands the run as
    ERROR (what we want); in a criterion it is still scored as FAILURE, so the real
    guard is running these checks in `pre_run` before an agent run is spent.
    """
    sys.exit(f"{TENANT_NOT_READY} — test precondition failed: {message}. This is an ENVIRONMENT "
             "gap (tenant / identity / fixture), NOT a skill regression")


# --- tenant switch: keep in sync with _shared/live_template/.uip-recorder/uip ------
TENANT_MARKER_NAME = ".ah-tenant.json"
_ENV_AUTH = {
    "UIPATH_CLI_AUTH_TOKEN": "UIPATH_ACCESS_TOKEN",
    "UIPATH_CLI_ORGANIZATION_NAME": "UIPATH_ORGANIZATION_NAME",
    "UIPATH_CLI_ORGANIZATION_ID": "UIPATH_ORGANIZATION_ID",
}


def _read_login(path: str) -> dict:
    values = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            key, sep, value = line.strip().partition("=")
            if sep:
                values[key] = value
    return values


def _expires_soon(token: str, margin: int = 300) -> bool:
    try:
        payload = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        return float(claims["exp"]) < time.time() + margin
    except (IndexError, KeyError, ValueError):
        return False


def tenant_env(env: dict, marker: str, real_uip: str) -> dict:
    """`env` switched to the marker's tenant through the CLI's env-var auth.

    The token and organization come from the shared login file on every call, so
    a refresh by any other CLI call is picked up; a token about to expire is
    refreshed first with a plain file-auth `uip login status`.
    """
    with open(marker, encoding="utf-8") as handle:
        target = json.load(handle)
    login = _read_login(target["auth_file"])
    if _expires_soon(login.get("UIPATH_ACCESS_TOKEN", "")):
        subprocess.run([real_uip, "login", "status", "--output", "json"], env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        login = _read_login(target["auth_file"])
    switched = dict(env)
    for env_key, file_key in _ENV_AUTH.items():
        if not login.get(file_key):
            raise RuntimeError(f"{file_key} missing from {target['auth_file']}")
        switched[env_key] = login[file_key]
    switched["UIPATH_CLI_TENANT_NAME"] = target["tenant_name"]
    switched["UIPATH_CLI_TENANT_ID"] = target["tenant_id"]
    switched["UIPATH_CLI_ENABLE_ENV_AUTH"] = "true"
    return switched
# ----------------------------------------------------------------------------------

# Written by use_tenant.py when the task targets a second tenant of the organization.
TENANT_MARKER = TENANT_MARKER_NAME


def uip_env() -> dict:
    """Environment for the harness's own `uip` calls.

    Never recorded (the call log is the agent's alone), and on the tenant that
    use_tenant.py selected when this task runs on a second tenant.
    """
    env = {**os.environ, "UIPATH_CLI_DISABLE_VERSION_SYNC": "1", "AH_EVAL_NO_RECORD": "1"}
    if os.path.isfile(TENANT_MARKER):
        env = tenant_env(env, TENANT_MARKER, shutil.which("uip") or "uip")
    return env


# A server-side blip, not an answer: the service's 5xx, the gateway's, or Automation
# Hub's SQL pool dropping its connection (surfaced as a raw query + ODBC text, even under
# an AuthenticationError result). On 2026-12-03 DefaultTenant answered ~half its calls
# this way for ~4 minutes, and every pre_run that hit it failed its row while calls a
# few seconds later succeeded. A bare 502-504 counts (as the grader always did); a bare
# 500 does not, so validation text such as "exceeds 500 characters" is never a blip.
# check_publish.py grades "the create failed but may have landed" with this same pattern.
TRANSIENT_FAILURE = re.compile(
    r"\b50[234]\b|status code 5\d\d|\b500 \(?internal|internal server error|service unavailable"
    r"|upstream connect error|gateway time-?out|connection is broken", re.I)


def _retry_delays(raw: str | None) -> tuple[float, ...]:
    """AH_EVAL_RETRY_DELAYS ("0,0,0") lets the unit tests run a failing stub without the
    waits. A value that does not parse falls back to the default, never to a crash."""
    try:
        return tuple(float(d) for d in (raw or "").split(",") if d.strip()) if raw else (5.0, 10.0, 20.0)
    except ValueError:
        return (5.0, 10.0, 20.0)


_ENV_RETRY_DELAYS = os.environ.get("AH_EVAL_RETRY_DELAYS")
TRANSIENT_RETRY_DELAYS = _retry_delays(_ENV_RETRY_DELAYS)
# A retry starts only when its wait plus a whole attempt still fits inside both this
# per-call budget and the script's deadline (set_deadline). A retry attempt gets at most
# RETRY_ATTEMPT_TIMEOUT s: a fast 5xx needs ~2 s, and a hang is not worth 50 s twice.
# A Timeout is never retried. So one call lasts at most TRANSIENT_RETRY_BUDGET s, or
# `timeout` when its first attempt hangs.
TRANSIENT_RETRY_BUDGET = 75
RETRY_ATTEMPT_TIMEOUT = 20
_deadline: float | None = None


def set_deadline(seconds: float, *, retry_delays: tuple[float, ...] | None = None,
                 retry_attempt_timeout: float | None = None) -> None:
    """Bound every later uip_json call of this script to `seconds` from now in total.

    Each script passes a little less than its own `timeout:` in the task YAML, so a
    tenant blip ends in the script's own TENANT NOT READY / FAIL message instead of
    the harness killing it mid-retry.

    A short deadline needs short retries too, or none ever fits: under 26 s a 5 s wait
    plus a 20 s attempt only starts if the first call failed within a second. Such a
    script passes its own `retry_delays` and `retry_attempt_timeout`. AH_EVAL_RETRY_DELAYS
    still wins over `retry_delays`, so the unit tests keep running without the waits.
    """
    global _deadline, TRANSIENT_RETRY_DELAYS, RETRY_ATTEMPT_TIMEOUT
    _deadline = time.monotonic() + seconds
    if retry_delays is not None and not _ENV_RETRY_DELAYS:
        TRANSIENT_RETRY_DELAYS = tuple(retry_delays)
    if retry_attempt_timeout is not None:
        RETRY_ATTEMPT_TIMEOUT = retry_attempt_timeout


def is_transient(envelope: dict) -> bool:
    if envelope.get("Result") == "Success":
        return False
    # A gateway's HTML/plain-text 502 does not parse: its text is in raw/err, not Message.
    text = " ".join(str(envelope.get(k) or "") for k in ("Message", "raw", "err"))
    return bool(TRANSIENT_FAILURE.search(text))


def _uip_json_once(args: list[str], timeout: float) -> dict:
    env = uip_env()
    try:
        proc = subprocess.run(["uip", *args, "--output", "json"],
                              capture_output=True, text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return {"Result": "Timeout", "Message": f"uip {' '.join(args)} gave no answer in {timeout:g} s"}
    except OSError as exc:
        return {"Result": "ExecError", "Message": f"could not run uip: {exc}"}
    envelope = parse_envelope(proc.stdout)
    if envelope is None:
        return {"Result": "ParseError", "exit_code": proc.returncode,
                "raw": (proc.stdout or "")[-1500:], "err": (proc.stderr or "")[-800:]}
    return envelope


def uip_json(args: list[str], timeout: int = 50) -> dict:
    """Run `uip <args> --output json` and return the response envelope.

    A hang or a missing CLI comes back as a non-Success envelope, never an exception,
    so each caller's `succeeded()` check reports it with the TENANT NOT READY marker.
    The 50 s default keeps preflight's five calls inside its 300 s pre_run budget.
    A transient server failure is retried (see TRANSIENT_FAILURE and the budget above);
    every harness call is a read or an idempotent `phases set`, so a retry never
    duplicates anything.
    """
    limit = time.monotonic() + TRANSIENT_RETRY_BUDGET
    if _deadline is not None:
        limit = min(limit, _deadline)
    first = timeout if _deadline is None else max(1.0, min(timeout, _deadline - time.monotonic()))
    envelope = _uip_json_once(args, first)
    retry_timeout = min(timeout, RETRY_ATTEMPT_TIMEOUT)
    for delay in TRANSIENT_RETRY_DELAYS:
        if not is_transient(envelope) or time.monotonic() + delay + retry_timeout > limit:
            break
        time.sleep(delay)
        envelope = _uip_json_once(args, retry_timeout)
    return envelope


def items(payload: dict) -> list:
    data = payload.get("Data")
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return data.get("Items") or data.get("items") or []
    return []


def succeeded(payload: dict) -> bool:
    return payload.get("Result") == "Success"


def describe_failure(payload: dict) -> str:
    return " | ".join(str(payload.get(k)) for k in ("Result", "Message", "Instructions") if payload.get(k))


def business_process_flow(flows: list[dict]) -> dict | None:
    matches = [f for f in flows if BUSINESS_PROCESS_FLOW in str(f.get("Name", "")).lower()]
    return matches[0] if matches else None


def archive_target(flow: dict) -> tuple[str, str] | None:
    """(phase variable, status variable) of the flow's first Archived status.

    Tenants name the variable differently (`ARCHIVED`, `QUALIFICATION_ARCHIVED`, ...),
    so match the suffix or the display value; an exact miss would make cleanup a silent no-op.
    """
    for statuses in (flow.get("Phases") or {}).values():
        for status in (statuses or {}).values():
            variable = str(status.get("StatusVariable", "")).upper()
            value = str(status.get("StatusValue", "")).strip().lower()
            if variable.endswith(ARCHIVED_STATUS) or value == "archived":
                return status["PhaseVariable"], status["StatusVariable"]
    return None


def active_categories(categories: list[dict]) -> list[dict]:
    """Flatten the tree to the active, non-"Other" nodes.

    Archived is exactly 0, as Automation Hub checks it: the column is nullable and a
    null is active, so `== 1` would grade a valid pick as archived.
    """
    found: list[dict] = []
    for category in categories or []:
        if category.get("CategoryIsActive") != 0 and not category.get("CategoryIsOther"):
            found.append(category)
        found.extend(active_categories(category.get("Subcategories") or []))
    return found


def load_seed() -> dict:
    if not os.path.exists(SEED_FILE):
        precondition_failed(f"{SEED_FILE} is missing; pre_run seed_publish.py did not run")
    with open(SEED_FILE, encoding="utf-8") as handle:
        seed = json.load(handle) or {}
    if not seed.get("run_token"):
        precondition_failed(f"{SEED_FILE} carries no run_token")
    return seed


def has_placeholder(text: str) -> bool:
    lowered = (text or "").lower()
    return any(p in lowered for p in PLACEHOLDERS)
