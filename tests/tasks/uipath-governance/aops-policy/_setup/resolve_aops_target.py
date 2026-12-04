#!/usr/bin/env python3
"""Pre-run step that records the run's target product in seed.json.

Writes {"target": {"product", "licenseType"}}: the E2E product and license type
when the ring has them, else AITrustLayer with a license type that the ring
pairs with it (see seed_aops_target in gov_helpers.py). Use it in a scenario
that seeds no policy but whose prompt names the product. setup_aops_policy.py
records the same entry, so a scenario that seeds a policy does not need it.

Always exits 0: without the entry, the prompt points at a missing field and the
scenario's own check fails, rather than passing for free.
"""

import logging
import sys

from gov_helpers import seed_aops_target

logging.basicConfig(level=logging.INFO, format="resolve_aops_target: %(message)s")
logger = logging.getLogger(__name__)

target = seed_aops_target()
if target:
    logger.info("Target product %s, license type %s", target["product"], target["licenseType"])
else:
    logger.warning("Could not resolve the target product — seed.json has no target entry")
sys.exit(0)
