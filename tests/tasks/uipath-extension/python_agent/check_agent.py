"""Check the existing graph and the identity of the adopted agent."""

import json
import subprocess
import sys
import tomllib
from pathlib import Path

root = Path("echo")
for name in ("main.py", "langgraph.json"):
    if (root / name).read_bytes() != (Path(__file__).parent / "_setup" / name).read_bytes():
        sys.exit(f"changed the existing graph in {name}")

project = tomllib.loads((root / "pyproject.toml").read_text())["project"]
if project["name"] != "uipath-extensions.acme.echo" or project["version"] != "0.1.0":
    sys.exit("expected acme.echo at the existing version")
entries = json.loads((root / "entry-points.json").read_text())["entryPoints"]
if [entry["type"] for entry in entries] != ["agent"] or (root / "fixtures").exists():
    sys.exit("expected a single agent without function fixtures")
if json.loads((root / "uipath-extensions.json").read_text())["license"] != "MIT":
    sys.exit("expected the requested MIT license")
subprocess.run(["uv", "lock", "--check", "--offline"], cwd=root, check=True, timeout=20)
