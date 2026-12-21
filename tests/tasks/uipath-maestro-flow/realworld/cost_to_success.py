#!/usr/bin/env python3
"""Cost to a working flow, per model, from coder-eval run directories.

Usage: cost_to_success.py PERSIST_RUN_DIR [ONE_SHOT_RUN_DIR]

PERSIST_RUN_DIR is a run of experiments/realworld-model-tiers-persist.yaml: the
criteria are checked after every exchange and the dialog stops when they all
pass, so a trial that passed reached a working flow on its last exchange, and
everything it spent up to then is what the user paid for it.

ONE_SHOT_RUN_DIR (optional) is a run of experiments/realworld-model-tiers.yaml,
for the naive "cost per attempt / pass rate" comparison.

Agent cost only: the simulated user and the graders are the measuring
instrument and are reported separately.
"""

import json
import statistics
import sys
from pathlib import Path


def trials(run_dir: Path):
    for task_json in sorted(run_dir.glob("*/*/*/task.json")):
        d = json.loads(task_json.read_text())
        its = d.get("iterations") or []
        sim = d.get("simulation") or {}
        tu = d.get("total_token_usage") or {}
        yield {
            "variant": d["variant_id"],
            "task": d["task_id"],
            "passed": d.get("final_status") == "SUCCESS" or d.get("final_status") == "success",
            "status": d.get("final_status"),
            "score": d.get("weighted_score") or 0.0,
            "stop": sim.get("stop_reason"),
            "exchanges": len(its),
            "cost": tu.get("total_cost_usd") or sum(((i.get("token_usage") or {}).get("total_cost_usd") or 0) for i in its),
            "tokens": tu.get("input_tokens", 0) + tu.get("output_tokens", 0),
            "agent_s": sum(i.get("duration_seconds") or 0 for i in its),
            "wall_s": d.get("duration_seconds") or 0,
            "sim_tokens": (sim.get("simulator_input_tokens") or 0) + (sim.get("simulator_output_tokens") or 0),
        }


def fmt_usd(x):
    return "n/a" if x is None else (f"${x:,.3f}" if x < 1 else f"${x:,.2f}")


def fmt_s(x):
    return "n/a" if x is None else f"{x / 60:,.1f} min"


def mean(xs):
    return statistics.mean(xs) if xs else None


def summarize(rows):
    ok = [r for r in rows if r["passed"]]
    spent = sum(r["cost"] for r in rows)
    return {
        "n": len(rows),
        "ok": len(ok),
        "rate": len(ok) / len(rows) if rows else 0,
        "spent": spent,
        "per_success": spent / len(ok) if ok else None,
        "cost_ok": mean([r["cost"] for r in ok]),
        "cost_fail": mean([r["cost"] for r in rows if not r["passed"]]),
        "exch_ok": mean([r["exchanges"] for r in ok]),
        "exch_med": statistics.median([r["exchanges"] for r in ok]) if ok else None,
        "first_try": sum(1 for r in ok if r["exchanges"] == 1),
        "time_ok": mean([r["agent_s"] for r in ok]),
        "time_per_success": sum(r["agent_s"] for r in rows) / len(ok) if ok else None,
        "tokens_per_success": sum(r["tokens"] for r in rows) / len(ok) if ok else None,
    }


def main():
    persist = list(trials(Path(sys.argv[1])))
    variants = sorted({r["variant"] for r in persist})
    print("## Persistent user: keep going until the graders pass (cap: 10 messages)\n")
    print("| Model | Reached working | Exchanges to working (mean / median) | Agent cost per working flow | Cost of a run that worked | Cost of a run that never did | Agent time per working flow |")
    print("|---|---|---|---|---|---|---|")
    for v in variants:
        s = summarize([r for r in persist if r["variant"] == v])
        exch = "n/a" if s["exch_ok"] is None else f"{s['exch_ok']:.1f} / {s['exch_med']:g}"
        print(f"| {v} | {s['ok']}/{s['n']} ({s['rate']:.0%}) | {exch} | {fmt_usd(s['per_success'])} | {fmt_usd(s['cost_ok'])} | {fmt_usd(s['cost_fail'])} | {fmt_s(s['time_per_success'])} |")
    print("\n'Per working flow' = everything spent across all trials of that model, failed ones included, divided by the trials that ended working.\n")

    print("### Per task (agent cost per working flow; working/trials; mean exchanges for the ones that worked)\n")
    tasks = sorted({r["task"] for r in persist})
    print("| Task | " + " | ".join(variants) + " |")
    print("|---|" + "---|" * len(variants))
    for t in tasks:
        cells = []
        for v in variants:
            s = summarize([r for r in persist if r["variant"] == v and r["task"] == t])
            exch = "" if s["exch_ok"] is None else f", {s['exch_ok']:.1f} exch"
            cells.append(f"{fmt_usd(s['per_success'])} ({s['ok']}/{s['n']}{exch})")
        print(f"| {t} | " + " | ".join(cells) + " |")

    print("\n### Every trial\n")
    print("| Model | Task | Outcome | Ended because | Exchanges | Agent cost | Agent time | Score |")
    print("|---|---|---|---|---|---|---|---|")
    for r in sorted(persist, key=lambda r: (r["variant"], r["task"])):
        print(f"| {r['variant']} | {r['task']} | {'working' if r['passed'] else 'not working'} | {r['stop']} | {r['exchanges']} | {fmt_usd(r['cost'])} | {fmt_s(r['agent_s'])} | {r['score']:.2f} |")

    if len(sys.argv) > 2:
        one = list(trials(Path(sys.argv[2])))
        print("\n## Compared with the one-shot run (user accepts the first \"done\")\n")
        print("| Model | One-shot pass rate | One-shot cost per attempt | Naive cost per success (attempt / pass rate) | Measured cost per working flow, persistent user |")
        print("|---|---|---|---|---|")
        for v in variants:
            o = summarize([r for r in one if r["variant"] == v])
            p = summarize([r for r in persist if r["variant"] == v])
            per_attempt = o["spent"] / o["n"] if o["n"] else None
            naive = fmt_usd(o["per_success"]) if o["per_success"] is not None else "infinite (0 passes)"
            print(f"| {v} | {o['ok']}/{o['n']} | {fmt_usd(per_attempt)} | {naive} | {fmt_usd(p['per_success'])} |")
        tasks_one = sorted({r["task"] for r in one})
        if tasks_one != tasks:
            print(f"\nNote: task sets differ (one-shot: {tasks_one}; persistent: {tasks}).")


if __name__ == "__main__":
    main()
