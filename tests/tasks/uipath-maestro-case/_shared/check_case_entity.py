#!/usr/bin/env python3
"""Case-entity edit check (MST-18413).

Reads the compiled case plan the agent left in the workspace and asserts, by flag group:

- write: ``--write-task`` names a task that gained an entity write row with ``--write-action``,
  ``--write-entitytype`` and every ``--write-field Name=value`` (the row's ``source`` is parsed as
  JSON and each field compared after parsing; the flag value is parsed as JSON too, a bare word
  being a string). The row's ``target`` must begin ``=datafabric[bindings.`` and reference both
  entity bindings of the plan's root ``bindings``. Rows that the starting plan already holds do not
  count: the write must be new.
- gate: ``--gate-stage`` carries an entry rule whose ``conditionExpression`` contains
  ``<runtime expression of --gate-table>.<--gate-field>``, the expression read from the plan's own
  table variable; and no rule expression anywhere in the plan still reads ``vars.<table>``
  (the platform has no such variable at run time, so an un-lowered read never resolves).

Always, against ``--baseline`` (the starting plan, compared as JSON): the entity bindings (resource
"Entity", ``isCaseEntity``) and the ``type: "reference"`` table variables are unchanged, and every
entity write row the starting plan held is still on its task, unchanged.

Exit status is 1 with a ``FAIL:`` line naming what was expected and what was found.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TARGET_PREFIX = "=datafabric[bindings."


def fail(msg: str) -> None:
    sys.exit(f"FAIL: {msg}")


def load(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def stages(plan: dict) -> list[dict]:
    return [n for n in plan.get("nodes") or [] if n.get("type") == "case-management:Stage"]


def label_of(node: dict) -> str:
    return (node.get("data") or {}).get("label") or node.get("id") or "<unnamed>"


def tasks_of(stage: dict) -> list[dict]:
    out: list[dict] = []
    for lane in (stage.get("data") or {}).get("tasks") or []:
        out += [t for t in (lane if isinstance(lane, list) else [lane]) if isinstance(t, dict)]
    return out


def all_tasks(plan: dict) -> list[dict]:
    return [t for s in stages(plan) for t in tasks_of(s)]


def write_rows(task: dict) -> list[dict]:
    """The task's outputs that are entity writes (they carry an ``action``)."""
    return [o for o in (task.get("data") or {}).get("outputs") or [] if isinstance(o, dict) and o.get("action")]


def entity_bindings(plan: dict) -> list[dict]:
    rows = [b for b in plan.get("bindings") or [] if b.get("resource") == "Entity" and b.get("isCaseEntity")]
    return sorted(rows, key=lambda b: str(b.get("id")))


def table_variables(plan: dict) -> dict[str, dict]:
    return {
        v["id"]: v
        for v in (plan.get("variables") or {}).get("inputOutputs") or []
        if isinstance(v, dict) and v.get("type") == "reference" and v.get("id")
    }


def dump(value: object) -> str:
    return json.dumps(value, sort_keys=True)


def parse_flag_value(text: str) -> object:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def row_problems(row: dict, args: argparse.Namespace, fields: dict[str, object], binding_ids: list[str]) -> list[str]:
    problems = []
    if row.get("action") != args.write_action:
        problems.append(f"expected action {args.write_action!r}, found {row.get('action')!r}")
    if row.get("entitytype") != args.write_entitytype:
        problems.append(f"expected entitytype {args.write_entitytype!r}, found {row.get('entitytype')!r}")
    try:
        source = json.loads(row.get("source"))
        if not isinstance(source, dict):
            raise ValueError
    except (TypeError, ValueError):
        problems.append(f"source is not a JSON object: {row.get('source')!r}; expected fields {sorted(fields)}")
        source = {}
    for name, want in fields.items():
        if source.get(name) != want:
            problems.append(f"expected source field {name} = {want!r}, found {source.get(name, '<absent>')!r}")
    target = row.get("target")
    if not isinstance(target, str) or not target.startswith(TARGET_PREFIX):
        problems.append(f"expected target beginning {TARGET_PREFIX!r}, found {target!r}")
    else:
        for bid in binding_ids:
            if f"bindings.{bid}" not in target:
                problems.append(f"target does not reference entity binding id {bid!r}: {target!r}")
    return problems


def check_write(plan: dict, baseline: dict, args: argparse.Namespace) -> str:
    fields = {}
    for item in args.write_field:
        name, sep, value = item.partition("=")
        if not sep or not name:
            fail(f"--write-field must be Name=value, got {item!r}")
        fields[name] = parse_flag_value(value)
    binding_ids = [b["id"] for b in entity_bindings(plan)]
    if not binding_ids:
        fail("the plan has no entity bindings (resource 'Entity', isCaseEntity), so no write can reach the entity")
    matches = [t for t in all_tasks(plan) if t.get("displayName") == args.write_task]
    if not matches:
        found = [t.get("displayName") for t in all_tasks(plan)]
        fail(f"task {args.write_task!r} not found; tasks present: {found}")
    before = {dump(r) for t in all_tasks(baseline) for r in write_rows(t)}
    attempts: list[str] = []
    for task in matches:
        new_rows = [r for r in write_rows(task) if dump(r) not in before]
        if not new_rows:
            attempts.append(f"task {args.write_task!r} has no new entity write row (rows: {[r.get('name') for r in write_rows(task)]})")
        for row in new_rows:
            problems = row_problems(row, args, fields, binding_ids)
            if not problems:
                return f"{args.write_action} {args.write_entitytype} {fields} on {args.write_task!r}"
            attempts.append(f"row {row.get('name')!r}: " + "; ".join(problems))
    fail("no matching write on task " + repr(args.write_task) + ": " + " | ".join(attempts))


