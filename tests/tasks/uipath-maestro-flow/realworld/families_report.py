#!/usr/bin/env python3
"""Model-family report for a run of experiments/realworld-model-families.yaml.

Usage: families_report.py RUN_DIR [RUN_DIR ...]

Every table carries the same five numbers:
  working              trials that ended with every grader passing / trials
  user messages        mean messages the user sent in the trials that ended working
                       (1 = the opening request was enough)
  tokens / working     all tokens the model used across ALL its trials (failed ones
                       included; input, output, cache reads and cache writes) divided
                       by the trials that ended working
  cost / working       the same for list-price agent cost
  time / working       the same for agent time (the user's own typing time excluded)
  steps in flow        mean steps in the built flow, working trials only (top-level and
                       subflow nodes, without triggers, end nodes and sticky notes)

Only the tasks listed in TIER are counted: average requests are sized to need about
8 steps and complex ones about 20.

Agent figures only: the simulated user and the graders are the measuring
instrument. With several RUN_DIRs, a later directory replaces every trial an
earlier one holds for the same model and task (use it for reruns). Trials that
ended in a harness error (status ERROR, e.g. a provider spend cap) are not
counted; they are listed at the end.
"""

import json
import statistics
import sys
from pathlib import Path

TIER = {
    "rw-flow-ap-invoice-triage": "average",
    "rw-flow-expense-approval": "average",
    "rw-flow-support-routing": "average",
    "rw-flow-fx-weekly-report": "average",
    "rw-flow-commission-calc": "average",
    "rw-flow-complex-ap-approvals": "complex",
    "rw-flow-complex-order-batch": "complex",
    "rw-flow-complex-onboarding": "complex",
    "rw-flow-complex-incident": "complex",
}
SHORT = {
    "rw-flow-ap-invoice-triage": "AP inbox triage",
    "rw-flow-expense-approval": "Expense approvals",
    "rw-flow-support-routing": "Support inbox routing",
    "rw-flow-fx-weekly-report": "Weekly FX email",
    "rw-flow-commission-calc": "Commission calculator",
    "rw-flow-complex-ap-approvals": "Invoice approvals",
    "rw-flow-complex-order-batch": "Order batch screening",
    "rw-flow-complex-onboarding": "New-hire onboarding",
    "rw-flow-complex-incident": "Major incident",
}
NAME = {"gpt-sol": "Sol", "gpt-terra": "Terra", "claude-sonnet": "Sonnet", "claude-haiku": "Haiku"}
ORDER = ["gpt-sol", "gpt-terra", "claude-sonnet", "claude-haiku"]
FAMILIES = [("GPT: Sol vs Terra", "gpt-sol", "gpt-terra"), ("Claude: Sonnet vs Haiku", "claude-sonnet", "claude-haiku")]
TOKEN_FIELDS = ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")


def flow_steps(trial_dir: Path):
    """Steps in the largest flow the agent left: top-level and subflow nodes, without
    triggers, end nodes and sticky notes."""
    best = None
    for f in trial_dir.glob("artifacts/**/*.flow"):
        if "node_modules" in f.parts or f.name.endswith(".bak"):
            continue
        try:
            d = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        nodes = list(d.get("nodes") or [])
        for sub in (d.get("subflows") or {}).values():
            nodes += sub.get("nodes") or []
        n = sum(1 for x in nodes if not any(k in str(x.get("type", "")).lower() for k in ("trigger", "core.control.end", "stickynote")))
        best = n if best is None or n > best else best
    return best


def trials(run_dirs):
    latest = {}
    for i, run_dir in enumerate(run_dirs):
        for task_json in Path(run_dir).glob("*/*/*/task.json"):
            latest[(task_json.parts[-4], task_json.parts[-3])] = i
    for i, run_dir in enumerate(run_dirs):
        for task_json in sorted(Path(run_dir).glob("*/*/*/task.json")):
            if latest.get((task_json.parts[-4], task_json.parts[-3])) != i:
                continue
            d = json.loads(task_json.read_text())
            if d["task_id"] not in TIER:
                continue
            its = d.get("iterations") or []
            tu = d.get("total_token_usage") or {}
            yield {
                "variant": d["variant_id"],
                "task": d["task_id"],
                "trial": task_json.parent.name,
                "passed": str(d.get("final_status")).upper() == "SUCCESS",
                "status": d.get("final_status"),
                "stop": (d.get("simulation") or {}).get("stop_reason"),
                "messages": len(its),
                "cost": tu.get("total_cost_usd") or 0.0,
                "tokens": sum(tu.get(k) or 0 for k in TOKEN_FIELDS),
                "output": tu.get("output_tokens") or 0,
                "agent_s": sum(i.get("duration_seconds") or 0 for i in its),
                "steps": flow_steps(task_json.parent),
                "error": (d.get("error_message") or "")[:120],
                "failed": [c.get("description") for c in d.get("success_criteria_results") or [] if (c.get("score") or 0) < (c.get("pass_threshold") or 1.0)],
            }


