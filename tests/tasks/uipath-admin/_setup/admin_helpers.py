#!/usr/bin/env python3
"""Shared helpers for uipath-admin check and cleanup scripts."""

import json
import logging
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid

logger = logging.getLogger(__name__)


def run_cli(args: list[str], timeout: int = 30, quiet: bool = False) -> dict | None:
    """Run a uip CLI command and return parsed JSON, or None on failure.

    Set quiet=True for commands whose output contains secret material — notably
    `external-apps generate-secret`, which returns the client secret exactly
    once. The error paths below echo stderr/stdout into pre_run logs, and those
    are forwarded verbatim into downloadable CI artifacts, so a non-JSON banner
    or an output-then-nonzero-exit would put the secret in an artifact.

    A failure's text is kept in memory (record_cli_failure) for abort_setup to
    classify, and is never printed from there; a success clears it.
    """
    try:
        result = subprocess.run(
            ["uip", *args, "--output", "json"],
            capture_output=True, text=True, timeout=timeout,
        )
        if result.returncode != 0:
            record_cli_failure(result.stderr.strip() or result.stdout.strip())
            if quiet:
                logger.warning("CLI returned exit code %d (output suppressed: may contain a secret)",
                               result.returncode)
            else:
                logger.warning(
                    "CLI returned exit code %d: %s",
                    result.returncode, result.stderr.strip() or result.stdout.strip(),
                )
            return None
        data = json.loads(result.stdout)
        failed = isinstance(data, dict) and data.get("Result") not in (None, "Success")
        record_cli_failure(result.stdout if failed else "")
        return data
    except json.JSONDecodeError:
        record_cli_failure("non-JSON output")
        if quiet:
            logger.warning("CLI returned non-JSON (output suppressed: may contain a secret)")
        else:
            logger.warning("CLI returned non-JSON: %s", result.stdout[:200])
        return None
    except subprocess.TimeoutExpired:
        record_cli_failure(f"timed out after {timeout}s")
        logger.warning("CLI timed out after %ds", timeout)
        return None
    except Exception as e:
        record_cli_failure(f"call failed: {e}")
        logger.warning("CLI call failed: %s", e)
        return None


def find_all(data: dict, needle: str, fields: list[str]) -> list[dict]:
    """Find all items in data['Data'] where needle matches exactly in any field."""
    matches = []
    for item in data.get("Data", []):
        for field in fields:
            val = item.get(field) or ""
            if val == needle:
                matches.append(item)
                break
    return matches


def find_one(data: dict, needle: str, fields: list[str]) -> dict | None:
    """Find first item in data['Data'] where needle matches exactly in any field."""
    matches = find_all(data, needle, fields)
    return matches[0] if matches else None


def poll(fn, max_attempts: int = 4, delay: int = 5):
    """Retry fn() up to max_attempts times with delay between attempts.

    Returns the first truthy result. Returns None after all attempts fail.
    Handles eventual consistency in tenant APIs.
    """
    for i in range(max_attempts):
        result = fn()
        if result:
            return result
        if i < max_attempts - 1:
            logger.info("Attempt %d/%d returned falsy — retrying in %ds", i + 1, max_attempts, delay)
            time.sleep(delay)
    return None


def fail(message: str):
    """Print FAIL message and exit 1."""
    print(f"FAIL: {message}")
    sys.exit(1)


def ok(message: str):
    """Print OK message."""
    print(f"OK: {message}")


# The PR smoke gate (smoke-skills.yml, "Enforce pass-rate threshold") leaves a task
# out of the pass rate when its pre_run exits non-zero with this marker on stderr
# and the agent never ran. Other skills' preflights print the same marker.
TENANT_NOT_READY = "TENANT NOT READY"

