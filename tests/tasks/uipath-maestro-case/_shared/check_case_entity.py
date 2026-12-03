#!/usr/bin/env python3
"""Case-entity edit check (MST-18413).

Reads the compiled case plan the agent left in the workspace and asserts, by flag group:

- write: ``--write-task`` names a task that gained an entity write row with ``--write-action``,
  ``--write-entitytype`` and every ``--write-field Name=value`` (the row's ``source`` is parsed as
  JSON and each field compared after parsing; the flag value is parsed as JSON too, a bare word
  being a string). The row's ``target`` must begin ``=datafabric[bindings.`` and reference both
  entity bindings of the plan's root ``bindings``. Rows that the starting plan already holds do not
  count: the write must be new.
- gate: ``--gate-stage`` keeps every entry rule the starting plan has on it (compared ignoring ``id``
  and ``conditionExpression``), and the gate is the ``conditionExpression`` ON that kept rule (same
  rule type and selectedStageIds as in the starting plan). A condition on a separate rule object added
  beside it fails: the SDK's ``when(expr)`` on a stage entry resolves to a ``case-entered`` rule, which
  may never fire next to a later stage's ``selected-stage-completed`` rule. The expression starts with
  ``=`` (without it the platform treats it as a literal), contains
  ``<runtime expression of --gate-table>.<--gate-field>``, read from the plan's own table variable,
  and ``--gate-value`` in single or double quotes, all in that one expression, with ``==`` or ``===``
  between the read and the value (``!=`` and ``!==`` fail). No rule expression anywhere in the plan
  may still read ``vars.<table>``, which has no value at run time.
- an update write also carries the starting plan's filter on the primary table (the same
  ``filterGroup`` in the row's ``reference.query`` and in its ``target``) and selects the written
  fields, so it changes the case's own row only.

Always, against ``--baseline`` (the starting plan, compared as JSON): the entity bindings (resource
"Entity", ``isCaseEntity``) and the ``type: "reference"`` table variables are unchanged, and every
entity write row the starting plan held is still on its task, unchanged; the stage ids and names and
the task ids and names equal the starting plan's (nothing added, removed or renamed).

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


def row_problems(
    row: dict, args: argparse.Namespace, fields: dict[str, object], binding_ids: list[str], baseline: dict
) -> list[str]:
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
    if args.write_action == "update":
        problems += query_problems(row, args, fields, baseline)
    return problems


def query_problems(row: dict, args: argparse.Namespace, fields: dict[str, object], baseline: dict) -> list[str]:
    table = next(
        (v for v in table_variables(baseline).values()
         if str((v.get("reference") or {}).get("entityType", "")).lower() == args.write_entitytype.lower()),
        None,
    )
    want = (((table or {}).get("reference") or {}).get("query") or {}).get("filterGroup")
    if want is None:
        return []
    query = (row.get("reference") or {}).get("query") or {}
    problems = []
    if dump(query.get("filterGroup")) != dump(want):
        problems.append(f"expected reference.query.filterGroup {dump(want)} as on table {table.get('id')!r}, "
                        f"found {dump(query.get('filterGroup'))}")
    compact = '"filterGroup":' + json.dumps(want, separators=(",", ":"))
    if compact not in str(row.get("target")):
        problems.append(f"expected target to carry filterGroup {compact}, found {row.get('target')!r}")
    missing = [f for f in fields if f not in (query.get("selectedFields") or [])]
    if missing:
        problems.append(f"expected reference.query.selectedFields to contain {missing}, found {query.get('selectedFields')}")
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
            problems = row_problems(row, args, fields, binding_ids, baseline)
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


def strip_rule(rule: dict) -> str:
    return dump({k: v for k, v in rule.items() if k not in ("id", "conditionExpression")})


def entry_groups(stage: dict) -> list[tuple[dict, list[dict]]]:
    """``(condition, inner AND group)`` for every group of every entry condition of ``stage``."""
    return [
        (cond, [r for r in group if isinstance(r, dict)])
        for cond in (stage.get("data") or {}).get("entryConditions") or []
        for group in cond.get("rules") or []
        if isinstance(group, list)
    ]


EQUALS = re.compile(r"(?<![!<>=])===?(?!=)")


def equality_between(expression: str, needle: str, value: str) -> bool:
    """True when ``==`` or ``===`` sits between the read and a quoted ``value`` (either order)."""
    for q in ('"', "'", "`"):
        quoted = f"{q}{value}{q}"
        for n in re.finditer(re.escape(needle), expression):
            for v in re.finditer(re.escape(quoted), expression):
                between = expression[n.end():v.start()] if n.start() < v.start() else expression[v.end():n.start()]
                if EQUALS.search(between):
                    return True
    return False


def gate_problems(expression: str, needle: str, value: str) -> list[str]:
    problems = []
    if not expression.lstrip().startswith("="):
        problems.append(f"expression must start with '=' (without it the platform reads a literal): {expression!r}")
    if needle not in expression:
        problems.append(f"expression must contain {needle!r}: {expression!r}")
    if not any(f"{q}{value}{q}" in expression for q in ('"', "'", "`")):
        problems.append(f"expression must compare to {value!r} (quoted): {expression!r}")
    elif needle in expression and not equality_between(expression, needle, value):
        problems.append(f"expression must compare with '==' or '===' between the read and {value!r} (not '!=' or '!=='): {expression!r}")
    return problems


def check_gate(plan: dict, baseline: dict, args: argparse.Namespace) -> str:
    stage = next((s for s in stages(plan) if label_of(s) == args.gate_stage), None)
    if stage is None:
        fail(f"stage {args.gate_stage!r} not found; stages present: {[label_of(s) for s in stages(plan)]}")
    var = table_variables(plan).get(args.gate_table)
    expression = ((var or {}).get("reference") or {}).get("expression")
    if not isinstance(expression, str):
        fail(f"table variable {args.gate_table!r} not found in the plan; tables present: {sorted(table_variables(plan))}")
    needle = f"{expression.lstrip('=')}.{args.gate_field}"
    base_stage = next((s for s in stages(baseline) if label_of(s) == args.gate_stage), None)
    kept = [r for _, g in entry_groups(base_stage or {}) for r in g]
    if not kept:
        fail(f"the starting plan has no entry rule on stage {args.gate_stage!r} to keep the gate beside")
    current = entry_groups(stage)
    found: list[str] = []
    for want in kept:
        homes = [r for _, g in current for r in g if strip_rule(r) == strip_rule(want)]
        if not homes:
            fail(f"stage {args.gate_stage!r} lost its entry rule {strip_rule(want)}; the gate goes in addition to it")
        exprs = [r["conditionExpression"] for r in homes if isinstance(r.get("conditionExpression"), str)]
        good = [e for e in exprs if not gate_problems(e, needle, args.gate_value)]
        if not good:
            added = [r["conditionExpression"] for _, g in current for r in g
                     if strip_rule(r) != strip_rule(want) and isinstance(r.get("conditionExpression"), str)]
            detail = [p for e in exprs for p in gate_problems(e, needle, args.gate_value)]
            if not exprs:
                detail = ["no conditionExpression on the existing rule"
                          + (f" (found one on a separate added rule: {added}; it may never fire)" if added else "")]
            fail(
                f"stage {args.gate_stage!r}: the condition must be on the stage's existing rule {strip_rule(want)} "
                f"as its conditionExpression, not on a separate rule added beside it (the SDK's when() adds a "
                f"case-entered rule); problems: " + "; ".join(detail) + ". "
                f"Expected a conditionExpression starting '=', containing {needle!r} == {args.gate_value!r}"
            )
        found.append(good[0])
    stale = re.compile(rf"\bvars\.{re.escape(args.gate_table)}\b")
    leftover = [e for e in rule_expressions(plan) if stale.search(e)]
    if leftover:
        fail(f"rule expression still reads vars.{args.gate_table}, which has no value at run time: {leftover}")
    return f"stage {args.gate_stage!r} existing entry rule carries the gate on {args.gate_table}.{args.gate_field} == {args.gate_value!r}"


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
    for what, pick in (("stage", lambda p: [(s.get("id"), label_of(s)) for s in stages(p)]),
                       ("task", lambda p: [(t.get("id"), t.get("displayName")) for t in all_tasks(p)])):
        before, after = sorted(map(str, pick(baseline))), sorted(map(str, pick(plan)))
        if before != after:
            fail(f"the {what} ids and names changed (a {what} was added, removed or renamed): "
                 f"expected {pick(baseline)} as in the starting plan, found {pick(plan)}")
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
    ap.add_argument("--gate-value", help="the value the gate compares the field to")
    args = ap.parse_args(argv)
    for group in ("write", "gate"):
        flags = {
            "write": ("write_task", "write_action", "write_entitytype"),
            "gate": ("gate_stage", "gate_table", "gate_field", "gate_value"),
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
        passed.append(check_gate(plan, baseline, args))
    check_invariants(plan, baseline)
    print("PASS: " + "; ".join(passed + ["entity bindings, table variables, existing writes, stages and tasks unchanged"]))


if __name__ == "__main__":
    main()
