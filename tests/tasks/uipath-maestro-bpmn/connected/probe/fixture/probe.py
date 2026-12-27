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


for name in NAMES:
    found, took = uip("solution", "resources", "list", "--kind", "Process", "--search", name, "--limit", "100", "--source", "remote")
    rows = [r for r in found.get("Data") or [] if name.lower() in str(r.get("Name")).lower() and str(r.get("Folder")).startswith("Shared")]
    print(f"### {name}: {len(rows)} rows, {took} s")
    for r in rows[:7]:
        got, t = uip("or", "processes", "get", str(r.get("Key")))
        d = got.get("Data") or {}
        print(f"  {r.get('Name')} | {r.get('Type')} | {r.get('Folder')} | in: {fields(d.get('InputArgumentsSchema'))} | out: {fields(d.get('OutputArgumentsSchema'))} | {t} s")
for args in (["login", "status"], ["user"], ["is", "connections", "list", "--all-folders"], ["or", "processes", "list", "--all-folders", "--name", "WeatherAPI"], ["or", "folders", "list"]):
    got, took = uip(*args)
    rows = got.get("Data")
    print("$", " ".join(args), "|", len(rows) if isinstance(rows, list) else type(rows).__name__, "|", took, "s")
    if args[1] == "connections":
        for r in rows or []:
            if r.get("Folder") == "uipath-maestro-flow" or str(r.get("Folder")).endswith("/uipath-maestro-flow"):
                print("  ", r.get("ConnectorKey"), "|", r.get("State"), "| default", r.get("IsDefault"))
