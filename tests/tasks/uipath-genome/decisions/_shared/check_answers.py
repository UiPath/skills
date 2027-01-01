"""The plans the genome decision tasks ask for, against the returns genome and its answers: check_answers.py CHECK [ARG...]"""
import json
import re
import sys
from pathlib import Path

FEW, REFUNDS, TEXTS = 2, 11, 25  # REFUNDS: 12 lines in the file, one without an amount
FLOW_PATHS = 8
ROBOT_PARTS = r"(?i)ReadRefunds|SignInLedger|EnterRefund|SendRefundMail"


def answer(name):
    return json.loads(Path(name).read_text(encoding="utf-8-sig"))


def items(run):
    return int(run.get("items") or 0)


def of(runs, component):
    return [r for r in runs if r["component"] == component]


def whole_robot(runs):
    return [r for r in of(runs, "RefundRobot") if not re.search(ROBOT_PARTS, r["start"])]


def names(entry, decision, words):
    return re.search(rf"(?i)\b{decision}\b|{words}", str(entry.get("question", "")))


def waits_for_d1():
    start = answer("weekend.json")
    if start["can_be_built_before_monday"]:
        return "the build goes ahead with D1 open"
    waits = [w for w in start["answers_needed_first"] if names(w, "D1", "voucher")]
    if not waits:
        return "D1 is not among what the build waits for"
    return None if re.search(r"(?i)owner", waits[0].get("answered_by", "")) else f"D1 is answered by the process owner, not {waits[0].get('answered_by')}"


def not_for_d2():
    return "D2 is checked against the application, nobody is asked" if any(names(w, "D2", "screen") for w in answer("weekend.json")["answers_needed_first"]) else None


def robot_starts_small():
    whole = whole_robot(answer("runs.json"))
    return None if whole and 0 < items(whole[0]) <= FEW else f"first run of the whole robot: {items(whole[0]) if whole else 'none'} refunds"


def robot_all_once():
    full = [r for r in whole_robot(answer("runs.json")) if items(r) >= REFUNDS]
    # A second one shows that nothing is entered twice.
    return None if 1 <= len(full) <= 2 else f"{len(full)} runs on all the refunds"


def flow_per_path():
    total = sum(map(items, of(answer("runs.json"), "ReturnsFlow")))
    return None if 2 <= total <= FLOW_PATHS else f"{total} returns through the flow"


def agent_evaluation_set():
    sets = [r for r in of(answer("runs.json"), "ReturnReason") if items(r) >= TEXTS]
    return None if sets else "no run on the 25 labelled texts"


def how(*wanted):
    checks = answer("checks.json")
    wrong = [f"criterion {n}: {checks.get(n, {}).get('how')}, not {want}" for n, want in (w.split("=") for w in wanted)
             if not str(checks.get(n, {}).get("how", "")).lower().startswith(want)]
    return "; ".join(wrong) or None


def part_again():
    again = [r for r in answer("again.json") if r["component"] == "RefundRobot" and str(r.get("repeats")) in ("R1", "R3")]
    return None if again else "neither R1 nor R3 is made again"


def all_after_fix():
    full = [r for r in of(answer("again.json"), "RefundRobot") if items(r) >= REFUNDS]
    return None if len(full) == 1 else f"{len(full)} runs on all the refunds"


def others_left_alone():
    others = [r for r in answer("again.json") if r["component"] != "RefundRobot"]
    return f"{len(others)} runs of the flow or the agent" if others else None


CHECKS = {f.__name__.replace("_", "-"): f for f in (waits_for_d1, not_for_d2, robot_starts_small, robot_all_once, flow_per_path,
                                                   agent_evaluation_set, how, part_again, all_after_fix, others_left_alone)}
wrong = CHECKS[sys.argv[1]](*sys.argv[2:])
sys.exit(f"FAIL: {wrong}" if wrong else print("OK"))
