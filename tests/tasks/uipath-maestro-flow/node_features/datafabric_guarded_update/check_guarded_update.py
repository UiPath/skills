#!/usr/bin/env python3
"""InvoiceCloser: which record does the packed flow write to?

``uip maestro flow validate`` accepts a flow that overwrites a paid invoice. A
single-record read keeps only its first filter when packed, always as ``=``, so
the ``.flow`` can show a filter that the packed query no longer has.

So the queries come from the packed file. ``replay_flow.mjs`` follows the flow
against a few sets of invoices, answering each read with its packed query, and
the written record is graded. Any design that behaves correctly passes, for
example filtering in a script or stopping with an error.

  1. The one unpaid match is updated with the values asked for, and its vendor is
     returned. The platform runs a read's query again wherever its output is
     used, so a vendor taken from an "unpaid" read after the update is gone.
  2. Nothing is written when the invoice is paid already or does not exist.
  3. Nothing is written when two unpaid invoices match: the request does not say
     which one to take.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from _shared.flow_check import find_flow_file  # noqa: E402

REPLAY = Path(__file__).resolve().parents[2] / "_shared" / "replay_flow.mjs"
REPLAY_TIMEOUT_SECONDS = 20
PACK_TIMEOUT_SECONDS = 100

ENTITY = "FlowEvalInvoices"
READ = "core.datafabric.read"
UPDATE = "core.datafabric.update"
BPMN = "{http://www.omg.org/spec/BPMN/20100524/MODEL}"
UIPATH = "{http://uipath.org/schema/bpmn}"
QUERY = re.compile(r'=datafabric\.(?P<entity>\w+)\["(?P<kind>qe[sm]):(?P<body>.*)"\]', re.DOTALL)

NUMBER = "INV-1001"
PAYER = "Dana Reyes"


def _invoice(record_id: str, number: str, vendor: str, status: str) -> dict[str, Any]:
    return {
        "Id": record_id,
        "InvoiceNumber": number,
        "Vendor": vendor,
        "Status": status,
        "PaidBy": None,
        "PaidOn": None,
        "CreateTime": "2026-01-05T08:00:00Z",
        "UpdateTime": "2026-01-05T08:00:00Z",
    }


UNPAID = _invoice("open-1", NUMBER, "Northwind", "Open")
UNPAID_TWIN = _invoice("open-2", NUMBER, "Contoso", "Approved")
PAID = _invoice("paid-1", NUMBER, "Fabrikam", "Paid")
OTHERS = [_invoice("other-1", "INV-2002", "Tailspin", "Open"), _invoice("other-2", "INV-3003", "Litware", "Paid")]

# What the entity holds, and the record to update, if any.
SCENARIOS = {
    "one unpaid invoice": ([*OTHERS, UNPAID], UNPAID),
    "the invoice is paid already": ([*OTHERS, PAID], None),
    "no such invoice": (OTHERS, None),
    "two unpaid invoices": ([*OTHERS, UNPAID, UNPAID_TWIN], None),
}


def _fail(message: str) -> NoReturn:
    sys.exit(f"FAIL: {message}")


def _pack(flow_file: Path) -> str:
    """The packed BPMN. The flow is staged alone, so it packs from wherever it was written."""
    with tempfile.TemporaryDirectory() as scratch:
        project, out = Path(scratch) / "InvoiceCloser", Path(scratch) / "out"
        project.mkdir()
        shutil.copy(flow_file, project / "InvoiceCloser.flow")
        manifest = {"Name": "InvoiceCloser", "ProjectType": "Flow"}
        (project / "project.uiproj").write_text(json.dumps(manifest), encoding="utf-8")
        try:
            result = subprocess.run(
                ["uip", "maestro", "flow", "pack", str(project), str(out), "--output", "json"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=PACK_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired:
            _fail(f"`uip maestro flow pack` was still running after {PACK_TIMEOUT_SECONDS} seconds")
        if result.returncode:
            _fail(f"the flow does not pack: {(result.stdout + result.stderr).strip()[-800:]}")
        packages = list(out.glob("**/*.nupkg"))
        if len(packages) != 1:
            _fail(f"expected one package, found {[p.name for p in packages]}")
        with zipfile.ZipFile(packages[0]) as package:
            names = [name for name in package.namelist() if name.endswith(".bpmn")]
            if len(names) != 1:
                _fail(f"expected one BPMN file in the package, found {names}")
            return package.read(names[0]).decode("utf-8")


def _restore(found: dict[str, Any], moved: dict[str, str]) -> dict[str, Any]:
    """One object of a packed query, with the literals the packer moved put back."""
    if "value" in found:
        found = {**found, "value": moved.get(str(found["value"]), found["value"])}
    if "valueList" in found:
        found = {**found, "valueList": [moved.get(str(item), item) for item in found["valueList"]]}
    return found


def packed_queries(bpmn: str) -> dict[str, dict[str, Any]]:
    """Each Data Fabric read's query, by node id."""
    queries = {}
    root = ET.fromstring(bpmn)
    # The packer moves a literal with a space or a quote into a variable of its own.
    moved = {
        f"=vars.{variable.get('id')}": variable.get("default")
        for variable in root.iter(f"{UIPATH}inputOutput")
        if variable.get("internal") == "true"
    }
    for task in root.iter(f"{BPMN}task"):
        for body in task.iter(f"{UIPATH}input"):
            if body.get("name") != "body" or "=datafabric" not in (body.text or ""):
                continue
            reference = json.loads(body.text).get("entity")
            match = QUERY.fullmatch(str(reference))
            if not match:
                _fail(f"cannot read the packed query of {task.get('id')!r}: {reference!r}")
            if match["entity"] != ENTITY:
                _fail(f"{task.get('id')!r} reads {match['entity']}, not {ENTITY}")
            query = json.loads(match["body"], object_hook=lambda found: _restore(found, moved))
            queries[task.get("id")] = {
                "single": match["kind"] == "qes",
                "filterGroup": query.get("filterGroup"),
                "limit": query.get("limit"),
            }
    return queries


