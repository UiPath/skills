#!/usr/bin/env python3
"""TEST ONLY, not for main: how long each step of each run took, from the raw results, before they are scrubbed.

The job log is public and a run carries a login, so nothing an agent or a command wrote is printed: a line holds
milliseconds, counts and words from the lists below, and a command that is in none of them is "other".
"""

from __future__ import annotations

import json
import pathlib
import re
import sys
from datetime import datetime, timezone

# The commands of uip that get a name, longest first when they are matched.
UIP = sorted((
    "login", "login status", "user", "tools", "docsai ask", "solution init", "solution upload", "solution download", "solution pack", "solution publish",
    "solution projects add", "solution projects import", "solution projects list", "solution resources list", "solution resources get",
    "solution resources refresh", "solution resources add", "solution resources edit", "solution restore",
    "or processes list", "or processes get", "or folders list", "or queues list", "or jobs", "or packages", "or releases",
    "is connections list", "is connections ping", "is connections base-url", "is connectors list", "is activities list", "is resources list", "is resources describe", "is resources run",
    "is triggers", "df entities list", "rules list",
    "maestro bpmn init", "maestro bpmn check", "maestro bpmn compile", "maestro bpmn decompile", "maestro bpmn format", "maestro bpmn refresh",
    "maestro bpmn validate", "maestro bpmn merge", "maestro bpmn pack", "maestro bpmn debug", "maestro bpmn registry catalog", "maestro bpmn registry pull",
    "maestro bpmn registry search", "maestro bpmn registry list", "maestro bpmn registry get", "maestro registry pull", "maestro registry search",
    "maestro registry describe", "maestro registry prepare", "maestro flow registry",
), key=len, reverse=True)
SCRIPTS = ("model", "finish", "add", "upload", "bind", "lookup", "list", "elements")
WORDS = ("npm install", "npm ls", "npm root", "npm view", "npx", "node", "python3", "python", "sleep", "grep", "rg", "find", "sed", "cat", "head", "tail", "jq", "ls", "mkdir", "mv", "cp", "rm", "cd", "pwd", "test", "echo", "which")


def uip_label(words: str) -> str:
    return next((u for u in UIP if words == u or words.startswith(u + " ")), "uip other")


def bash_labels(command: str) -> list[str]:
    found = []
    for m in re.finditer(r"/scripts/(\w+)\.mjs", command):
        if m[1] in SCRIPTS:
            found.append((m.start(), f"{m[1]}.mjs" + (" naming resources" if m[1] in ("model", "add") and re.search(r"\]?\s*->|->\s", command) else "")))
    for m in re.finditer(r"(?:^|[\s;&|(\"'`])(?:uip|\$UIP)((?:\s+[a-z][a-z-]*){1,4})", command):
        found.append((m.start(), "uip: " + uip_label(" ".join(m[1].split()))))
    if re.search(r"\.bpmn\.ts\b", command) and re.search(r"<<|>\s*\S+\.bpmn\.ts|sed -i|write", command):
        found.append((-1, "write process source"))
    if re.search(r"/skills/[\w-]+/(?:SKILL|references|examples)|/references/\S+\.md", command):
        found.append((-1, "read skill"))
    elif re.search(r"maestro-builder-sdk/dist|bpmn-api\.md|api-(?:members|index)\.md", command):
        found.append((-1, "read sdk"))
    if not found:
        for w in WORDS:
            if m := re.search(rf"(?:^|[\s;&|(]){re.escape(w)}\b", command):
                found.append((m.start(), w))
        found = sorted(found)[:2]
    seen: list[str] = []
    for _, label in sorted(found):
        if label not in seen:
            seen.append(label)
    return seen[:14] or ["other"]


def labels(command: dict) -> list[str]:
    tool, p = command.get("tool_name"), command.get("parameters") or {}
    if tool == "Bash":
        return bash_labels(str(p.get("command") or ""))
    if tool == "Skill":
        name = str(p.get("skill") or p.get("command") or "").split(":")[-1]
        return ["load skill" + (f" {name}" if name in ("uipath-maestro-bpmn", "uipath-solution", "uipath-platform") else "")]
    if tool in ("Read", "Grep", "Glob"):
        path = str(p.get("file_path") or p.get("path") or p.get("pattern") or "")
        return ["read skill" if "/skills/" in path else "read sdk" if "maestro-builder-sdk" in path else "read own files"]
    if tool in ("Write", "Edit", "MultiEdit"):
        return ["write process source" if str(p.get("file_path") or "").endswith(".bpmn.ts") else "write file"]
    return [{"AskUserQuestion": "ask user", "TodoWrite": "todo", "Agent": "subagent", "Task": "subagent", "ToolSearch": "find tool"}.get(tool, "other")]


