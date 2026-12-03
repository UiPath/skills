"""Unit tests for check_case_entity.py, the case-entity edit grader (MST-18413).

The starting plan is the Designer-saved entity fixture (``case_entity/fixtures``): stage
Review holds "Collect Docs" with a comment create and a Status update, stage Payout holds
"Pay Claim". The "after" plans are copies of it edited here, the way a correct or a wrong
agent edit would change the compiled plan.
"""

import copy
import json
import subprocess
import sys
from pathlib import Path

CHECKER = Path(__file__).with_name("check_case_entity.py")
BASELINE = Path(__file__).parents[1] / "case_entity/fixtures/entityFixture/intake/caseplan.case"
TABLE = "IntakeCase"


def base():
    return json.loads(BASELINE.read_text())


def stage(plan, label):
    return next(n for n in plan["nodes"] if n["data"].get("label") == label)


def task(plan, name):
    for node in plan["nodes"]:
        for lane in node.get("data", {}).get("tasks") or []:
            for t in lane:
                if t["displayName"] == name:
                    return t
    raise KeyError(name)


def write_rows(plan, name):
    return [o for o in task(plan, name)["data"]["outputs"] if o.get("action")]


def update_row(fields, **changes):
    """A compiled update row for the primary table, copied from the fixture's own."""
    row = copy.deepcopy(next(r for r in write_rows(base(), "Collect Docs") if r["action"] == "update"))
    row["var"] = "dataFabric_pay0001"
    row["source"] = json.dumps(fields)
    row.update(changes)
    return row


def paid_plan(source=None, **changes):
    plan = base()
    task(plan, "Pay Claim")["data"]["outputs"].append(update_row(source or {"Status": "Paid"}, **changes))
    return plan


def table_expression(plan):
    var = next(v for v in plan["variables"]["inputOutputs"] if v["id"] == TABLE)
    return var["reference"]["expression"].lstrip("=")


def gate_plan(expression=None, label="Payout"):
    plan = base()
    expr = expression or f'={table_expression(plan)}.Status === "Docs collected"'
    group = stage(plan, label)["data"]["entryConditions"][0]["rules"][0]
    group.append({"rule": "current-stage-entered", "id": "Rule_gate01", "conditionExpression": expr})
    return plan


def run(tmp_path, plan, *flags, baseline=BASELINE):
    path = tmp_path / "entityFixture/intake/caseplan.case"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(plan))
    return subprocess.run(
        [sys.executable, str(CHECKER), "--plan", str(path), "--baseline", str(baseline), *flags],
        cwd=tmp_path, capture_output=True, text=True,
    )


WRITE = ["--write-task", "Pay Claim", "--write-action", "update", "--write-entitytype", "case",
         "--write-field", "Status=Paid"]
GATE = ["--gate-stage", "Payout", "--gate-table", TABLE, "--gate-field", "Status"]


def ok(res):
    assert res.returncode == 0, res.stdout + res.stderr


def bad(res, needle):
    assert res.returncode != 0, res.stdout + res.stderr
    assert needle in res.stderr, res.stderr


# --- passing plans ------------------------------------------------------------------------

def test_write_passes(tmp_path):
    ok(run(tmp_path, paid_plan(), *WRITE))


def test_gate_passes(tmp_path):
    ok(run(tmp_path, gate_plan(), *GATE))


def test_both_groups_pass_together(tmp_path):
    plan = gate_plan()
    task(plan, "Pay Claim")["data"]["outputs"].append(update_row({"Status": "Paid"}))
    ok(run(tmp_path, plan, *WRITE, *GATE))


def test_unchanged_baseline_passes_invariants_alone(tmp_path):
    ok(run(tmp_path, base()))


# --- write assertions ---------------------------------------------------------------------

def test_wrong_action_fails(tmp_path):
    bad(run(tmp_path, paid_plan(action="create"), *WRITE), "action 'update'")


def test_wrong_entitytype_fails(tmp_path):
    bad(run(tmp_path, paid_plan(entitytype="casecomment"), *WRITE), "entitytype 'case'")


def test_wrong_field_value_fails(tmp_path):
    bad(run(tmp_path, paid_plan({"Status": "Pending"}), *WRITE), "Status")


def test_field_missing_fails(tmp_path):
    bad(run(tmp_path, paid_plan({"Other": "Paid"}), *WRITE), "Status")


def test_write_on_wrong_task_fails(tmp_path):
    plan = base()
    task(plan, "Collect Docs")["data"]["outputs"].append(update_row({"Status": "Paid"}))
    bad(run(tmp_path, plan, *WRITE), "Pay Claim")


