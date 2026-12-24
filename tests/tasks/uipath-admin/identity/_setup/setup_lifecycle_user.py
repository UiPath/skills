#!/usr/bin/env python3
"""Pre-run seed for the user-lifecycle e2e: (re)invite the marker user with an
initial surname, so the agent's job is a genuine UPDATE (not an invite folded
with --surname). Verify then proves the surname changed.

Exits 1 through abort_setup when the user cannot be seeded, so the agent never
runs against a user that does not exist."""

import logging
import sys
import time

from admin_helpers import TEST_EMAIL_DOMAIN, abort_setup, invite_user, run_cli, poll

logging.basicConfig(level=logging.INFO, format="setup_lifecycle_user: %(message)s")
logger = logging.getLogger(__name__)

MARKER_EMAIL = f"ce-identity-lifecycle@{TEST_EMAIL_DOMAIN}"
SEARCH = "ce-identity-lifecycle"
INITIAL_SURNAME = "LifecycleUser"


def find_user():
    data = run_cli(["admin", "users", "list", "--search", SEARCH])
    if not data or data.get("Result") != "Success":
        return None
    for u in data.get("Data", []):
        if (u.get("Email") or u.get("email") or "").lower() == MARKER_EMAIL:
            return u
    return None


def main():
    # Remove any leftover marker user first (idempotent seed), and wait for the
    # delete to propagate so the re-invite does not collide with it.
    u = find_user()
    uid = (u.get("Id") or u.get("id")) if u else None
    if uid:
        run_cli(["admin", "users", "delete", uid])
        for _ in range(4):
            if not find_user():
                break
            time.sleep(3)

    if not invite_user(MARKER_EMAIL, "Test", INITIAL_SURNAME):
        abort_setup(f"could not invite the lifecycle user '{MARKER_EMAIL}'")
    if not poll(find_user):
        abort_setup(f"the invited user '{MARKER_EMAIL}' never appeared in the users list")
    logger.info("Seeded lifecycle user '%s' (surname=%s)", MARKER_EMAIL, INITIAL_SURNAME)


main()
sys.exit(0)
