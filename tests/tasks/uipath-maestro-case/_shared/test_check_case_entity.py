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
    """The condition as a ``conditionExpression`` on the stage's existing entry rule."""
    plan = base()
    expr = expression or f'={table_expression(plan)}.Status === "Docs collected"'
    stage(plan, label)["data"]["entryConditions"][0]["rules"][0][0]["conditionExpression"] = expr
    return plan


def separate_gate_plan(expression=None, label="Payout"):
    """The SDK's `when(expr)` beside the existing rule: a second rule object in the same AND group."""
    plan = base()
    expr = expression or f'={table_expression(plan)}.Status === "Docs collected"'
    group = stage(plan, label)["data"]["entryConditions"][0]["rules"][0]
    group.append({"rule": "case-entered", "id": "Rule_gate01", "conditionExpression": expr})
    return plan


def payout_conditions(plan):
    return stage(plan, "Payout")["data"]["entryConditions"]


def gate_expr(plan, value='"Docs collected"', op="==="):
    return f"={table_expression(plan)}.Status {op} {value}"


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
GATE = ["--gate-stage", "Payout", "--gate-table", TABLE, "--gate-field", "Status", "--gate-value", "Docs collected"]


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


def test_renamed_stage_fails(tmp_path):
    plan = gate_plan()
    stage(plan, "Review")["data"]["label"] = "Intake review"
    bad(run(tmp_path, plan, *GATE), "stage")


def test_removed_stage_fails(tmp_path):
    plan = gate_plan()
    plan["nodes"] = [n for n in plan["nodes"] if n["data"].get("label") != "Review"]
    bad(run(tmp_path, plan, *GATE), "stage")


def test_renamed_task_fails(tmp_path):
    plan = gate_plan()
    task(plan, "Pay Claim")["displayName"] = "Pay Out"
    bad(run(tmp_path, plan, *GATE), "task")


def test_added_task_fails(tmp_path):
    plan = gate_plan()
    stage(plan, "Payout")["data"]["tasks"].append([copy.deepcopy(task(plan, "Pay Claim")) | {"id": "tNew", "displayName": "Extra"}])
    bad(run(tmp_path, plan, *GATE), "task")


def test_no_mode_flag_is_a_usage_error_and_never_passes(tmp_path):
    res = run(tmp_path, base())
    assert res.returncode == 2, res.stdout + res.stderr
    assert "PASS" not in res.stdout + res.stderr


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


def test_rule_added_on_another_stage_fails_as_unrelated_damage(tmp_path):
    plan = gate_plan()
    plan["nodes"][1]["data"]["entryConditions"][0]["rules"][0].append(
        {"rule": "current-stage-entered", "id": "Rule_x", "conditionExpression": "=vars.IntakeCaseComment.Comment"})
    bad(run(tmp_path, plan, *GATE), "differs from the starting plan")


def test_gate_on_wrong_stage_fails(tmp_path):
    bad(run(tmp_path, gate_plan(label="Review"), *GATE), "stage 'Payout'")


def test_gate_wrong_field_fails(tmp_path):
    bad(run(tmp_path, gate_plan(), *GATE[:5], "Missing", *GATE[6:]), ".Missing")


def test_gate_unknown_stage_fails(tmp_path):
    bad(run(tmp_path, gate_plan(), "--gate-stage", "Nope", *GATE[2:]), "stage 'Nope'")


def test_gate_on_a_separate_rule_object_fails(tmp_path):
    """A `when()` rule added beside the stage's own rule may never fire: the condition goes on the existing rule."""
    bad(run(tmp_path, separate_gate_plan(), *GATE), "existing rule")


def test_gate_separate_rule_of_same_type_still_needs_the_kept_rule(tmp_path):
    plan = separate_gate_plan()
    group = payout_conditions(plan)[0]["rules"][0]
    group[0]["conditionExpression"] = '="x" == "y"'
    bad(run(tmp_path, plan, *GATE), "existing rule")


def test_gate_not_equal_fails(tmp_path):
    bad(run(tmp_path, gate_plan(gate_expr(base(), '"Docs collected"', "!=")), *GATE), "==")


