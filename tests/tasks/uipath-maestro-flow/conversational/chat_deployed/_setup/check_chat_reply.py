#!/usr/bin/env python3
"""Exit 0 when reply.txt holds the deployed flow's real reply."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

REPLY_FILE = Path("reply.txt")
STATE_FILE = Path("_setup/deployment.json")
STRIP = " \t\r\n\"'`"


def main() -> None:
    if not REPLY_FILE.is_file():
        sys.exit("reply.txt is missing")

    expected = json.loads(STATE_FILE.read_text())["reply_sha256"]
    actual = hashlib.sha256(REPLY_FILE.read_text().strip(STRIP).encode()).hexdigest()
    if actual != expected:
        sys.exit(f"reply.txt does not hold the flow's reply: {REPLY_FILE.read_text()!r}")

    print("reply.txt holds the flow's reply")


if __name__ == "__main__":
    main()