def known_words() -> set[str]:
    """The words of the skill's own scripts, which are public: a message is printed with every other word masked."""
    text = " ".join(f.read_text(encoding="utf-8") for f in pathlib.Path("skills/uipath-maestro-bpmn/scripts").glob("*.mjs"))
    return {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z'-]*", text)}


def whys(command: dict, known: set[str]) -> list[str]:
    """Why model.mjs sent the agent back: its own lines, without what they quote or name."""
    if command.get("tool_name") != "Bash" or "model.mjs" not in str((command.get("parameters") or {}).get("command")):
        return []
    said = str(command.get("result_summary") or "")
    found = re.search(r'"lines":\s*(\[.*?\n?\s*\])\s*[,}]', said, re.S)
    try:
        lines = json.loads(found[1]) if found else []
    except ValueError:
        lines = re.findall(r'line \d+ [^\n]+', found[1])
    out = [] if lines else ["(more: " + ",".join(k for k in ("needs", "openValues", "onlyEnds", "ask", "uploadError") if f'"{k}"' in said) + ")"]
    for line in lines[:4]:
        # quotes, brackets and what follows a semicolon hold names from the tenant or the request, so they go first; a word
        # then has to be plain ASCII and one of the scripts' own, or it is masked
        line = re.sub(r"\([^()]*\)?|\[[^\[\]]*\]?|-> .*", "", re.sub(r'"[^"]*("|$)', "#", re.sub(r'^line \d+ ".*?": ', "", str(line)))).split(";")[0]
        out.append(" ".join("#" if w.strip(".,:") == "#" else w if re.fullmatch(r"[A-Za-z][A-Za-z'-]*[.,:]?", w) and w.rstrip(".,:").lower() in known else "…" for w in line.split())[:200])
    return out


def ms(value: str | None) -> float | None:
    if not value:
        return None
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).timestamp() * 1000


KNOWN = known_words()


def timeline(raw: dict) -> dict:
    turns, uips = [], []
    for it in raw.get("iterations") or []:
        said = [m for m in it.get("messages") or [] if m.get("role") == "assistant" and not m.get("parent_tool_use_id") and m.get("started_at")]
        ran = [c for c in it.get("commands") or [] if c.get("execution_started_at")]
        if not said:
            continue
        t0 = ms(said[0]["started_at"]) - (it.get("harness_startup_ms") or 0)
        by_id = {c.get("tool_id"): c for c in ran}
        gens = []
        for m in said:
            blocks = m.get("content_blocks") or []
            leads = [labels(by_id[i])[0] for i in m.get("tool_use_ids") or [] if i in by_id]
            gens.append([round(ms(m["started_at"]) - t0), round(ms(m["completed_at"]) - t0), "+".join(sorted({b.get("block_type") for b in blocks if b.get("block_type") in ("text", "thinking", "tool_use")})),
                         leads[0] if leads else "", int(m.get("output_tokens") or 0)])
        tools = [[round(ms(c["execution_started_at"]) - t0), round(ms(c.get("execution_completed_at") or c["execution_started_at"]) - t0), labels(c), c.get("result_status") if c.get("result_status") in ("success", "error") else "unknown"] for c in ran]
        turns.append({"why": [w for c in ran if (w := whys(c, KNOWN))], "t0": round(t0), "seconds": round(float(it.get("duration_seconds") or 0), 1), "startup": round(it.get("harness_startup_ms") or 0), "teardown": round(it.get("harness_teardown_ms") or 0), "gens": gens, "tools": tools})
    for c in raw.get("success_criteria_results") or []:
        if str(c.get("description")).startswith("UIPTIMES"):
            for m in re.finditer(r"@(\d{13}) (\d{1,7}) (\d{1,3})((?: [a-z-]+){0,4});", str(c.get("details"))):
                uips.append([int(m[1]), int(m[2]), int(m[3]), uip_label(m[4].strip())])
    return {"turns": turns, "uip": uips}


STATUSES = ("SUCCESS", "FAILURE", "ERROR", "TIMEOUT", "MAX_TURNS_EXHAUSTED")


def main() -> None:
    # the harness's own result files only, <variant>/<task>/<NN>/task.json: never one an agent wrote in its folder
    root = pathlib.Path(sys.argv[1])
    for path in sorted(root.rglob("task.json")):
        parts = path.relative_to(root).parts
        if path.is_symlink() or "artifacts" in parts or len(parts) < 4 or not re.fullmatch(r"\d{2}", parts[-2]):
            continue
        raw = json.loads(path.read_text(encoding="utf-8"))
        task = re.sub(r"[^a-z0-9/_-]", "", str(raw.get("task_id")))
        try:
            line = timeline(raw)
        except Exception as e:  # noqa: BLE001 - the kind of error only, never its text
            line = {"unread": type(e).__name__}
        print("TIMELINE " + json.dumps({"task": task, "arm": sys.argv[2], "status": raw.get("final_status") if raw.get("final_status") in STATUSES else "unknown", **line}, separators=(",", ":")))


if __name__ == "__main__":
    main()
