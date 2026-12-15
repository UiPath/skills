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


def _bag(node: dict) -> dict:
    """A trigger's settings: `data.inputs` on uipath.case.trigger, `data.uipath` on the legacy type.

    Mirrors the builder SDK's `triggerData` (decompile.ts at v6.120.17).
    """
    data = node.get("data") or {}
    return (data.get("inputs") if node.get("type") == "uipath.case.trigger" else data.get("uipath")) or {}


def _manual_triggers(plan: dict) -> list[dict]:
    """Trigger nodes the SDK reads as manual: no serviceType, or the manual one ('None')."""
    nodes = [n for n in plan.get("nodes") or [] if n.get("type") in ("uipath.case.trigger", "case-management:Trigger")]
    return [n for n in nodes if _bag(n).get("serviceType") in (None, "", "None")]


def hold_for_binding(plan: dict) -> tuple[str, dict]:
    """(variable id, slot row) for the holdFor value a manual start supplies.

    A manual starter's output `{source: =vars.<slot id>, var: <id>}` copies its
    `inputs` slot into the `inputOutputs` variable; both rows must belong to that
    starter (`elementId`). The default is read from that exact slot, so a second
    input sharing the name cannot stand in for it.
    """
    variables = get_variables(plan)
    named_slots = [v for v in variables.get("inputs") or [] if str(v.get("name") or "") == INPUT]
    if not named_slots:
        fail(f"no input named {INPUT} is declared")
    manual = _manual_triggers(plan)
    if not manual:
        fail("the case has no manual starter, so nothing supplies holdFor when someone starts it by hand")
    for trigger in manual:
        tid = trigger.get("id")
        slots = {str(v.get("id")): v for v in named_slots if v.get("elementId") == tid}
        companions = {
            str(v.get("id"))
            for v in variables.get("inputOutputs") or []
            if v.get("elementId") == tid and v.get("id")
        }
        for out in _bag(trigger).get("outputs") or []:
            slot = slots.get(read_of(str(out.get("source") or "")) or "")
            var = str(out.get("var") or "")
            if slot is not None and var in companions:
                return var, slot
    fail(
        f"no manual starter copies the {INPUT} start value into a variable: expected an output "
        f"with source =vars.<{INPUT} input slot id> and var <its inputOutputs id>, both on that starter"
    )
    raise AssertionError("unreachable")


def timer_task(plan: dict) -> dict:
    """The case's only task: a duration timer that reads holdFor's variable."""
    tasks = list(iter_tasks(plan))
    if len(tasks) != 1:
        fail(f"the request asks for exactly one task; found {len(tasks)}: {[(t.get('displayName'), t.get('type')) for t in tasks]}")
    task = tasks[0]
    if task.get("type") != "wait-for-timer":
        fail(f"the case's only task is {task.get('type')!r}, not a wait-for-timer")
    var_id, slot = hold_for_binding(plan)
    default = None if slot.get("default") is None else str(slot.get("default"))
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
