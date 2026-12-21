#!/usr/bin/env python3
"""Check an API workflow that reads a Text and a JSON solution asset via $assets."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, NoReturn

TEXT_ASSET = "ApiBaseUrl"
JSON_ASSET = "ApiConfig"
BASE_URL_HOST = "api.example.com"
ALIAS_RE = re.compile(r"^[A-Za-z_$][\w$]*$")
ORCHESTRATOR_CONNECTOR = "uipath-uipath-orchestrator"
# Get Asset is an IntSvc call to the Orchestrator connector's /assets endpoint.
ASSET_ENDPOINT_RE = re.compile(r"^/assets(?:/|\{|$)", re.IGNORECASE)


def fail(message: str) -> NoReturn:
    sys.exit(f"FAIL: {message}")


def ignored(path: Path) -> bool:
    return "node_modules" in path.parts


def workflow_path() -> Path:
    matches = sorted(
        path
        for path in Path.cwd().rglob("Workflow.json")
        if not ignored(path) and path.parent != Path.cwd()
    )
    if len(matches) != 1:
        fail(f"expected one project Workflow.json, found {len(matches)}")
    return matches[0]


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"cannot read valid JSON from {path}: {exc}")


def declared_aliases(document: dict[str, Any]) -> dict[str, str]:
    """Return {asset name: alias} after checking the declaration shape."""
    assets = document.get("document", {}).get("metadata", {}).get("assets")
    if not isinstance(assets, list):
        fail("document.metadata.assets must be a list")
    aliases: dict[str, str] = {}
    seen: set[str] = set()
    for entry in assets:
        if not isinstance(entry, dict):
            fail("each document.metadata.assets entry must be an object")
        alias, name, value_type = entry.get("alias"), entry.get("name"), entry.get("valueType")
        if not isinstance(alias, str) or not ALIAS_RE.match(alias):
            fail(f"asset alias {alias!r} is not a JavaScript identifier")
        if alias in seen:
            fail(f"asset alias {alias!r} is declared twice")
        seen.add(alias)
        expected_type = {TEXT_ASSET: "text", JSON_ASSET: "json"}.get(name)
        if expected_type is not None:
            if value_type != expected_type:
                fail(f"asset {name} must have valueType {expected_type!r}, got {value_type!r}")
            aliases.setdefault(name, alias)
    for name in (TEXT_ASSET, JSON_ASSET):
        if name not in aliases:
            fail(f"asset {name} is not declared in document.metadata.assets")
    return aliases


def strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for child in value.values() for s in strings(child)]
    if isinstance(value, list):
        return [s for child in value for s in strings(child)]
    return []


def check_workflow(document: dict[str, Any]) -> None:
    aliases = declared_aliases(document)
    text_read = re.compile(rf"\$assets\s*(\?\.|\.)\s*{re.escape(aliases[TEXT_ASSET])}\b")
    json_read = re.compile(rf"\$assets\s*(\?\.|\.)\s*{re.escape(aliases[JSON_ASSET])}\b")
    # A string that reads the JSON asset and names its retries property, e.g.
    # $assets.config.retries, $assets.config?.retries, $assets.config["retries"],
    # or a script that binds the asset and then reads .retries.
    retries = re.compile(r"\bretries\b")
    values = strings(document.get("do", []))
    if not any(text_read.search(v) for v in values):
        fail(f"no expression reads $assets.{aliases[TEXT_ASSET]}")
    if not any(json_read.search(v) and retries.search(v) for v in values):
        fail(f"no expression reads the retries property of $assets.{aliases[JSON_ASSET]}")


def dicts(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, dict):
        return [value] + [d for child in value.values() for d in dicts(child)]
    if isinstance(value, list):
        return [d for child in value for d in dicts(child)]
    return []


def is_get_asset(task: dict[str, Any]) -> bool:
    call = task.get("with")
    return (
        task.get("call") == "UiPath.IntSvc"
        and isinstance(call, dict)
        and call.get("connector") == ORCHESTRATOR_CONNECTOR
        and isinstance(call.get("endpoint"), str)
        and ASSET_ENDPOINT_RE.match(call["endpoint"]) is not None
    )


def check_no_shortcut(document: dict[str, Any]) -> None:
    serialized = json.dumps(document)
    if BASE_URL_HOST in serialized:
        fail(f"Workflow.json hard-codes the asset value ({BASE_URL_HOST})")
    if any(is_get_asset(d) for d in dicts(document.get("do", []))):
        fail("Workflow.json uses a Get Asset activity instead of $assets")


def check_bindings(workflow: Path) -> None:
    bindings_path = workflow.parent / "bindings_v2.json"
    if not bindings_path.is_file():
        fail(f"{bindings_path} is missing")
    bindings = load_json(bindings_path)
    resources = bindings.get("resources") if isinstance(bindings, dict) else None
    if not isinstance(resources, list):
        fail("bindings_v2.json has no resources list")
    for name in (TEXT_ASSET, JSON_ASSET):
        matching = [
            r
            for r in resources
            if isinstance(r, dict)
            and r.get("resource") == "asset"
            and r.get("key") == name
            and r.get("value", {}).get("name", {}).get("defaultValue") == name
        ]
        if len(matching) != 1:
            fail(f"bindings_v2.json needs exactly one asset binding keyed {name}, found {len(matching)}")


def solution_assets() -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for path in Path.cwd().rglob("*.json"):
        if ignored(path) or "resources" not in path.parts:
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        resource = data.get("resource") if isinstance(data, dict) else None
        if isinstance(resource, dict) and resource.get("kind") == "asset":
            found[str(resource.get("name"))] = resource.get("spec") or {}
    return found


def check_solution_resources() -> None:
    assets = solution_assets()
    text = assets.get(TEXT_ASSET)
    if text is None or text.get("type") != "Text" or BASE_URL_HOST not in str(text.get("value", "")):
        fail(f"solution has no Text asset {TEXT_ASSET} holding the base URL")
    config = assets.get(JSON_ASSET)
    if config is None or config.get("type") != "Json":
        fail(f"solution has no Json asset {JSON_ASSET}")
    try:
        value = json.loads(config.get("value") or "")
    except (TypeError, json.JSONDecodeError):
        fail(f"{JSON_ASSET} value is not a JSON string")
    if not isinstance(value, dict) or value.get("retries") != 3:
        fail(f"{JSON_ASSET} value must hold retries 3")


def check_validation(path: Path) -> None:
    result = subprocess.run(
        ["uip", "api-workflow", "validate", str(path), "--output", "json"],
        check=False,
        capture_output=True,
        text=True,
    )
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        fail(f"validator did not return JSON: {exc}")
    if result.returncode != 0 or payload.get("Data", {}).get("Status") != "Valid":
        fail(f"validate did not return Valid: {payload.get('Instructions', '')}")


CHECKS = {"workflow", "no-shortcut", "bindings", "solution-resources", "validation"}


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in CHECKS:
        fail(f"usage: check_asset_read.py {'|'.join(sorted(CHECKS))}")
    check = sys.argv[1]
    path = workflow_path()
    if check == "solution-resources":
        check_solution_resources()
    elif check == "validation":
        check_validation(path)
    else:
        document = load_json(path)
        if not isinstance(document, dict):
            fail("Workflow.json root must be an object")
        if check == "workflow":
            check_workflow(document)
        elif check == "no-shortcut":
            check_workflow(document)
            check_no_shortcut(document)
        else:
            check_bindings(path)
    print(f"OK: asset-read {check} check passed")


if __name__ == "__main__":
    main()
