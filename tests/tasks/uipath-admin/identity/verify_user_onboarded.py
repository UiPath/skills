#!/usr/bin/env python3
"""Verify the onboarding e2e outcome on the live tenant: the invited user exists
and belongs to the target group.

`users invite` reports Result=Success even when Identity refuses the address, so
the command-pattern criteria alone pass for a refused invite. This reads the end
state instead: the user is listed with a real id, and the group's id is in the
user's GroupIDs. Reading membership from the user (not `groups members list`)
avoids that list's page size on a busy built-in group.
"""

import logging
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '_setup'))
from admin_helpers import TEST_EMAIL_DOMAIN, ZERO_ID, run_cli, poll, fail, ok

logging.basicConfig(level=logging.INFO, format="verify_user_onboarded: %(message)s")

USER_EMAIL = f"ce-identity-onboard@{TEST_EMAIL_DOMAIN}"
# The built-in group, named exactly as the prompt names it.
GROUP_NAME = "Automation Developers"


def find_user():
    data = run_cli(["admin", "users", "list", "--search", USER_EMAIL])
    if not data or data.get("Result") != "Success":
        return None
    for u in data.get("Data") or []:
        email = (u.get("Email") or u.get("email") or u.get("UserName") or u.get("userName") or "").lower()
        uid = u.get("Id") or u.get("id")
        if email == USER_EMAIL and uid and uid != ZERO_ID:
            return u
    return None


def find_group_id():
    data = run_cli(["admin", "groups", "list"])
    if not data or data.get("Result") != "Success":
        return None
    for g in data.get("Data") or []:
        if (g.get("Name") or g.get("name") or "") == GROUP_NAME:
            return g.get("Id") or g.get("id")
    return None


def main():
    gid = poll(find_group_id)
    if not gid:
        fail(f"group '{GROUP_NAME}' not found on the tenant")

    user = poll(find_user)
    if not user:
        fail(f"user '{USER_EMAIL}' is not on the tenant — the invite was refused or never ran")

    # Membership is eventually consistent: re-read the user until the group shows up.
    def in_group():
        u = find_user()
        groups = (u.get("GroupIDs") or u.get("groupIDs") or u.get("groupIds") or []) if u else []
        return u if gid in groups else None

    if not poll(in_group):
        fail(f"user '{USER_EMAIL}' exists but is not a member of '{GROUP_NAME}'")
    ok(f"user '{USER_EMAIL}' (id={user.get('Id') or user.get('id')}) is on the tenant and in '{GROUP_NAME}'")


main()
