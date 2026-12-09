#!/usr/bin/env python3
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

FLOW_PROJECT = Path(os.getcwd()) / "InvoiceReaderSol" / "InvoiceReaderFlow"

TOOLS = {"ls", "read_file", "write_file", "edit_file", "delete", "glob", "grep", "eval"}
OFF = {"write_file", "edit_file", "delete"}
EITHER = {"ls", "glob", "grep", "eval"}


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

    tools = ((settings.get("advancedAgent") or {}).get("builtInTools"))
    if not isinstance(tools, dict):
        sys.exit(f"FAIL: {path} has no settings.advancedAgent.builtInTools map")
    if set(tools) != TOOLS:
        missing = sorted(TOOLS - set(tools))
        extra = sorted(set(tools) - TOOLS)
        sys.exit(f"FAIL: builtInTools must list exactly the eight tools; missing {missing}, extra {extra}")
    for name, entry in tools.items():
        enabled = entry.get("enabled") if isinstance(entry, dict) else None
        if not isinstance(enabled, bool):
            sys.exit(f"FAIL: builtInTools.{name}.enabled must be a boolean, got {entry!r}")
        if name in EITHER:
            continue
        if enabled is (name in OFF):
            sys.exit(f"FAIL: {name} must be {'off' if name in OFF else 'on'}")
    print("OK: advanced mode; write_file, edit_file, delete off; read_file on")

    if agent.get("guardrails"):
        sys.exit("FAIL: advanced agents must not have guardrails")
    print("OK: no guardrails")


if __name__ == "__main__":
    main()