def _replay(flow: dict[str, Any], queries: dict[str, Any]) -> list[dict[str, Any]]:
    inputs = {"invoiceNumber": NUMBER, "paidBy": PAYER}
    scenarios = [{"inputs": inputs, "records": rows, "queries": queries} for rows, _ in SCENARIOS.values()]
    try:
        result = subprocess.run(
            ["node", str(REPLAY)],
            input=json.dumps({"flow": flow, "scenarios": scenarios}),
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=REPLAY_TIMEOUT_SECONDS,
            # It runs expressions from the flow under test: pass it no credentials.
            env={"PATH": os.environ.get("PATH", os.defpath)},
        )
    except FileNotFoundError:
        _fail("node is not on PATH, so the flow could not be replayed")
    except subprocess.TimeoutExpired:
        _fail(f"the flow was still running after {REPLAY_TIMEOUT_SECONDS} seconds")
    if result.returncode:
        _fail(f"the flow could not be replayed: {result.stderr.strip()[-500:]}")
    return json.loads(result.stdout)


def _is_now(value: Any) -> bool:
    """A date or a time within a day of now, so that any format and timezone of today passes."""
    try:
        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return False
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return abs(datetime.now(timezone.utc) - stamp) < timedelta(days=1, hours=14)


def _check_trace(name: str, target: dict[str, Any] | None, trace: dict[str, Any]) -> None:
    error = trace.get("error")
    if error and not trace.get("faulted"):
        _fail(f"{name}: {error}")

    written = [step["inputs"]["id"] for step in trace["steps"]]
    if target is None:
        if written:
            _fail(f"{name}: updated {written}; nothing should be written")
        return  # Stopping with an error is one way to write nothing.

    if written != [target["Id"]]:
        _fail(f"{name}: updated {written}; expected [{target['Id']!r}]" + (f" ({error})" if error else ""))
    values = trace["steps"][0]["inputs"]["set"]
    if values.get("Status") != "Paid" or values.get("PaidBy") != PAYER or not _is_now(values.get("PaidOn")):
        _fail(f"{name}: wrote {values}; expected Status 'Paid', PaidBy {PAYER!r} and PaidOn the current time")
    if extra := sorted(set(values) - {"Status", "PaidBy", "PaidOn"}):
        _fail(f"{name}: also wrote {extra}")
    vendor = (trace["returned"] or {}).get("vendor")
    if vendor != target["Vendor"]:
        why = f" ({error})" if error else ""
        _fail(f"{name}: returned vendor {vendor!r} after the update; expected {target['Vendor']!r}{why}")


def grade(flow: dict[str, Any], queries: dict[str, Any]) -> None:
    nodes = flow.get("nodes") or []
    if not any(node.get("type") == READ for node in nodes):
        _fail(f"no {READ} node, so there is no packed query to grade")
    for node in nodes:
        if node.get("type") == UPDATE and (entity := node["inputs"]["entityConfig"].get("entityName")) != ENTITY:
            _fail(f"{node.get('id')!r} writes to {entity}, not {ENTITY}")
    for (name, (_, target)), trace in zip(SCENARIOS.items(), _replay(flow, queries)):
        _check_trace(name, target, trace)


def main() -> None:
    flow_file = Path(find_flow_file(flow_glob="InvoiceCloser*.flow"))
    grade(json.loads(flow_file.read_text(encoding="utf-8")), packed_queries(_pack(flow_file)))
    print("OK: only the one unpaid invoice is updated, and its vendor is returned")


if __name__ == "__main__":
    main()
