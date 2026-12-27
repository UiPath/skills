"""TEST ONLY, not for main: which of the resources this repo's evals already name are on the tenant, and how long uip takes to say so."""
import json, os, re, subprocess, time

NAMES = ["WeatherAPI", "EmailDrafter", "CountLetters", "ProcurementProcess", "HelpDeskLookup", "FibonacciRPA", "ProjectEuler",
         "FinancialPostingFunction", "NameToAge", "CaseTest", "acme-echo"]


def uip(*args):
    began = time.time()
    out = subprocess.run(["uip", *args, "--output", "json"], capture_output=True, text=True, timeout=180).stdout
    took = round(time.time() - began, 1)
    try:
        return json.loads(out[out.index("{"):]), took
    except ValueError:
        return {}, took


def fields(text):
    try:
        schema = json.loads(text or "{}")
    except (TypeError, ValueError):
        return "?"
    need = schema.get("required") or []
    return ", ".join(f"{k}{'*' if k in need else ''}:{v.get('type')}" for k, v in (schema.get("properties") or {}).items() if isinstance(v, dict))


for args in (["is", "connections", "list", "--all-folders"], ["or", "processes", "list", "--all-folders", "--name", "WeatherAPI"], ["or", "folders", "list"]):
    got, took = uip(*args)
    rows = got.get("Data")
    print("$", " ".join(args), "|", len(rows) if isinstance(rows, list) else type(rows).__name__, "|", took, "s")
    if args[1] == "connections":
        for r in rows or []:
            if r.get("ConnectorKey") in ("uipath-salesforce-slack", "uipath-microsoft-outlook365", "uipath-atlassian-jira", "uipath-google-gmail"):
                pinged, t = uip("is", "connections", "ping", str(r.get("Id")))
                where = str(r.get("Folder"))
                print("  ", r.get("ConnectorKey"), "|", where if "uipath-maestro" in where or where == "Shared" else "another folder", "|", r.get("State"), "| default", r.get("IsDefault"), "| ping", pinged.get("Result"), t, "s")
