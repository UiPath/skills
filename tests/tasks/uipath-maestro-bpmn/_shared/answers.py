"""What goes wrong with a person's answer only when it runs: the button they pressed is a text, not what they typed.

``uip maestro bpmn validate`` passes a calculation with ``vars.review.score`` where ``review`` holds the button. The
button has no ``score``, so the sum is no number.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

UIPATH = "{http://uipath.org/schema/bpmn}"
OF_A_TEXT = r"(?:length|trim|to\w+Case|toString|includes|startsWith|endsWith|indexOf|match|replace\w*|split|slice|substring|concat|localeCompare)\b"


def answer_faults(path: Path) -> list[str]:
    root = ET.parse(path).getroot()
    outputs = [(o.get("var"), (o.get("source") or "").strip()) for o in root.iter(UIPATH + "output") if o.get("var")]
    buttons = {v for v, source in outputs if source == "=Action"} - {v for v, source in outputs if source != "=Action"}
    text = "\n".join([*(e.text or "" for e in root.iter()), *(value for e in root.iter() for value in e.attrib.values())])
    faults = []
    for v in sorted(buttons):
        found = re.search(rf"\bvars\.{re.escape(v)}\??\.(?!{OF_A_TEXT})(\w+)", text)
        if found:
            faults.append(f'"{v}" is the button a person pressed, so {found[0].removeprefix("vars.")} holds nothing')
    return faults
