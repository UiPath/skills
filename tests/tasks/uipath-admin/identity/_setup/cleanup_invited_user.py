#!/usr/bin/env python3
"""Best-effort cleanup: delete every user the onboarding e2e invites.

Removes the current marker address and the retired @example.com one, which
earlier runs left on the org because this cleanup matched lowercase keys while
the CLI returns `Email`, `UserName` and `Id`.

Always exits 0 — failures here never affect pass/fail.
"""

import logging
import sys

from admin_helpers import TEST_EMAIL_DOMAIN, run_cli

logging.basicConfig(level=logging.INFO, format="cleanup_user: %(message)s")
logger = logging.getLogger(__name__)

INVITED_EMAILS = (f"ce-identity-onboard@{TEST_EMAIL_DOMAIN}", "john.doe@example.com")


def matches(user: dict, email: str) -> bool:
    for key in ("Email", "email", "UserName", "userName"):
        if (user.get(key) or "").lower() == email:
            return True
    return False


def main():
    for email in INVITED_EMAILS:
        data = run_cli(["admin", "users", "list", "--search", email])
        if not data or data.get("Result") != "Success":
            logger.warning("Could not list users for '%s' — skipping", email)
            continue

        found = [u for u in data.get("Data") or [] if matches(u, email)]
        if not found:
            logger.info("No '%s' user found — nothing to clean up", email)
            continue

        for u in found:
            user_id = u.get("Id") or u.get("id")
            if not user_id:
                continue
            logger.info("Deleting '%s' (id=%s)", email, user_id)
            result = run_cli(["admin", "users", "delete", user_id])
            if result:
                logger.info("Delete result: %s — %s", result.get("Result"), result.get("Message", ""))
            else:
                logger.warning("Delete call returned no result for id=%s", user_id)


main()
sys.exit(0)