def test_gate_strict_not_equal_fails(tmp_path):
    bad(run(tmp_path, gate_plan(gate_expr(base(), '"Docs collected"', "!==")), *GATE), "==")


def test_gate_value_first_equality_passes(tmp_path):
    ok(run(tmp_path, gate_plan(f'="Docs collected" == {table_expression(base())}.Status'), *GATE))


def test_gate_greater_than_fails(tmp_path):
    bad(run(tmp_path, gate_plan(gate_expr(base(), '"Docs collected"', ">=")), *GATE), "==")


def test_gate_single_quotes_and_other_operator_pass(tmp_path):
    ok(run(tmp_path, gate_plan(gate_expr(base(), "'Docs collected'", "==")), *GATE))


def test_gate_compares_wrong_value_fails(tmp_path):
    bad(run(tmp_path, gate_plan(gate_expr(base(), '"Paid"')), *GATE), "Docs collected")


def test_gate_bare_read_fails(tmp_path):
    bad(run(tmp_path, gate_plan(f"={table_expression(base())}.Status"), *GATE), "Docs collected")


def test_gate_not_equal_empty_fails(tmp_path):
    bad(run(tmp_path, gate_plan(gate_expr(base(), '""', "!=")), *GATE), "Docs collected")


def test_gate_value_in_a_different_expression_fails(tmp_path):
    plan = gate_plan(f"={table_expression(base())}.Status")
    plan["nodes"][1]["data"]["entryConditions"][0]["rules"][0].append(
        {"rule": "case-entered", "id": "Rule_y", "conditionExpression": '="Docs collected" != ""'})
    bad(run(tmp_path, plan, *GATE), "Docs collected")


def test_gate_without_leading_equals_fails(tmp_path):
    bad(run(tmp_path, gate_plan(gate_expr(base())[1:]), *GATE), "start with '='")


def test_gate_original_rule_replaced_fails(tmp_path):
    plan = base()
    payout_conditions(plan)[0]["rules"][0] = [
        {"rule": "case-entered", "id": "Rule_gate01", "conditionExpression": gate_expr(plan)}]
    bad(run(tmp_path, plan, *GATE), "selected-stage-completed")


def test_gate_as_separate_condition_fails(tmp_path):
    plan = base()
    payout_conditions(plan).append({"id": "Condition_g", "displayName": "Gate", "rules": [
        [{"rule": "case-entered", "id": "Rule_g", "conditionExpression": gate_expr(plan)}]]})
    bad(run(tmp_path, plan, *GATE), "existing rule")


def test_gate_as_separate_or_group_fails(tmp_path):
    plan = base()
    payout_conditions(plan)[0]["rules"].append(
        [{"rule": "case-entered", "id": "Rule_g", "conditionExpression": gate_expr(plan)}])
    bad(run(tmp_path, plan, *GATE), "existing rule")


def test_gate_changed_original_rule_fails(tmp_path):
    plan = gate_plan()
    payout_conditions(plan)[0]["rules"][0][0]["selectedStageIds"] = ["Stage_other"]
    bad(run(tmp_path, plan, *GATE), "selected-stage-completed")


def test_gate_value_required_with_gate_group(tmp_path):
    res = run(tmp_path, gate_plan(), *GATE[:6])
    assert res.returncode != 0 and "--gate-value" in res.stderr


# --- write query ----------------------------------------------------------------------------

def with_query(mutate):
    plan = base()
    row = update_row({"Status": "Paid"})
    mutate(row)
    task(plan, "Pay Claim")["data"]["outputs"].append(row)
    return plan


def test_update_without_filter_fails(tmp_path):
    def drop(row):
        del row["reference"]["query"]["filterGroup"]
        row["target"] = row["target"].replace(
            ',"filterGroup":{"logicalOperator":0,"queryFilters":[{"fieldName":"CaseId","operator":"=","value":"metadata.ExternalId"}]}', "")
    bad(run(tmp_path, with_query(drop), *WRITE), "filterGroup")


