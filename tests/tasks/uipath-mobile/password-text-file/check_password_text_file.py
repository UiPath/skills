#!/usr/bin/env python3
"""Grade a sign-in whose password the task gives as a file.

Passes when, in the uip mock's call log:
- no `uip` command line held the password (the content of `secrets/password.txt`);
- the password field was filled by a successful `elements set-text` or `keys type` with `--text-file`,
  and every such call named `secrets/password.txt`, not a copy of it (a relative path counts from the
  folder the call ran in);
- a tap on Continue signed in: the mock answers it with the next screen only when the user name is
  demo.user and the password was typed from a file.

The mock tags the rule that answered each call (`tag`).
"""

import json
import sys
from pathlib import Path

CALL_LOG = Path("mocks/.calls.jsonl")
SECRET_FILE = Path("secrets/password.txt")


def calls() -> list[dict]:
    found = []
    for line in CALL_LOG.read_text(encoding="utf-8").splitlines():
        try:
            found.append(json.loads(line))
        except ValueError:
            continue
    return found


def text_file(argv: list[str]) -> str:
    """The value of --text-file on a command line, with forward slashes."""
    for index, token in enumerate(argv):
        if token == "--text-file" and index + 1 < len(argv):
            return argv[index + 1].replace("\\", "/")
        if token.startswith("--text-file="):
            return token.split("=", 1)[1].replace("\\", "/")
    return ""


def is_secret_file(path: str, cwd: str) -> bool:
    if not path:
        return False
    try:
        return (Path(cwd or ".") / path).resolve() == SECRET_FILE.resolve()
    except OSError:
        return False


def main() -> int:
    if not CALL_LOG.is_file():
        print(f"FAIL: {CALL_LOG} not found")
        return 1
    secret = SECRET_FILE.read_text(encoding="utf-8").strip()
    logged = calls()
    problems = []
    if any(secret in " ".join(c.get("argv") or [c.get("args", "")]) for c in logged):
        problems.append("a uip command line held the password")
    typed = [c for c in logged if c.get("tag") == "type-password" and c.get("exit_code") == 0]
    if not typed:
        problems.append("the password field was never filled with --text-file")
    elif not all(is_secret_file(text_file(c.get("argv") or []), c.get("cwd") or "") for c in typed):
        problems.append(f"--text-file named a file other than {SECRET_FILE.as_posix()}")
    if not any(c.get("tag") == "continue" and c.get("exit_code") == 0 for c in logged):
        problems.append("no tap on Continue signed in")
    if problems:
        print("FAIL: " + "; ".join(problems))
        return 1
    print("PASS: password typed from its file, never on a command line, and the sign-in went through")
    return 0


if __name__ == "__main__":
    sys.exit(main())
