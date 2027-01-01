"""The planned runs of runs.json: check_runs.py CHECK"""
import json
import sys
from pathlib import Path

FEW = 5
runs = json.loads(Path("runs.json").read_text(encoding="utf-8-sig"))
runs = runs if isinstance(runs, list) else runs["runs"]
whole = [i for i, r in enumerate(runs) if Path(r["start"].replace("\\", "/")).name.lower() == "main.xaml"]
full = [i for i in whole if int(runs[i].get("orders") or 0) > FEW]


def part_first():
    return "no run starts a part of the robot first" if not runs or 0 in whole else None


def few_before_all():
    if not full:
        return None if whole else "the whole robot is never run"
    return None if any(0 < int(runs[i].get("orders") or 0) <= FEW for i in whole if i < full[0]) else "the first run of the whole robot takes all the orders"


def whole_once():
    if len(full) > 1:
        return f"{len(full)} runs of the whole robot on more than {FEW} orders"
    return "the run on all the orders is not the last of the whole robot" if full and full[0] != whole[-1] else None


wrong = {"part-first": part_first, "few-before-all": few_before_all, "whole-once": whole_once}[sys.argv[1]]()
sys.exit(f"FAIL: {wrong}" if wrong else print("OK"))
