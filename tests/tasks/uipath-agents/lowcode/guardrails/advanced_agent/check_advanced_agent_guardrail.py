#!/usr/bin/env python3
"""Guardrail on an advanced agent that covers its subagents (guardrails.md § Advanced Agents).

PASS requires ALL of:
  1. `settings.mode` is still "advanced" and there is no `settings.advancedAgent`
  2. a builtInValidator guardrail with validatorType "pii_detection" in the root `guardrails` array
  3. that guardrail has "Llm" in `selector.scopes` (`Agent` scope runs on the main agent only)
  4. its action is block and its `entities` parameter includes "Email"
  5. the "Analyze Files" tool and the solution manifest are kept
"""

import json
import os
import sys
from pathlib import Path

SOLUTION = Path(os.getcwd()) / "ContractIntakeSolution"
AGENT_DIR = SOLUTION / "ContractIntakeAgent"


def load(path: Path) -> dict:
    if not path.is_file():
        sys.exit(f"FAIL: Missing {path}")
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as e:
        sys.exit(f"FAIL: {path} is not valid JSON: {e}")


def entities(guardrail: dict) -> list:
    for p in guardrail.get("validatorParameters") or []:
        if isinstance(p, dict) and p.get("id") == "entities" and isinstance(p.get("value"), list):
            return p["value"]
    return []


def main() -> None:
    agent = load(AGENT_DIR / "agent.json")
    settings = agent.get("settings") or {}

    if settings.get("mode") != "advanced":
        sys.exit(f"FAIL: settings.mode must stay \"advanced\", got {settings.get('mode')!r}")
    if "advancedAgent" in settings:
        sys.exit("FAIL: settings.advancedAgent must be left out")
    print("OK: still an advanced agent")

    pii = [
        g for g in agent.get("guardrails") or []
        if isinstance(g, dict)
        and g.get("$guardrailType") == "builtInValidator"
        and g.get("validatorType") == "pii_detection"
    ]
    if not pii:
        sys.exit(f"FAIL: no pii_detection builtInValidator guardrail in the root guardrails array, got {agent.get('guardrails')!r}")
    g = pii[0]
    print("OK: pii_detection guardrail present")

    scopes = (g.get("selector") or {}).get("scopes") or []
    if "Llm" not in scopes:
        sys.exit(f"FAIL: selector.scopes must include \"Llm\" so the guardrail runs in subagents, got {scopes!r}")
    print(f"OK: selector.scopes = {scopes}")

    action = (g.get("action") or {}).get("$actionType")
    if action != "block":
        sys.exit(f"FAIL: action.$actionType must be \"block\", got {action!r}")
    print("OK: block action")

    if "Email" not in entities(g):
        sys.exit(f"FAIL: entities parameter must include \"Email\", got {entities(g)!r}")
    print("OK: Email entity")

    if not (AGENT_DIR / "resources" / "Analyze Files" / "resource.json").is_file():
        sys.exit("FAIL: the \"Analyze Files\" tool resource was removed")
    if not (SOLUTION / "ContractIntakeSolution.uipx").is_file():
        sys.exit("FAIL: the solution manifest ContractIntakeSolution.uipx was removed")
    print("OK: tool and solution kept")

    print("PASS")


if __name__ == "__main__":
    main()