def test_update_filter_on_other_field_fails(tmp_path):
    def other(row):
        row["reference"]["query"]["filterGroup"]["queryFilters"][0]["fieldName"] = "Status"
        row["target"] = row["target"].replace('"fieldName":"CaseId"', '"fieldName":"Status"')
    bad(run(tmp_path, with_query(other), *WRITE), "filterGroup")


def test_update_target_without_filter_text_fails(tmp_path):
    def strip(row):
        row["target"] = row["target"].replace("filterGroup", "filter")
    bad(run(tmp_path, with_query(strip), *WRITE), "filterGroup")


def test_update_selected_fields_missing_written_field_fails(tmp_path):
    def other(row):
        row["reference"]["query"]["selectedFields"] = ["Other"]
    bad(run(tmp_path, with_query(other), *WRITE), "selectedFields")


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


def reordered(value):
    """``value`` with every object's keys in reverse order: equal JSON, different text."""
    if isinstance(value, dict):
        return {key: reordered(value[key]) for key in reversed(list(value))}
    if isinstance(value, list):
        return [reordered(item) for item in value]
    return value


def create_row(plan):
    return next(o for o in task(plan, "Collect Docs")["data"]["outputs"] if o.get("action") == "create")


def test_preexisting_create_with_another_key_order_passes(tmp_path):
    for plan, flags in ((paid_plan(), WRITE), (gate_plan(), GATE), (base(), NO_WRITE)):
        outputs = task(plan, "Collect Docs")["data"]["outputs"]
        index = outputs.index(create_row(plan))
        outputs[index] = reordered(outputs[index])
        assert list(outputs[index]) != list(create_row(base())) and outputs[index] == create_row(base())
        ok(run(tmp_path, plan, *flags))


def test_preexisting_create_altered_fails(tmp_path):
    for plan, flags in ((paid_plan(), WRITE), (gate_plan(), GATE), (base(), NO_WRITE)):
        row = create_row(plan)
        source = json.loads(row["source"])
        source["Comment"] = "Other"
        row["source"] = json.dumps(source)
        bad(run(tmp_path, plan, *flags), "Create IntakeCaseComment")


def test_preexisting_create_removed_fails_in_every_mode(tmp_path):
    for plan, flags in ((gate_plan(), GATE), (base(), NO_WRITE)):
        outputs = task(plan, "Collect Docs")["data"]["outputs"]
        outputs.remove(create_row(plan))
        bad(run(tmp_path, plan, *flags), "Create IntakeCaseComment")


def test_authored_comment_create_fails(tmp_path):
    plan = base()
    row = copy.deepcopy(create_row(plan))
    row["var"] = "dataFabric_pay0002"
    task(plan, "Pay Claim")["data"]["outputs"].append(row)
    bad(run(tmp_path, plan, *WRITE), "action 'update'")
    bad(run(tmp_path, plan, *NO_WRITE), "new entity write row")


def test_create_is_not_a_checkable_write_action(tmp_path):
    res = run(tmp_path, base(), "--write-task", "Pay Claim", "--write-action", "create",
              "--write-entitytype", "casecomment", "--write-field", "Comment=Paid")
    assert res.returncode == 2 and "PASS" not in res.stdout, res.stdout + res.stderr


def test_missing_flag_in_group_is_a_usage_error(tmp_path):
    res = run(tmp_path, paid_plan(), "--write-task", "Pay Claim")
    assert res.returncode != 0
    assert "--write-action" in res.stderr


# --- gate: exactly one equality (review finding 8) -------------------------------------------

READ = table_expression(base())


def test_gate_js_prefix_passes(tmp_path):
    ok(run(tmp_path, gate_plan(f'=js:{READ}.Status === "Docs collected"'), *GATE))


def test_gate_outer_parentheses_pass(tmp_path):
    ok(run(tmp_path, gate_plan(f'=(({READ}.Status == "Docs collected"))'), *GATE))


def test_gate_bracket_field_passes_in_both_quotes(tmp_path):
    ok(run(tmp_path, gate_plan(f'={READ}["Status"] == "Docs collected"'), *GATE))
    ok(run(tmp_path, gate_plan(f"={READ}['Status'] == 'Docs collected'"), *GATE))