# Environment faults that earn the marker, matched against the failing CLI output.
AUTH = "the login is gone or was refused"
QUOTA = "a quota or rate limit was hit"
UNREACHABLE = "the tenant did not answer"
ENVIRONMENT_FAULTS = (
    (AUTH, re.compile(r"not logged in|unauthori[sz]ed|forbidden|invalid_grant"
                      r"|(?:token|session|login) (?:has )?expired|\b40[13]\b", re.IGNORECASE)),
    (QUOTA, re.compile(r"limit of \d+|limit (?:is |was )?reached|quota|too many requests|\b429\b",
                       re.IGNORECASE)),
    (UNREACHABLE, re.compile(r"timed out|ETIMEDOUT|ECONNRESET|ECONNREFUSED|ENOTFOUND|EAI_AGAIN"
                             r"|socket hang up|bad gateway|service unavailable|gateway time-?out"
                             r"|\b50[234]\b", re.IGNORECASE)),
)

_last_cli_failure = ""


def record_cli_failure(text: str) -> None:
    """Remember what the latest CLI call failed with ("" after a success)."""
    global _last_cli_failure
    _last_cli_failure = text or ""


def environment_fault(text: str) -> str | None:
    """The environment fault a CLI failure's text shows, or None when it shows none."""
    for label, pattern in ENVIRONMENT_FAULTS:
        if pattern.search(text or ""):
            return label
    return None


def abort_setup(message: str, cause: str | None = None):
    """Stop a pre_run step with exit 1 when it could not build the task's state.

    coder-eval reports a failed pre_run as ERROR ("Pre-run command failed") and
    never starts the agent, which then never works on a broken scenario. Use only
    in pre_run steps; post_run cleanup stays best-effort.

    Only an environment fault earns the TENANT_NOT_READY marker that keeps the
    ERROR out of the PR smoke pass rate: a lost login, a 401/403, a quota or an
    unreachable tenant. Pass `cause` (AUTH, QUOTA, UNREACHABLE) when the script
    established it itself, for example by counting PATs; otherwise the latest CLI
    failure is classified. Anything else, such as a rejected create, a missing
    seed or an empty catalog, could be a `uip` regression or a setup bug, so it
    still counts against the pass rate.
    """
    cause = cause or environment_fault(_last_cli_failure)
    print(f"SETUP ABORTED: {message}", flush=True)
    if cause:
        print(f"{TENANT_NOT_READY}: {cause}. This is an environment failure, not an agent failure. "
              f"{message}", file=sys.stderr, flush=True)
    else:
        print("SETUP FAILED: no login, quota or connectivity error came back, so this may be a "
              "CLI regression or a setup bug. It counts against the PR smoke pass rate.",
              file=sys.stderr, flush=True)
    sys.exit(1)


def pat_holders(rows=None) -> str:
    """Name what holds the bot's PAT slots, for a setup abort message.

    Lists descriptions only, never token values. A full limit can be the bot's own
    tokens or another run's in-flight seed (ce-pat-regen-*, the revoke smoke's
    marker), and each needs a different fix. Pass rows already listed, or None to
    list them here.
    """
    if rows is None:
        # Only feeds the message: keep the failure abort_setup is about to classify.
        failure = _last_cli_failure
        data = run_cli(["admin", "pat", "list"])
        record_cli_failure(failure)
        if not data or data.get("Result") != "Success":
            return "the PAT list could not be read"
        rows = data.get("Data") or []
    names = ", ".join(sorted(repr(t.get("Description") or t.get("description") or "?") for t in rows))
    return f"{len(rows)} PATs held: {names or 'none'}"


# Alpha and staging accept only these domains when a user is added to an org
# (invite, create, or an email change). Any other address is refused with "This
# email address can't be added to an organization in this environment." Every
# user a test invites must use TEST_EMAIL_DOMAIN.
TEST_EMAIL_DOMAIN = "uipath-qa.com"
ZERO_ID = "00000000-0000-0000-0000-000000000000"


