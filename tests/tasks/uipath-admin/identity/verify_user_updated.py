#!/usr/bin/env python3
"""Verify the agent updated the seeded lifecycle user's surname.

pre_run seeds the user with surname LifecycleUser and aborts if it cannot. This
reads the user back from the tenant and asserts it still exists with the updated
surname, proving the update landed. The post_run cleanup deletes the user.
"""

import logging
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '_setup'))
from admin_helpers import TEST_EMAIL_DOMAIN, run_cli, poll, fail, ok

logging.basicConfig(level=logging.INFO, format="verify_user_updated: %(message)s")

MARKER_EMAIL = f"ce-identity-lifecycle@{TEST_EMAIL_DOMAIN}"
EXPECTED_SURNAME = "UpdatedUser"


def find():
    data = run_cli(["admin", "users", "list", "--search", "ce-identity-lifecycle"])
    if not data or data.get("Result") != "Success":
        return None
    for u in data.get("Data", []):
        if (u.get("Email") or u.get("email") or "").lower() == MARKER_EMAIL:
            return u
    return None


def main():
    u = poll(find)
    if not u:
        # pre_run aborts unless the seeded user is listed, so a missing user was
        # deleted or had its email changed during the run.
        fail(f"user '{MARKER_EMAIL}' not found — it was deleted or its email was changed")
    surname = u.get("Surname") or u.get("surname") or ""
    if surname != EXPECTED_SURNAME:
        fail(f"user found but surname not updated (got {surname!r}, expected {EXPECTED_SURNAME!r})")
    ok(f"user '{MARKER_EMAIL}' invited and updated (surname={surname})")


main()
