#!/usr/bin/env python3
"""Best-effort cleanup: delete this run's external app (seed.json `fedcred.app`).

Deletes by exact name, so a peer run's app is never touched. Leftovers from runs
that crashed before their post_run are swept by setup_fedcred_app.py once they
are two days old.

Always exits 0 — failures here never affect pass/fail.
"""

import logging
import sys

from admin_helpers import run_cli, seed_entry

logging.basicConfig(level=logging.INFO, format="cleanup_fedapp: %(message)s")
logger = logging.getLogger(__name__)


def main():
    name = (seed_entry("fedcred") or {}).get("app")
    if not name:
        logger.info("seed.json has no 'fedcred' entry — nothing to clean up")
        return

    data = run_cli(["admin", "external-apps", "list"])
    if not data or data.get("Result") != "Success":
        logger.warning("Could not list external apps — skipping cleanup")
        return

    matches = [a for a in data.get("Data") or [] if (a.get("Name") or a.get("name") or "") == name]
    if not matches:
        logger.info("No '%s' found — nothing to clean up", name)
        return

    for app in matches:
        client_id = app.get("ClientId") or app.get("clientId") or app.get("Id") or app.get("id")
        if not client_id:
            continue
        logger.info("Deleting external app '%s' (id=%s)", name, client_id)
        result = run_cli(["admin", "external-apps", "delete", client_id])
        if result:
            logger.info("Delete result: %s — %s", result.get("Result"), result.get("Message", ""))
        else:
            logger.warning("Delete call returned no result for id=%s", client_id)


main()
sys.exit(0)
