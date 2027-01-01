#!/usr/bin/env python3
"""TEST ONLY, not for main: where the time of one answer went, as numbers and fixed words, for the public job log.

Reads only the result files the harness writes, by the same layout rule as scrub-run-artifacts.py, never a file an agent
left. Every value printed is a number or one of a fixed set; anything else, or any error, prints nothing and exits 1.
Usage: flame.py <run_dir> <arms.txt> "<task id> <task id> ..."
"""

import json
import pathlib
import re
import sys
from datetime import datetime

RUN, ARMS, IDS = pathlib.Path(sys.argv[1]), {x.split()[0] for x in open(sys.argv[2], encoding="utf-8") if x.strip() and not x.startswith("#")}, set(sys.argv[3].split())
STATUS = {"SUCCESS", "FAILURE", "ERROR", "BUILD_FAILED", "TIMEOUT", "MAX_TURNS_EXHAUSTED"}
FILES = {"model.mjs", "finish.mjs", "add.mjs", "upload.mjs", "fast.mjs", "build.mjs"}
KINDS = {"text", "thinking", "tool_use", "tool_result"}
RESULTS = {"success", "error", "unknown", None}
TOOLS = {"Bash", "Read", "Write", "Edit", "Glob", "Grep", "Skill", "AskUserQuestion", "Task", "Agent", "TodoWrite"}
SCRIPTS = re.compile(r"scripts/(model|finish|add|upload|fast|build)\.mjs")
# what the script asks for, or refuses, by its own fixed texts: only these names and how often each was found are printed
WHY = {"nothing goes in": r"nothing goes in yet", "comes with": r"\(comes with ", "no step sets": r"\(no step sets it\)", "nothing reads": r"nothing reads", "nothing sets or takes": r"nothing sets it and no",
       "how to tell": r"nothing says how to tell", "only one is left": r"only one of them is left", "one after another": r"one after another, since", "ends only": r"ends only ", "each round": r"each round:", "no time": r"no time given",
       "after a timeout": r"as if what it waited for had come", "has to say": r": has to say ", "found": r'"found"', "only ends": r'"onlyEnds"', "open values": r'"openValues"', "lines": r'"lines"', "nothing catches": r"nothing catches",
       "on some ways": r"on only some of the ways", "goes on empty": r"which is empty then", "goes on undone": r"was not done\. When", "no script": r"no script yet", "comes back": r"nothing of this comes back", "tells nobody": r"tells nobody",
       "shows nothing": r"shows nothing", "looks for words": r"looks for words", "replaces": r"replaces what line", "never runs": r"never runs", "in or out": r"gets nothing, and it takes", "app or robot": r"is an app or a system", "no app named": r"and names none", "vague": r"write the name of the value that is",
       "build failed": r" failed\.", "run again": r"run the same command again", "whole reply": r"your whole reply is"}
at = lambda x: datetime.fromisoformat(x).timestamp() * 1000 if x else None


def tool(c: dict) -> str:
    name = c.get("tool_name") if c.get("tool_name") in TOOLS else "other"
    text = json.dumps(c.get("parameters") or {})
    m = SCRIPTS.search(text)
    if m:
        return m[1] + ".mjs"
    return "uip" if name == "Bash" and re.search(r"\buip\b", text) else name


def outline(r: dict, turn: dict) -> list[str]:
    """The pseudocode of the first build, for the made-up requests only: every word that isn't in the skill or in the
    request, both public files of this repo, becomes "_", and so does every number of more than two digits."""
    here = pathlib.Path(__file__).resolve().parents[2]
    ask = here / "tests/tasks/uipath-maestro-bpmn/requests" / r["task_id"].rsplit("-", 1)[1]
    known = {w.lower() for p in [here / "skills/uipath-maestro-bpmn/SKILL.md", *ask.glob("*.yaml")] for w in re.findall(r"[^\W\d_]+", p.read_text(encoding="utf-8"))}
    ok = lambda t: re.fullmatch(r"\d{1,2}|\d,000", t) or all(w.lower() in known for w in re.split(r"[.|-]", t) if w)
    word = lambda m: m[0] if ok(m[0]) else "_"
    mask = lambda x: re.sub(r"[^\s\[\]():\"'<>{}=]+", lambda m: "".join(re.sub(r"[^,;?!]+", word, m[0])) if not re.fullmatch(r"\d,000", m[0]) else m[0], x)
    asked = []
    for c in turn.get("commands") or []:
        said = str(c.get("result_summary") or "")
        if tool(c) == "model.mjs" and (m := re.search(r'"(lines|openValues|notes)": \[(.*?)\n ?\]', said, re.S)):
            # the script's own sentences about the pseudocode, masked the same way; its words are in the skill's public scripts
            known |= {w.lower() for f in (here / "skills/uipath-maestro-bpmn/scripts").glob("*.mjs") for w in re.findall(r"[^\W\d_]+", f.read_text(encoding="utf-8"))}
            asked += [f"OUTLINE ? {m[1]} " + mask(x)[:420] for x in m[2].split("\n") if x.strip()][:8]
    for c in turn.get("commands") or []:
        text = (c.get("parameters") or {}).get("command") or ""
        if tool(c) == "model.mjs" and "<<" in text:
            lines = text.split("\n")[1:60]
            # whole words only: a token that mixes letters and digits, or holds one unknown word, goes as a whole
            return [f"OUTLINE {r['variant_id']} {r['task_id'].rsplit('-', 1)[1]} {r.get('final_status') if r.get('final_status') in STATUS else 'OTHER'}"] + ["OUTLINE | " + mask(x)[:200] for x in lines] + asked
    return []


