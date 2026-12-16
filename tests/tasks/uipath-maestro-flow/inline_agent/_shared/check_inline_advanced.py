#!/usr/bin/env python3
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

FLOW_PROJECT = Path(os.getcwd()) / "InvoiceReaderSol" / "InvoiceReaderFlow"


def main() -> None:
    from _shared.inline_wiring import (
        find_autonomous_agent_node,
        load_json,
        main_flow_path,
        resolve_inline_agent_dir,
    )

    flow_path = main_flow_path(FLOW_PROJECT / "InvoiceReaderFlow.flow")
    flow = load_json(flow_path)
    agent_dir = resolve_inline_agent_dir(flow_path, find_autonomous_agent_node(flow))
    path = agent_dir / "agent.json"
    agent = load_json(path)
    settings = agent.get("settings") or {}

    if settings.get("mode") != "advanced":
        sys.exit(f"FAIL: {path} settings.mode must be 'advanced', got {settings.get('mode')!r}")
    print("OK: advanced mode")

    if "advancedAgent" in settings:
        sys.exit(f"FAIL: {path} settings.advancedAgent must be left out")
    print("OK: no advancedAgent")

    if agent.get("guardrails"):
        sys.exit("FAIL: advanced agents must not have guardrails")
    print("OK: no guardrails")


if __name__ == "__main__":
    main()
