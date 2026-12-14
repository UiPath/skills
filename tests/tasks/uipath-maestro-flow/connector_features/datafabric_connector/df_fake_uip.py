"""A stand-in `uip` for the checker tests: answers the three calls the checkers make."""
import json
import os
import stat
import sys
from pathlib import Path

SCRIPT = """#!{python}
import json, sys
cfg = json.load(open({cfg!r}))
args = sys.argv[1:]
if args[:3] == ["or", "folders", "get"]:
    out = {{"Result": "Success", "Data": {{"Key": cfg["folderKey"]}}}}
elif args[:3] == ["df", "entities", "list"]:
    out = {{"Result": "Success", "Data": cfg["entities"]}}
elif args[:3] == ["maestro", "flow", "validate"]:
    out = {{"Result": "Success" if cfg["validate"] else "Failure", "Message": "bad flow"}}
else:
    sys.exit("unexpected: " + " ".join(args))
print(json.dumps(out))
"""


def install(tmp_path: Path, folder_key: str, entities: list[dict], validate: bool = True) -> dict[str, str]:
    """Write the fake `uip` under tmp_path and return an env that finds it first."""
    bin_dir = tmp_path / "fakebin"
    bin_dir.mkdir()
    cfg = tmp_path / "fake_uip.json"
    cfg.write_text(json.dumps({"folderKey": folder_key, "entities": entities, "validate": validate}))
    uip = bin_dir / "uip"
    uip.write_text(SCRIPT.format(python=sys.executable, cfg=str(cfg)))
    uip.chmod(uip.stat().st_mode | stat.S_IXUSR)
    return {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
