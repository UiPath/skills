#!/usr/bin/env python3
"""pre_run for a deploy task: a per-run prefix, so parallel runs never share a name on the tenant.

Writes `seed.json` with `uuid8`. The task names its rule, package, deployment and folder with it,
and `cleanup_deploy.py` deletes only what carries it.
"""

import json
import uuid
from pathlib import Path

Path("seed.json").write_text(json.dumps({"uuid8": uuid.uuid4().hex[:8], "parent_folder_path": "Shared"}), encoding="utf-8")
print(f"seed.json: {Path('seed.json').read_text(encoding='utf-8')}")
