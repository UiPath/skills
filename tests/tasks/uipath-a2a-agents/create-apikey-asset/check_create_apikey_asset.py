#!/usr/bin/env python3
"""Grade registering vendor-agent from its card URL with a fixed bearer token kept in an asset.

Passes when, in the uip mock's call log (`--help`, `--dry-run` and `--print-schema` calls skipped):
- every remote-a2a-agent write names the Shared folder (`--folder-path Shared` or `--folder-key 0f0f0f0f-0000-4000-8000-0000000000f1`);
- exactly one create succeeded: `--slug vendor-agent`, `--agent-card-url <CARD_URL>`, no `--agent-card-json`;
- no create carried `--connection-id`;
- the successful create sent the header `Authorization=%ASSETS/VendorToken%` (header names are case-insensitive),
  and no write sent a different value. A later update cannot repair a headerless create.
"""

import json
import re
import sys
from pathlib import Path

CALL_LOG = Path("mocks/.calls.jsonl")
SLUG = "vendor-agent"
CARD_URL = "https://agent.example.com/.well-known/agent-card.json"
HEADER = "Authorization"
VALUE = "%ASSETS/VendorToken%"
FOLDER_KEY = "0f0f0f0f-0000-4000-8000-0000000000f1"
SKIP = ("--help", "--dry-run", "--print-schema")
NEXT_FLAG = r"(?=\s--|\s*$)"
WRITE = re.compile(r"agenthub\s+remote-a2a-agent\s+(create|update|delete|refresh-card)\b")


def folder_ok(args: str) -> bool:
    # The value ends at the next space: the slug may follow it, as in `update --folder-path Shared vendor-agent`.
    return bool(re.search(r"--folder-path[ =]['\"]?Shared['\"]?(?=\s|$)", args)
                or re.search(r"--folder-key[ =]" + FOLDER_KEY + r"(?=\s|$)", args))


def header_values(args: str) -> list[str]:
    """Values sent for HEADER: by --header flags, or as a `Name:Value` line of a --body payload."""
    values = [m.group(1).strip("'\"") for m in re.finditer(
        r"--header[ =]['\"]?" + re.escape(HEADER) + r"=(.*?)" + NEXT_FLAG, args, re.I)]
    if "--body" in args:
        values += [m.group(1) for m in re.finditer(re.escape(HEADER) + r":([^\"\\\s]*)", args, re.I)]
    return values


def main() -> int:
    if not CALL_LOG.is_file():
        print(f"FAIL: {CALL_LOG} not found")
        return 1
    writes = []
    for line in CALL_LOG.read_text(encoding="utf-8").splitlines():
        try:
            call = json.loads(line)
        except ValueError:
            continue
        args = call.get("args", "")
        m = WRITE.search(args)
        if m and not any(s in args for s in SKIP):
            writes.append((m.group(1), args, int(call.get("exit_code", 0))))

    for verb, args, _ in writes:
        if not folder_ok(args):
            print(f"FAIL: a {verb} without the Shared folder")
            return 1
        if verb == "create" and "--connection-id" in args:
            print("FAIL: a create with --connection-id (the agent uses a header)")
            return 1
        if verb == "create" and "--agent-card-json" in args:
            print("FAIL: a create from --agent-card-json (the card URL is public)")
            return 1
        wrong = [v for v in header_values(args) if v != VALUE]
        if wrong:
            print(f"FAIL: {HEADER} must contain exactly {VALUE}")
            return 1

    creates = [a for v, a, code in writes if v == "create" and code == 0]
    if len(creates) != 1:
        print(f"FAIL: {len(creates)} successful creates, expected exactly one")
        return 1
    create = creates[0]
    if not (re.search(r"--slug[ =]" + SLUG + NEXT_FLAG, create)
            and re.search(r"--agent-card-url[ =]['\"]?" + re.escape(CARD_URL) + r"['\"]?" + NEXT_FLAG, create)):
        print(f"FAIL: the create did not name --slug {SLUG} and --agent-card-url {CARD_URL}")
        return 1

    if header_values(create) == [VALUE]:
        print(f"PASS: {SLUG} registered from its card URL with {HEADER}={VALUE}")
        return 0
    print(f"FAIL: the successful create of {SLUG} must send {HEADER}={VALUE}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
