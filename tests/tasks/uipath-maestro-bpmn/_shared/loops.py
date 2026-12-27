"""What goes wrong in a loop only when it runs: every item reads its own values, and the loop is numbered by its depth.

Both faults pass ``uip maestro bpmn validate`` and were seen in real runs. A value that is set and read in a loop whose
items run side by side, but declared outside it, is shared: one item reads what another one set. A second loop after
the first, numbered ``iterator[1]`` with no loop around it, holds nothing, so its scripts fail.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

BPMN = "{http://www.omg.org/spec/BPMN/20100524/MODEL}"
UIPATH = "{http://uipath.org/schema/bpmn}"
MANY = BPMN + "multiInstanceLoopCharacteristics"


def _declared(scope: ET.Element) -> set[str]:
    """The names declared on this process or stage itself, not on a stage inside it."""
    return {v.get("id") for ext in scope.findall(BPMN + "extensionElements") for v in ext.iterfind(f"{UIPATH}variables/*")}


def loop_faults(path: Path) -> list[str]:
    faults: list[str] = []

    def walk(el: ET.Element, depth: int) -> None:
        many = el.find(MANY)
        if many is not None:
            name = el.get("name") or el.get("id")
            holder = next(many.iter(UIPATH + "loopCharacteristics"), None)
            number = re.search(r"iterator\[(\d+)\]", holder.get("inputElement") or "") if holder is not None else None
            if number and int(number[1]) != depth:
                faults.append(f'"{name}" is iterator[{number[1]}] with {depth} loops around it, so its steps read no item')
            if many.get("isSequential") != "true" and el.tag == BPMN + "subProcess":
                own = {v for stage in el.iter(BPMN + "subProcess") for v in _declared(stage)}
                body = [x for x in el if x.tag not in (BPMN + "extensionElements", MANY)]
                written = {o.get("var") for x in body for o in x.iter(UIPATH + "output") if o.get("var")}
                read = set(re.findall(r"\bvars\.(\w+)", "".join(ET.tostring(x, encoding="unicode") for x in body)))
                shared = sorted((written & read) - own)
                if shared:
                    faults.append(f'the items of "{name}" run side by side and overwrite each other\'s {", ".join(shared)}')
            depth += 1
        for child in el:
            walk(child, depth)

    walk(ET.parse(path).getroot(), 0)
    return faults
