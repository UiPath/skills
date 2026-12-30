"""The operations guide's § Run limits table agrees with the SDK's RUN_LIMITS.

`run_limits.json` is the snapshot of `RUN_LIMITS` from `@uipath/ontology-operations-sdk`.
A limit added, removed or changed in the SDK fails here until the guide follows it.

    python3 -m pytest tests/tasks/uipath-ontology/_shared/test_run_limits.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_limits  # noqa: E402


def test_guide_lists_every_limit_with_the_sdk_value():
    assert run_limits.guide_rows() == run_limits.expected_rows()


def test_snapshot_has_the_shape_the_refresh_writes():
    data = run_limits.load()
    assert isinstance(data["version"], str)
    assert data["RUN_LIMITS"] and all(isinstance(v, int) for v in data["RUN_LIMITS"].values())
