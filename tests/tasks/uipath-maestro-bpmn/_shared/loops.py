"""What goes wrong in a loop only when it runs: every item reads its own values, and the loop is numbered by its depth.

All of these faults pass ``uip maestro bpmn validate`` and were seen in real runs. A value that is set and read in a loop whose
items run side by side, but declared outside it, is shared: one item reads what another one set. Read after the
loop, it holds what the last item to finish left, and the others are lost. A second loop after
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


def _depends(output: ET.Element) -> bool:
    """Whether what is written can differ from item to item: a fixed value is the same whoever writes it last."""
    source = output.get("source") or ""
    return bool(re.search(r"\bvars\.|\biterator\b|\bresult\b|\bresponse\b|=\w+$", re.sub(r'"[^"]*"', "", source)))


def _after(root: ET.Element, loop: ET.Element) -> list[ET.Element]:
    """The steps the process can still come to once the loop is done, the loop itself left out."""
    parents = {child: el for el in root.iter() for child in el}
    byid = {el.get("id"): el for el in root.iter() if el.get("id")}
    leads: dict[str, list[ET.Element]] = {}
    for el in root.iter():
        if el.tag == BPMN + "sequenceFlow":
            leads.setdefault(el.get("sourceRef"), []).append(el)
        elif el.tag == BPMN + "boundaryEvent":
            leads.setdefault(el.get("attachedToRef"), []).append(el)
    seen, todo = {loop}, [loop]
    while todo:
        el = todo.pop()
        ahead = list(leads.get(el.get("id"), []))
        if el.tag == BPMN + "sequenceFlow":
            ahead = [byid[el.get("targetRef")]] if el.get("targetRef") in byid else []
        elif el.tag == BPMN + "endEvent" and parents.get(el) is not None and parents[el].tag == BPMN + "subProcess":
            ahead = [parents[el]]
        if el.tag == BPMN + "subProcess" and el is not loop and not any(x in seen for x in el):
            ahead += [x for x in el if x.tag == BPMN + "startEvent"]
        for x in ahead:
            if x not in seen:
                seen.add(x)
                todo.append(x)
    return [el for el in seen if el is not loop and el.tag != BPMN + "subProcess"]


def loop_faults(path: Path) -> list[str]:
    faults: list[str] = []
    root = ET.parse(path).getroot()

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
                later = _after(root, el)
                told = set(re.findall(r"\bvars\.(\w+)", "".join(ET.tostring(x, encoding="unicode") for x in later)))
                anew = {o.get("var") for x in later for o in x.iter(UIPATH + "output")}
                differs = {o.get("var") for x in body for o in x.iter(UIPATH + "output") if _depends(o)}
                lost = sorted((differs & told) - own - anew - set(shared))
                if lost:
                    faults.append(f'the items of "{name}" run side by side, so after it {", ".join(lost)} holds only what the last one left')
            depth += 1
        for child in el:
            walk(child, depth)

    walk(root, 0)
    return faults
