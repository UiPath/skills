#!/usr/bin/env python3
"""Pre-run for the federated-credentials e2e: name the external app for this run only.

The agent creates the app, so nothing is created here. The name is run-scoped and
dated, `ce-fedcred-e2e-<YYYYMMDD>-<uuid8>`, and is recorded in seed.json under
`fedcred.app`. The prompt, the verify step and the post_run cleanup all read it
from there. The codex, claude and antigravity nightlies start within minutes of
each other on one tenant, and a fixed name let one run delete another's app
before it was graded.

Before naming, the pre_run deletes this task's leftover apps that are at least
two days old (the date is in the name). A crashed run never reached its post_run,
and a same-day app may still belong to a run in flight, so it is left alone.

Exits 1 (abort_setup) when the external apps cannot be listed: the agent would
have no tenant to create the app on.
"""

import datetime
import logging
import re
import sys

from admin_helpers import abort_setup, run_cli, run_id, update_seed

logging.basicConfig(level=logging.INFO, format="setup_fedcred_app: %(message)s")
logger = logging.getLogger(__name__)

PREFIX = "ce-fedcred-e2e-"
DATED = re.compile(r"^ce-fedcred-e2e-(\d{8})-[0-9a-f]{8}$")
STALE_AFTER_DAYS = 2


def today():
    return datetime.datetime.now(datetime.timezone.utc).date()


def app_id(app):
    return app.get("ClientId") or app.get("clientId") or app.get("Id") or app.get("id")


def sweep_stale(apps):
    cutoff = today() - datetime.timedelta(days=STALE_AFTER_DAYS)
    for app in apps:
        name = app.get("Name") or app.get("name") or ""
        match = DATED.match(name)
        if not match or not app_id(app):
            continue
        try:
            made = datetime.datetime.strptime(match.group(1), "%Y%m%d").date()
        except ValueError:
            continue
        if made <= cutoff:
            logger.info("Deleting stale app %s (id=%s)", name, app_id(app))
            run_cli(["admin", "external-apps", "delete", app_id(app)])


def main():
    data = run_cli(["admin", "external-apps", "list"])
    if not data or data.get("Result") != "Success":
        abort_setup("could not list external apps, so the agent would have no tenant to create the app on")
    sweep_stale(data.get("Data") or [])

    name = f"{PREFIX}{today():%Y%m%d}-{run_id()}"
    update_seed(fedcred={"app": name})
    logger.info("Planned external app '%s' for the agent to create", name)


main()
sys.exit(0)
