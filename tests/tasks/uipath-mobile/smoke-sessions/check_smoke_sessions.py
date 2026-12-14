#!/usr/bin/env python3
"""Check that the installed `uip` has every `uip mobile` command the uipath-mobile skill names.

Passes when `uip mobile <group> <command> --help` exits 0 for each command of COMMANDS and prints its usage
line. Runs the real CLI; needs no device and no Appium server. COMMANDS is the command table of the skill's
SKILL.md: change both together.
"""

import subprocess
import sys

COMMANDS = {
    "sessions": ["create", "get", "list", "delete"],
    "screens": ["get"],
    "elements": ["tap", "set-text", "clear", "get", "list"],
    "keys": ["type", "press", "hide-keyboard"],
    "gestures": ["swipe"],
    "links": ["open"],
    "apps": ["activate", "terminate"],
    "contexts": ["list", "switch"],
    "traces": ["start", "checkpoint", "finish"],
}


def main() -> int:
    missing = []
    for group, commands in COMMANDS.items():
        for command in commands:
            try:
                done = subprocess.run(["uip", "mobile", group, command, "--help"], capture_output=True, text=True, timeout=60)
            except (OSError, subprocess.TimeoutExpired) as error:
                missing.append(f"{group} {command}: {error}")
                continue
            if done.returncode != 0 or f"{group} {command}" not in done.stdout:
                missing.append(f"{group} {command}: exit {done.returncode}")
    if missing:
        print("FAIL: `uip mobile` commands the skill names that this CLI does not have:")
        for line in missing:
            print(f"  {line}")
        return 1
    print(f"PASS: all {sum(len(c) for c in COMMANDS.values())} `uip mobile` commands answer --help")
    return 0


if __name__ == "__main__":
    sys.exit(main())
