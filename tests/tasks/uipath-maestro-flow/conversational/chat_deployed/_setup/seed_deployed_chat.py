#!/usr/bin/env python3
"""Deploy a one-exchange chat flow whose reply carries a random token, then
delete the local solution, so the reply exists only on the tenant. The grader
keeps a hash of the reply, never the reply."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

PROJECT = "ChatDesk"
PARENT_FOLDER = "Shared"
VERSION = "1.0.0"
NAME_FILE = Path("DEPLOYMENT.txt")
STATE_FILE = Path("_setup/deployment.json")

FLOW_SOURCE = """import {{ flow, conversationTrigger, waitForMessage, sendMessage, out }} from '@uipath/maestro-builder-sdk';

export default flow('chat-desk')
  .name('{project}')
  .version('{version}')
  .trigger(conversationTrigger())
  .step('listen', waitForMessage({{ conversationId: out('start', 'conversationId') }}))
  .step('reply', sendMessage({{
    conversationId: out('start', 'conversationId'),
    exchangeId: out('listen', 'conversationContext.latestExchangeId'),
    content: '{reply}',
    endExchange: true,
  }}))
  .build();
"""


def _uip(*args: str, cwd: str = ".") -> dict:
    result = subprocess.run(["uip", *args, "--output", "json"], cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"seed: uip {' '.join(args)} failed: {result.stdout}{result.stderr}")
    start = result.stdout.find("{")
    return json.loads(result.stdout[start:]) if start >= 0 else {}


def main() -> None:
    token = uuid.uuid4().hex
    name = f"ChatRun{token[:8]}"
    reply = f"Desk token {token[8:20]}."
    project_dir = Path(name) / PROJECT
    state = {"name": name, "version": VERSION}
    STATE_FILE.write_text(json.dumps(state))

    _uip("solution", "init", name)
    _uip("maestro", "flow", "init", PROJECT, cwd=name)

    source = project_dir / ".flow-sdk" / f"{PROJECT}.flow.ts"
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text(FLOW_SOURCE.format(project=PROJECT, version=VERSION, reply=reply))

    _uip("maestro", "flow", "compile", str(source), "-o", str(project_dir / f"{PROJECT}.flow"))
    _uip("maestro", "flow", "validate", str(project_dir / f"{PROJECT}.flow"))

    packed = _uip("solution", "pack", name, "_pack")
    _uip("solution", "publish", packed["Data"]["Packages"])
    _uip(
        "solution", "deploy", "run",
        "-n", name, "--package-name", name, "--package-version", VERSION,
        "--folder-name", name, "--parent-folder-path", PARENT_FOLDER,
    )

    shutil.rmtree(name)
    shutil.rmtree("_pack")

    NAME_FILE.write_text(f"{name}\n")
    state["reply_sha256"] = hashlib.sha256(reply.encode()).hexdigest()
    STATE_FILE.write_text(json.dumps(state))
    print(f"seed: deployed {name} to {PARENT_FOLDER}/{name}")


if __name__ == "__main__":
    main()