def invite_user(email: str, name: str, surname: str) -> str | None:
    """Invite one user and return their id, or None when no user was created.

    `users invite` answers Result=Success whenever Identity replies, even when
    Identity refused the address: the per-user outcome is in Data.Users[]. A
    refused user comes back with the all-zero id and an ErrorMsg. A user whose
    invitation email failed to send also has Success=false, but has a real id,
    so the id, not Success, says whether the user exists. The ErrorMsg is logged
    and kept for abort_setup.
    """
    res = run_cli(["admin", "users", "invite", "--email", email,
                   "--name", name, "--surname", surname])
    if not res or res.get("Result") != "Success":
        return None
    data = res.get("Data")
    if not isinstance(data, dict):
        data = {}
    rows = data.get("Users") or data.get("users") or []
    for row in rows:
        if (row.get("Email") or row.get("email") or "").lower() != email.lower():
            continue
        uid = row.get("Id") or row.get("id") or ""
        error = row.get("ErrorMsg") or row.get("errorMsg") or ""
        if uid and uid != ZERO_ID:
            if error:
                logger.info("Invited '%s' (id=%s); Identity also reported: %s", email, uid, error)
            return uid
        record_cli_failure(error or "the invite returned no user id")
        logger.warning("Invite of '%s' was refused: %s", email, error or "no user id returned")
        return None
    record_cli_failure("the invite response has no entry for the address")
    logger.warning("Invite response has no entry for '%s': %s", email, data)
    return None


def first_list(o):
    """Return the first list found anywhere in a nested dict/list structure.

    Tolerates how an API/agent wraps a collection (bare list, under a key, or in
    a paginated envelope). Returns None if no list exists.
    """
    if isinstance(o, list):
        return o
    if isinstance(o, dict):
        for v in o.values():
            r = first_list(v)
            if r is not None:
                return r
    return None


# --- Authorization (authz) helpers -------------------------------------------
#
# The authz endpoints have two shapes worth knowing:
#   * `roles list` nests rows under Data.Results (paginated envelope).
#   * `roles assignments list` groups rows by identity:
#     Data.Results[].RoleAssignmentDtos[].
# Both are normalized below so verify/setup scripts read tenant truth the same way.


def login_info() -> dict:
    """Return the `uip login status` Data block (UserId, TenantId, ...) or {}."""
    data = run_cli(["login", "status"])
    if not data or data.get("Result") != "Success":
        return {}
    return data.get("Data") or {}


def resolve_scope_path(raw: str | None, tenant_id: str | None = None) -> str:
    """Expand a scope-path template: `<TID>` -> the login tenant id.

    Defaults to the login tenant path (`/tenant/<TID>`) — the same default the
    CLI applies when no scope flags are given.
    """
    path = (raw or "/tenant/<TID>").strip()
    if "<TID>" in path:
        tid = tenant_id or login_info().get("TenantId") or ""
        path = path.replace("<TID>", tid)
    return path


def roles_matching(needle: str, role_type: str = "Custom", exact: bool = True) -> list[dict]:
    """Return roles whose Name matches `needle` (exact by default, else substring).

    `--filter` is a server-side substring match; the client-side comparison below
    pins it to the intended role(s).
    """
    data = run_cli([
        "admin", "authorization", "roles", "list",
        "--role-type", role_type, "--filter", needle, "--limit", "100",
    ])
    if not data or data.get("Result") != "Success":
        return []
    payload = data.get("Data") or {}
    results = payload.get("Results", []) if isinstance(payload, dict) else (payload or [])
    out = []
    for r in results:
        name = r.get("Name") or r.get("name") or ""
        if (name == needle) if exact else (needle in name):
            out.append(r)
    return out


def role_get(role_id: str) -> dict | None:
    """Fetch one role by id. Returns the role dict, or None when it does not exist."""
    data = run_cli(["admin", "authorization", "roles", "get", role_id])
    if not data or data.get("Result") != "Success":
        return None
    return data.get("Data") or None


