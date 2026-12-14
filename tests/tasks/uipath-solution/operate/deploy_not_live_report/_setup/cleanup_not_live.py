#!/usr/bin/env python3
"""post_run: remove the run's deployment and package. Best-effort, exits 0."""
import glob
import json
import os
import subprocess


def uip(*args):
    subprocess.run(["uip", *args, "--output", "json"], capture_output=True, text=True, timeout=240)


if os.path.exists("seed.json"):
    uuid8 = json.load(open("seed.json"))["uuid8"]
    deployment = f"notlive-{uuid8}"
    uip("solution", "deploy", "uninstall", deployment, "--yes", "--force")
    uip("solution", "deploy", "delete", deployment, "--yes")
    names = {f"NotLive{uuid8}"} | {os.path.splitext(os.path.basename(p))[0] for p in glob.glob("**/*.uipx", recursive=True)}
    for name in names:
        uip("solution", "packages", "delete", name, "1.0.0", "--yes")
