"""What a change to an existing process has to leave alone: every step, setting, variable and connection the request
doesn't name, and the picture the user arranged."""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import combinations

from _shared.edit_check import local, shape_bounds

FLOW_ELEMENTS = {
    "startEvent", "endEvent", "intermediateCatchEvent", "intermediateThrowEvent", "boundaryEvent",
    "task", "serviceTask", "sendTask", "receiveTask", "userTask", "manualTask", "businessRuleTask", "scriptTask", "callActivity", "subProcess",
    "exclusiveGateway", "parallelGateway", "inclusiveGateway", "eventBasedGateway", "complexGateway",
}  # fmt: skip


@dataclass(frozen=True)
class Allowed:
    """What the request lets change. ``changed`` maps a step to a function that takes the change out of its view, or to None
    when a check of its own judges the whole step. A person in ``shows`` may be shown more than before."""

    gone: frozenset[str] = frozenset()
    changed: dict[str, Callable | None] = field(default_factory=dict)
    cut: frozenset[tuple[str, str]] = frozenset()
    joined: frozenset[tuple[str, str]] = frozenset()
    bindings: frozenset[str] = frozenset()
    shows: frozenset[str] = frozenset()
    notes: bool = False


def nodes(root: ET.Element) -> dict[str, ET.Element]:
    return {e.get("id"): e for e in root.iter() if local(e.tag) in FLOW_ELEMENTS and e.get("id")}


def _text(raw: str | None) -> str:
    text = (raw or "").strip()
    if text[:1] in "[{":
        try:
            return json.dumps(json.loads(text), sort_keys=True)
        except ValueError:
            pass
    return "\n".join(line.strip() for line in text.splitlines())


def same_events(before: ET.Element, after: ET.Element) -> None:
    """A deadline or reminder that was built anew on the same step is still that deadline: it gets its old id back in ``after``."""
    old, new = nodes(before), nodes(after)
    role = lambda e: (e.get("attachedToRef"), e.get("cancelActivity", "true"), sorted(local(c.tag) for c in e if local(c.tag).endswith("Definition")))  # noqa: E731
    for i, e in old.items():
        if i in new or not e.get("attachedToRef"):
            continue
        fits = [n for n, x in new.items() if n not in old and x.get("attachedToRef") and role(x) == role(e)]
        if len(fits) == 1:
            for x in after.iter():
                for key in ("id", "sourceRef", "targetRef", "bpmnElement", "elementId"):
                    if x.get(key) == fits[0]:
                        x.set(key, i)
            new = nodes(after)


def view(element: ET.Element) -> tuple:
    """A step as it is set up: no lines in and out, nothing that sits inside it, and no order among its settings by kind."""
    skip = FLOW_ELEMENTS | {"incoming", "outgoing", "sequenceFlow", "variables", "textAnnotation", "association"}
    children = [view(c) for c in element if isinstance(c.tag, str) and local(c.tag) not in skip]
    children = [c for c in children if c != ("extensionElements", (), "", ())]
    if local(element.tag) == "extensionElements":
        children.sort(key=lambda c: c[0])
    attributes = tuple(sorted((k, _text(v)) for k, v in element.attrib.items() if k not in ("id", "default")))
    return (local(element.tag), attributes, _text(element.text), tuple(children))


def lines(root: ET.Element) -> dict[tuple[str, str], tuple]:
    """Every line by the two steps it joins: its name, its condition, and whether it is the way that is left."""
    left = {e.get("default") for e in nodes(root).values() if e.get("default")}
    found = {}
    for e in root.iter():
        if local(e.tag) == "sequenceFlow":
            condition = " ".join("".join(c.text or "" for c in e if local(c.tag) == "conditionExpression").split())
            found[e.get("sourceRef"), e.get("targetRef")] = (e.get("name") or "", condition, e.get("id") in left)
    return found


def _declared(root: ET.Element, kind: str) -> dict[tuple, tuple]:
    return {
        (local(e.tag), e.get("id")): (tuple(sorted((k, v) for k, v in e.attrib.items() if k != "elementId")), _text(e.text), e.get("elementId"))
        for block in root.iter()
        if local(block.tag) == kind
        for e in block
    }


def called(e: ET.Element) -> str:
    return repr(" ".join((e.get("name") or e.get("id") or "").split()))


def _difference(was: tuple, now: tuple) -> str:
    """The first setting that differs between two views of a step."""
    (tag, attributes, text, children), other = was, now
    where = dict(attributes).get("name") or tag
    if tag != other[0] or attributes != other[1] or text != other[2]:
        return where
    pairs = [(a, b) for a, b in zip(children, other[3]) if a != b]
    return _difference(*pairs[0]) if pairs else f"what {where} holds"