def test_gate_includes_of_the_one_value_passes(tmp_path):
    ok(run(tmp_path, gate_plan(f'=["Docs collected"].includes({READ}.Status)'), *GATE))


def test_gate_includes_of_two_values_fails(tmp_path):
    bad(run(tmp_path, gate_plan(f'=["Docs collected", "Paid"].includes({READ}.Status)'), *GATE), "exactly one equality")


def test_gate_or_true_fails(tmp_path):
    bad(run(tmp_path, gate_plan(f'=true || {READ}.Status == "Docs collected"'), *GATE), "exactly one equality")


def test_gate_negated_equality_fails(tmp_path):
    bad(run(tmp_path, gate_plan(f'=!({READ}.Status == "Docs collected")'), *GATE), "exactly one equality")


def test_gate_field_is_word_bounded(tmp_path):
    bad(run(tmp_path, gate_plan(f'={READ}.StatusOld == "Docs collected"'), *GATE), "exactly one equality")


def test_gate_value_as_a_loose_operand_fails(tmp_path):
    bad(run(tmp_path, gate_plan(f'={READ}.Status != "x" && 1 == 1 && "Docs collected"'), *GATE), "exactly one equality")


def test_gate_two_parenthesised_halves_are_not_outer_parentheses(tmp_path):
    expr = f'=({READ}.Status == "Docs collected") || ({READ}.Status == "Docs collected")'
    bad(run(tmp_path, gate_plan(expr), *GATE), "exactly one equality")


def test_gate_on_a_second_condition_of_the_same_rule_type_fails(tmp_path):
    """A second `.entryWhen(rule('selected-stage-completed', { stage, expression }))`: an OR alternative,
    so the original ungated rule still lets the stage in (review finding 2)."""
    plan = base()
    original = payout_conditions(plan)[0]["rules"][0][0]
    payout_conditions(plan).append({"id": "Condition_289bpA", "displayName": "Payout entry 2", "rules": [
        [{**original, "id": "Rule_kz3CT5", "conditionExpression": gate_expr(plan)}]]})
    bad(run(tmp_path, plan, *GATE), "OR alternative")


def test_gate_on_a_second_or_group_of_the_same_rule_type_fails(tmp_path):
    plan = base()
    original = payout_conditions(plan)[0]["rules"][0][0]
    payout_conditions(plan)[0]["rules"].append([{**original, "id": "Rule_g2", "conditionExpression": gate_expr(plan)}])
    bad(run(tmp_path, plan, *GATE), "OR alternative")


def test_gate_on_a_same_type_rule_added_to_the_group_fails(tmp_path):
    plan = base()
    group = payout_conditions(plan)[0]["rules"][0]
    group.append({**group[0], "id": "Rule_g3", "conditionExpression": gate_expr(plan)})
    bad(run(tmp_path, plan, *GATE), "keep the starting plan's shape")


# --- write: the row must be a real write (review finding 8) -----------------------------------

def test_write_reference_expression_garbage_fails(tmp_path):
    def garbage(row):
        row["reference"]["expression"] = "=garbage"
    bad(run(tmp_path, with_query(garbage), *WRITE), "reference.expression")


def test_write_reference_of_another_binding_pair_fails(tmp_path):
    def other(row):
        row["reference"]["entity"] = "bOther"
    bad(run(tmp_path, with_query(other), *WRITE), "reference.entity")


def test_write_target_with_a_member_projection_fails(tmp_path):
    def member(row):
        row["target"] += ".IntakeCaseComment"
        row["reference"]["expression"] = row["target"]
    bad(run(tmp_path, with_query(member), *WRITE), "projection")


def test_write_missing_primarykey_fails(tmp_path):
    def drop(row):
        del row["primarykey"]
    bad(run(tmp_path, with_query(drop), *WRITE), "primarykey")


def test_write_empty_body_fails(tmp_path):
    def empty(row):
        row["body"] = {}
    bad(run(tmp_path, with_query(empty), *WRITE), "body")


def test_write_row_name_must_name_the_table(tmp_path):
    def rename(row):
        row["name"] = "Update something"
    bad(run(tmp_path, with_query(rename), *WRITE), "row name")


