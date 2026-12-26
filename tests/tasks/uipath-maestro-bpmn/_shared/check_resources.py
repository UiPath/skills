#!/usr/bin/env python3
"""Assert which resource each step of the finished process uses.

    --uses "<activity type>=<name> (<folder>)"   exactly one step of that type uses that resource, and is
                                                 given process data; the folder is optional
    --not-used "<name>"                          no step uses it, however well its name seems to fit
    --open "<regex>"                             a step whose name matches is there and still open
    --own-connection                             the step that calls a connector uses the shared connection,
                                                 not the user's personal one from the stand-in tenant

Usage: check_resources.py <Name> [options]; every option may be repeated.
"""

from __future__ import annotations

import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _shared.bpmn_check import fail, parse_bpmn, root_bindings  # noqa: E402
from _shared.unwired import _q, label, steps, wiring  # noqa: E402

OWN_ID = "0b5d6c1e-0000-4000-8000-00000000c0de"  # tenant_template/mocks/uip
NAMES = {"name", "queueName", "processName", "agentName"}
FOLDERS = {"folderPath", "folder"}


def types(step) -> list[str]:
    return [t.get("value") or "" for t in step.iter(_q("uipath:type"))]


def values(step, bindings, wanted: set[str]) -> set[str]:
    found: set[str] = set()
    for inp in step.iter(_q("uipath:input")):
        if inp.get("name") in wanted:
            value = (inp.get("value") or inp.text or "").strip()
            if value.startswith("=bindings."):  # what runs is the default; the resource key only labels it
                bound = bindings.get(value[len("=bindings."):], {})
                value = bound.get("default") or bound.get("resourceKey") or ""
            found |= {value.lower()} - {""}
    return found


def given_data(step) -> bool:
    return any("vars." in (inp.get("value") or inp.text or "") for inp in step.iter(_q("uipath:input")))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--uses", action="append", default=[])
    parser.add_argument("--not-used", action="append", default=[])
    parser.add_argument("--open", action="append", default=[])
    parser.add_argument("--own-connection", action="store_true")
    asked = parser.parse_args()
    path, root = parse_bpmn(asked.name)
    bindings, every, wrong = root_bindings(root), steps(root), []

    for rule in asked.uses:
        kind, name, folder = re.fullmatch(r"([\w.|]+)=(.+?)(?:\s+\(([^()]+)\))?", rule).groups()
        using = [s for s in every if any(re.search(kind, t) for t in types(s)) and name.lower() in values(s, bindings, NAMES)]
        if len(using) != 1:
            wrong.append(f"{len(using)} steps use {name}, instead of one")
        elif folder and folder.lower() not in values(using[0], bindings, FOLDERS):
            wrong.append(f"{label(using[0])!r} does not take {name} from the folder {folder}")
        elif not given_data(using[0]):
            wrong.append(f"{label(using[0])!r} uses {name} but gives it nothing from the process")

    for name in asked.not_used:
        wrong += [f"{label(s)!r} uses {name}, which does other work" for s in every if name.lower() in values(s, bindings, NAMES)]

    for rule in asked.open:
        there = [s for s in every if re.search(rule, label(s), re.IGNORECASE)]
        if not there:
            wrong.append(f"no step matches /{rule}/: the work is gone from the process")
        wrong += [f"{label(s)!r} should still be open, but has {wiring(root, s)}" for s in there if wiring(root, s) is not None]

    if asked.own_connection:
        calls = [s for s in every if any(t.startswith("Intsvc.") for t in types(s))]
        used = {(b.get("default") or b.get("resourceKey") or "").lower() for b in bindings.values()
                if (b.get("propertyAttribute") or "").lower() == "connectionid"}
        if not calls:
            wrong.append("no step calls a connector")
        elif any("implicitconnection" in v or OWN_ID in v for v in used) or OWN_ID in " ".join(root.itertext()):
            wrong.append("the process uses the user's personal connection, although a shared one does the same")
        elif not used - {"", "unbound"}:
            wrong.append("the step that calls the connector has no connection")

    if wrong:
        fail(f"{path}: " + "; ".join(wrong))
    print(f"OK: {path} uses the resources asked for")


if __name__ == "__main__":
    main()