def _plain_end(e: ET.Element) -> bool:
    return local(e.tag) == "endEvent" and not e.get("name") and not any(local(c.tag).endswith("Definition") for c in e)


def _still_joined(a: str, b: str, what: tuple, old: dict, new: dict, now: dict) -> bool:
    """Whether ``a`` still goes on to ``b``: over a new gateway that only sits in between, or to an end without a name that was built anew."""
    seen, queue = set(), [y for (x, y), w in now.items() if x == a and w == what]
    while queue:
        at = queue.pop()
        if at == b or (_plain_end(old[b]) and at in new and _plain_end(new[at])):
            return True
        if at in seen or at in old or not local(new[at].tag).endswith("Gateway"):
            continue
        seen.add(at)
        queue += [y for x, y in now if x == at]
    return False


def touched(before: ET.Element, after: ET.Element, allowed: Allowed) -> list[str]:
    """Everything that changed although the request doesn't name it."""
    faults = []
    old, new = nodes(before), nodes(after)
    for i, e in old.items():
        if i in allowed.gone:
            continue
        if i not in new:
            if _plain_end(e) and any(n not in old and _plain_end(x) for n, x in new.items()):
                continue  # the lines below say whether every way that ended here still ends
            faults.append(f"{called(e)} is gone")
            continue
        was, now = view(e), view(new[i])
        if i in allowed.changed:
            undo = allowed.changed[i]
            if undo is None:
                continue
            was, now = undo(was), undo(now)
        if was != now and not (i in allowed.shows and shows_no_less(was, now)):
            faults.append(f"{called(e)} is set up differently: {_difference(was, now)}")
    was, now = lines(before), lines(after)
    for (a, b), what in was.items():
        if (a, b) in allowed.cut or {a, b} & allowed.gone:
            continue
        if (a, b) not in now:
            if _still_joined(a, b, what, old, new, now):
                continue
            faults.append(f"the line from {called(old[a])} to {called(old[b])} is gone")
        elif now[a, b] != what:
            faults.append(f"the line from {called(old[a])} to {called(old[b])} has another name or condition")
    for a, b in now:
        if a in old and b in old and (a, b) not in was and (a, b) not in allowed.joined:
            faults.append(f"a line from {called(old[a])} to {called(old[b])} is new")
    before_, after_ = _declared(before, "variables"), _declared(after, "variables")
    for key, (what, text, of) in before_.items():
        if of in allowed.gone:
            continue
        if key not in after_ or after_[key][:2] != (what, text):
            faults.append(f"the variable {dict(what).get('name')!r} is gone or different")
    before_, after_ = _declared(before, "bindings"), _declared(after, "bindings")
    used = "".join(ET.tostring(e, encoding="unicode") for i, e in old.items() if i not in allowed.gone and local(e.tag) != "subProcess")
    for key, what in before_.items():
        if key[1] not in allowed.bindings and f"bindings.{key[1]}" in used and after_.get(key) != what:
            faults.append(f"the connection or resource {dict(what[0]).get('name')!r} is gone or different")
    texts = lambda root: sorted(" ".join("".join(t.itertext()).split()) for t in root.iter() if local(t.tag) == "textAnnotation")  # noqa: E731
    if not allowed.notes and texts(before) != texts(after):
        faults.append("a note on the picture is gone or different")
    return faults


def _colours(root: ET.Element) -> dict[str, tuple]:
    return {s.get("bpmnElement"): c for s in root.iter() if local(s.tag) == "BPMNShape" and (c := tuple(sorted((k, v) for k, v in s.attrib.items() if "color" in k)))}


def _inside(root: ET.Element) -> set[frozenset[str]]:
    """Pairs that are drawn on top of each other on purpose."""
    pairs = {frozenset((e.get("id"), e.get("attachedToRef"))) for e in nodes(root).values() if e.get("attachedToRef")}
    for sub in root.iter():
        if local(sub.tag) == "subProcess":
            pairs |= {frozenset((sub.get("id"), e.get("id"))) for e in sub.iter() if e is not sub and e.get("id")}
    return pairs


