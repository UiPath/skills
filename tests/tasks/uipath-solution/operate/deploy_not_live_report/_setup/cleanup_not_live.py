#!/usr/bin/env python3
"""post_run: remove the run's deployment and package. Best-effort, exits 0."""
import json
import os
import subprocess


def uip(*args):
    subprocess.run(["uip", *args, "--output", "json"], capture_output=True, text=True, timeout=600)


if os.path.exists("seed.json"):
    uuid8 = json.load(open("seed.json"))["uuid8"]
    deployment = f"notlive-{uuid8}"
    uip("solution", "deploy", "uninstall", deployment, "--yes", "--force")
    uip("solution", "deploy", "delete", deployment, "--yes")
    uip("solution", "packages", "delete", f"NotLive{uuid8}", "1.0.0", "--yes")
