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

def main() -> None:
    request, what = sys.argv[1:]
    path = Path(find_bpmn_file(REQUESTS[request][0]))
    graph = read_process(path)[0].g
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
