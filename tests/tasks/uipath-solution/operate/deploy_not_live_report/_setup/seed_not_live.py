#!/usr/bin/env python3
"""pre_run: write seed.json with a per-run suffix."""
import json
import uuid

json.dump({"uuid8": uuid.uuid4().hex[:8]}, open("seed.json", "w"))