def rule_expressions(value: object) -> list[str]:
    """Every ``conditionExpression`` string anywhere in the plan."""
    out: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "conditionExpression" and isinstance(item, str):
                out.append(item)
            else:
                out += rule_expressions(item)
    elif isinstance(value, list):
        for item in value:
            out += rule_expressions(item)
    return out


def check_gate(plan: dict, args: argparse.Namespace) -> str:
    stage = next((s for s in stages(plan) if label_of(s) == args.gate_stage), None)
    if stage is None:
        fail(f"stage {args.gate_stage!r} not found; stages present: {[label_of(s) for s in stages(plan)]}")
    var = table_variables(plan).get(args.gate_table)
    expression = ((var or {}).get("reference") or {}).get("expression")
    if not isinstance(expression, str):
        fail(f"table variable {args.gate_table!r} not found in the plan; tables present: {sorted(table_variables(plan))}")
    needle = f"{expression.lstrip('=')}.{args.gate_field}"
    entry = [
        r
        for cond in (stage.get("data") or {}).get("entryConditions") or []
        for group in cond.get("rules") or []
        for r in (group if isinstance(group, list) else [])
        if isinstance(r, dict)
    ]
    exprs = [r["conditionExpression"] for r in entry if isinstance(r.get("conditionExpression"), str)]
    if not any(needle in e for e in exprs):
        fail(
            f"stage {args.gate_stage!r} has no entry rule whose conditionExpression contains {needle!r}; "
            f"its entry rule expressions: {exprs}"
        )
    stale = re.compile(rf"\bvars\.{re.escape(args.gate_table)}\b")
    leftover = [e for e in rule_expressions(plan) if stale.search(e)]
    if leftover:
        fail(f"rule expression still reads vars.{args.gate_table}, which has no value at run time: {leftover}")
    return f"stage {args.gate_stage!r} entry rule reads {args.gate_table}.{args.gate_field} at run time"


def check_invariants(plan: dict, baseline: dict) -> None:
    want, got = entity_bindings(baseline), entity_bindings(plan)
    if dump(want) != dump(got):
        fail(f"entity binding rows changed: expected {[b['id'] for b in want]} as in the starting plan, "
             f"found {[b.get('id') for b in got]} (or an edited row)")
    want_vars, got_vars = table_variables(baseline), table_variables(plan)
    for vid, var in want_vars.items():
        if vid not in got_vars:
            fail(f"table variable {vid!r} is missing; the starting plan declares {sorted(want_vars)}")
        if dump(var) != dump(got_vars[vid]):
            fail(f"table variable {vid!r} was edited; it must stay as in the starting plan")
    extra = sorted(set(got_vars) - set(want_vars))
    if extra:
        fail(f"unexpected table variables {extra}; the starting plan declares {sorted(want_vars)}")
    current = {t.get("id"): t for t in all_tasks(plan)}
    for task in all_tasks(baseline):
        for row in write_rows(task):
            now = current.get(task.get("id"))
            if now is None or dump(row) not in {dump(r) for r in write_rows(now)}:
                fail(f"pre-existing write row {row.get('name')!r} on task {task.get('displayName')!r} "
                     f"is missing or changed")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", help="the edited plan; default: the entityFixture plan under the working directory")
    ap.add_argument("--baseline", required=True, help="the starting plan")
    ap.add_argument("--write-task")
    ap.add_argument("--write-action")
    ap.add_argument("--write-entitytype")
    ap.add_argument("--write-field", action="append", default=[], metavar="Name=value")
    ap.add_argument("--gate-stage")
    ap.add_argument("--gate-table")
    ap.add_argument("--gate-field")
    args = ap.parse_args(argv)
    for group in ("write", "gate"):
        flags = {
            "write": ("write_task", "write_action", "write_entitytype"),
            "gate": ("gate_stage", "gate_table", "gate_field"),
        }[group]
        used = [f for f in flags if getattr(args, f)] or (["write_field"] if group == "write" and args.write_field else [])
        missing = [f"--{f.replace('_', '-')}" for f in flags if not getattr(args, f)]
        if used and missing:
            ap.error(f"the {group} flags go together; missing {', '.join(missing)}")
    if args.write_field and not args.write_task:
        ap.error("--write-field needs --write-task, --write-action and --write-entitytype")

    if args.plan:
        plan_path = args.plan
    else:
        from _shared.case_check import find_caseplan

        plan_path = find_caseplan("entityFixture/**/caseplan.json")
    plan, baseline = load(plan_path), load(args.baseline)

    passed = []
    if args.write_task:
        passed.append(check_write(plan, baseline, args))
    if args.gate_stage:
        passed.append(check_gate(plan, args))
    check_invariants(plan, baseline)
    print("PASS: " + "; ".join(passed + ["entity bindings, table variables and existing writes unchanged"]))


if __name__ == "__main__":
    main()
