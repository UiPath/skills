#!/usr/bin/env python3
"""TEST ONLY, not for main: one short line per answer for the job log, for passing answers too.

Holds only yes/no per need, counts, and element types from a fixed list; no names and no text from the process.
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2])]
from _checks.process import CONNECTOR_KEY  # noqa: E402
from _shared.loops import loop_faults  # noqa: E402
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

EXTRA = "get set send wait mark record log check find create make update tell ask work out for each done over ended failed error yes no after before not needed unresolved script variables default result status count list all any input output inOut in out response body content item iterator task app agent robot"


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
        if t and re.fullmatch(r"[RPTYMWDHSZ0-9/:.+-]+", t):
            time = t
        words = lambda found: ",".join(dict.fromkeys(say(re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", v).replace("_", " ")) for v in found))
        xml = x["xml"].replace("&quot;", '"')
        form = [(re.search(r'"id":\s*"(\w+)"', y), re.search(r'"direction":\s*"(\w+)"', y)) for y in re.findall(r'\{[^{}]*"direction"[^{}]*\}', xml)]
        fields = words(f"{i[1]} {d[1]}" for i, d in form if i and d)
        flags = "".join(c for c, r in (("f", r"filter\s*\("), ("c", "completionCondition"), ("d", r"86400|setDate|setUTCDate")) if re.search(r, xml))
        uses = f"form=({fields}) uses=({words(re.findall(r'vars[.](\w+)', xml))}) sets=({words(re.findall(r'var=.(\w+)', xml))}) has={flags} url=({say(chr(32).join(u for u in re.findall(r"https?://[^\s<>\x22]+", xml) if "omg.org" not in u and "uipath.org" not in u and "json-schema" not in u and "w3.org" not in u))})" if x["type"] else ""
        rest = f"{uses} time={time} in={at.get(x['parent'], '')} on={at.get(x['on'], '')} loop={x['loop'] or ''} key={int(bool(CONNECTOR_KEY.search(x['name'])))}"
        print(f"SHAPE {request} {at[i]} {KINDS.get(x['k'], '?')}{event[:2]}.{kind} {rest} '{say(x['name'])}' -> {to}"[:1100])


def main() -> None:
    request, what = sys.argv[1:]
    path = Path(find_bpmn_file(REQUESTS[request][0]))
    graph = read_process(path)[0].g
    if what == "made":
        shape(request, graph)
        print(f"SHAPE {request} LOOPS shared={sum('side by side' in x for x in loop_faults(path))} depth={sum('iterator' in x for x in loop_faults(path))} parallel={sum(x['loop'] == 'par' for x in graph.n.values())}")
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
        print("stderr: MADE " + request + " " + " ".join(f"{k}{'' if n == 1 else n}" for k, n in sorted(rows.items())))
    sys.exit(1)


if __name__ == "__main__":
    main()
