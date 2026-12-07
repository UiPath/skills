#!/usr/bin/env python3
"""TimerHoldCase: a wait-for-timer whose duration comes from the holdFor input.

Plan check: the case's only task is a wait-for-timer with `timerType:
timeDuration` whose value reads holdFor's variable directly (`=js:vars.<id>`,
`=js:(vars.<id>)` or `=vars.<id>`). `<id>` is the variable the manual trigger's
output copies the start value into, so the start value reaches the timer.
holdFor defaults to PT10S. A literal or another variable fails.

Run check (default): also runs the case once under `uip maestro case debug` and
requires that wait-for-timer task to complete. `--plan-only` skips the run.
"""

from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from _shared.case_run_evidence import assert_completed, fail  # noqa: E402
from _shared.case_check import get_variables, iter_tasks, read_caseplan, run_debug  # noqa: E402

INPUT = "holdFor"
DEFAULT = "PT10S"
# Every spelling that reads one case variable directly and that the runtime or
# the Designer produces: `=js:vars.x` (Designer pick), `=js:(vars.x)` (Designer
# expression editor), and bare `=vars.x` (runs: a 10 s timer on PT10S, probe
# runs 47904781504 and 47904788365). Anything else is not a plain read.
VAR = re.compile(r"vars\.([A-Za-z_]\w*)")


def read_of(value: str) -> str | None:
    """The variable id a value reads directly, or None for anything else.

    Accepts `=vars.x`, `=js:vars.x` and `=js:` with balanced parentheses around
    the read (`=js:(vars.x)`, `=js:((vars.x))`); the parens are JS, so bare `=`
    takes none.
    """
    text = value.strip()
    if text.startswith("=js:"):
        body = text[4:].strip()
        while body.startswith("(") and body.endswith(")"):
            body = body[1:-1].strip()
    elif text.startswith("="):
        body = text[1:].strip()
    else:
        return None
    m = VAR.fullmatch(body)
    return m.group(1) if m else None


def _rows(plan: dict, group: str) -> list[dict]:
    return [v for v in get_variables(plan).get(group) or [] if str(v.get("name") or "") == INPUT]


def companion_id(plan: dict) -> str:
    """The id `vars.` resolves for holdFor, proven by the manual trigger's binding.

    The input's `inputs` row is the trigger's formal slot; the trigger output
    `{source: =vars.<slot id>, var: <companion id>}` copies the start value into
    the `inputOutputs` variable. A matching name alone does not prove the start
    value reaches the variable, so the binding is followed.
    """
    slots = {str(v.get("id")) for v in _rows(plan, "inputs") if v.get("id")}
    companions = {str(v.get("id")) for v in _rows(plan, "inputOutputs") if v.get("id")}
    if not slots or not companions:
        fail(f"no input named {INPUT} is declared")
    for node in plan.get("nodes") or []:
        if "trigger" not in str(node.get("type") or "").lower():
            continue
        for out in ((node.get("data") or {}).get("inputs") or {}).get("outputs") or []:
            src = read_of(str(out.get("source") or ""))
            if src in slots and str(out.get("var") or "") in companions:
                return str(out["var"])
    fail(
        f"no trigger output copies the {INPUT} start value into its variable: expected "
        f"source =vars.<one of {sorted(slots)}> and var <one of {sorted(companions)}>"
    )
    raise AssertionError("unreachable")


def _hold_for_default(plan: dict) -> str | None:
    for v in _rows(plan, "inputs"):
        return None if v.get("default") is None else str(v.get("default"))
    return None


def timer_task(plan: dict) -> dict:
    """The case's only task: a duration timer that reads holdFor's variable."""
    tasks = list(iter_tasks(plan))
    if len(tasks) != 1:
        fail(f"the request asks for exactly one task; found {len(tasks)}: {[(t.get('displayName'), t.get('type')) for t in tasks]}")
    task = tasks[0]
    if task.get("type") != "wait-for-timer":
        fail(f"the case's only task is {task.get('type')!r}, not a wait-for-timer")
    var_id = companion_id(plan)
    default = _hold_for_default(plan)
    if default != DEFAULT:
        fail(f"input {INPUT} defaults to {default!r}, expected {DEFAULT!r}; declare {INPUT} with default {DEFAULT}")
    data = task.get("data") or {}
    value = str(data.get("timeDuration") or "")
    if data.get("timerType") != "timeDuration" or read_of(value) != var_id:
        fail(
            f"the timer does not read {INPUT}'s variable ({var_id!r}) as a duration: "
            f"timerType={data.get('timerType')!r} timeDuration={value!r}"
        )
    return task


def main() -> None:
    plan = read_caseplan()
    task = timer_task(plan)
    if "--plan-only" in sys.argv[1:]:
        print(f"OK: timer {task.get('displayName')!r} reads {INPUT} as {task['data']['timeDuration']}")
        return
    payload = run_debug(timeout=840)
    assert_completed(payload, task)
    print(f"OK: debug Completed; timer {task.get('displayName')!r} reading {INPUT} completed")


if __name__ == "__main__":
    main()
