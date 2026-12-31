#!/usr/bin/env python3
"""TEST ONLY, not for main: where the time of one answer went, as numbers and fixed words, for the public job log."""

import json
import pathlib
import re
import sys
from datetime import datetime

TOOLS = {"Bash", "Read", "Write", "Edit", "Glob", "Grep", "Skill", "AskUserQuestion", "Task", "Agent", "TodoWrite"}
SCRIPTS = re.compile(r"scripts/(model|finish|add|upload|fast|build)\.mjs")
at = lambda x: datetime.fromisoformat(x).timestamp() * 1000 if x else None


def tool(c: dict) -> str:
    name = c.get("tool_name") if c.get("tool_name") in TOOLS else "other"
    text = json.dumps(c.get("parameters") or {})
    m = SCRIPTS.search(text)
    if m:
        return m[1] + ".mjs"
    return "uip" if name == "Bash" and re.search(r"\buip\b", text) else name


for p in sorted(pathlib.Path(sys.argv[1]).rglob("task.json")):
    r = json.loads(p.read_text(encoding="utf-8"))
    for turn in r.get("iterations") or []:
        said = [m for m in turn.get("messages") or [] if m.get("role") == "assistant" and m.get("started_at")]
        if not said:
            continue
        zero = min(at(m["started_at"]) for m in said) - (turn.get("harness_startup_ms") or 0)
        # one row per model call; the CLI splits a call into one message per kind of block
        rows, calls = [], {}
        for m in said:
            k = m.get("message_id") or id(m)
            c = calls.setdefault(k, {"from": at(m["started_at"]), "to": 0, "out": 0, "think": 0, "kinds": [], "in": 0, "write": 0, "read": 0})
            c["to"] = max(c["to"], at(m["completed_at"]))
            for a, b in (("out", "output_tokens"), ("think", "reasoning_tokens"), ("in", "input_tokens"), ("write", "cache_creation_tokens"), ("read", "cache_read_tokens")):
                c[a] += m.get(b) or 0
            c["kinds"] += [b["block_type"] for b in m.get("content_blocks") or []]
        for c in calls.values():
            rows.append((c["from"], ["model", round(c["from"] - zero), round(c["to"] - c["from"]), c["out"], c["think"], c["in"] + c["write"], c["read"], "+".join(c["kinds"])]))
        for c in turn.get("commands") or []:
            a, b = at(c.get("execution_started_at")), at(c.get("execution_completed_at"))
            if a and b:
                rows.append((a, [tool(c), round(a - zero), round(b - a), c.get("result_status")]))
        rows.sort(key=lambda x: x[0])
        ok = {"text", "thinking", "tool_use", "tool_result", "success", "error", "unknown", None}
        assert all(isinstance(v, (int, float)) or v in ok or v in TOOLS | {"other", "uip", "model"} or v.endswith(".mjs") or set(v.split("+")) <= ok | {""} for _, x in rows for v in x)
        print("FLAME " + json.dumps({"arm": r.get("variant_id"), "task": r.get("task_id"), "status": r.get("final_status"), "score": r.get("weighted_score"), "startup": round(turn.get("harness_startup_ms") or 0), "total": round((turn.get("duration_seconds") or 0) * 1000), "rows": [x[1] for x in rows]}))
