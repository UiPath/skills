"""Run an authored process on paper and look at what comes out.

    run = process_run(root, {"value": 24}, steps={"onboard": "({})"})
    run["ends"]      the end events of the process, and of its error handler, reached in order
    run["outputs"]   what the process returns, by name
    run["did"]       the steps carried out, in order (no events or gateways)
    run["visited"]   everything passed, in order
    run["sent"]      what each step outside the process was given, by step name
    run["failed"]    set when the run stops or nothing catches an error, else absent

A grader that asks "which fields does the XML carry" ties the answer to one way of
building it. This asks what the user would see for given inputs, so any correct
build passes and a well-shaped process that computes the wrong thing does not.

Scripts, expressions, gateways, joins, loops, sub-processes and error handlers run
as written. A step that leaves the process (a robot, a person, a connector, a wait)
is answered from ``steps``: a pattern for its name, and JavaScript that gives its
result or calls ``fail('CODE')``. The JavaScript can read ``vars``, ``iterator``
and ``sent`` (what the step passes on). A person's answer is ``({Action: 'approve'})``
plus the fields they fill in; unanswered, they press the first button. ``fire`` names timers or messages that come first.

It is a stand-in for the engine, not the engine: parallel work runs one after the
other, timers take no time, and loop items share their variables.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

from _shared.bpmn_check import fail

RUNNER = Path(__file__).with_name("process_run.js")


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _plain(element: ET.Element) -> dict:
    return {
        "tag": _local(element.tag),
        "attrs": dict(element.attrib),
        "text": element.text or "",
        "children": [_plain(child) for child in element if isinstance(child.tag, str)],
    }


def process_run(
    root: ET.Element,
    inputs: dict | None = None,
    *,
    steps: dict[str, str] | None = None,
    fire: tuple[str, ...] = (),
) -> dict:
    if shutil.which("node") is None:
        fail("node is not on PATH, so the process cannot be run")
    process = next((el for el in root if _local(el.tag) == "process"), None)
    if process is None:
        fail("the file holds no process")
    errors = {el.get("id"): el.get("errorCode") or "" for el in root if _local(el.tag) == "error"}
    asked = {"process": _plain(process), "errors": errors, "inputs": inputs or {},
             "steps": [*(steps or {}).items(), *_first_buttons(root)], "fire": list(fire)}
    run = subprocess.run(
        ["node", str(RUNNER)], input=json.dumps(asked), capture_output=True, text=True, timeout=20, check=False
    )
    if run.returncode != 0:
        fail(f"the process could not be run: {run.stderr[-400:]}")
    return json.loads(run.stdout)


def _forms(root: ET.Element) -> dict[str, dict]:
    """Each person's step with the quick form it shows, by step name."""
    forms = {}
    for task in root.iter():
        if _local(task.tag) != "userTask":
            continue
        form: dict = {"fields": [], "outcomes": []}
        for row in task.iter():
            if _local(row.tag) == "input" and row.get("name") == "__hitlFormSchema":
                try:
                    form = {**form, **json.loads(row.text or row.get("value") or "{}")}
                except ValueError:
                    fail(f"the form of {task.get('name') or task.get('id')!r} is not valid JSON")
        outputs = [o for o in task.iter() if _local(o.tag) == "output" and o.get("var")]
        forms[" ".join((task.get("name") or task.get("id") or "").split())] = {**form, "outputs": outputs}
    return forms


def _first_buttons(root: ET.Element) -> list[tuple[str, str]]:
    """What a person answers when the grader doesn't say: they press the first button."""
    return [("^" + re.escape(name) + "$", f"({json.dumps({'Action': (form['outcomes'] or [{}])[0].get('name') or 'Done'})})")
            for name, form in _forms(root).items()]


YES = re.compile(r"approv|accept|yes|confirm|onboard", re.IGNORECASE)
NO = re.compile(r"reject|declin|den(?:y|ied)|refus|\bno\b", re.IGNORECASE)


def decide(root: ET.Element, about: str, yes: bool) -> dict[str, str]:
    """``steps`` that answer the person's step named like ``about`` with yes or no.

    Presses the button that says so, and also ticks any yes/no field, so a decision
    kept as the button or as a field both work. A form with no such button fails: a
    person can't answer "reject" with a button called "Other".
    """
    found = {name: form for name, form in _forms(root).items() if re.search(about, name, re.IGNORECASE)}
    if not found:
        fail(f"no step where a person decides matches {about!r}; people's steps: {sorted(_forms(root))}")
    steps = {}
    for name, form in found.items():
        answer: dict = {}
        for field in form["fields"]:
            if field.get("direction") in ("output", "inOut"):
                answer[field["id"]] = yes if field.get("type") == "boolean" else ""
        for out in form["outputs"]:
            if (out.get("type") or "").lower() in ("boolean", "bool"):
                answer[out.get("name")] = yes
                source = re.fullmatch(r"=(?:js:)?(?:result\.)?(\w+)", out.get("source") or "")
                if source:
                    answer[source.group(1)] = yes
        buttons = [o for o in form["outcomes"] if (YES if yes else NO).search(f"{o.get('id')} {o.get('name')}")]
        ticks = any(value is yes for value in answer.values())
        if buttons:
            answer["Action"] = buttons[0].get("name") or buttons[0].get("id")
        elif not ticks:
            shown = [o.get("name") for o in form["outcomes"]]
            fail(f"{name!r} gives the person no way to say {'yes' if yes else 'no'}: its buttons are {shown}")
        steps["^" + re.escape(name) + "$"] = f"({json.dumps(answer)})"
    return steps


def finished(run: dict, what: str) -> dict:
    """The run, or a failure that says for which case it stopped."""
    if run.get("failed"):
        fail(f"{what}: {run['failed']}")
    return run


def require_handover(root: ET.Element, step: ET.Element, takes: str, returns: str) -> None:
    """Whoever starts the process gives ``takes``; it reaches ``step``, and the process returns ``returns``.

    Holds for a step whose robot, agent or queue is still to be picked: what goes in
    and what comes back is settled by the request, not by the pick.
    """
    mark = f"the {takes} given at the start"
    run = finished(process_run(root, {takes: mark}), f"started with {takes}")
    name = " ".join((step.get("name") or step.get("id") or "").split())
    if mark not in json.dumps(run["sent"].get(name, [])):
        fail(f"{name!r} never gets the {takes} the process was started with")
    if returns.lower() not in {str(out).lower() for out in run["outputs"]}:
        fail(f"the process does not return {returns}; it returns {sorted(run['outputs']) or 'nothing'}")
