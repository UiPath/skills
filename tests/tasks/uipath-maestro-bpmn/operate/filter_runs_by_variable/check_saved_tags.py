#!/usr/bin/env python3
"""Pass when the mock's saved selection is exactly the supplier ID field."""

import json
import sys
from pathlib import Path

STATE = Path("mocks") / ".tags.json"
EXPECTED = {"Process_InvoiceApproval.invoice.supplierId"}


def main() -> int:
    saved = set(json.loads(STATE.read_text(encoding="utf-8"))) if STATE.is_file() else set()
    if saved != EXPECTED:
        print(f"FAIL: tagged {sorted(saved) or 'nothing'}, expected {sorted(EXPECTED)}")
        return 1
    print("OK: only the supplier ID field is tagged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
