"""Reads a built ``.bpmn`` as a graph, so a check asks what the process does and not how it was written.

``Graph`` holds the elements and which can follow which. ``Process`` adds the short questions the checks in
``needs_*.py`` ask. Everything comes from the ``.bpmn`` and the project files beside it.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from html import unescape
from pathlib import Path

BPMN = "{http://www.omg.org/spec/BPMN/20100524/MODEL}"
UIPATH = "{http://uipath.org/schema/bpmn}"
NOT_NODES = {
    "incoming", "outgoing", "extensionElements", "sequenceFlow", "laneSet", "textAnnotation", "association",
    "dataObject", "dataObjectReference", "dataStoreReference", "group",
}  # fmt: skip
STAGES = ("subProcess", "transaction")
LOOPS = (BPMN + "multiInstanceLoopCharacteristics", BPMN + "standardLoopCharacteristics")
TIMES = (BPMN + "timeCycle", BPMN + "timeDuration", BPMN + "timeDate")

# Element types, by what they do for the user.
PERSON = r"^Actions\.HITL"
AI = r"StartAgentJob|AsyncExecution"
APP = r"^Intsvc\.(ActivityExecution|UnifiedHttpRequest)|^DataFabric"
ROBOT = r"^Orchestrator\.StartJob$"
WORK = APP + "|" + ROBOT
CALC = r"BPMN\.(ScriptTask|Variables)"

# A box with no type of its own can still say what it is: it names the connector, or its kind in brackets.
CONNECTOR_KEY = re.compile(r"\buipath-[a-z0-9]+(?:-[a-z0-9]+)+\b")
KINDS = (
    (r"\[Action app\]", "Actions.HITL"),
    (r"\[RPA workflow\]", "Orchestrator.StartJob"),
    (r"\[(AI )?Agent\]", "Orchestrator.StartAgentJob"),
    (r"\[Execute script\]", "BPMN.ScriptTask"),
    (r"\[Execute HTTP request\]", "Intsvc.UnifiedHttpRequest"),
)
CONNECTOR_EVENT = " (Wait for connector, not bound)"
# A step nobody could connect or decide on yet says so behind its name, such as "(uipath-xero-xero / create-bill, unresolved)".
OPEN = re.compile(r"\bunresolved\b|\([^)]*(not [^)]*\byet|\bno [^)]*(connector|connection|process|model|system))", re.I)
APP_OPEN = re.compile(r"\bunresolved\b|\([^)]*connector", re.I)
OPEN_KINDS = (
    (r"\([^)]*(\bIXP\b|document (understanding|extraction))", "IXP.DocumentExtraction"),
    (r"\brobot\b.*\bunresolved\b", "Orchestrator.StartJob"),
    (r"\([^)]*uipath-crewai|\([^)]*external agent", "Intsvc.AsyncExecution"),
)

# A choice on a fixed answer, such as =js:vars.decision == "approve" or vars.result.status == "accepted", with nothing else in it.
IS_TEXT = re.compile(r"""^\s*\(*vars\.(\w+(?:\.\w+)*)\s*(===?|!==?)\s*["']?((?<=["'])[^"']*(?=["'])|true|false|\d+)["']?\)*\s*$""")
# A choice on a number, such as vars.tests < 3. It is kept as "is it >= 3", with yes or no.
IS_BOUND = re.compile(r"^\s*\(*vars\.(\w+(?:\.\w+)*)\s*(<=?|>=?)\s*(\d+(?:\.\d+)?)\)*\s*$")
BOUND = re.compile(r"(>=?)(\d+(?:\.\d+)?)")


# what an answer holds until a step gives it one: "if the answer is yes" is not taken when nobody answered
UNSET = "(nothing yet)"


def _fact(part: str) -> tuple[str, str, bool] | None:
    if m := IS_TEXT.search(part):
        return m[1], m[3], m[2][0] == "="
    if m := IS_BOUND.search(part):
        return m[1], (">" if m[2] in (">", "<=") else ">=") + f"{float(m[3]):g}", m[2][0] == ">"
    return None


def _settled(cond: str) -> tuple[list[tuple[str, str, bool]], bool]:
    """What holds when this choice is taken, and whether that is all of it. "a or b" settles neither."""
    if re.search(r"\|\||\?|!\s*\(", cond):
        return [], False
    parts = [_fact(part) for part in re.sub(r"^\s*=js:", "", cond).split("&&")]
    return [x for x in parts if x], all(parts)


def _either(cond: str) -> list[list[tuple[str, str, bool]]]:
    """For "a or b", what holds in each of the two. Nothing when the choice is more tangled than that."""
    if "||" not in cond or re.search(r"\?|!\s*\(|\([^()]*\|\|[^()]*\)\s*&&|&&\s*\([^()]*\|\|", cond):
        return []
    return [_settled(part)[0] for part in re.sub(r"^\s*=js:", "", cond).split("||")]


def _of(fact: tuple[str, str, bool]) -> str:
    """The variable a fact is about: "result" for result.status."""
    return fact[0].split(".")[0]


def _fixed(var: str, xml: str) -> str | None:
    """The one value this step gives the variable, written on the step or returned by a script that does nothing else."""
    source = re.search(rf'source="([^"]*)"[^>]*\bvar="{var}"', xml)
    text = source[1] if source else ""
    copied = re.fullmatch(r"=js:vars\.(\w+)", text)
    if copied and copied[1] != var:
        text = next(iter(re.findall(rf'source="([^"]*)"[^>]*\bvar="{copied[1]}"', xml)), "")
    if text == "=result.response":
        script = re.search(r"<(?:\w+:)?script>\s*return ([^;<]*?);?\s*</", xml)
        text = "=js:" + script[1] if script else ""
    value = re.fullmatch(r"""=js:(?:(?:&quot;|["'])([^&"']*)(?:&quot;|["'])|(true|false|\d+))""", text)
    return (value[1] or value[2]) if value else None


def _clash(x: tuple[str, str, bool], y: tuple[str, str, bool]) -> bool:
    if x[0] != y[0]:
        return False
    if x[1] == y[1]:
        return x[2] != y[2]
    bounds = [BOUND.fullmatch(z[1]) for z in (x, y)]
    if not any(bounds):
        return x[2] and y[2]
    bound, fact, other = (bounds[0], x, y) if bounds[0] else (bounds[1], y, x)
    if all(bounds) or not other[2] or not re.fullmatch(r"\d+(\.\d+)?", other[1]):
        return False
    value, limit = float(other[1]), float(bound[2])
    return (value > limit or bound[1] == ">=" and value == limit) != fact[2]


def _local(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


class Graph:
    """The process as nodes and what can follow them.

    A stage (sub-process) is entered at its id and left at ``id + "/out"``. With ``lenient=True`` a box nobody gave a
    type counts by what it is called or drawn as, so a check on what the process does doesn't fail a second time for
    an element that a check on the right element has already refused.
    """

    def __init__(self, path: Path, lenient: bool = False):
        self.lenient = lenient
        self.xml = path.read_text(encoding="utf-8")
        root = ET.fromstring(self.xml)
        self.n: dict[str, dict] = {}
        self.flows: list[dict] = []
        self.errors = {e.get("id"): f"{e.get('name') or ''} {e.get('errorCode') or ''}" for e in root.iter(BPMN + "error")}
        self.messages = {e.get("id"): e.get("name") or "" for e in root.iter(BPMN + "message")}
        for process in root.iter(BPMN + "process"):
            self._read(process, None)
        for node in self.n.values():
            self._untyped(node, lenient)
        self._connect()
        self._settle()
        self.starts = [i for i, x in self.n.items() if x["k"] == "startEvent" and not x["parent"]]
        self.globals = [i for i, x in self.n.items() if x["event"] and not x["parent"]]

    def _read(self, scope: ET.Element, parent: str | None) -> None:
        for el in scope:
            kind = _local(el)
            if kind == "sequenceFlow":
                cond = el.find(BPMN + "conditionExpression")
                self.flows.append(
                    dict(
                        id=el.get("id"), a=el.get("sourceRef"), b=el.get("targetRef"), name=el.get("name") or "",
                        cond=(cond.text or "") if cond is not None else "",
                    )
                )  # fmt: skip
                continue
            if kind in NOT_NODES or not el.tag.startswith(BPMN) or not el.get("id"):
                continue
            stage = kind in STAGES
            own = [y for y in el if y.tag == BPMN + "extensionElements" or y.tag in LOOPS] if stage else [el]
            types = [] if stage else [t.get("value") for t in el.iter(UIPATH + "type")]
            types += [] if stage else [t.text for t in el.iter(UIPATH + "tag") if t.get("key") == "unboundType"]
            events = [y for y in el if y.tag.startswith(BPMN) and y.tag.endswith("EventDefinition")]
            timer = next(("".join(y.itertext()).strip() for y in el.iter() if not stage and y.tag in TIMES), None)
            loop = el.find(BPMN + "multiInstanceLoopCharacteristics")
            message = next((y.get("messageRef") for y in events if _local(y) == "messageEventDefinition"), None)
            error = next((y.get("errorRef") for y in events if _local(y) == "errorEventDefinition"), None)
            self.n[el.get("id")] = dict(
                id=el.get("id"), k=kind, name=el.get("name") or "", type=(types or [None])[0],
                ev=_local(events[0]).replace("EventDefinition", "") if events else None,
                timer=timer, parent=parent, on=el.get("attachedToRef"),
                stops=el.get("cancelActivity") != "false" and el.get("isInterrupting") != "false",
                event=el.get("triggeredByEvent") == "true",
                loop=None if loop is None else "seq" if loop.get("isSequential") == "true" else "par",
                xml="".join(ET.tostring(y, encoding="unicode") for y in own),
                err=self.errors.get(error), default=el.get("default"), message=self.messages.get(message, ""),
            )  # fmt: skip
            if stage:
                self._read(el, el.get("id"))

    def _untyped(self, x: dict, lenient: bool) -> None:
        """What an element without a connection or a type is, as far as its name says."""
        named = f"{x['name']} {x['message']}"
        if x["ev"] == "message":
            if re.search(r"\(Intsvc\.(EventTrigger|WaitForEvent)\b", x["message"]) or CONNECTOR_KEY.search(named):
                if "Wait for connector" not in x["name"]:
                    x["name"] += CONNECTOR_EVENT
        # A box that only sets variables is as empty as one without a type when it says that its step is still open.
        # One that sets values is what it is.
        opened = bool(OPEN.search(x["name"]) or CONNECTOR_KEY.search(named))
        empty = x["type"] is None or x["type"] == "BPMN.Variables" and (opened or "output " not in x["xml"])
        if empty and x["k"].lower().endswith("task"):
            kind = next((t for pattern, t in KINDS + OPEN_KINDS if re.search(pattern, x["name"], re.I)), None)
            if kind is None and (CONNECTOR_KEY.search(named) or APP_OPEN.search(x["name"])):
                kind = "Intsvc.WaitForEvent" if x["k"] == "receiveTask" else "Intsvc.ActivityExecution"
            x["type"] = kind or x["type"]
            x["empty"] = empty = kind is None
        elif x["k"] == "startEvent" and x["ev"] is None and CONNECTOR_KEY.search(named):
            x["name"] += CONNECTOR_EVENT
        if not lenient:
            return
        if empty and x["k"] in ("userTask", "manualTask"):
            x["type"] = "Actions.HITL"
        elif empty and x["k"] == "sendTask":
            x["type"] = "Intsvc.ActivityExecution"
        elif empty and x["k"] in ("task", "serviceTask"):
            x["any"] = True
        waits = x["k"] in ("receiveTask", "intermediateCatchEvent", "boundaryEvent")
        if waits and (x["ev"] == "message" or x["k"] == "receiveTask") and "Wait for connector" not in x["name"]:
            x["name"] += CONNECTOR_EVENT

    def _connect(self) -> None:
        self.e: dict[str, set[str]] = {}

        def add(a: str, b: str) -> None:
            self.e.setdefault(a, set()).add(b)

        def out(i: str) -> str:
            return i + "/out" if i in self.n and self.n[i]["k"] in STAGES else i

        leaves = {f["a"] for f in self.flows}
        for f in self.flows:
            add(out(f["a"]), f["b"])
        for i, x in self.n.items():
            p = x["parent"]
            last = x["k"] not in ("endEvent", "boundaryEvent") and i not in leaves and not x["event"]
            plain_end = x["k"] == "endEvent" and x["ev"] not in ("error", "terminate", "escalation")
            if x["k"] == "startEvent" and p:
                add(p, i)
            if x["k"] == "boundaryEvent":
                add(x["on"], i)
            if x["event"] and p:
                add(p, i)
            if not p:
                continue
            if self.n[p]["event"]:
                # a handler that interrupts a stage ends the stage, and the process goes on after it
                interrupts = any(y["parent"] == p and y["k"] == "startEvent" and y["stops"] for y in self.n.values())
                if self.n[p]["parent"] and interrupts and (plain_end or last):
                    add(out(i), self.n[p]["parent"] + "/out")
                continue
            if plain_end or last:
                add(out(i), p + "/out")
            if x["ev"] == "error" and x["k"] == "endEvent":
                stage = p
                while stage:
                    caught = [j for j, y in self.n.items() if y["on"] == stage and y["ev"] == "error"]
                    if caught:
                        for j in caught:
                            add(i, j)
                        break
                    stage = self.n[stage]["parent"]

    # ---- questions

    def find(self, ty=None, name=None, k=None, f=None, xml=None) -> list[str]:
        return [
            i
            for i, x in self.n.items()
            if (ty is None or re.search(ty, x["type"] or "") or name is not None and x.get("any"))
            and (name is None or re.search(name, x["name"], re.I))
            and (k is None or re.search(k, x["k"]))
            and (xml is None or re.search(xml, x["xml"], re.I))
            and (f is None or f(x))
        ]

    def _settle(self) -> None:
        """What a choice on a fixed answer settles for the choices after it, and which step sets the answer anew.

        "If approved" followed by "if rejected" never runs both, so no path here does either. An answer that a step can
        change while another path runs, beside a split or in a "meanwhile", settles nothing."""
        self.known: dict[tuple[str, str], frozenset] = {}
        for i in {f["a"] for f in self.flows}:
            ways = [f for f in self.flows if f["a"] == i]
            told = {f["b"]: _settled(f["cond"]) for f in ways if f["cond"]}
            single = [facts[0] for facts, whole in told.values() if whole and len(facts) == 1]
            for f in ways:
                here = told[f["b"]][0] if f["b"] in told else [(v, x, not same) for v, x, same in single]
                self.known[i, f["b"]] = frozenset(here)
        self.either = {(f["a"], f["b"]): _either(f["cond"]) for f in self.flows}
        told = [fact for facts in self.known.values() for fact in facts] + [x for ways in self.either.values() for way in ways for x in way]
        answers = {_of(fact) for fact in told}
        writes = {i: set(re.findall(r'\bvar="(\w+)"', x["xml"])) & answers for i, x in self.n.items()}
        beside = [i for i, x in self.n.items() if x["k"] in ("parallelGateway", "inclusiveGateway") or x["event"] or not x["stops"]]
        shared = {v for i in self._walk([(i, frozenset()) for i in beside], (), {})[0] for v in writes.get(i, ())}
        self.known = {way: frozenset(x for x in facts if _of(x) not in shared) for way, facts in self.known.items()}
        self.either = {way: [[x for x in facts if _of(x) not in shared] for facts in ways] for way, ways in self.either.items()}
        self.sets = {i: {v: _fixed(v, self.n[i]["xml"]) for v in found} for i, found in writes.items() if found}
        self.options = {fact[0]: {"true", "false"} for facts in self.known.values() for fact in facts if fact[1] in ("true", "false")}
        for x in self.n.values():
            form, answer = re.search(r'"outcomes":(\[.*?\])', unescape(x["xml"])), re.search(r'source="=Action"[^>]*\bvar="(\w+)"', x["xml"])
            if form and answer:
                buttons = set(re.findall(r'"name":\s*"([^"]*)"', form[1])) | self.options.get(answer[1], set())
                self.options[answer[1]] = buttons
        begins = [i for i, x in self.n.items() if x["k"] == "startEvent" and not x["parent"] or x["event"]]
        empty = {v for v in answers - shared if re.search(rf'<\w+:inputOutput id="{v}"(?![^>]*\bdefault=)', self.xml)}
        by = {v: [i for i, found in writes.items() if v in found] for v in empty}
        empty = {v for v in empty if by[v] and not any(i in begins or any(self.n[s]["loop"] for s in self.up(i)) for i in by[v])}
        begin = [(i, frozenset() if self.n[i]["event"] else frozenset((v, UNSET, True) for v in empty)) for i in begins]
        self.states = self._walk(begin, (), self.known)[1]

    def _walk(self, begin, walls, known) -> tuple[set[str], dict[str, set[frozenset]]]:
        states: dict[str, set[frozenset]] = {}
        todo = [(i, facts) for i, facts in begin if i not in walls]
        while todo:
            i, facts = todo.pop()
            if facts in states.setdefault(i, set()):
                continue
            states[i].add(facts)
            for j in self.e.get(i, ()):
                new = known.get((i, j), frozenset())
                if j in walls or known and self._never(facts, new, (i, j)):
                    continue
                todo += self._step(i, j, facts) if known else [(j, facts)]
        return set(states), states

    def _never(self, facts: frozenset, new: Iterable[tuple[str, str, bool]], way: tuple[str, str]) -> bool:
        """This way is never taken: it contradicts what is settled, or it rules out the last answer that was left.

        A form with the buttons keep and send back gives nothing else, and a true or false is one of the two."""
        if any(_clash(x, y) for x in facts for y in new):
            return True
        either = self.either.get(way)
        if either and all(any(_clash(x, y) for x in facts for y in each) for each in either):
            return True
        ruled_out = {(v, value) for v, value, same in facts | set(new) if not same}
        return any(v in self.options and all((v, o) in ruled_out for o in self.options[v]) for v, _, _ in new)

    def _step(self, i: str, j: str, facts: frozenset) -> list[tuple[str, frozenset]]:
        """At ``j`` after ``i``, with what is settled by then."""
        kept = set(facts | self.known.get((i, j), frozenset()))
        if self.n.get(j, {}).get("on") == i and self.n[i]["k"] in STAGES:
            # what stops a stage can come at any moment in it, so an answer set in there is either the old one or the new
            changed = {v for x, found in self.sets.items() if self.inside(x, i) for v in found}
            kept = {x for x in kept if _of(x) not in changed}
        for v, fixed in self.sets.get(j, {}).items():
            kept = {x for x in kept if _of(x) != v} | ({(v, fixed, True)} if fixed else set())
        return [(j, frozenset(kept))]

    def reach(self, a, without: Iterable[str] = ()) -> set[str]:
        begin = [(i, facts) for i in ([a] if isinstance(a, str) else a) for facts in self.states.get(i, {frozenset()})]
        return self._walk(begin, set(without), self.known)[0]

    def after(self, a, without: Iterable[str] = (), given: Iterable[tuple[str, str, bool]] = ()) -> set[str]:
        """What can come after ``a``; ``a`` itself only when a path leads back to it. ``given`` is what ``a`` settles."""
        walls, found = set(without), set()
        for i in [a] if isinstance(a, str) else a:
            for out in (i, i + "/out"):
                for before in self.states.get(out, {frozenset()}):
                    facts = frozenset({x for x in before if x[0] not in {v for v, _, _ in given}} | set(given))
                    for j in self.e.get(out, ()):
                        if j not in walls and not self._never(facts, self.known.get((out, j), ()), (out, j)):
                            found |= self._walk(self._step(out, j, facts), walls, self.known)[0]
        return found

    def all(self) -> set[str]:
        return self.reach(self.starts + self.globals)

    def always(self, via, to, frm=None) -> bool:
        """Every way to one of ``to`` goes through one of ``via``."""
        begin = list(frm or self.starts + self.globals)
        via = list(via)
        if via:
            # all branches of a parallel split run, so a split counts when one of its branches always goes through `via`
            split = [i for i, x in self.n.items() if x["k"] == "parallelGateway"]
            stop = {i for i in split if sum(f["b"] == i for f in self.flows) > 1} | set(to)
            via += [
                i
                for i in split
                if len(self.e.get(i, ())) > 1
                and any(set(via) & self.reach([b]) and not stop & self.reach([b], via) for b in self.e[i])
            ]
        reached = self.reach(begin)
        targets = {x for x in to if x in reached}
        return bool(targets) and bool(via) and not targets & self.reach(begin, via)

    def up(self, i: str) -> list[str]:
        """The stages around ``i``, the nearest first."""
        found, i = [], self.n[i]["parent"]
        while i:
            found.append(i)
            i = self.n[i]["parent"]
        return found

    def inside(self, i: str, stage: str) -> bool:
        return i == stage or stage in self.up(i)

    def on(self, i: str, ev: str) -> list[str]:
        """Events of this kind that watch step ``i``: on the step, or on a stage around it."""
        watched = [i, *self.up(i)]
        found = [j for j, x in self.n.items() if x["on"] in watched and x["ev"] == ev]
        for j, x in self.n.items():
            if x["k"] == "startEvent" and x["ev"] == ev and x["parent"] and self.n[x["parent"]]["event"]:
                if self.n[x["parent"]]["parent"] in [*watched, None]:
                    found.append(j)
        return found

    def ends(self) -> list[str]:
        """Where the whole process stops, not where a stage or one item of a loop does."""
        reached = self.all()
        return [
            i
            for i, x in self.n.items()
            if x["k"] == "endEvent"
            and i in reached
            and (x["ev"] == "terminate" or all(self.n[u]["event"] for u in self.up(i)) or x["ev"] == "error" and not self.e.get(i))
        ]

    def conds(self) -> str:
        parts = [f"{f['cond']} {f['name']}" for f in self.flows]
        return " ; ".join(parts + [x["name"] for x in self.n.values() if "Gateway" in x["k"]])


def on_day(q: Process, day: int, hour: int) -> bool:
    """Runs on this day of the month at this hour: a monthly timer, or a daily one and a choice that looks at the date."""
    timers = [q.n[i]["timer"] or "" for i in q.g.starts]
    if any(re.search(rf"-{day:02}T{hour:02}:00.*P1M|\b0?0? ?0 0?{hour} 0?{day} ", t) for t in timers):
        return True
    daily = any(re.search(rf"T{hour:02}:00.*P1D|\b0?0? ?0 0?{hour} (\*|\?) ", t) for t in timers)
    text = q.g.conds() + " " + " ".join(x["xml"] for x in q.n.values() if x["type"] and re.search(CALC, x["type"]))
    return daily and bool(re.search(rf"(Date\(|day)[^;]*\b0?{day}\b", text, re.I))


def dur(text: str | None) -> float | None:
    """An ISO duration in days; None when it is a date or an expression."""
    m = re.search(r"P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$", text or "")
    if not m or "T" in (text or "") and not re.search(r"P[\dT]", text):
        return None
    return sum(int(v or 0) * k for v, k in zip(m.groups(), (7, 1, 1 / 24, 1 / 1440, 1 / 86400)))


def WAIT(x: dict) -> bool:
    """Waits for something an app reports, such as a reply to an email."""
    return x["k"] != "startEvent" and (x["type"] == "Intsvc.WaitForEvent" or "Wait for connector" in x["name"])


class Process:
    """Short questions about one graph."""

    def __init__(self, g: Graph, entry_points: list[dict], saved: str):
        self.g, self.n, self.A = g, g.n, g.all()
        self.entry_points, self.saved = entry_points, saved
        self.timers = {
            i: x["timer"] or "" for i, x in g.n.items() if x["ev"] == "timer" and (x["k"] != "startEvent" or x["parent"])
        }

    def F(self, ty=None, name=None, **k) -> list[str]:
        return [i for i in self.g.find(ty, name, **k) if i in self.A]

    def _by_app(self, i: str) -> bool:
        return "Wait for connector" in self.n[i]["name"] or "EventTrigger" in (self.n[i]["type"] or "")

    def start(self, ev=None, conn=False, name=None) -> bool:
        return any(
            (ev is None or self.n[i]["ev"] in ev)
            and (not conn or self._by_app(i))
            and (name is None or re.search(name, self.called_for(i) + (self.n[i]["type"] or ""), re.I))
            for i in self.g.starts
        )

    def called(self) -> bool:
        return any(self.n[i]["ev"] in (None, "message") and not self._by_app(i) for i in self.g.starts)

    def called_for(self, i: str) -> str:
        """What an event says it waits for: its own name, its message and the name of the handler it starts."""
        x = self.n[i]
        handler = self.n[x["parent"]]["name"] if x["parent"] and self.n[x["parent"]]["event"] else ""
        return f"{x['name']} {x['message']} {handler}"

    def msgs(self, extra="", no="$^") -> list[str]:
        words = r"mail|tell|notif|inform|let .* know|send|write|message|answer" + extra
        return [i for i in self.F(APP, words) if not re.search(no, self.n[i]["name"], re.I)]

    def t(self, days: float, tol=0.02) -> list[str]:
        return [i for i, x in self.timers.items() if dur(x) is not None and abs(dur(x) - days) <= tol * max(days, 0.01)]

    def from_date(self, i: str) -> bool:
        return bool(re.search(r"vars\.|=js:|=vars|iterator", self.timers.get(i) or ""))

    def next(self, i: str) -> list[str]:
        return [f["b"] for f in self.g.flows if f["a"] == i]

    def errs(self, i: str) -> list[str]:
        return self.g.on(i, "error")

    def reads(self) -> list[str]:
        """Who can make sense of free text: an agent, a person, or an app step that says it reads it."""
        return self.F(AI + "|" + PERSON) + self.F("^Intsvc.ActivityExecution", r"read|classif|interpret|understand|analy|work out|decide")

    def field(self, i: str) -> bool:
        """The task has a field a person fills in."""
        return bool(re.search(r'"direction":\s*"(output|inOut)"', self.n[i]["xml"].replace("&quot;", '"'), re.I))

    def fake_empty(self) -> bool:
        return bool(re.search(r'[=!]=+\s*"(empty|missing|blank|none|null|nothing|undefined)"', self.g.conds()))

    def plain(self, a) -> set[str]:
        """What follows without any choice in between."""
        return self.g.after(a, [i for i, x in self.n.items() if re.search("exclusive|inclusive|eventBased", x["k"])])


def io(q: Process, way: str, starts: list[str] | None = None) -> str:
    """The names of what the process takes ("input") or gives back ("output").

    They are in ``entry-points.json`` and in the process itself. A start that waits for a message has no inputs there:
    what comes with the message is held in variables that no other step sets.
    """
    root = ET.fromstring(q.g.xml)
    declared = [v for block in root.iter(UIPATH + "variables") for v in block]
    names = [k for e in q.entry_points for k in (e.get(way) or {}).get("properties", {})]
    names += [v.get(a) or "" for v in declared if _local(v) == way for a in ("id", "name")]
    starts = q.g.starts if starts is None else starts
    if way == "input" and any(q.n[i]["ev"] == "message" or "EventTrigger" in (q.n[i]["type"] or "") for i in starts):
        by_steps = {
            m for i, x in q.n.items() if i not in starts for m in re.findall(r'output [^>]*\bvar="([^"]+)"', x["xml"])
        }
        names += [
            v.get("name") or v.get("id") or ""
            for v in declared
            if _local(v) == "inputOutput" and v.get("id") not in by_steps and v.get("elementId") not in set(q.n) - set(starts)
        ]
    return " ".join(names)


def size(g: Graph) -> int:
    """How many elements the user sees on the canvas: every box, event and gateway, and what is inside a stage. No arrows.

    A gateway that only joins branches again is left out: some ways of building draw it and others don't.
    """
    incoming = {i: sum(f["b"] == i for f in g.flows) for i in g.n}
    outgoing = {i: sum(f["a"] == i for f in g.flows) for i in g.n}
    return sum(not ("Gateway" in x["k"] and outgoing[i] < 2 <= incoming[i]) for i, x in g.n.items())


def read_process(path: Path) -> tuple[Process, Process]:
    """The process as it is, and the same one with untyped boxes read by their name."""
    entry_points = []
    beside = path.parent / "entry-points.json"
    if beside.is_file():
        entry_points = json.loads(beside.read_text(encoding="utf-8")).get("entryPoints") or []
    # what the skill saved next to the process, such as its source and the text of a step that has no connection yet
    saved = "".join(p.read_text(encoding="utf-8", errors="replace") for p in _saved(path))
    strict, lenient = (Process(Graph(path, lenient=way), entry_points, saved) for way in (False, True))
    return strict, lenient


def _saved(path: Path) -> list[Path]:
    name = path.stem
    around = [path.parent, *list(path.parent.parents)[:3]]
    return [d / f"{name}{end}" for d in around for end in (".result.json", ".bpmn.ts") if (d / f"{name}{end}").is_file()]