def picture(before: ET.Element, after: ET.Element) -> list[tuple[str, bool]]:
    """The picture as (need, met): everything drawn, nothing on top of something else, colours and places kept."""
    new = nodes(after)
    boxes = {i: box for i in new if (box := shape_bounds(after, i)) is not None}
    edges = {e.get("bpmnElement") for e in after.iter() if local(e.tag) == "BPMNEdge"}
    flows = {e.get("id") for e in after.iter() if local(e.tag) == "sequenceFlow"}
    drawn = {s.get("bpmnElement") for s in after.iter() if local(s.tag) == "BPMNShape"} | edges
    ids = {e.get("id") for e in after.iter() if e.get("id")}
    allowed = _inside(after)
    on_top = [
        f"{called(new[a])} on {called(new[b])}"
        for (a, p), (b, q) in combinations(boxes.items(), 2)
        if frozenset((a, b)) not in allowed and p[0] < q[0] + q[2] and q[0] < p[0] + p[2] and p[1] < q[1] + q[3] and q[1] < p[1] + p[3]
    ]
    colours = _colours(after)
    old = {i: shape_bounds(before, i) for i in nodes(before)}
    both = [i for i in old if old[i] and i in boxes and local(new[i].tag) != "subProcess"]
    # where two boxes stood clearly beside or above each other, they still do
    clear = kept = 0
    for a, b in combinations(both, 2):
        for axis in (0, 1):
            was, now = old[a][axis] - old[b][axis], boxes[a][axis] - boxes[b][axis]
            if abs(was) > 60:
                clear += 1
                kept += (was > 0) == (now > 0) and abs(now) > 5
    share = kept / clear if clear else 1.0
    return [
        ("every step and line is on the picture", set(new) <= set(boxes) and flows <= edges and drawn <= ids),
        ("nothing is drawn on top of something else" + (": " + ", ".join(on_top[:3]) if on_top else ""), not on_top),
        ("the colours the user gave are kept", all(colours.get(i) == c for i, c in _colours(before).items() if i in new)),
        (f"the boxes that stay keep their places among each other ({share:.0%})", share >= 0.9),
    ]


def fields(root: ET.Element, step: str) -> dict:
    """The form of a person's step."""
    for row in nodes(root)[step].iter() if step in nodes(root) else ():
        if local(row.tag) == "input" and row.get("name") == "__hitlFormSchema":
            return json.loads(row.text or row.get("value") or "{}")
    return {}


def without_button(name: str) -> Callable:
    """The view of a person's step with one of its buttons taken out."""

    def undo(v: tuple) -> tuple:
        tag, attributes, text, children = v
        if ("name", "__hitlFormSchema") in attributes and text:
            form = json.loads(text)
            form["outcomes"] = [o for o in form.get("outcomes", []) if o.get("name") != name]
            text = json.dumps(form, sort_keys=True)
        return (tag, attributes, text, tuple(map(undo, children)))

    return undo


def shows_no_less(was: tuple, now: tuple) -> bool:
    """Two views of a person's step, where the second may show them more: more to read, nothing else to fill in or to press."""

    def parts(v: tuple, found: dict) -> tuple:
        tag, attributes, text, children = v
        name = dict(attributes).get("name")
        if name in ("__hitlFormSchema", "HitlTaskArguments") and text:
            data = json.loads(text)
            rows = data.pop("fields", []) if name == "__hitlFormSchema" else [[k, value] for k, value in data.items()]
            found[name] = rows
            text = json.dumps(data, sort_keys=True) if name == "__hitlFormSchema" else ""
        return (tag, attributes, text, tuple(parts(c, found) for c in children))

    old, new = {}, {}
    if parts(was, old) != parts(now, new):
        return False
    more = [f for f in new.get("__hitlFormSchema", []) if f not in old.get("__hitlFormSchema", [])]
    return all(row in new.get(name, []) for name, rows in old.items() for row in rows) and all(f.get("direction") == "input" for f in more)


def without_time(v: tuple) -> tuple:
    """The view of a timer without its name and its time."""
    tag, attributes, text, children = v
    if tag in ("timeDuration", "timeCycle", "timeDate"):
        return ("time", (), "", ())
    if tag.endswith("Event"):
        attributes = tuple(a for a in attributes if a[0] != "name")
    return (tag, attributes, text, tuple(map(without_time, children)))


DAYS = {"D": 1, "W": 7}


def days(root: ET.Element, step: str) -> tuple[float | None, bool]:
    """How many days a timer waits, and whether it comes again and again."""
    for e in nodes(root)[step].iter() if step in nodes(root) else ():
        if local(e.tag) in ("timeDuration", "timeCycle"):
            text = "".join(e.itertext()).strip()
            length = re.search(r"P(?:(\d+)W)?(?:(\d+)D)?(?:T(\d+)H)?$", text)
            if length and any(length.groups()):
                weeks, day, hours = (int(x or 0) for x in length.groups())
                return weeks * 7 + day + hours / 24, text.startswith("R")
    return None, False
