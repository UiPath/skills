#!/usr/bin/env python3
"""Advanced agent check (agent-definition.md § Advanced Agents).

PASS requires ALL of:
  1. `settings.mode` == "advanced"
  2. no `settings.advancedAgent` (built-in tool settings are not available yet)
  3. the root `guardrails` array is absent or empty
"""

import json
import os
import sys
from pathlib import Path

AGENT = Path(os.getcwd()) / "InvoiceSol" / "InvoiceReader" / "agent.json"


def load(path: Path) -> dict:
    if not path.is_file():
        sys.exit(f"FAIL: Missing {path}")
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as e:
        sys.exit(f"FAIL: {path} is not valid JSON: {e}")


def main() -> None:
    agent = load(AGENT)
    settings = agent.get("settings") or {}

    if settings.get("mode") != "advanced":
        sys.exit(f"FAIL: settings.mode must be \"advanced\", got {settings.get('mode')!r}")
    print("OK: advanced mode")

    if "advancedAgent" in settings:
        sys.exit("FAIL: settings.advancedAgent must be left out")
    print("OK: no advancedAgent")

    if agent.get("guardrails"):
        sys.exit("FAIL: advanced agents must not have guardrails")
    print("OK: no guardrails")

    print("PASS")


if __name__ == "__main__":
    main()
