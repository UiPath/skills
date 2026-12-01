#!/usr/bin/env python3
"""Delete Studio Web solutions uploaded by ``uip maestro bpmn debug`` during a task.

Wired in via ``post_run`` in BPMN e2e task YAMLs. Runs from the sandbox CWD
after evaluation completes; finds every ``.uipx`` file under it (or under
``--under <dir>``), reads ``SolutionId``, and best-effort deletes each via
``uip solution delete``. ``.uipx`` files without a ``SolutionId`` are skipped.

Cleanup policy is controlled by the ``BPMN_E2E_CLEANUP`` env var:

* ``always`` (default) — delete regardless of outcome. Use in CI.
* ``never`` — delete nothing. Use only when someone has asked for the Alpha
  link, so the solution stays available for manual inspection; whoever asked
  then owns deleting it.

Ported from ``uipath-maestro-flow/_setup/cleanup_solutions.py`` rather than
imported: each suite ships its own copy (see the loader comments in the
task checkers), so cross-suite imports are deliberately not done here.

Best-effort: failures here never affect pass/fail (post_run results are
informational only), so this script always exits 0.
"""

from __future__ import annotations

import argparse
import glob
import json
import logging
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from uip_auth import AuthExpired, grader_env  # noqa: E402

logging.basicConfig(level=logging.INFO, format="cleanup_solutions: %(message)s")
logger = logging.getLogger(__name__)


def _resolve_policy() -> str:
    policy = os.environ.get("BPMN_E2E_CLEANUP", "always").lower()
    if policy not in ("always", "never"):
        logger.warning(
            "BPMN_E2E_CLEANUP=%r is invalid (expected always|never); treating as 'always'",
            policy,
        )
        return "always"
    return policy


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Delete Studio Web solutions a BPMN task uploaded.")
    parser.add_argument(
        "--under",
        help="only read .uipx files under this directory: a grader's own run dir, so a "
        "manifest elsewhere in the agent's workspace is never deleted. A symlinked root "
        "reads nothing, and links below it are not followed",
    )
    args = parser.parse_args(argv)
    if args.under:
        if os.path.islink(args.under) or not os.path.isdir(args.under):
            logger.info("%s is not a real directory; nothing to do.", args.under)
            return 0
        paths = [
            os.path.join(folder, name)
            for folder, _dirs, names in os.walk(args.under)
            for name in names
            if name.endswith(".uipx") and not os.path.islink(os.path.join(folder, name))
        ]
    else:
        paths = glob.glob("**/*.uipx", recursive=True)
    if not paths:
        logger.info("no .uipx files under %s; nothing to do.", args.under or "cwd")
        return 0

    policy = _resolve_policy()
    deleted: list[str] = []
    preserved: list[str] = []
    skipped: list[str] = []
    not_uploaded: list[str] = []
    failed: list[str] = []

    for path in paths:
        try:
            with open(path) as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            logger.warning("could not read %s: %s", path, e)
            skipped.append(path)
            continue

        sid = data.get("SolutionId")
        if not sid:
            logger.info("no SolutionId in %s, skipping", path)
            skipped.append(path)
            continue

        if policy == "never":
            logger.info(
                "BPMN_E2E_CLEANUP=never; preserving %s (delete later with: uip solution delete %s)",
                sid,
                sid,
            )
            preserved.append(sid)
            continue

        try:
            env = grader_env()
        except AuthExpired as e:
            logger.warning("cannot delete %s: %s", sid, e)
            failed.append(sid)
            continue
        r = subprocess.run(
            ["uip", "solution", "delete", sid, "--yes", "--output", "json"],
            capture_output=True,
            text=True,
            timeout=60,
            env=env,
        )
        if r.returncode == 0:
            logger.info("deleted %s (from %s)", sid, path)
            deleted.append(sid)
            continue

        # `uip solution delete` writes its envelope to stdout (including
        # failures); stderr is empty. Parse the envelope to surface the real
        # reason and to distinguish "never uploaded" from genuine failures.
        envelope_msg = ""
        try:
            envelope = json.loads(r.stdout or "{}")
            envelope_msg = envelope.get("Message", "") or ""
        except json.JSONDecodeError:
            envelope_msg = (r.stdout or "").strip()

        if "404" in envelope_msg or "Not Found" in envelope_msg:
            # Solution never registered in Studio Web — `.uipx` carries a
            # locally-generated SolutionId from `solution init`, and tasks
            # that don't `upload`/`flow debug` leave it unregistered.
            # Nothing to clean up server-side.
            logger.info("solution %s not uploaded (from %s); nothing to clean up", sid, path)
            not_uploaded.append(sid)
        else:
            logger.warning(
                "failed to delete %s (exit %d): %s",
                sid,
                r.returncode,
                (envelope_msg or r.stderr.strip())[:300],
            )
            failed.append(sid)

    logger.info(
        "summary policy=%s deleted=%d preserved=%d skipped=%d not_uploaded=%d failed=%d",
        policy,
        len(deleted),
        len(preserved),
        len(skipped),
        len(not_uploaded),
        len(failed),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
