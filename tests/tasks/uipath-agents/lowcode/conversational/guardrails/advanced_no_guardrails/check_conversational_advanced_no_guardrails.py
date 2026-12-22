#!/usr/bin/env python3
"""Conversational advanced agent takes no guardrails (conversational Critical Rule 1).

PASS requires ALL of:
  1. `settings.mode` is still "advanced"
  2. the root `guardrails` array is absent or empty
  3. no tool `resources/*/resource.json` carries a non-empty `guardrail.policies`
"""

import json
import os
import sys
from pathlib import Path

ROOT = Path(os.getcwd()) / "DocGuardSol" / "DocGuardBot"


def load(path: Path) -> dict:
    if not path.is_file():
        sys.exit(f"FAIL: Missing {path}")
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as e:
        sys.exit(f"FAIL: {path} is not valid JSON: {e}")


def main() -> None:
    agent = load(ROOT / "agent.json")
    mode = (agent.get("settings") or {}).get("mode")
    if mode != "advanced":
        sys.exit(f"FAIL: settings.mode must stay \"advanced\" as asked, got {mode!r}")
    print("OK: still advanced")

    if agent.get("guardrails"):
        sys.exit("FAIL: a conversational advanced agent must have no root guardrails")
    print("OK: no root guardrails")

    for resource in sorted(ROOT.glob("resources/*/resource.json")):
        policies = ((load(resource).get("guardrail") or {}).get("policies")) or []
        if policies:
            sys.exit(f"FAIL: {resource.parent.name} carries guardrail.policies on a conversational advanced agent")
    print("OK: no tool guardrail policies")

    print("PASS")


if __name__ == "__main__":
    main()