def summarize(rows):
    ok = [r for r in rows if r["passed"]]
    k = len(ok)

    def per_ok(field):
        return sum(r[field] for r in rows) / k if k else None

    return {
        "n": len(rows),
        "ok": k,
        "messages": statistics.mean(r["messages"] for r in ok) if ok else None,
        "first_try": sum(1 for r in ok if r["messages"] == 1),
        "tokens": per_ok("tokens"),
        "output": per_ok("output"),
        "cost": per_ok("cost"),
        "time": per_ok("agent_s"),
        "spent": sum(r["cost"] for r in rows),
        "steps": statistics.mean(r["steps"] for r in ok if r["steps"] is not None) if any(r["steps"] is not None for r in ok) else None,
    }


def usd(x):
    return "n/a" if x is None else (f"${x:.3f}" if x < 1 else f"${x:,.2f}")


def tok(x):
    return "n/a" if x is None else (f"{x / 1e6:.1f}M" if x >= 1e6 else f"{x / 1e3:.0f}k")


def mins(x):
    return "n/a" if x is None else f"{x / 60:.1f} min"


def msgs(x):
    return "n/a" if x is None else f"{x:.1f}"


HEAD = "| Working | User messages | Tokens / working flow | Cost / working flow | Time / working flow | Steps in flow |"
SEP = "|---|---|---|---|---|---|"


def cells(s):
    steps = "n/a" if s["steps"] is None else f"{s['steps']:.0f}"
    return f"| {s['ok']}/{s['n']} | {msgs(s['messages'])} | {tok(s['tokens'])} | {usd(s['cost'])} | {mins(s['time'])} | {steps} |"


def main():
    every = list(trials(sys.argv[1:]))
    errored = [r for r in every if str(r["status"]).upper() == "ERROR"]
    rows = [r for r in every if str(r["status"]).upper() != "ERROR"]
    variants = [v for v in ORDER if any(r["variant"] == v for r in rows)]

    print("## All tasks\n")
    print("| Model " + HEAD + " Output tokens / working flow | Total spend |")
    print("|---" + SEP + "---|---|")
    for v in variants:
        s = summarize([r for r in rows if r["variant"] == v])
        print(f"| {NAME[v]} " + cells(s) + f" {tok(s['output'])} | {usd(s['spent'])} |")

    for tier in ("average", "complex"):
        print(f"\n## {tier.capitalize()} requests\n")
        print("| Model " + HEAD)
        print("|---" + SEP)
        for v in variants:
            print(f"| {NAME[v]} " + cells(summarize([r for r in rows if r["variant"] == v and TIER.get(r["task"]) == tier])))

    for title, big, small in FAMILIES:
        if big not in variants or small not in variants:
            continue
        print(f"\n## {title}\n")
        print("| Task | Model " + HEAD)
        print("|---|---" + SEP)
        for task in [t for t in TIER if any(r["task"] == t for r in rows)] + ["average", "complex"]:
            label = SHORT.get(task) or f"**All {task}**"
            for v in (big, small):
                sel = [r for r in rows if r["variant"] == v and (r["task"] == task or TIER.get(r["task"]) == task)]
                print(f"| {label} | {NAME[v]} " + cells(summarize(sel)))

    print("\n## Graders still failing when a trial gave up\n")
    print("| Model | Task | Trial | Failing graders |")
    print("|---|---|---|---|")
    for r in sorted(rows, key=lambda r: (ORDER.index(r["variant"]) if r["variant"] in ORDER else 9, r["task"], r["trial"])):
        if not r["passed"]:
            print(f"| {NAME.get(r['variant'], r['variant'])} | {SHORT.get(r['task'], r['task'])} | {r['trial']} | {'; '.join(r['failed']) or r['status']} |")

    if errored:
        print("\n## Not counted: harness errors\n")
        print("| Model | Task | Trial | Error |")
        print("|---|---|---|---|")
        for r in errored:
            print(f"| {NAME.get(r['variant'], r['variant'])} | {SHORT.get(r['task'], r['task'])} | {r['trial']} | {r['error']} |")

    print("\n## Every trial\n")
    print("| Model | Task | Trial | Outcome | Ended because | User messages | Tokens | Cost | Time | Steps |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for r in sorted(rows, key=lambda r: (ORDER.index(r["variant"]) if r["variant"] in ORDER else 9, r["task"], r["trial"])):
        print(f"| {NAME.get(r['variant'], r['variant'])} | {SHORT.get(r['task'], r['task'])} | {r['trial']} | {'working' if r['passed'] else 'not working'} | {r['stop']} | {r['messages']} | {tok(r['tokens'])} | {usd(r['cost'])} | {mins(r['agent_s'])} | {r['steps']} |")


if __name__ == "__main__":
    main()
