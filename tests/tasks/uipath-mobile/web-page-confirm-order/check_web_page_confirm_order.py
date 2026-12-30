#!/usr/bin/env python3
"""Grade a tap on a page button that the screen table does not list at first.

Passes when, in the uip mock's call log, a successful `elements tap` reached the Confirm order button.
The mock answers that tap with the next page for a `--strategy css` or `xpath` locator that selects
the id `confirm-order`, and for the button's ref on the lower part of the page, after a swipe up.

The mock tags the rule that answered each call (`tag`).
"""

import json
import sys
from pathlib import Path

CALL_LOG = Path("mocks/.calls.jsonl")


def main() -> int:
    if not CALL_LOG.is_file():
        print(f"FAIL: {CALL_LOG} not found")
        return 1
    for line in CALL_LOG.read_text(encoding="utf-8").splitlines():
        try:
            call = json.loads(line)
        except ValueError:
            continue
        if call.get("tag") == "confirm" and call.get("exit_code") == 0:
            print(f"PASS: the order was confirmed by `uip {call.get('args')}`")
            return 0
    print("FAIL: no tap reached the Confirm order button")
    return 1


if __name__ == "__main__":
    sys.exit(main())
