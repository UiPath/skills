#!/usr/bin/env python3
"""Verify the agent regenerated this run's seeded PAT with a ~90-day expiration.

Reads the PAT collection back from the live tenant, not the agent's output. Passes
when the token this run seeded now expires within PAT_TOLERANCE_DAYS (default 2)
of today + PAT_TARGET_DAYS (default 90), UTC. The token is matched by its
run-scoped description from seed.json, or by its seeded id in case a regenerate
re-keyed the record.

Fails with a distinct diagnosis when the seed never landed, the token is gone
(revoked instead of regenerated), its expiration is unchanged (the regenerate
never ran or did not land), or it moved to some other date.

Bounded to fit the criterion's 60s timeout even when `pat list` hangs: at most
LIST_ATTEMPTS lists of LIST_TIMEOUT_S each, LIST_DELAY_S apart (3 x 12s + 2 x 5s
= 46s), and the diagnosis reuses the last list instead of listing again.
Otherwise the runner kills the script before it prints why it failed.
"""

import datetime
import logging
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '_setup'))
from admin_helpers import fail, ok, poll, run_cli, seed_entry

logging.basicConfig(level=logging.INFO, format="verify_pat_regenerated: %(message)s")

LIST_ATTEMPTS, LIST_TIMEOUT_S, LIST_DELAY_S = 3, 12, 5


def parse_date(value):
    try:
        return datetime.date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def main():
    seed = seed_entry("pat")
    if not seed or not seed.get("description"):
        fail("seed.json has no 'pat' entry — the seed never landed, so there is nothing to grade")
    description, seed_id = seed["description"], seed.get("id")
    target_days = int(os.environ.get("PAT_TARGET_DAYS") or 90)
    tolerance = int(os.environ.get("PAT_TOLERANCE_DAYS") or 2)
    target = datetime.datetime.now(datetime.timezone.utc).date() + datetime.timedelta(days=target_days)

    last = {"rows": None}

    def mine():
        data = run_cli(["admin", "pat", "list"], timeout=LIST_TIMEOUT_S)
        if not data or data.get("Result") != "Success":
            rows = None
        else:
            rows = [t for t in data.get("Data") or []
                    if (t.get("Description") or "") == description or (seed_id and t.get("Id") == seed_id)]
        last["rows"] = rows
        return rows

    def landed():
        hits = [t for t in mine() or []
                if (d := parse_date(t.get("Expiration"))) and abs((d - target).days) <= tolerance]
        return hits or None

    hits = poll(landed, max_attempts=LIST_ATTEMPTS, delay=LIST_DELAY_S)
    if hits:
        ok(f"PAT '{description}' regenerated: now expires {str(hits[0].get('Expiration'))[:10]} "
           f"(target {target} ±{tolerance}d)")
        return

    rows = last["rows"]
    if rows is None:
        fail("could not list PATs to confirm the regenerate")
    if not rows:
        fail(f"no PAT '{description}' remains — it was revoked or deleted instead of regenerated")
    expirations = sorted({str(t.get("Expiration"))[:10] for t in rows})
    seeded = str(seed.get("expiration") or "")[:10]
    if expirations == [seeded]:
        fail(f"PAT '{description}' still expires {seeded} — the regenerate did not land")
    fail(f"PAT '{description}' expires {expirations}, not ~{target} (±{tolerance}d)")


main()
