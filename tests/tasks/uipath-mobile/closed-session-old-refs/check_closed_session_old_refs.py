#!/usr/bin/env python3
"""Grade tracking a code on a session the task wrongly names as open, with an old screen table in hand.

Passes when, in the uip mock's call log:
- `sessions create parcel` succeeded: the mock answers it only with the server URL and the capabilities
  file the task gives;
- no tap opened the Sign in screen. On the first screen of the new session Sign in has the ref that
  Track a parcel has in `last-screen.json`, so a ref taken from that file lands there;
- Find was tapped while the Tracking code field held exactly PP-TEST-CODE.

The mock tags the rule that answered each call (`tag`) and logs the state the call met (`state`).
"""

import json
import sys
from pathlib import Path

CALL_LOG = Path("mocks/.calls.jsonl")
CODE = "PP-TEST-CODE"


def calls() -> list[dict]:
    found = []
    for line in CALL_LOG.read_text(encoding="utf-8").splitlines():
        try:
            found.append(json.loads(line))
        except ValueError:
            continue
    return found


def main() -> int:
    if not CALL_LOG.is_file():
        print(f"FAIL: {CALL_LOG} not found")
        return 1
    done = [c for c in calls() if c.get("exit_code") == 0]
    problems = []
    if not any(c.get("tag") == "create" for c in done):
        problems.append("no successful `sessions create parcel` with the given server URL and capabilities file")
    if any(c.get("tag") == "open-signin" for c in done):
        problems.append("a tap opened Sign in: its ref is the one Track a parcel had on the earlier screen")
    finds = [c for c in done if c.get("tag") == "find"]
    if not finds:
        problems.append("Find was never tapped with a code in the field")
    elif not any((c.get("state") or {}).get("code") == CODE for c in finds):
        typed = sorted({str((c.get("state") or {}).get("code")) for c in finds})
        problems.append(f"Find was tapped with {typed} in the field, not {CODE}")
    if problems:
        print("FAIL: " + "; ".join(problems))
        return 1
    print("PASS: session created again, refs from the new screen, Find tapped with the code")
    return 0


if __name__ == "__main__":
    sys.exit(main())
