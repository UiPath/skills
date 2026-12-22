#!/usr/bin/env python3
"""Advanced agent with a guardrail (agent-definition.md and guardrails.md § Advanced Agents).

PASS requires ALL of:
  1. `settings.mode` == "advanced"
  2. no `settings.advancedAgent`
  3. a builtInValidator guardrail with validatorType "pii_detection" in the root `guardrails` array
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

    guardrails = agent.get("guardrails")
    if not isinstance(guardrails, list) or not any(
        isinstance(g, dict)
        and g.get("$guardrailType") == "builtInValidator"
        and g.get("validatorType") == "pii_detection"
        for g in guardrails
    ):
        sys.exit(f"FAIL: no pii_detection builtInValidator guardrail in the root guardrails array, got {guardrails!r}")
    print("OK: pii_detection guardrail on the advanced agent")

    print("PASS")


if __name__ == "__main__":
    main()