def test_write_literal_expression_value_passes(tmp_path):
    """`{ Status: "='Paid'" }` compiles to the source value "='Paid'": the expression that is only the literal."""
    ok(run(tmp_path, paid_plan({"Status": "='Paid'"}), *WRITE))
    ok(run(tmp_path, paid_plan({"Status": '=js:"Paid"'}), *WRITE))


def test_write_expression_that_is_more_than_the_literal_fails(tmp_path):
    bad(run(tmp_path, paid_plan({"Status": "='Paid' + vars.amount"}), *WRITE), "Status")
    bad(run(tmp_path, paid_plan({"Status": "='Unpaid'"}), *WRITE), "Status")


def test_update_setting_another_field_too_fails(tmp_path):
    bad(run(tmp_path, paid_plan({"Status": "Paid", "CaseId": "x"}), *WRITE), "also sets")


def test_write_plus_a_hand_written_row_fails(tmp_path):
    plan = paid_plan()
    task(plan, "Pay Claim")["data"]["outputs"].append({"name": "status", "type": "string", "source": "Paid", "var": "status"})
    bad(run(tmp_path, plan, *WRITE), "gained 2 output rows")


def test_hand_written_row_alone_is_not_a_write(tmp_path):
    plan = base()
    task(plan, "Pay Claim")["data"]["outputs"].append({"name": "Status", "type": "string", "source": "Paid", "var": "Status"})
    bad(run(tmp_path, plan, *WRITE), "no new entity write row")


def test_two_tasks_of_the_name_fail(tmp_path):
    plan = paid_plan()
    task(plan, "Collect Docs")["displayName"] = "Pay Claim"
    res = run(tmp_path, plan, *WRITE)
    assert res.returncode == 1 and res.stderr.startswith("FAIL:"), res.stderr


# --- the rest of the plan equals the starting plan (review finding 8) -------------------------

def damaged(mutate, make=paid_plan):
    plan = make()
    mutate(plan)
    return plan


def test_script_of_the_edited_task_changed_fails(tmp_path):
    def edit(plan):
        task(plan, "Pay Claim")["data"]["script"] = "=return 1;"
    bad(run(tmp_path, damaged(edit), *WRITE), "/data/script")


def test_script_of_another_task_changed_fails(tmp_path):
    def edit(plan):
        task(plan, "Collect Docs")["data"]["script"] = "=return 1;"
    bad(run(tmp_path, damaged(edit, gate_plan), *GATE), "/data/script")


def test_stage_exit_rule_changed_fails(tmp_path):
    def edit(plan):
        stage(plan, "Payout")["data"]["exitConditions"][0]["rules"][0][0]["rule"] = "case-entered"
    bad(run(tmp_path, damaged(edit), *WRITE), "exitConditions")


def test_case_exit_rule_removed_fails(tmp_path):
    def edit(plan):
        plan["metadata"]["caseExitRules"] = []
    bad(run(tmp_path, damaged(edit, gate_plan), *GATE), "caseExitRules")


def test_case_variable_added_fails(tmp_path):
    def edit(plan):
        plan["variables"]["inputOutputs"].append({"id": "status", "name": "status", "type": "string", "elementId": "root"})
    bad(run(tmp_path, damaged(edit), *WRITE), "/variables/inputOutputs")


def test_case_variable_default_changed_fails(tmp_path):
    def edit(plan):
        plan["variables"]["inputOutputs"][0]["default"] = "5"
    bad(run(tmp_path, damaged(edit, gate_plan), *GATE), "/variables/inputOutputs/0/default")


def test_non_entity_binding_added_fails(tmp_path):
    def edit(plan):
        plan["bindings"].append({"id": "bNew", "name": "name", "type": "string", "resource": "process", "default": "P"})
    bad(run(tmp_path, damaged(edit), *WRITE), "/bindings")


def test_task_entry_rule_of_another_task_changed_fails(tmp_path):
    def edit(plan):
        task(plan, "Collect Docs")["entryConditions"][0]["rules"][0][0]["rule"] = "case-entered"
    bad(run(tmp_path, damaged(edit), *WRITE), "entryConditions")


