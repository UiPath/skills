#!/usr/bin/env python3
"""TEST ONLY, not for main: one short line per answer for the job log, for passing answers too.

Holds only yes/no per need, counts, and element types from a fixed list; no names and no text from the process.
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
from _checks.process import CONNECTOR_KEY  # noqa: E402
from check_request import REQUESTS, find_bpmn_file, judge, read_process, size  # noqa: E402

TYPES = {
    "HITL": r"^Actions\.HITL$", "AGENT": r"StartAgentJob|AsyncExecution", "ROBOT": r"^Orchestrator\.StartJob$",
    "APP": r"^Intsvc\.ActivityExecution$", "HTTP": r"UnifiedHttpRequest", "DATA": r"^DataFabric", "SCRIPT": r"ScriptTask",
    "VARS": r"^BPMN\.Variables$", "WAIT": r"WaitForEvent", "TRIG": r"EventTrigger", "QUEUE": r"Queue|Transaction",
    "READ": r"^IXP", "MSG": r"^Maestro\.", "CALL": r"Process|Case|Flow", "NONE": r"^$",
}  # fmt: skip
KINDS = {
    "startEvent": "S", "endEvent": "E", "boundaryEvent": "B", "intermediateCatchEvent": "C", "intermediateThrowEvent": "T",
    "exclusiveGateway": "X", "inclusiveGateway": "I", "parallelGateway": "P", "eventBasedGateway": "V", "subProcess": "G",
    "task": "t", "sendTask": "s", "userTask": "u", "receiveTask": "r", "scriptTask": "j", "serviceTask": "v",
    "callActivity": "c", "manualTask": "m", "businessRuleTask": "b",
}  # fmt: skip

APPS = (
    r"paypal|stripe|jira|opsgenie|pagerduty|slack|teams|outlook|airtable|twilio|salesforce|sap|xero|dhl|shopify|docusign|kronos|"
    r"coupa|adyen|zendesk|amadeus|booking|hertz|netsuite|workday|sharepoint|calendar|chargebee|servicenow|bamboohr|sftp"
)

EXTRA = "get set send wait mark record log check find create make update tell ask work out for each done over ended failed error yes no after before not needed unresolved script variables default result status count list all any task app agent robot"


def shape(request: str, graph) -> None:
    """The process with every word left out that isn't in the request's own public text or in a fixed list."""
    folder = Path(__file__).resolve().parents[1] / request / f"{request}.yaml"
    known = set(re.findall(r"\w+", (folder.read_text(encoding="utf-8") + " " + EXTRA).lower()))
    say = lambda text: " ".join(w if w.lower() in known or w.isdigit() and len(w) < 4 else "_" for w in re.findall(r"\w+|[<>=!]+", text))
    at = {i: str(k) for k, i in enumerate(graph.n)}
    for i, x in graph.n.items():
        kind = next((t for t, p in TYPES.items() if re.search(p, x["type"] or "")), "OTHER")
        event = x["ev"] if x["ev"] in ("timer", "message", "error", "signal", "terminate", "escalation") else ""
        to = " ".join(f"{at.get(f['b'], '?')}[{say(f['name'])}|{say(f['cond'])}]" for f in graph.flows if f["a"] == i)
        t = x["timer"]
        time = "" if t is None else "value" if re.search(r"vars|=js|iterator", t) else "cycle" if t.startswith("R") else "length" if t.startswith("P") else "date" if t else "none"
        rest = f"time={time} in={at.get(x['parent'], '')} on={at.get(x['on'], '')} loop={x['loop'] or ''} key={int(bool(CONNECTOR_KEY.search(x['name'])))}"
        raw = x["xml"].replace("&quot;", '"')
        if "__hitlFormSchema" in raw:
            ways = Counter(re.findall(r'"direction":\s*"(\w+)"', raw))
            rest += f" form=in{ways['input']}/out{ways['output']}/both{ways['inOut']}/buttons{len(re.findall(r'"action":', raw))}/numbered{len(re.findall(r'"name":\s*"[0-9]+"', raw))}"
        elif kind == "HITL":
            rest += " form=none"
        print(f"SHAPE {request} {at[i]} {KINDS.get(x['k'], '?')}{event[:2]}.{kind} {rest} '{say(x['name'])}' -> {to}"[:700])


def main() -> None:
    request, what = sys.argv[1:]
    log = Path("/tmp/one-loop-rounds.jsonl")
    for line in log.read_text(encoding="utf-8").splitlines() if log.is_file() and what == "made" else []:
        print(f"ROUNDLOG {request} {line[:1500]}")
    path = Path(find_bpmn_file(REQUESTS[request][0]))
    graph = read_process(path)[0].g
    if what == "made":
        shape(request, graph)
    if what == "needs":
        bits = {k: "".join("01"[met] for kind, _, met in judge(request, path) if kind == k) for k in "ebd"}
        print(f"stderr: NEEDS {request} e={bits['e']} b={bits['b']} d={bits['d']} n={size(graph)} all={len(graph.n)} arrows={len(graph.flows)}")
    else:
        rows = Counter()
        for x in graph.n.values():
            kind = next((t for t, p in TYPES.items() if re.search(p, x["type"] or "")), "OTHER")
            event = x["ev"] if x["ev"] in ("timer", "message", "error", "signal", "terminate", "escalation") else ""
            if kind in ("NONE", "VARS") and x["k"].lower().endswith("task"):  # an empty box: does it name a connector, an app?
                kind += "+key" if CONNECTOR_KEY.search(x["name"]) else "+app" if re.search(APPS, x["name"], re.I) else ""
            wait = "app" if "Wait for connector" in x["name"] else ""
            rows[KINDS.get(x["k"], "?") + event[:2] + wait + ("" if kind == "NONE" else "." + kind)] += 1
        print(f"stderr: MADE {request} n={size(graph)} all={len(graph.n)} arrows={len(graph.flows)} " + " ".join(f"{k}{'' if n == 1 else n}" for k, n in sorted(rows.items())))
    sys.exit(1)


if __name__ == "__main__":
    main()
