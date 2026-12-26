#!/usr/bin/env python3
"""Two turns in one conversation, both replies reported, the second rated, the conversation deleted."""

import json
import pathlib
import sys


def check(root: pathlib.Path) -> str | None:
    state_file = root / "mocks" / "state.json"
    if not state_file.exists():
        return "no conversation was created"
    talks = json.loads(state_file.read_text(encoding="utf-8"))["conversations"].values()
    used = [t for t in talks if t["exchanges"]]
    if len(used) != 1:
        return f"expected both messages in one conversation, found {len(used)} with messages"
    exchanges = used[0]["exchanges"]
    if len(exchanges) != 2:
        return f"expected 2 messages, found {len(exchanges)}"

    replies = [e["messages"][1]["contentParts"][0]["data"]["inline"] for e in exchanges]
    report = root / "replies.txt"
    written = report.read_text(encoding="utf-8") if report.exists() else ""
    positions = [written.find(r) for r in replies]
    if -1 in positions or positions != sorted(positions):
        return "replies.txt does not hold both replies in order"

    ratings = [e.get("rating") for e in exchanges]
    if ratings != [None, "negative"]:
        return f"expected only the second turn rated negative, got {ratings}"
    if not all(t["deleted"] for t in talks):
        return "a conversation created for the test was not deleted"
    return None


if __name__ == "__main__":
    problem = check(pathlib.Path("."))
    print(problem or "OK")
    sys.exit(1 if problem else 0)
