#!/usr/bin/env python3
"""Post-run cleanup for the pat-regenerate smoke: revoke this run's token only.

Matches the run-scoped description recorded in seed.json, or the seeded id in
case a regenerate re-keyed the record. A concurrent run's token is never touched.
Always exits 0: failures here never affect pass/fail.
"""

import logging
import sys

from admin_helpers import run_cli, seed_entry

logging.basicConfig(level=logging.INFO, format="cleanup_regen_pat: %(message)s")
logger = logging.getLogger(__name__)


def main():
    seed = seed_entry("pat")
    if not seed:
        logger.info("No seeded PAT recorded in seed.json — nothing to clean up")
        return
    data = run_cli(["admin", "pat", "list"])
    if not data or data.get("Result") != "Success":
        logger.warning("Could not list PATs — skipping cleanup")
        return
    for token in data.get("Data") or []:
        if (token.get("Description") or "") == seed.get("description") or token.get("Id") == seed.get("id"):
            logger.info("Revoking this run's PAT (id=%s)", token.get("Id"))
            run_cli(["admin", "pat", "revoke", token["Id"]])


main()
sys.exit(0)