def assignments_at(identity_id: str, scope_path: str) -> list[dict]:
    """Return the assignment records for one identity at an exact scope path.

    Uses `--scope-path` deliberately: the composed `--scope Organization|Tenant`
    form also sets a serviceName filter, which hides grants of roles owned by
    another service (built-in roles among them). The verbatim path is the
    reliable read-back.
    """
    data = run_cli([
        "admin", "authorization", "roles", "assignments", "list",
        "--scope-path", scope_path, "--identity-id", identity_id, "--limit", "10",
    ])
    if not data or data.get("Result") != "Success":
        return []
    payload = data.get("Data") or {}
    groups = payload.get("Results", []) if isinstance(payload, dict) else (payload or [])
    return [a for g in groups for a in (g.get("RoleAssignmentDtos") or [])]


def state_file(name: str) -> str:
    """Absolute path of a cross-step state file (setup writes, verify reads)."""
    return os.path.join(tempfile.gettempdir(), name)


def write_state(name: str, payload: dict) -> None:
    with open(state_file(name), "w", encoding="utf-8") as fh:
        json.dump(payload, fh)


def read_state(name: str) -> dict | None:
    """Return the recorded seed state, or None when the seed never ran."""
    path = state_file(name)
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (json.JSONDecodeError, OSError):
        return None


def clear_state(name: str) -> None:
    try:
        os.remove(state_file(name))
    except OSError:
        pass

# --- Per-run isolation ------------------------------------------------------
#
# The admin tests run against ONE shared organization while several agents
# (claude, codex, gemini) execute the same task concurrently. Every seeded
# object therefore needs a name unique to its run, and every check needs to look
# at its own run's objects only.
#
# The mechanism mirrors tests/tasks/uipath-platform/seed.py: pre_run writes
# `seed.json` into the run's working directory — shared by pre_run, the agent and
# the success criteria, isolated between runs — carrying a `uuid8` prefix plus
# whatever the run seeded. Names are suffixed with that prefix, so a concurrent
# run's objects are invisible to this run's checks and untouched by its cleanup.

SEED_FILE = "seed.json"


def load_seed() -> dict:
    """The run's seed.json from the working directory ({} when absent)."""
    if not os.path.exists(SEED_FILE):
        return {}
    try:
        with open(SEED_FILE, encoding="utf-8") as fh:
            return json.load(fh) or {}
    except (json.JSONDecodeError, OSError):
        return {}


def update_seed(**values) -> dict:
    """Merge values into seed.json, creating it (with a fresh uuid8) if needed."""
    seed = load_seed()
    if not seed.get("uuid8"):
        seed["uuid8"] = uuid.uuid4().hex[:8]
    seed.update(values)
    with open(SEED_FILE, "w", encoding="utf-8") as fh:
        json.dump(seed, fh)
    return seed


def run_id() -> str:
    """This run's short unique prefix, minted on first use."""
    return update_seed()["uuid8"]


def scoped(base: str) -> str:
    """Name an object for this run only: `ce-authz-role` -> `ce-authz-role-1a2b3c4d`."""
    return f"{base}-{run_id()}"


def seed_entry(key: str) -> dict | None:
    """A record this run seeded, e.g. the role a delete-scenario must remove."""
    entry = load_seed().get(key)
    return entry if isinstance(entry, dict) else None


def owned_by_this_run(name: str) -> bool:
    """True when an object name carries this run's prefix."""
    seed = load_seed()
    token = seed.get("uuid8")
    return bool(token) and str(name).endswith(token)


def peer_test_object(name, prefix: str) -> bool:
    """True when `name` is a test object that another run owns.

    Such an object carries the reserved test `prefix` but not this run's uuid8.
    Its owner creates, renames and deletes it on its own schedule, so a check
    that compares live state against a snapshot or a saved listing has to skip
    it. Otherwise a correct run fails whenever a peer task overlaps it. A
    customer's object (no prefix) and this run's own object (its uuid8) are still
    compared strictly.
    """
    text = str(name or "")
    return prefix.lower() in text.lower() and not owned_by_this_run(text)
