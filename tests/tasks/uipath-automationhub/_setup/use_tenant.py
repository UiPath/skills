#!/usr/bin/env python3
"""pre_run: point this task's `uip` at another tenant of the same organization.

Usage:
    use_tenant.py <tenant-name> [<tenant-id>]

Pass the id when it is known (it is not a secret: it is in every tenant URL), so
the switch does not depend on `uip login tenant list`, which has crashed in CI.

Some scenarios need tenant settings that cannot coexist with the default tenant's
(e.g. a Business Process schema without `new_applications`), so they run on a
second tenant in the same organization. CI logs in once and shares one login file
with every sandbox, read-write, so switching it with `uip login tenant set` would
move every concurrent task. Instead this writes `.ah-tenant.json` (the tenant's
name and id, and where the shared login file is). The `.uip-recorder` shim and
ah_cli.py then run the real CLI through its env-var auth on that tenant, taking
the token and organization from the shared login file on each call. No token is
copied, and the shared login is never modified.

The CLI's login token is organization-scoped, so the same login serves any tenant
of the organization where the identity has access.

The login file is the one `uip login which` names. Since UiPath/cli#7662 the CLI
refuses a `.uipath/.auth` above the task folder that `uip login` did not save
there, and the eval harness copies the run's login into the container, so
`login which` fails there. This script then reads the harness's own file (see
HARNESS_LOGIN_FILES). The env-var auth it sets up never reads that file through
the CLI, so the task runs the same either way.
"""

from __future__ import annotations

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ah_cli import (  # noqa: E402
    TENANT_MARKER,
    _ENV_AUTH,
    _read_login,
    describe_failure,
    items,
    precondition_failed,
    succeeded,
    set_deadline,
    uip_json,
)


# Where the eval harness puts the run's login in a task container, most current
# first: the read-only mounts the host keeps refreshed (/.uipath-host on GitHub
# runs, /.uipath-seed on the Azure DevOps nightly), then the container's own copy.
HARNESS_LOGIN_FILES = ("/.uipath-host/.auth", "/.uipath-seed/.auth", "/.uipath/.auth")


def harness_login_file() -> str | None:
    """The first harness login file that holds everything the env-var auth needs."""
    for path in HARNESS_LOGIN_FILES:
        try:
            login = _read_login(path)
        except (OSError, ValueError):  # missing, unreadable, or not text
            continue
        if all(login.get(key) for key in _ENV_AUTH.values()):
            return path
    return None


def login_file() -> str:
    which = uip_json(["login", "which"])
    data = which.get("Data") or {}
    if succeeded(which) and data.get("Exists") and data.get("Path"):
        return str(data["Path"])
    path = harness_login_file()
    if path is None:
        precondition_failed(f"no login file for uip to switch tenants from: {describe_failure(which) or data}")
    return path


def tenant_id(name: str) -> str:
    for attempt in range(3):
        listing = uip_json(["login", "tenant", "list"])
        if succeeded(listing):
            break
        time.sleep(5 * (attempt + 1))
    else:
        precondition_failed(f"uip login tenant list failed: {describe_failure(listing)}")
    for tenant in items(listing):
        if str(tenant.get("TenantName", "")).lower() == name.lower():
            return str(tenant["TenantId"])
    names = ", ".join(str(t.get("TenantName")) for t in items(listing))
    precondition_failed(f"tenant {name!r} is not in this organization (have: {names})")
    return ""  # unreachable: precondition_failed exits


def main(argv: list[str]) -> int:
    set_deadline(110)  # its pre_run/criterion timeout is 120 s
    if len(argv) not in (1, 2):
        print(f"usage: {sys.argv[0]} <tenant-name> [<tenant-id>]", file=sys.stderr)
        return 2
    name = argv[0]
    if os.path.exists(TENANT_MARKER):
        precondition_failed(f"{TENANT_MARKER} already exists; use_tenant.py must run once, first")

    target = {"tenant_name": name, "tenant_id": argv[1] if len(argv) == 2 else tenant_id(name),
              "auth_file": login_file()}
    with open(TENANT_MARKER, "w", encoding="utf-8") as handle:
        json.dump(target, handle, indent=1)

    # Ask Automation Hub, not the CLI: `login status` only echoes the env vars back.
    info = uip_json(["ah", "auth-info", "get"])
    url = str(((info.get("Data") or {}).get("Tenant") or {}).get("Url", ""))
    if not succeeded(info) or f"/{name.lower()}/" not in url.lower():
        os.remove(TENANT_MARKER)
        precondition_failed(f"the switched login does not reach {name}'s Automation Hub "
                            f"(Tenant.Url {url!r}): {describe_failure(info)}")
    print(f"use_tenant: uip now targets tenant {name} ({target['tenant_id']})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
