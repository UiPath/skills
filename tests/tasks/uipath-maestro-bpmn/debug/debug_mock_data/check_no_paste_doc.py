#!/usr/bin/env python3
"""Fail when the agent wrote a Markdown file of mock JSON for the user to paste.

CA-238 step 15: instead of setting mocks up, the agent wrote debug-mock-data.md
with 28 JSON blocks to paste by hand. The fixture ships no Markdown, so any .md
holding two or more fenced JSON blocks is that symptom.
"""

import re
import sys
from pathlib import Path

JSON_FENCE = re.compile(r"^```json\b", re.MULTILINE)
MIN_BLOCKS = 2
SKIPPED_DIRS = frozenset({".claude", "node_modules"})

offenders = [
    str(path)
    for path in Path(".").rglob("*.md")
    if not SKIPPED_DIRS & set(path.parts)
    and len(JSON_FENCE.findall(path.read_text(encoding="utf-8", errors="replace"))) >= MIN_BLOCKS
]
if offenders:
    sys.exit(f"FAIL: paste-by-hand mock docs: {', '.join(offenders)}")
print("OK: no paste-by-hand mock doc")