def test_unknown_task_fails(tmp_path):
    bad(run(tmp_path, paid_plan(), *WRITE[:1], "Nope", *WRITE[2:]), "task 'Nope'")


def test_target_not_datafabric_fails(tmp_path):
    bad(run(tmp_path, paid_plan(target="=somewhere"), *WRITE), "=datafabric[bindings.")


def test_target_missing_a_binding_fails(tmp_path):
    plan = base()
    target = update_row({"Status": "Paid"})["target"].replace("?folderPath=bindings.bmaqQSqay", "")
    task(plan, "Pay Claim")["data"]["outputs"].append(update_row({"Status": "Paid"}, target=target))
    bad(run(tmp_path, plan, *WRITE), "bmaqQSqay")


def test_source_not_json_fails(tmp_path):
    plan = base()
    task(plan, "Pay Claim")["data"]["outputs"].append(update_row({}, source="not json"))
    bad(run(tmp_path, plan, *WRITE), "Status")


# --- gate assertions ----------------------------------------------------------------------

def test_vars_left_unlowered_fails(tmp_path):
    bad(run(tmp_path, gate_plan('=vars.IntakeCase.Status === "Docs collected"'), *GATE), "vars.IntakeCase")


def test_vars_anywhere_fails_even_with_runtime_expression(tmp_path):
    plan = gate_plan()
    plan["nodes"][1]["data"]["entryConditions"][0]["rules"][0].append(
        {"rule": "current-stage-entered", "id": "Rule_x", "conditionExpression": "=vars.IntakeCase.Status"})
    bad(run(tmp_path, plan, *GATE), "vars.IntakeCase")


def test_vars_of_another_table_is_not_flagged(tmp_path):
    plan = gate_plan()
    plan["nodes"][1]["data"]["entryConditions"][0]["rules"][0].append(
        {"rule": "current-stage-entered", "id": "Rule_x", "conditionExpression": "=vars.IntakeCaseComment.Comment"})
    ok(run(tmp_path, plan, *GATE))


def test_gate_on_wrong_stage_fails(tmp_path):
    bad(run(tmp_path, gate_plan(label="Review"), *GATE), "stage 'Payout'")


def test_gate_wrong_field_fails(tmp_path):
    bad(run(tmp_path, gate_plan(), "--gate-stage", "Payout", "--gate-table", TABLE, "--gate-field", "Missing"),
        ".Missing")


def test_gate_unknown_stage_fails(tmp_path):
    bad(run(tmp_path, gate_plan(), "--gate-stage", "Nope", "--gate-table", TABLE, "--gate-field", "Status"),
        "stage 'Nope'")


# --- invariants ---------------------------------------------------------------------------

def test_table_variable_edited_fails(tmp_path):
    plan = paid_plan()
    next(v for v in plan["variables"]["inputOutputs"] if v["id"] == TABLE)["reference"]["expression"] += " "
    bad(run(tmp_path, plan, *WRITE), "table variable")


def test_table_variable_removed_fails(tmp_path):
    plan = paid_plan()
    plan["variables"]["inputOutputs"] = [v for v in plan["variables"]["inputOutputs"] if v["id"] != "IntakeCaseComment"]
    bad(run(tmp_path, plan, *WRITE), "IntakeCaseComment")


def test_binding_removed_fails(tmp_path):
    plan = paid_plan()
    plan["bindings"] = plan["bindings"][:1]
    bad(run(tmp_path, plan, *WRITE), "binding")


def test_binding_edited_fails(tmp_path):
    plan = paid_plan()
    plan["bindings"][0]["default"] = "Other"
    bad(run(tmp_path, plan, *WRITE), "binding")


def test_preexisting_write_removed_fails(tmp_path):
    plan = paid_plan()
    outputs = task(plan, "Collect Docs")["data"]["outputs"]
    outputs[:] = [o for o in outputs if o.get("action") != "create"]
    bad(run(tmp_path, plan, *WRITE), "Create IntakeCaseComment")


def test_preexisting_write_changed_fails(tmp_path):
    plan = paid_plan()
    row = next(o for o in task(plan, "Collect Docs")["data"]["outputs"] if o.get("action") == "update")
    row["source"] = json.dumps({"Status": "Other"})
    bad(run(tmp_path, plan, *WRITE), "Update IntakeCase")


def test_missing_flag_in_group_is_a_usage_error(tmp_path):
    res = run(tmp_path, paid_plan(), "--write-task", "Pay Claim")
    assert res.returncode != 0
    assert "--write-action" in res.stderr
