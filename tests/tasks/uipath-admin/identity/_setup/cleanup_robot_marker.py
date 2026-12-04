#!/usr/bin/env python3
"""Best-effort cleanup: delete robot accounts whose name contains the smoke marker.

Exits 0, unless ADMIN_SETUP_STRICT=1 (set on a pre_run) and the robot accounts
cannot be listed: then the tenant is unreachable, so it exits 1 (abort_setup) and
coder-eval records an infra ERROR instead of an agent FAILURE. Uses the PascalCase
Name/Id keys the tenant returns.
"""

import logging
import os
import sys

from admin_helpers import abort_setup, run_cli

logging.basicConfig(level=logging.INFO, format="cleanup_robot_marker: %(message)s")
logger = logging.getLogger(__name__)

MARKER = "ce-identity-smoke-bot"


def main():
    data = run_cli(["admin", "robot-accounts", "list"])
    if not data or data.get("Result") != "Success":
        if (os.environ.get("ADMIN_SETUP_STRICT") or "").strip() in ("1", "true", "yes"):
            abort_setup("could not list robot accounts (login gone or no access)")
        logger.warning("Could not list robot accounts — skipping cleanup")
        return
    for r in data.get("Data", []):
        name = r.get("Name") or r.get("name") or ""
        if MARKER in name:
            rid = r.get("Id") or r.get("id")
            if rid:
                logger.info("Deleting robot account id=%s", rid)
                run_cli(["admin", "robot-accounts", "delete", rid])


main()
sys.exit(0)
