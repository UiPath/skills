#!/usr/bin/env python3
"""TEST ONLY: one or more steps use the resource, all from its folder, and are given something to work on.

A loop's item and a fixed value (one step per city) count as much as a variable; check_resources.py takes a variable only.
Usage: check_uses.py <Name> "<activity type>=<name> (<folder>)" ...
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.bpmn_check import fail, parse_bpmn, root_bindings  # noqa: E402
from _shared.check_resources import FOLDERS, NAMES, types, values  # noqa: E402
from _shared.unwired import _q, label, steps  # noqa: E402

path, root = parse_bpmn(sys.argv[1])
bindings, wrong = root_bindings(root), []
for rule in sys.argv[2:]:
    kind, name, folder = re.fullmatch(r"([\w.|]+)=(.+?)\s+\(([^()]+)\)", rule).groups()
    using = [s for s in steps(root) if any(re.search(kind, t) for t in types(s)) and name.lower() in values(s, bindings, NAMES)]
    if not using:
        wrong.append(f"no step uses {name}")
    for s in using:
        texts = [(i.get("value") or i.text or "") for i in s.iter(_q("uipath:input")) if i.get("name") not in NAMES | FOLDERS]
        if folder.lower() not in values(s, bindings, FOLDERS):
            wrong.append(f"{label(s)!r} does not take {name} from the folder {folder}")
        elif not any(re.search(r"vars\.|iterator|:\s*\"[^\"]+\"", t) for t in texts):
            wrong.append(f"{label(s)!r} uses {name} but gives it nothing")
if wrong:
    fail(f"{path}: " + "; ".join(wrong))
print(f"OK: {path} uses the resources asked for")