def main() -> list[str]:
    out = []
    for p in sorted(RUN.glob("*/*/*/task.json")):
        if p.is_symlink() or "artifacts" in p.parts or not p.parent.name.isdigit() or not p.resolve().is_relative_to(RUN.resolve()):
            continue
        r = json.loads(p.read_text(encoding="utf-8"))
        if r.get("variant_id") not in ARMS or r.get("task_id") not in IDS:
            continue
        # one line per try: which checks that count it missed, by their place in the eval's own list
        missed = [i for i, c in enumerate(r.get("success_criteria_results") or []) if type(c.get("score")) in (int, float) and c["score"] < 1]
        out.append("TRY " + json.dumps([r["variant_id"], r["task_id"], int(p.parent.name), r.get("final_status") if r.get("final_status") in STATUS else "OTHER", missed]))
        # the size of the finished process, as the check counted it, which only the log beside the result holds: numbers only
        log = p.with_name("task.log")
        if log.is_file() and not log.is_symlink() and (m := re.search(r"MADE \w+ n=(\d+) all=(\d+) arrows=(\d+)", log.read_text(encoding="utf-8", errors="replace"))):
            out.append("SIZE " + json.dumps([r["variant_id"], r["task_id"], *map(int, m.groups())]))
        for turn in r.get("iterations") or []:
            said = [m for m in turn.get("messages") or [] if m.get("role") == "assistant" and m.get("started_at")]
            if not said:
                continue
            zero = min(at(m["started_at"]) for m in said) - (turn.get("harness_startup_ms") or 0)
            # one row per model call; the CLI splits a call into one message per kind of block
            rows, calls = [], {}
            for m in said:
                k = m.get("message_id") or id(m)
                c = calls.setdefault(k, {"from": at(m["started_at"]), "to": 0, "out": 0, "think": 0, "kinds": [], "in": 0, "write": 0, "read": 0, "thought": 0, "wrote": 0})
                c["to"] = max(c["to"], at(m["completed_at"]))
                for a, b in (("out", "output_tokens"), ("think", "reasoning_tokens"), ("in", "input_tokens"), ("write", "cache_creation_tokens"), ("read", "cache_read_tokens")):
                    c[a] += m.get(b) or 0
                for b in m.get("content_blocks") or []:
                    c["kinds"].append(b["block_type"])
                    c["thought"] += len(b.get("thinking") or "")
                    c["wrote"] += len(json.dumps(b.get("tool_input") or b.get("input") or "", ensure_ascii=False)) + len(b.get("text") or "") if b["block_type"] != "thinking" else 0
            for c in calls.values():
                rows.append((c["from"], ["model", round(c["from"] - zero), round(c["to"] - c["from"]), c["out"], c["think"], c["in"] + c["write"], c["read"], c["thought"], c["wrote"], "+".join(c["kinds"])]))
            for c in turn.get("commands") or []:
                a, b = at(c.get("execution_started_at")), at(c.get("execution_completed_at"))
                if a and b:
                    rows.append((a, [tool(c), round(a - zero), round(b - a), c.get("result_status"), len(json.dumps(c.get("parameters") or {}, ensure_ascii=False))]))
            rows.sort(key=lambda x: x[0])
            def safe(row: list) -> bool:
                head, *rest = row
                if head == "model":
                    *numbers, kinds = rest
                    return all(type(v) in (int, float) for v in numbers) and set(kinds.split("+")) <= KINDS | {""}
                return head in TOOLS | FILES | {"other", "uip"} and all(type(v) in (int, float) for v in rest[:2] + rest[3:]) and rest[2] in RESULTS

            if not all(safe(x) for _, x in rows):
                raise ValueError
            if "# outlines" in pathlib.Path(sys.argv[2]).read_text(encoding="utf-8") and r["task_id"].startswith("skill-bpmn-request-"):
                out += outline(r, turn)
            for c in turn.get("commands") or []:
                if tool(c) == "model.mjs":
                    said = str(c.get("result_summary") or "")
                    out.append("WHY " + json.dumps([r["variant_id"], r["task_id"], c.get("result_status") if c.get("result_status") in RESULTS else None, len(said), {k: n for k, v in WHY.items() if (n := len(re.findall(v, said)))}]))
            number = lambda v: v if type(v) in (int, float) else None
            out.append("FLAME " + json.dumps({"arm": r["variant_id"], "task": r["task_id"], "status": r.get("final_status") if r.get("final_status") in STATUS else "OTHER", "score": number(r.get("weighted_score")), "zero": round(zero), "startup": round(turn.get("harness_startup_ms") or 0), "total": round((turn.get("duration_seconds") or 0) * 1000), "rows": [x[1] for x in rows]}))
    return out


if __name__ == "__main__":
    try:
        print("\n".join(main()))
    except Exception:  # its text could hold a value from the file
        sys.exit(1)
