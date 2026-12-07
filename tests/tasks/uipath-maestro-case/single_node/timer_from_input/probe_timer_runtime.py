#!/usr/bin/env python3
"""Eval-only probe (eval/case-timer-baseline, never merged): debug whatever
wait-for-timer the agent wrote, with no plan gate, and print how it ended.
Answers: does a bare `=vars.holdFor` timer duration fault at runtime?"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from _shared.case_check import SuspendedRun, format_debug_failure, iter_tasks, read_caseplan, start_debug  # noqa: E402
from _shared.case_run_evidence import execution_of  # noqa: E402

plan = read_caseplan()
timers = [t for t in iter_tasks(plan) if t.get("type") == "wait-for-timer"]
for t in timers:
    d = t.get("data") or {}
    print(f"PROBE plan: timer {t.get('displayName')!r} timerType={d.get('timerType')!r} timeDuration={d.get('timeDuration')!r}")
if not timers:
    print("PROBE plan: no wait-for-timer task"); sys.exit(1)
payload = start_debug(timeout=840, suspended=SuspendedRun.PARKED) or {}
status = payload.get("finalStatus") or payload.get("FinalStatus") or payload.get("status")
print(f"PROBE run: finalStatus={status!r}")
for t in timers:
    ex = execution_of(payload, str(t.get("id")))
    print(f"PROBE run: timer {t.get('displayName')!r} execution={json.dumps(ex, default=str)[:600]}")
print("PROBE detail:", format_debug_failure(payload)[:2000])
sys.exit(0 if status in ("Completed", "Successful") else 1)
