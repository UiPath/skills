#!/usr/bin/env python3
"""Pre-run seed for the user-delete smoke: (re)invite the marker user the agent
will be asked to delete. Records the created user's id to a state file so the
verify step can prove the seed existed — otherwise a do-nothing agent would
"pass" because the user is trivially absent.

Exits 1 through abort_setup when the user cannot be seeded, so the agent never
runs against a user that does not exist (it would correctly find nothing to
delete and be graded as a failure).

Assumes serial execution: the marker email and the state-file name are fixed
(org-wide singletons), so two concurrent instances of this task on the same org
would race the shared user record. This matches the repo's sequential-run rule
and the other single-marker identity tests; salt both if parallelism is enabled."""

import logging
import os
import sys
import tempfile
import time

from admin_helpers import TEST_EMAIL_DOMAIN, abort_setup, invite_user, run_cli, poll

logging.basicConfig(level=logging.INFO, format="setup_delete_user: %(message)s")
logger = logging.getLogger(__name__)

MARKER_EMAIL = f"ce-identity-delete@{TEST_EMAIL_DOMAIN}"
SEARCH = "ce-identity-delete"
STATE_FILE = os.path.join(tempfile.gettempdir(), "ce_delete_user_seed.txt")


def find_user():
    data = run_cli(["admin", "users", "list", "--search", SEARCH])
    if not data or data.get("Result") != "Success":
        return None
    for u in data.get("Data", []):
        if (u.get("Email") or u.get("email") or "").lower() == MARKER_EMAIL:
            return u
    return None


def main():
    # Clear any stale state from a prior run in this container.
    try:
        os.remove(STATE_FILE)
    except OSError:
        pass

    # Remove any leftover marker user first (idempotent seed).
    u = find_user()
    if u:
        uid = u.get("Id") or u.get("id")
        if uid:
            run_cli(["admin", "users", "delete", uid])
            # Wait for the delete to propagate before re-inviting the same email
            # — otherwise the invite can collide ("already exists") and the seed
            # fails, which would false-FAIL a correct agent at verify time.
            for _ in range(4):
                if not find_user():
                    break
                time.sleep(3)

    if not invite_user(MARKER_EMAIL, "Test", "DeleteUser"):
        abort_setup(f"could not invite the delete-target user '{MARKER_EMAIL}'")

    # Resolve the invited user's id from the listing the agent will search, and
    # record it as authoritative proof of the seed. User provisioning is
    # eventually-consistent — poll so a listing lag does not hand the agent a
    # user it cannot find yet.
    u = poll(find_user)
    seed_id = (u.get("Id") or u.get("id")) if u else None
    if not seed_id:
        abort_setup(f"the invited user '{MARKER_EMAIL}' never appeared in the users list")
    with open(STATE_FILE, "w") as f:
        f.write(seed_id)
    logger.info("Seeded delete-target user '%s' id=%s", MARKER_EMAIL, seed_id)


main()
sys.exit(0)
