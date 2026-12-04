#!/usr/bin/env python3
"""Pre-run seed for the pat-regenerate smoke: create one PAT for this run only.

The description is run-scoped and dated, `ce-pat-regen-<YYYYMMDD>-<uuid8>`, and is
recorded in seed.json under `pat` with the token's id and expiration. The prompt
and the verify step read it from there. Concurrent runs (codex, claude and gemini
start the nightly within minutes of each other) therefore never regenerate, grade
or clean up each other's token, and the identity smokes' marker sweep
(`ce-identity-smoke*`) never touches it.

The seed expires PAT_SEED_DAYS out (default 30): far enough from the 90 days the
prompt asks for that a regenerate which did not land is unmistakable.

Before creating, the seed revokes this task's leftovers that are at least two days
old (the date is in the description). A crashed run never reached its post_run,
and a same-day token may still belong to a run in flight, so it is left alone.

Exits 1 (abort_setup) when the token cannot be listed, created or read back,
usually because the per-user PAT limit is full. coder-eval then records an infra
ERROR instead of an agent FAILURE.
"""

import datetime
import logging
import os
import re
import sys

from admin_helpers import abort_setup, pat_holders, run_cli, run_id, update_seed

logging.basicConfig(level=logging.INFO, format="setup_regen_pat: %(message)s")
logger = logging.getLogger(__name__)

PREFIX = "ce-pat-regen-"
DATED = re.compile(r"^ce-pat-regen-(\d{8})-[0-9a-f]{8}$")
STALE_AFTER_DAYS = 2


def today():
    return datetime.datetime.now(datetime.timezone.utc).date()


def list_pats():
    data = run_cli(["admin", "pat", "list"])
    if not data or data.get("Result") != "Success":
        return None
    return data.get("Data") or []


def sweep_stale(pats):
    cutoff = today() - datetime.timedelta(days=STALE_AFTER_DAYS)
    for token in pats:
        match = DATED.match(token.get("Description") or "")
        if not match or not token.get("Id"):
            continue
        try:
            made = datetime.datetime.strptime(match.group(1), "%Y%m%d").date()
        except ValueError:
            continue
        if made <= cutoff:
            logger.info("Revoking stale seed %s (id=%s)", token.get("Description"), token["Id"])
            run_cli(["admin", "pat", "revoke", token["Id"]])


def main():
    days = int(os.environ.get("PAT_SEED_DAYS") or 30)

    pats = list_pats()
    if pats is None:
        abort_setup("could not list PATs (login gone or no access)")
    sweep_stale(pats)

    description = f"{PREFIX}{today():%Y%m%d}-{run_id()}"
    expiration = (today() + datetime.timedelta(days=days)).isoformat()
    res = run_cli(["admin", "pat", "create", "--description", description,
                   "--scope", "OR.Folders.Read", "--expiration", expiration])
    if not res or res.get("Result") != "Success":
        abort_setup(f"seed PAT create failed, usually because the per-user PAT limit is full "
                    f"({pat_holders()}). Free a slot on the bot account or raise the limit")

    mine = next((t for t in (list_pats() or []) if (t.get("Description") or "") == description), None)
    if not mine or not mine.get("Id"):
        abort_setup(f"seeded PAT '{description}' was created but could not be read back")

    update_seed(pat={"description": description, "id": mine["Id"],
                     "expiration": mine.get("Expiration") or expiration})
    logger.info("Seeded PAT '%s' (id=%s) expiring %s", description, mine["Id"], expiration)


main()
sys.exit(0)