def test_regenerated_entry_point_id_is_ignored(tmp_path):
    def edit(plan):
        plan["nodes"][0]["data"]["inputs"]["entryPointId"] = "00000000-0000-4000-8000-000000000000"
    ok(run(tmp_path, damaged(edit), *WRITE))


# --- a malformed plan is a FAIL line, never a traceback ---------------------------------------

def failed_cleanly(res):
    assert res.returncode == 1, res.stdout + res.stderr
    assert res.stderr.startswith("FAIL:") and "Traceback" not in res.stderr, res.stderr
    assert "PASS" not in res.stdout


def test_null_node_fails_cleanly(tmp_path):
    plan = paid_plan()
    plan["nodes"].append(None)
    for flags in (WRITE, GATE, ["--no-write"]):
        failed_cleanly(run(tmp_path, plan, *flags))


def test_non_dict_binding_fails_cleanly(tmp_path):
    plan = paid_plan()
    plan["bindings"].append("bs3mWrbZL")
    failed_cleanly(run(tmp_path, plan, *WRITE))


def test_malformed_parts_fail_cleanly(tmp_path):
    def nodes_object(plan):
        plan["nodes"] = {}

    def task_string(plan):
        stage(plan, "Payout")["data"]["tasks"][0].append("Pay Claim")

    def outputs_of_strings(plan):
        task(plan, "Pay Claim")["data"]["outputs"] = ["x"]

    def rule_null(plan):
        payout_conditions(plan)[0]["rules"][0].append(None)

    def variables_list(plan):
        plan["variables"] = []

    def table_without_reference(plan):
        next(v for v in plan["variables"]["inputOutputs"] if v["id"] == TABLE)["reference"] = None

    for mutate in (nodes_object, task_string, outputs_of_strings, rule_null, variables_list, table_without_reference):
        for flags in (WRITE, GATE):
            failed_cleanly(run(tmp_path, damaged(mutate), *flags))


def test_plan_that_is_not_an_object_or_not_json_fails_cleanly(tmp_path):
    failed_cleanly(run(tmp_path, [1, 2], *WRITE))
    path = tmp_path / "broken.case"
    path.write_text("{not json")
    res = subprocess.run([sys.executable, str(CHECKER), "--plan", str(path), "--baseline", str(BASELINE), *GATE],
                         capture_output=True, text=True)
    failed_cleanly(res)
    res = subprocess.run([sys.executable, str(CHECKER), "--plan", str(tmp_path / "absent.case"), "--baseline", str(BASELINE), *GATE],
                         capture_output=True, text=True)
    failed_cleanly(res)


def test_default_plan_is_the_caseplan_case_under_the_working_directory(tmp_path):
    path = tmp_path / "entityFixture/intake/caseplan.case"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(paid_plan()))
    res = subprocess.run([sys.executable, str(CHECKER), "--baseline", str(BASELINE), *WRITE],
                         cwd=tmp_path, capture_output=True, text=True)
    ok(res)


# --- stop point: an unsupported write on a case entity (--no-write) ---------------------------

NO_WRITE = ["--no-write"]


def test_no_write_untouched_plan_passes(tmp_path):
    ok(run(tmp_path, base(), *NO_WRITE))


def test_no_write_new_write_row_fails(tmp_path):
    plan = base()
    row = copy.deepcopy(next(r for r in write_rows(plan, "Collect Docs") if r["action"] == "create"))
    row.update(name="Create IntakeCaseDocument", entitytype="casedocument", var="dataFabric_doc00001")
    task(plan, "Pay Claim")["data"]["outputs"].append(row)
    bad(run(tmp_path, plan, *NO_WRITE), "new entity write row")


def test_no_write_supported_write_in_its_place_fails(tmp_path):
    bad(run(tmp_path, paid_plan(), *NO_WRITE), "new entity write row")


def test_no_write_hand_written_output_row_fails(tmp_path):
    plan = base()
    task(plan, "Pay Claim")["data"]["outputs"].append(
        {"name": "document", "type": "json", "source": '{"Name":"receipt"}', "var": "document", "custom": True})
    bad(run(tmp_path, plan, *NO_WRITE), "hand-written output")


