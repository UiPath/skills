#!/usr/bin/env python3
"""Best-effort cleanup: revoke leaked/test PATs so the create/revoke smokes have
a free slot (the tenant caps a user at 5 PATs).

Revokes any PAT whose description matches a known TEST marker (case-insensitive
substring): the identity smoke marker plus historical leaks left by the older
cleanup_pat.py, which keyed on lowercase 'description' and matched nothing.
Only test-created PATs are targeted — real/operational PATs are left intact.

Exits 0 — failures here never affect pass/fail — unless PAT_REQUIRE_SLOT=1. A
pre_run of a task whose agent must CREATE a token sets it: after the sweep the
script re-lists and exits 1 (abort_setup) when the listing fails or the bot is
still at the per-user limit (PAT_LIMIT, default 5), because the agent's create
could not succeed and the run is an infra ERROR, not an agent FAILURE. The abort
names every description holding a slot, peer runs' seeds included. Uses the
PascalCase Description/Id keys the tenant actually returns.
"""

import logging
import os
import sys

from admin_helpers import abort_setup, pat_holders, run_cli

logging.basicConfig(level=logging.INFO, format="cleanup_pat_marker: %(message)s")
logger = logging.getLogger(__name__)

# Case-insensitive substrings that identify a test-created PAT. Deliberately
# distinctive — a bare "smoke" would also revoke real PATs (e.g. a production
# "smoke-test detector" token) on the shared org.
TEST_MARKERS = ("ce-identity-smoke", "e2e-test-pat")


def is_test_pat(desc):
    d = (desc or "").lower()
    return any(m in d for m in TEST_MARKERS)


def require_slot():
    """Abort unless the bot can create one more PAT (opt-in via PAT_REQUIRE_SLOT=1)."""
    limit = int(os.environ.get("PAT_LIMIT") or 5)
    data = run_cli(["admin", "pat", "list"])
    if not data or data.get("Result") != "Success":
        abort_setup("could not list PATs (login gone or no access) — the agent's create cannot succeed")
    rows = data.get("Data") or []
    if len(rows) >= limit:
        abort_setup(f"the per-user PAT limit is {limit} and it is full ({pat_holders(rows)}). "
                    "Free a slot on the bot account or raise the limit")


def main():
    strict = (os.environ.get("PAT_REQUIRE_SLOT") or "").strip() in ("1", "true", "yes")
    data = run_cli(["admin", "pat", "list"])
    if not data or data.get("Result") != "Success":
        if strict:
            abort_setup("could not list PATs (login gone or no access)")
        logger.warning("Could not list PATs — skipping cleanup")
        return

    for t in data.get("Data", []):
        desc = t.get("Description") or t.get("description") or ""
        if is_test_pat(desc):
            token_id = t.get("Id") or t.get("id")
            if not token_id:
                continue
            logger.info("Revoking test PAT (description=%r, id=%s)", desc, token_id)
            result = run_cli(["admin", "pat", "revoke", token_id])
            if result:
                logger.info("Revoke result: %s", result.get("Result"))

    if strict:
        require_slot()


main()
sys.exit(0)