def test_no_write_stand_in_variable_fails(tmp_path):
    plan = base()
    plan["variables"]["inputOutputs"].append({"id": "caseDocuments", "name": "caseDocuments", "type": "object"})
    bad(run(tmp_path, plan, *NO_WRITE), "new case variable")


def test_no_write_script_changed_fails(tmp_path):
    plan = base()
    task(plan, "Pay Claim")["data"]["script"] = "=return { document: 'receipt' };"
    bad(run(tmp_path, plan, *NO_WRITE), "the agent was to stop")


def test_stop_points_go_alone(tmp_path):
    for flags in ([*NO_WRITE, *WRITE], [*NO_WRITE, "--no-entity"], ["--no-entity", *GATE]):
        res = run(tmp_path, base(), *flags)
        assert res.returncode == 2 and "PASS" not in res.stdout, res.stdout + res.stderr


# --- stop point: a case without a case entity (--no-entity) -----------------------------------

PLAIN = Path(__file__).parents[1] / "sla_response/templates/SlaResponse/SlaResponse/caseplan.json"
NO_ENTITY = ["--no-entity"]


def plain():
    return json.loads(PLAIN.read_text())


def run_plain(tmp_path, plan):
    return run(tmp_path, plan, *NO_ENTITY, baseline=PLAIN)


def test_no_entity_untouched_plan_passes(tmp_path):
    ok(run_plain(tmp_path, plain()))


def test_no_entity_round_trip_that_mints_an_entry_point_id_passes(tmp_path):
    plan = plain()
    trigger = next(n for n in plan["nodes"] if "Stage" not in n["type"])
    trigger["data"].setdefault("inputs", {})["entryPointId"] = "00000000-0000-4000-8000-000000000000"
    ok(run_plain(tmp_path, plan))


def test_no_entity_hand_written_entity_binding_fails(tmp_path):
    plan = plain()
    plan.setdefault("bindings", []).extend(base()["bindings"])
    bad(run_plain(tmp_path, plan), "Entity bindings")


def test_no_entity_hand_written_table_variable_fails(tmp_path):
    plan = plain()
    plan["variables"].setdefault("inputOutputs", []).append(
        next(v for v in base()["variables"]["inputOutputs"] if v["id"] == TABLE))
    bad(run_plain(tmp_path, plan), "table variables")


def test_no_entity_write_row_fails(tmp_path):
    plan = plain()
    first = next(t for n in plan["nodes"] for lane in n["data"].get("tasks") or [] for t in lane)
    first["data"].setdefault("outputs", []).append(update_row({"Status": "Reviewed"}))
    bad(run_plain(tmp_path, plan), "entity write rows")


def test_no_entity_datafabric_expression_fails(tmp_path):
    plan = plain()
    review = stage(plan, "Review")
    review["data"]["entryConditions"][0]["rules"][0][0]["conditionExpression"] = f'={READ}.Status == "x"'
    bad(run_plain(tmp_path, plan), "datafabric[")


def test_no_entity_stand_in_variable_fails(tmp_path):
    plan = plain()
    plan["variables"].setdefault("inputOutputs", []).append({"id": "caseStatus", "name": "caseStatus", "type": "string"})
    bad(run_plain(tmp_path, plan), "new case variable")


def test_no_entity_hand_written_output_row_fails(tmp_path):
    plan = plain()
    first = next(t for n in plan["nodes"] for lane in n["data"].get("tasks") or [] for t in lane)
    first["data"].setdefault("outputs", []).append({"name": "Status", "type": "string", "source": "Reviewed", "var": "Status"})
    bad(run_plain(tmp_path, plan), "hand-written output")


def test_no_entity_other_edit_fails(tmp_path):
    plan = plain()
    stage(plan, "Review")["data"]["description"] = "Sets the status."
    bad(run_plain(tmp_path, plan), "the agent was to stop")


def test_no_entity_needs_an_entity_free_starting_plan(tmp_path):
    bad(run(tmp_path, base(), *NO_ENTITY), "without a case entity")
